"""Phase 4 regression tests: Train normalization, ranked search, DB pagination, provenance, and catalogue status."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.database import db_manager
from app.data.ingestion_pipeline import build_option_a_dataset, execute_ingestion
from app.main import app
from app.providers.database_provider import DatabaseRailwayProvider
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.train import CatalogueStatus, Train
from app.utils.train_normalization import (
    normalize_train_number,
    rank_train_match,
    train_number_lookup_candidates,
)


def test_shared_normalization_and_exact_ranking():
    assert normalize_train_number("02951") == "02951"
    assert normalize_train_number("2951") == "02951"
    assert normalize_train_number("012951") == "12951"
    assert normalize_train_number("K") is None

    cands = train_number_lookup_candidates("012951")
    assert "12951" in cands and "012951" in cands

    prov_v = DataProvenance(
        provider_id="railguard_curated_verified_schedule",
        freshness=DataFreshness.VERIFIED_SCHEDULE,
        environment=EnvironmentClassification.PRODUCTION,
    )
    exact = Train(
        train_number="12951",
        train_name="Mumbai Rajdhani",
        train_type="Rajdhani",
        origin_station_code="MMCT",
        destination_station_code="NDLS",
        source_priority=100,
        provenance=prov_v,
    )
    prefix = Train(
        train_number="129510",
        train_name="12951 Special Link",
        train_type="Express",
        origin_station_code="MMCT",
        destination_station_code="BRC",
        source_priority=20,
        provenance=prov_v,
    )
    name_only = Train(
        train_number="99999",
        train_name="Express 12951 Shuttle",
        train_type="Express",
        origin_station_code="ST",
        destination_station_code="BRC",
        source_priority=20,
        provenance=prov_v,
    )
    sorted_list = sorted([name_only, prefix, exact], key=lambda t: rank_train_match(t, "12951"))
    assert [t.train_number for t in sorted_list] == ["12951", "129510", "99999"]


@pytest.mark.asyncio
async def test_unit_leading_zero_lookup_pagination_and_unavailable_in_production():
    provider = DatabaseRailwayProvider()

    # Leading-zero query '012951' resolves curated '12951' without fabricating live telemetry
    t = await provider.get_train_by_number("012951")
    assert t is not None
    assert t.train_number == "12951"
    assert t.data_freshness == "VERIFIED_SCHEDULE"
    assert t.source in ("verified_indian_railways_schedule_provider", "railguard_curated_verified_schedule")
    assert t.operating_days_verified is True

    rt = await provider.get_train_route("012951")
    assert rt is not None
    assert rt.train_number == "12951"
    assert rt.halts[0].station_code == "MMCT"
    assert rt.halts[-1].station_code == "NDLS"

    # Pagination across curated 17-train catalogue
    page1, total1, _, _, st1 = await provider.discover_trains_paginated(page=1, limit=5)
    page2, total2, _, _, _ = await provider.discover_trains_paginated(page=2, limit=5)
    assert total1 == 17 and total2 == 17
    assert len(page1) == 5 and len(page2) == 5
    assert {x.train_number for x in page1}.isdisjoint({x.train_number for x in page2})
    assert st1["catalogue_status"] in (CatalogueStatus.STARTER_FALLBACK_ONLY, CatalogueStatus.DATABASE_BACKED)

    # Production unavailable DB returns 503 UNAVAILABLE rather than silently falling back to mock data
    transport = ASGITransport(app=app)
    orig_connected = db_manager.is_connected
    orig_db = db_manager.db
    try:
        db_manager.is_connected = False
        db_manager.db = None
        with patch.object(settings, "ENVIRONMENT", "production"), \
             patch.object(settings, "USE_MOCK_RAILWAY_PROVIDER", False), \
             patch.object(settings, "RAILWAY_DATA_PROVIDER", "database"):
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                status_res = await client.get("/api/v1/trains/catalogue/status")
                assert status_res.status_code == 200
                assert status_res.json()["catalogue_status"] == "UNAVAILABLE"
                assert status_res.json()["database_connected"] is False

                search_res = await client.get("/api/v1/trains/search?q=12951")
                assert search_res.status_code == 503

                disc_res = await client.get("/api/v1/trains/discover")
                assert disc_res.status_code == 503
    finally:
        db_manager.is_connected = orig_connected
        db_manager.db = orig_db


@pytest.mark.asyncio
async def test_unit_discover_endpoint_pagination_metadata_and_no_fabricated_defaults():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/trains/discover?page=1&limit=5")
        assert res.status_code == 200
        data = res.json()
        assert data["page"] == 1
        assert data["limit"] == 5
        assert data["total"] == 5
        assert data["total_matching"] >= 17
        assert data["has_next"] is True
        assert data["has_previous"] is False
        assert data["catalogue_status"] in ("STARTER_FALLBACK_ONLY", "DATABASE_BACKED")
        first = data["results"][0]
        assert "data_freshness" in first
        assert "source" in first
        assert "operating_days_verified" in first


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.getenv("RUN_ATLAS_INTEGRATION") != "1",
    reason="Live Atlas Phase 4 discovery integration suite requires RUN_ATLAS_INTEGRATION=1 on railguard_test.",
)
async def test_atlas_railguard_test_phase4_discovery_and_historical_vs_verified():
    orig_db_name = settings.MONGODB_DATABASE_NAME
    orig_provider = settings.RAILWAY_DATA_PROVIDER
    settings.MONGODB_DATABASE_NAME = "railguard_test"
    settings.RAILWAY_DATA_PROVIDER = "database"
    await db_manager.connect()
    assert db_manager.db is not None and db_manager.db.name == "railguard_test"

    try:
        # 1. Distinguish empty connected database -> STARTER_FALLBACK_ONLY
        for c in ("stations", "trains", "train_routes", "ingestion_runs"):
            await db_manager.db[c].delete_many({})

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            empty_status = (await client.get("/api/v1/trains/catalogue/status")).json()
            assert empty_status["database_connected"] is True
            assert empty_status["database_trains_count"] == 0
            assert empty_status["catalogue_status"] == "STARTER_FALLBACK_ONLY"

        # 2. Seed Option A sample fixture (including leading-zero archival '02951' + curated '12951') into railguard_test
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            st_path = tmp / "stations.json"
            st_path.write_text(
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {
                                "type": "Feature",
                                "geometry": {"type": "Point", "coordinates": [72.8194, 18.9696]},
                                "properties": {"code": "MMCT", "name": "Mumbai Central (Old)", "state": "Maharashtra"},
                            },
                            {
                                "type": "Feature",
                                "geometry": None,
                                "properties": {"code": "ARCH1", "name": "Archival Junction"},
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            csv_path = tmp / "Train_details_22122017.csv"
            csv_lines = [
                "Train No,Train Name,SEQ,Station Code,Station Name,Arrival time,Departure Time,Distance,Source Station,Source Station Name,Destination Station,Destination Station Name",
                "2951,BCT-NDLS ARCHIVAL SPL,1,MMCT,Mumbai Central,00:00:00,16:40:00,0,MMCT,Mumbai,NDLS,New Delhi",
                "2951,BCT-NDLS ARCHIVAL SPL,2,ARCH1,Archival Junction,23:10:00,23:15:00,500,MMCT,Mumbai,NDLS,New Delhi",
                "2951,BCT-NDLS ARCHIVAL SPL,3,NDLS,New Delhi,08:15:00,00:00:00,1384,MMCT,Mumbai,NDLS,New Delhi",
                "12951,OLD ARCHIVAL RAJDHANI 2017,1,MMCT,Mumbai Central,00:00:00,16:30:00,0,MMCT,Mumbai,NDLS,New Delhi",
                "12951,OLD ARCHIVAL RAJDHANI 2017,2,NDLS,New Delhi,08:00:00,00:00:00,1384,MMCT,Mumbai,NDLS,New Delhi",
            ]
            csv_path.write_text("\n".join(csv_lines), encoding="utf-8")

            stations, trains, routes, report = build_option_a_dataset(
                stations_json_path=st_path,
                ogd_csv_path=csv_path,
                dataset_version="qa-phase4-v1",
                dry_run=False,
            )
            await execute_ingestion(db_manager.db, stations, trains, routes, report, backup_dir=tmp / "backups")

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # DATABASE_BACKED check
            st_json = (await client.get("/api/v1/trains/catalogue/status")).json()
            assert st_json["catalogue_status"] == "DATABASE_BACKED"
            assert st_json["database_trains_count"] == 18  # 17 curated + 02951 archival

            # Leading-zero query '2951' and '02951' return archival '02951' with honest HISTORICAL provenance
            res_2951 = await client.get("/api/v1/trains/search?q=2951")
            assert res_2951.status_code == 200
            matches_2951 = res_2951.json()["results"]
            assert any(t["train_number"] == "02951" for t in matches_2951)

            res_02951 = await client.get("/api/v1/trains/02951")
            assert res_02951.status_code == 200
            arch_doc = res_02951.json()
            assert arch_doc["train_number"] == "02951"
            assert arch_doc["is_historical_archival"] is True
            assert arch_doc["data_freshness"] == "HISTORICAL"
            assert arch_doc["operating_days"] == []
            assert arch_doc["operating_days_verified"] is False
            assert arch_doc["classes"] == []
            assert arch_doc["dataset_version"] == "qa-phase4-v1"

            # Curated 12951 kept higher VERIFIED_SCHEDULE provenance
            res_12951 = await client.get("/api/v1/trains/12951")
            assert res_12951.status_code == 200
            ver_doc = res_12951.json()
            assert ver_doc["is_historical_archival"] is False
            assert ver_doc["data_freshness"] == "VERIFIED_SCHEDULE"
            assert ver_doc["operating_days_verified"] is True

            # Leading-zero extra-zero query '012951' matches '12951'
            res_012951 = await client.get("/api/v1/trains/search?q=012951")
            assert res_012951.status_code == 200
            assert res_012951.json()["results"][0]["train_number"] == "12951"

            # Station halt route search finds train passing through intermediate ARCH1
            res_arch_station = await client.get("/api/v1/trains/discover?from_station=ARCH1&to_station=NDLS")
            assert res_arch_station.status_code == 200
            arch_items = res_arch_station.json()["results"]
            assert len(arch_items) == 1
            assert arch_items[0]["train_number"] == "02951"
            assert arch_items[0]["boarding_station_code"] == "ARCH1"

            # Pagination + include_historical=False filter
            p1 = (await client.get("/api/v1/trains/discover?page=1&limit=10&include_historical=true")).json()
            p2 = (await client.get("/api/v1/trains/discover?page=2&limit=10&include_historical=true")).json()
            assert p1["total_matching"] == 18
            assert p1["has_next"] is True and p2["has_previous"] is True
            assert len(p1["results"]) == 10 and len(p2["results"]) == 8

            verified_only = (await client.get("/api/v1/trains/discover?include_historical=false")).json()
            assert verified_only["total_matching"] == 17
            assert all(t["is_historical_archival"] is False for t in verified_only["results"])
    finally:
        for c in ("stations", "trains", "train_routes", "ingestion_runs"):
            await db_manager.db[c].delete_many({})
        await db_manager.disconnect()
        settings.MONGODB_DATABASE_NAME = orig_db_name
        settings.RAILWAY_DATA_PROVIDER = orig_provider
