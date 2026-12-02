"""Phase 6 deterministic backend tests: RailCore resilience, caching, quota, IST boundaries, and journey alerts."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.providers.factory import get_railway_provider
from app.providers.railcore import (
    RAILCORE_CACHE_MAX_ENTRIES,
    RAILCORE_NEGATIVE_CACHE_TTL_SECONDS,
    RAILCORE_STALE_GRACE_SECONDS,
    RailCoreRailwayProvider,
)
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.train import StationHalt, TrainRoute
from app.utils.ist_time import current_ist_date_str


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


def test_ist_journey_date_boundaries_around_midnight():
    # 18:29:59 UTC == 23:59:59 IST (same calendar day in India)
    before_midnight_ist = datetime(2026, 12, 2, 18, 29, 59, tzinfo=timezone.utc)
    assert current_ist_date_str(before_midnight_ist) == "2026-12-02"

    # 18:30:00 UTC == 00:00:00 IST (next calendar day in India!)
    at_midnight_ist = datetime(2026, 12, 2, 18, 30, 0, tzinfo=timezone.utc)
    assert current_ist_date_str(at_midnight_ist) == "2026-12-03"


@pytest.mark.asyncio
async def test_railcore_honest_status_mapping_and_missing_fields_stay_none():
    prov = RailCoreRailwayProvider(database_fallback=MagicMock())
    prov._api_key = "test_key_valid_12345"

    # 1. NOT_STARTED without speed, distance, coords, or ETA must stay None (no 0 / "In Transit")
    resp_not_started = MagicMock()
    resp_not_started.status_code = 200
    resp_not_started.headers = {}
    resp_not_started.json.return_value = {
        "success": True,
        "data": {
            "train_number": "12951",
            "train_name": "Test Rajdhani",
            "journey_date": "2026-12-02",
            "status": "NOT_STARTED",
            "status_text": "Scheduled to depart at 17:00",
            "current_station_code": "MMCT",
            "current_station_name": "Mumbai Central",
            "next_stop": {
                "station_code": "BVI",
                "station_name": "Borivali",
                "platform_number": "6",
                "timing_basis": "predicted",
            },
            "stations": [
                {"station_code": "MMCT", "station_name": "Mumbai Central", "has_arrived": True, "has_departed": False, "platform_number": "1"},
                {"station_code": "BVI", "station_name": "Borivali", "has_arrived": False, "has_departed": False},
            ],
        },
        "meta": {"timestamp": "2026-12-02T13:30:00+05:30", "freshness": {"retrieved_at": "2026-12-02T08:00:00Z"}},
    }
    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=resp_not_started)):
        res, meta = await prov.get_live_train_status_result("12951", "2026-12-02")

    assert res is not None and meta["reason"] == "LIVE_OK"
    assert res["current_status"] == "NOT_STARTED"
    assert res["status_text"] == "Scheduled to depart at 17:00"
    assert res["platform_number"] == "6"
    assert res["speed_kmh"] is None
    assert res["next_station_distance_km"] is None
    assert res["next_station_eta"] is None
    assert res["destination_eta"] is None
    assert res["reported_latitude"] is None
    assert res["reported_longitude"] is None
    assert [h["status"] for h in res["live_halts"]] == ["AT_STATION", "UPCOMING"]

    # 2. CANCELLED, DIVERTED, RESCHEDULED preserved
    for raw_status, extra, expected in [
        ("CANCELLED", {"cancellation": {"fully_cancelled": True, "message": "Track maintenance"}}, "CANCELLED"),
        ("DIVERTED", {"diversion": {"message": "Diverted via BRC"}}, "DIVERTED"),
        ("RESCHEDULED", {"rescheduled_minutes": 45}, "RESCHEDULED"),
    ]:
        prov._cache.clear()
        mock_r = MagicMock()
        mock_r.status_code = 200
        mock_r.headers = {}
        payload_data = {"train_number": "12952", "status": raw_status, **extra}
        mock_r.json.return_value = {"success": True, "data": payload_data, "meta": {}}
        with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=mock_r)):
            mapped, _ = await prov.get_live_train_status_result("12952", "2026-12-02")
        assert mapped is not None
        assert mapped["current_status"] == expected
        if expected == "CANCELLED":
            assert mapped["is_cancelled"] is True
            assert mapped["cancellation_message"] == "Track maintenance"
        if expected == "DIVERTED":
            assert mapped["is_diverted"] is True
            assert mapped["diversion_details"] == "Diverted via BRC"
        if expected == "RESCHEDULED":
            assert mapped["rescheduled_minutes"] == 45


@pytest.mark.asyncio
async def test_railcore_stale_cache_fallback_and_expiry_and_lru_bounds():
    prov = RailCoreRailwayProvider(database_fallback=MagicMock())
    prov._api_key = "test_key_valid_12345"
    prov._max_age = 60

    # Populate cache > max_age (200s old, within 30m grace window)
    key = "12951_2026-12-02"
    base_time = 1_700_000_000.0
    prov._put_lru(
        prov._cache,
        key,
        {
            "cached_at": base_time - 200.0,
            "source_timestamp_utc": "2026-12-02T08:00:00Z",
            "data": {
                "train_number": "12951",
                "train_name": "Test Express",
                "journey_date": "2026-12-02",
                "current_status": "RUNNING",
                "is_cancelled": False,
                "is_diverted": False,
                "provenance": {
                    "provider_id": "railcore_live_telemetry",
                    "retrieval_timestamp_utc": "2026-12-02T08:00:00Z",
                    "source_timestamp_utc": "2026-12-02T08:00:00Z",
                    "freshness": DataFreshness.LIVE_TELEMETRY,
                    "is_stale": False,
                    "quality_score": 0.98,
                    "environment": EnvironmentClassification.PRODUCTION,
                },
            },
        },
    )

    # Upstream times out twice -> serves eligible stale cache marked CACHED_VERIFIED_DATA + is_stale=True
    with patch("time.time", return_value=base_time), \
         patch("asyncio.sleep", new=AsyncMock()), \
         patch("httpx.AsyncClient.get", side_effect=httpx.TimeoutException("read timeout")) as mock_get:
        res, meta = await prov.get_live_train_status_result("12951", "2026-12-02")
        assert mock_get.call_count == 2  # 1 initial + 1 retry
        assert res is not None
        assert res["is_stale"] is True
        assert res["provenance"]["freshness"] == DataFreshness.CACHED_VERIFIED_DATA
        assert res["provenance"]["is_stale"] is True
        assert res["provenance"]["source_timestamp_utc"] == "2026-12-02T08:00:00Z"
        assert res["unavailable_reason"] == "TIMEOUT"
        assert meta["stale_served"] is True

    # Past 30-min stale grace -> evicted and returns None UNAVAILABLE
    with patch("time.time", return_value=base_time + RAILCORE_STALE_GRACE_SECONDS + 10.0), \
         patch("asyncio.sleep", new=AsyncMock()), \
         patch("httpx.AsyncClient.get", side_effect=httpx.TimeoutException("read timeout")):
        res_expired, meta_exp = await prov.get_live_train_status_result("12951", "2026-12-02")
        assert res_expired is None
        assert meta_exp["reason"] == "TIMEOUT"

    # LRU bound check (max 500 entries)
    for i in range(RAILCORE_CACHE_MAX_ENTRIES + 25):
        prov._put_lru(prov._cache, f"{10000 + i}_2026-12-02", {"cached_at": base_time, "data": {}})
    assert len(prov._cache) == RAILCORE_CACHE_MAX_ENTRIES
    assert "10000_2026-12-02" not in prov._cache


@pytest.mark.asyncio
async def test_railcore_retry_negative_cache_and_daily_quota_exhaustion():
    prov = RailCoreRailwayProvider(database_fallback=MagicMock())
    prov._api_key = "test_key_valid_12345"

    # 1. Transient timeout recovered on 1st retry
    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.headers = {"x-railcore-ratelimit-day-remaining": "1", "x-railcore-ratelimit-day-limit": "100"}
    ok_resp.json.return_value = {"success": True, "data": {"train_number": "12951", "status": "RUNNING"}, "meta": {}}

    with patch("asyncio.sleep", new=AsyncMock()), \
         patch("httpx.AsyncClient.get", side_effect=[httpx.TimeoutException("t1"), ok_resp]) as mock_get:
        res, _ = await prov.get_live_train_status_result("12951", "2026-12-02")
        assert res is not None and mock_get.call_count == 2

    # 2. HTTP 400 unlisted train negative-cached -> second call makes zero upstream calls
    resp_400 = MagicMock()
    resp_400.status_code = 400
    resp_400.headers = {}
    resp_400.text = ""
    resp_400.json.return_value = {"success": False, "error": {"message": "This train is not in the train catalog, so pass 'from' and 'to'"}}
    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=resp_400)) as mock_get:
        r1, m1 = await prov.get_live_train_status_result("00107", "2026-12-02")
        r2, m2 = await prov.get_live_train_status_result("00107", "2026-12-02")
        assert r1 is None and r2 is None
        assert m1["reason"] == "UNLISTED_TRAIN"
        assert m2.get("negative_cached") is True
        assert mock_get.call_count == 1  # NO retry on 400 and cached for 12m!

    # Expire negative cache and confirm 401 auth errors are NOT negative-cached
    resp_401 = MagicMock()
    resp_401.status_code = 401
    resp_401.headers = {}
    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=resp_401)) as mock_get:
        await prov.get_live_train_status_result("12004", "2026-12-02")
        assert "12004_2026-12-02" not in prov._negative_cache
        health = prov.get_health_details()
        assert health["status"] == "unavailable"
    prov._auth_failed = False

    # 3. Daily quota exhausted (day_remaining=0) blocks further upstream calls until reset
    prov._rate_limit_info["day_remaining"] = "0"
    prov._rate_limit_info["day_reset_epoch"] = str(int(1_700_000_500))
    with patch("time.time", return_value=1_700_000_100.0), \
         patch("httpx.AsyncClient.get", new=AsyncMock()) as mock_get:
        res_q, meta_q = await prov.get_live_train_status_result("22436", "2026-12-02")
        assert res_q is None
        assert meta_q["reason"] == "QUOTA_EXHAUSTED"
        assert meta_q["retry_after_seconds"] == 400
        assert mock_get.call_count == 0
        assert prov.get_health_details()["status"] == "throttled"

    # 4. Invalid train number rejected without upstream call
    with patch("httpx.AsyncClient.get", new=AsyncMock()) as mock_get:
        res_inv, meta_inv = await prov.get_live_train_status_result("INVALID!", "2026-12-02")
        assert res_inv is None
        assert meta_inv["reason"] == "INVALID_TRAIN_NUMBER"
        assert mock_get.call_count == 0


@pytest.mark.asyncio
async def test_historical_route_unlisted_live_tracking_and_retry_after_endpoint():
    archival_route = TrainRoute(
        train_number="00107",
        train_name="SWV-MAO-VLNK",
        origin_station_code="SWV",
        destination_station_code="MAO",
        halts=[StationHalt(station_code="SWV", station_name="SAWANTWADI ROAD", distance_from_origin_km=0, day_count=1)],
        total_halts=1,
        is_historical_archival=True,
        dataset_version="option-a-baseline-2026-12-v1",
        data_freshness="HISTORICAL",
        provenance=_prov(DataFreshness.HISTORICAL),
    )
    stub_db = MagicMock()
    stub_db.get_train_route = AsyncMock(return_value=archival_route)
    prov = RailCoreRailwayProvider(database_fallback=stub_db)
    prov._api_key = "test_key_valid_12345"

    app.dependency_overrides[get_railway_provider] = lambda: prov
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Invalid train number -> 400
            r_inv = await client.get("/api/v1/tracking/ABC")
            assert r_inv.status_code == 400
            assert r_inv.json()["error"]["reason"] == "INVALID_TRAIN_NUMBER"

            # 2. Historical archival train unlisted on RailCore -> 503 + route provenance preserved separately
            resp_400 = MagicMock()
            resp_400.status_code = 400
            resp_400.headers = {}
            resp_400.text = ""
            resp_400.json.return_value = {"success": False, "error": {"message": "not in the train catalog, so pass 'from' and 'to'"}}

            import httpx

            real_get = httpx.AsyncClient.get

            async def _dispatch_400(self_client, url, *args, **kwargs):
                if str(url).startswith("https://") or str(url).startswith("http://") and not str(url).startswith("http://test"):
                    return resp_400
                return await real_get(self_client, url, *args, **kwargs)

            with patch("httpx.AsyncClient.get", new=_dispatch_400):
                r_hist = await client.get("/api/v1/tracking/00107?journey_date=2026-12-02")
            assert r_hist.status_code == 503
            err = r_hist.json()["error"]
            assert err["reason"] == "UNLISTED_TRAIN"
            assert err["telemetry_freshness"] == "UNAVAILABLE"
            assert err["route_provenance"]["is_historical_archival"] is True
            assert err["route_provenance"]["freshness"] == "HISTORICAL"

            # 3. 429 upstream -> HTTP 429 + Retry-After header
            resp_429 = MagicMock()
            resp_429.status_code = 429
            resp_429.headers = {"Retry-After": "45"}

            async def _dispatch_429(self_client, url, *args, **kwargs):
                if str(url).startswith("https://") or str(url).startswith("http://") and not str(url).startswith("http://test"):
                    return resp_429
                return await real_get(self_client, url, *args, **kwargs)

            with patch("httpx.AsyncClient.get", new=_dispatch_429):
                r_rl = await client.get("/api/v1/tracking/12951?journey_date=2026-12-02")
            assert r_rl.status_code == 429
            assert r_rl.headers.get("retry-after") == "45"
            assert r_rl.json()["error"]["reason"] == "RATE_LIMITED"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_journey_alert_recalculation_ownership_and_unavailable_eta():
    from app.providers.database_provider import DatabaseRailwayProvider

    transport = ASGITransport(app=app)
    prov = RailCoreRailwayProvider(database_fallback=DatabaseRailwayProvider())
    app.dependency_overrides[get_railway_provider] = lambda: prov
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Owner user A registers and creates journey
            u1 = await client.post(
                "/api/v1/auth/register",
                json={"email": "owner.p6@example.in", "password": "Password123!", "display_name": "Owner"},
            )
            u2 = await client.post(
                "/api/v1/auth/register",
                json={"email": "other.p6@example.in", "password": "Password123!", "display_name": "Other"},
            )
            h_owner = {"Authorization": f"Bearer {u1.json()['access_token']}"}
            h_other = {"Authorization": f"Bearer {u2.json()['access_token']}"}

            j_res = await client.post(
                "/api/v1/journeys",
                json={
                    "train_number": "12951",
                    "boarding_station_code": "MMCT",
                    "destination_station_code": "NDLS",
                    "journey_date": "2026-12-02",
                },
                headers=h_owner,
            )
            jid = j_res.json()["journey_id"]

            # 1. Unauthenticated (separate client without registration cookies) -> 401
            async with AsyncClient(transport=transport, base_url="http://test") as anon_client:
                r_unauth = await anon_client.post(f"/api/v1/tracking/journeys/{jid}/recalculate-alerts")
            assert r_unauth.status_code == 401

            # 2. Different owner -> 403
            r_forbidden = await client.post(f"/api/v1/tracking/journeys/{jid}/recalculate-alerts", headers=h_other)
            assert r_forbidden.status_code == 403

            # 3. Nonexistent journey -> 404
            r_404 = await client.post("/api/v1/tracking/journeys/missing_jrn_id/recalculate-alerts", headers=h_owner)
            assert r_404.status_code == 404

            # 4. Live ETA unavailable -> returns truthful available=False, empty triggers (no fabricated timings)
            with patch.object(
                prov,
                "get_live_train_status_result",
                new=AsyncMock(return_value=(None, {"reason": "TIMEOUT"})),
            ):
                r_unavail = await client.post(f"/api/v1/tracking/journeys/{jid}/recalculate-alerts", headers=h_owner)
            assert r_unavail.status_code == 200
            d_unavail = r_unavail.json()
            assert d_unavail["available"] is False
            assert d_unavail["unavailable_reason"] == "TIMEOUT"
            assert d_unavail["recalculated_eta_utc"] is None
            assert d_unavail["alert_triggers_epoch_millis"] == {}
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_railcore_lock_cleanup_and_narrow_unlisted_detection():
    import gc

    prov = RailCoreRailwayProvider(database_fallback=MagicMock())
    prov._api_key = "test_key_valid_12345"

    # Generic 400 mentioning 'from' must NOT be misclassified as UNLISTED_TRAIN
    resp_400 = MagicMock()
    resp_400.status_code = 400
    resp_400.headers = {}
    resp_400.text = ""
    resp_400.json.return_value = {"success": False, "error": {"message": "Invalid date format from client"}}

    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=resp_400)):
        status_data, meta = await prov.get_live_train_status_result("12951", "2026-12-02")
    assert status_data is None
    assert meta["reason"] == "INVALID_TRAIN_NUMBER"
    assert meta["http_status"] == 400

    # WeakValueDictionary lock entry is collected once uncached request finishes
    gc.collect()
    assert len(prov._locks) == 0
