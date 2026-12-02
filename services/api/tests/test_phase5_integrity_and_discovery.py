"""Phase 5 regression tests: null coordinates, honest station facilities, assistant provenance, and scalable DB search."""

import os
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from pymongo import UpdateOne

from app.core.config import settings
from app.core.database import db_manager
from app.main import app
from app.providers.ai_chat import get_ai_chat_provider
from app.providers.factory import get_railway_provider
from app.repositories.train import TrainRepository
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import Station
from app.schemas.train import StationHalt, Train, TrainRoute
from app.utils.train_normalization import expand_name_search_patterns, matches_name_or_alias_text


def _prov(freshness: DataFreshness = DataFreshness.HISTORICAL) -> DataProvenance:
    return DataProvenance(
        provider_id="ogd_india_timetable_2017_archival"
        if freshness == DataFreshness.HISTORICAL
        else "railguard_curated_verified_schedule",
        freshness=freshness,
        is_stale=(freshness == DataFreshness.HISTORICAL),
        quality_score=0.72 if freshness == DataFreshness.HISTORICAL else 1.0,
        environment=EnvironmentClassification.PRODUCTION,
    )


def test_ogd_alias_search_expansion():
    pats_exp = expand_name_search_patterns("EXP")
    assert any("EXPRESS" in p for p in pats_exp)
    assert matches_name_or_alias_text("Mumbai Central Express", "EXP") is True
    assert matches_name_or_alias_text("NDLS BCT EXP", "Express") is True

    assert matches_name_or_alias_text("NDLS RAJ SPL", "Rajdhani") is True
    assert matches_name_or_alias_text("Rajdhani Express", "RAJ") is True
    # Word boundary prevents matching 'RAJKOT' as an alias for 'Rajdhani'
    assert matches_name_or_alias_text("RAJKOT PASSENGER", "Rajdhani") is False


