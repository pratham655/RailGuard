"""Unit & isolated safety tests for Option A open-data railway ingestion pipeline."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import settings
from app.core.database import db_manager
from app.data.ingestion_pipeline import (
    PRIORITY_CURATED_VERIFIED,
    PRIORITY_OGD_2017_ARCHIVAL,
    build_option_a_dataset,
    execute_ingestion,
    normalize_train_number,
    rollback_ingestion,
)
from app.schemas.provenance import DataFreshness


def _write_sample_sources(tmp: Path) -> tuple[Path, Path]:
    st_path = tmp / "stations.json"
    st_payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [72.8194, 18.9696]},
                "properties": {"code": "MMCT", "name": "Mumbai Central (Old)", "state": "Maharashtra", "zone": "WR"},
            },
            {
                "type": "Feature",
                "geometry": None,
                "properties": {"code": "NOGM", "name": "No Geometry Junction", "state": None, "zone": "CR"},
            },
        ],
    }
    st_path.write_text(json.dumps(st_payload), encoding="utf-8")

    csv_path = tmp / "Train_details_22122017.csv"
    csv_lines = [
        "Train No,Train Name,SEQ,Station Code,Station Name,Arrival time,Departure Time,Distance,Source Station,Source Station Name,Destination Station,Destination Station Name",
        # Leading zero stripped by Excel (2951 -> 02951) + unenriched OGD station stub (STUB1)
        "2951,BCT-NDLS SPL,1,NOGM,No Geometry Junction,00:00:00,17:00:00,0,NOGM,NOGM,STUB1,STUB1",
        "2951,BCT-NDLS SPL,2,STUB1,Stub One Halt,01:15:00,01:20:00,450,NOGM,NOGM,STUB1,STUB1",
        # Collision with curated train 12951 (must NOT overwrite higher priority curated 12951)
        "12951,ARCHIVAL RAJDHANI 2017,1,NOGM,No Geometry Junction,00:00:00,16:30:00,0,NOGM,NOGM,STUB1,STUB1",
        "12951,ARCHIVAL RAJDHANI 2017,2,STUB1,Stub One Halt,08:00:00,00:00:00,1384,NOGM,NOGM,STUB1,STUB1",
        # Corrupted CSV row ('K')
        "K,12:16:00,12:17:00,214,UBL,HUBLI JN.,BJP,BIJAPUR,NA,NA,NA,NA",
        # Non-monotonic distance train (99901 -> rejected)
        "99901,BAD DIST EXP,1,NOGM,No Geometry Junction,00:00:00,10:00:00,100,NOGM,NOGM,STUB1,STUB1",
        "99901,BAD DIST EXP,2,STUB1,Stub One Halt,12:00:00,00:00:00,50,NOGM,NOGM,STUB1,STUB1",
        # Single-halt train (99902 -> rejected)
        "99902,SINGLE HALT EXP,1,NOGM,No Geometry Junction,00:00:00,10:00:00,0,NOGM,NOGM,NOGM,NOGM",
    ]
    csv_path.write_text("\n".join(csv_lines), encoding="utf-8")
    return st_path, csv_path


def test_normalize_train_number_preserves_leading_zeros():
    assert normalize_train_number("02951") == "02951"
    assert normalize_train_number("2951") == "02951"
    assert normalize_train_number("107") == "00107"
    assert normalize_train_number("12951") == "12951"
    assert normalize_train_number("K") is None
    assert normalize_train_number("123456") is None
    assert normalize_train_number("") is None


def test_option_a_validation_provenance_and_priority_protection():
    with tempfile.TemporaryDirectory() as tmpdir:
        st_path, csv_path = _write_sample_sources(Path(tmpdir))
        stations, trains, routes, report = build_option_a_dataset(
            stations_json_path=st_path,
            ogd_csv_path=csv_path,
            dataset_version="qa-option-a-v1",
            dry_run=True,
        )

        # Leading-zero train preserved as string without inventing operating days or classes
        assert "02951" in trains
        archival = trains["02951"]
        assert archival["is_historical_archival"] is True
        assert archival["operating_days_verified"] is False
        assert archival["operating_days"] == []
        assert archival["classes"] == []
        assert archival["source_priority"] == PRIORITY_OGD_2017_ARCHIVAL
        assert archival["provenance"]["freshness"] == DataFreshness.HISTORICAL.value
        assert archival["provenance"]["is_stale"] is True
        assert routes["02951"]["halts"][1]["day_count"] == 2  # midnight crossing 17:00 -> 01:15

        # Curated train 12951 protected against downgrade
        assert trains["12951"]["is_historical_archival"] is False
        assert trains["12951"]["operating_days_verified"] is True
        assert trains["12951"]["source_priority"] == PRIORITY_CURATED_VERIFIED
        assert trains["12951"]["provenance"]["freshness"] == DataFreshness.VERIFIED_SCHEDULE.value
        assert "Mumbai Tejas Rajdhani Express" in trains["12951"]["train_name"]

        # Station without geometry / OGD stub never invents 0.0 coordinates
        assert stations["NOGM"]["coords_verified"] is False
        assert stations["NOGM"]["latitude"] is None
        assert stations["NOGM"]["longitude"] is None
        assert "location" not in stations["NOGM"]
        assert stations["STUB1"]["coords_verified"] is False

        # Corrupted CSV row & invalid routes rejected and counted
        assert report.rejected_csv_rows == 1
        assert report.rejected_trains == 2
        assert "99901" not in trains
        assert "99902" not in trains
        assert report.leading_zero_trains_preserved >= 1
        assert report.estimated_total_atlas_mb > 0


@pytest.mark.asyncio
async def test_dry_run_never_writes_to_database():
    with tempfile.TemporaryDirectory() as tmpdir:
        st_path, csv_path = _write_sample_sources(Path(tmpdir))
        stations, trains, routes, report = build_option_a_dataset(
            stations_json_path=st_path,
            ogd_csv_path=csv_path,
            dry_run=True,
        )

        mock_db = MagicMock()
        for col_name in ("stations", "trains", "train_routes"):
            col = MagicMock()
            # Empty cursor returning no existing docs
            async def _empty_iter():
                if False:
                    yield {}

            col.find.return_value = _empty_iter()
            col.bulk_write = AsyncMock()
            setattr(mock_db, col_name, col)

        res = await execute_ingestion(mock_db, stations, trains, routes, report)
        assert res.dry_run is True
        assert res.applied_counts == {"stations": 0, "trains": 0, "train_routes": 0}
        mock_db.stations.bulk_write.assert_not_called()
        mock_db.trains.bulk_write.assert_not_called()
        mock_db.train_routes.bulk_write.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.getenv("RUN_ATLAS_INTEGRATION") != "1",
    reason="Live Atlas apply+rollback test requires RUN_ATLAS_INTEGRATION=1 on isolated railguard_test DB.",
)
async def test_isolated_atlas_apply_idempotency_and_rollback():
    orig_db = settings.MONGODB_DATABASE_NAME
    settings.MONGODB_DATABASE_NAME = "railguard_test"
    await db_manager.connect()
    assert db_manager.db is not None and db_manager.db.name == "railguard_test"

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            st_path, csv_path = _write_sample_sources(tmp)
            backup_dir = tmp / "backups"

            # Insert an unrelated user record to prove rollback never touches user data
            await db_manager.db.users.insert_one({"user_id": "qa_keep_user", "normalized_email": "keep@test.local"})

            stations, trains, routes, report = build_option_a_dataset(
                stations_json_path=st_path,
                ogd_csv_path=csv_path,
                dataset_version="qa-rollback-v1",
                dry_run=False,
            )
            await execute_ingestion(db_manager.db, stations, trains, routes, report, backup_dir=backup_dir)
            assert await db_manager.db.trains.count_documents({"train_number": "02951"}) == 1
            assert await db_manager.db.trains.count_documents({"train_number": "12951"}) == 1

            # Running older low-priority ingestion again must skip higher-priority curated 12951
            stations2, trains2, routes2, report2 = build_option_a_dataset(
                stations_json_path=st_path,
                ogd_csv_path=csv_path,
                dataset_version="qa-rollback-v2",
                dry_run=True,
            )
            # Downgrade 12951 locally in test dict to simulate archival-only rerun
            trains2["12951"]["source_priority"] = 20
            await execute_ingestion(db_manager.db, stations2, trains2, routes2, report2)
            assert report2.skipped_higher_priority_trains >= 1

            # Safe rollback of run 1 removes ingested records and preserves users
            rb = await rollback_ingestion(db_manager.db, Path(report.backup_path))
            assert rb["deleted_trains"] >= 1
            assert await db_manager.db.trains.count_documents({"train_number": "02951"}) == 0
            assert await db_manager.db.users.count_documents({"user_id": "qa_keep_user"}) == 1
    finally:
        for col in ("users", "stations", "trains", "train_routes", "ingestion_runs"):
            await db_manager.db[col].delete_many({})
        await db_manager.disconnect()
        settings.MONGODB_DATABASE_NAME = orig_db