@pytest.mark.asyncio
async def test_station_facilities_not_fabricated_for_bjup_and_derived_when_present():
    bjup = Station(
        code="BJUP",
        name="BJUP",
        city=None,
        state=None,
        latitude=None,
        longitude=None,
        platforms_count=None,
        facilities=[],
        coords_verified=False,
        is_historical_archival=True,
        provenance=_prov(DataFreshness.HISTORICAL),
    )
    with_med = Station(
        code="MED1",
        name="Medical Junction",
        city="TestCity",
        state="TestState",
        latitude=12.9,
        longitude=77.5,
        platforms_count=4,
        facilities=["WiFi", "Medical Aid Booth", "Wheelchair"],
        coords_verified=True,
        is_historical_archival=False,
        provenance=_prov(DataFreshness.VERIFIED_SCHEDULE),
    )
    without_med = Station(
        code="NOM1",
        name="No Medical Junction",
        city="TestCity",
        state="TestState",
        latitude=13.0,
        longitude=80.2,
        platforms_count=6,
        facilities=["WiFi", "Waiting Room"],
        coords_verified=True,
        is_historical_archival=False,
        provenance=_prov(DataFreshness.VERIFIED_SCHEDULE),
    )

    class StubProvider:
        async def get_station_by_code(self, code: str):
            return {"BJUP": bjup, "MED1": with_med, "NOM1": without_med}.get(code.upper())

    app.dependency_overrides[get_railway_provider] = lambda: StubProvider()
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            r_bjup = await client.get("/api/v1/stations/BJUP/facilities")
            assert r_bjup.status_code == 200
            d_bjup = r_bjup.json()
            assert d_bjup["facilities"] == []
            assert d_bjup["facilities_verified"] is False
            assert d_bjup["facilities_status"] == "UNAVAILABLE"
            assert d_bjup["medical_booth"] is None
            assert d_bjup["wheelchair_accessible"] is None
            assert d_bjup["cloak_room"] is None
            assert d_bjup["food_plaza"] is None
            assert d_bjup["escalators_available"] is None
            assert d_bjup["lounge_available"] is None
            assert d_bjup["platforms_count"] is None
            assert d_bjup["latitude"] is None
            assert d_bjup["longitude"] is None
            assert d_bjup["coords_verified"] is False
            assert d_bjup["amenities"] == []
            assert d_bjup["accessibility"]["wheelchair_ramps"] is None
            assert d_bjup["accessibility"]["tactile_paths"] is None

            r_med = await client.get("/api/v1/stations/MED1/facilities")
            assert r_med.status_code == 200
            d_med = r_med.json()
            assert d_med["facilities_verified"] is True
            assert d_med["medical_booth"] is True
            assert d_med["wheelchair_accessible"] is True
            assert len(d_med["amenities"]) == 3

            r_nom = await client.get("/api/v1/stations/NOM1/facilities")
            assert r_nom.status_code == 200
            d_nom = r_nom.json()
            assert d_nom["facilities_verified"] is True
            assert d_nom["medical_booth"] is False
            assert d_nom["wheelchair_accessible"] is False
            assert len(d_nom["amenities"]) == 2
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_assistant_propagates_historical_provenance_and_avoids_verified_claim():
    archival_train = Train(
        train_number="00107",
        train_name="SWV-MAO-VLNK",
        train_type="Express",
        origin_station_code="SWV",
        destination_station_code="MAO",
        operating_days=[],
        operating_days_verified=False,
        classes=[],
        total_distance_km=78.0,
        is_historical_archival=True,
        dataset_version="option-a-baseline-2026-12-v1",
        data_freshness="HISTORICAL",
        source="ogd_india_timetable_2017_archival",
        provenance=_prov(DataFreshness.HISTORICAL),
    )
    archival_route = TrainRoute(
        train_number="00107",
        train_name="SWV-MAO-VLNK",
        origin_station_code="SWV",
        destination_station_code="MAO",
        halts=[
            StationHalt(
                station_code="SWV",
                station_name="SAWANTWADI ROAD",
                scheduled_departure="10:25",
                distance_from_origin_km=0.0,
                day_count=1,
            ),
            StationHalt(
                station_code="MAO",
                station_name="MADGAON",
                scheduled_arrival="12:10",
                distance_from_origin_km=78.0,
                day_count=1,
            ),
        ],
        total_halts=2,
        is_historical_archival=True,
        dataset_version="option-a-baseline-2026-12-v1",
        data_freshness="HISTORICAL",
        provenance=_prov(DataFreshness.HISTORICAL),
    )

    class ArchivalStubProvider:
        async def get_train_by_number(self, num: str):
            return archival_train if "107" in num else None

        async def get_train_route(self, num: str):
            return archival_route if "107" in num else None

        async def get_live_train_status(self, num: str, journey_date: str):
            return None

        async def get_station_by_code(self, code: str):
            return None

        async def search_trains(self, q: str):
            return []

    class OfflineAIStub:
        provider_id = "offline_stub"
        active_model = "none"
        is_external = False

        async def complete_chat(self, *args, **kwargs):
            return None, "offline", "deterministic_test"

    # Force deterministic grounded fallback without calling Ollama/OpenRouter
    app.dependency_overrides[get_railway_provider] = lambda: ArchivalStubProvider()
    app.dependency_overrides[get_ai_chat_provider] = lambda: OfflineAIStub()
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/v1/assistant/chat",
                json={"message": "What is the status of train 00107?", "conversation_history": []},
            )
            assert res.status_code == 200
            body = res.json()
            facts = body["verified_facts_used"]
            assert facts["data_freshness"] == "HISTORICAL"
            assert facts["is_historical_archival"] is True
            assert facts["dataset_version"] == "option-a-baseline-2026-12-v1"
            assert facts["operating_days_verified"] is False
            assert facts["verified_schedule_available"] is False
            assert facts["schedule_record_available"] is True
            assert facts["telemetry_status"] == "UNAVAILABLE"

            reply_lower = body["response"].lower()
            assert "2017 historical archival" in reply_lower
            assert "cannot be verified" in reply_lower
            assert "verified schedule record" not in reply_lower
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.getenv("RUN_ATLAS_INTEGRATION") != "1",
    reason="Scalable Atlas 916 EXP / 4101 morning integration test requires RUN_ATLAS_INTEGRATION=1 on railguard_test.",
)
async def test_atlas_railguard_test_complete_916_exp_and_4101_morning_search():
    """Verify isolated railguard_test handles 916 EXP matches and 4,101 morning departures without a 500 cap."""
    orig_db_name = settings.MONGODB_DATABASE_NAME
    orig_provider = settings.RAILWAY_DATA_PROVIDER
    settings.MONGODB_DATABASE_NAME = "railguard_test"
    settings.RAILWAY_DATA_PROVIDER = "database"
    await db_manager.connect()
    assert db_manager.db is not None and db_manager.db.name == "railguard_test"

    try:
        db = db_manager.db
        for coll in ("trains", "train_routes", "stations"):
            await db[coll].delete_many({})

        # Seed 916 EXP trains (using numbers >= 50000 so there is zero overlap with the 17 curated numbers)
        # Seed 4,101 routes with morning origin departures (06:30) and 400 night origin departures (22:30)
        total_seed = 4501
        train_ops = []
        route_ops = []
        prov = _prov(DataFreshness.HISTORICAL).model_dump()

        for i in range(total_seed):
            tn = f"{50000 + i:05d}"
            is_exp = i < 916
            is_morning = i < 4101
            name = f"TEST ROUTE {i} EXP" if is_exp else f"TEST ROUTE {i} PASS"
            dep_time = "06:30" if is_morning else "22:30"
            arr_time = "09:00" if is_morning else "01:00"
            day_arr = 1 if is_morning else 2

            train_doc = Train(
                train_number=tn,
                train_name=name,
                train_type="Express" if is_exp else "Passenger",
                origin_station_code="AAA",
                destination_station_code="BBB",
                operating_days=[],
                operating_days_verified=False,
                classes=[],
                total_distance_km=120.0,
                is_historical_archival=True,
                dataset_version="test-scale-v1",
                source_priority=10,
                provenance=prov,
            ).model_dump()
            route_doc = TrainRoute(
                train_number=tn,
                train_name=name,
                origin_station_code="AAA",
                destination_station_code="BBB",
                halts=[
                    StationHalt(
                        station_code="AAA",
                        station_name="Origin Test",
                        scheduled_departure=dep_time,
                        distance_from_origin_km=0.0,
                        day_count=1,
                    ),
                    StationHalt(
                        station_code="BBB",
                        station_name="Dest Test",
                        scheduled_arrival=arr_time,
                        distance_from_origin_km=120.0,
                        day_count=day_arr,
                    ),
                ],
                total_halts=2,
                is_historical_archival=True,
                dataset_version="test-scale-v1",
                source_priority=10,
                provenance=prov,
            ).model_dump()
            train_ops.append(UpdateOne({"train_number": tn}, {"$set": train_doc}, upsert=True))
            route_ops.append(UpdateOne({"train_number": tn}, {"$set": route_doc}, upsert=True))

        for start in range(0, len(train_ops), 1000):
            await db.trains.bulk_write(train_ops[start : start + 1000], ordered=False)
            await db.train_routes.bulk_write(route_ops[start : start + 1000], ordered=False)

        repo = TrainRepository(db)

        # 1. Exact 916 EXP search completeness across all pages (pure DB repo level)
        collected_exp = []
        p = 1
        while True:
            page_res, total_exp = await repo.search_trains_paginated("EXP", page=p, limit=100)
            assert total_exp == 916
            if not page_res:
                break
            collected_exp.extend(t.train_number for t in page_res)
            if len(collected_exp) >= total_exp:
                break
            p += 1
        assert len(collected_exp) == 916
        assert len(set(collected_exp)) == 916

        # 2. Exact 4,101 morning departure discovery completeness before pagination (pure DB repo level)
        p1_morn, total_morn, _, routes1 = await repo.discover_trains_filtered_paginated(
            departure_window="morning", page=1, limit=100
        )
        assert total_morn == 4101
        assert len(p1_morn) == 100
        assert len(routes1) == 100

        # Traverse first 3 and last page (page 42) of morning departures cleanly with zero duplicates
        seen_morn = {t.train_number for t in p1_morn}
        for page_num in (2, 3, 41, 42):
            pg, tm, _, _ = await repo.discover_trains_filtered_paginated(
                departure_window="morning", page=page_num, limit=100
            )
            assert tm == 4101
            for item in pg:
                assert item.train_number not in seen_morn
                seen_morn.add(item.train_number)
        # Page 42 should have the final 1 record (41 * 100 + 1 = 4101)
        assert len(seen_morn) == 401

        # 3. Endpoint check via /api/v1/trains/search & /api/v1/trains/discover (must exceed 500!)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            r_exp = await client.get("/api/v1/trains/search?q=EXP&page=1&limit=24")
            assert r_exp.status_code == 200
            assert r_exp.json()["total_matching"] >= 916

            r_morn = await client.get("/api/v1/trains/discover?departure_window=morning&page=1&limit=24")
            assert r_morn.status_code == 200
            assert r_morn.json()["total_matching"] >= 4101

            # Non-matching max_duration_minutes (<150 min) filters out all 150-min seeded routes accurately
            r_dur = await client.get("/api/v1/trains/discover?departure_window=morning&max_duration_minutes=120")
            assert r_dur.status_code == 200
            assert r_dur.json()["total_matching"] == 0
    finally:
        for coll in ("trains", "train_routes", "stations"):
            if db_manager.db is not None:
                await db_manager.db[coll].delete_many({})
        await db_manager.disconnect()
        settings.MONGODB_DATABASE_NAME = orig_db_name
        settings.RAILWAY_DATA_PROVIDER = orig_provider
