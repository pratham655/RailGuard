from unittest.mock import AsyncMock, patch
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app
from app.providers.database_provider import DatabaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.providers.railcore import RailCoreRailwayProvider


@pytest.mark.asyncio
async def test_get_live_train_status():
    sample_live = {
        "train_number": "12951",
        "train_name": "Mumbai Central - New Delhi Tejas Rajdhani Express",
        "journey_date": "2026-12-02",
        "current_status": "RUNNING",
        "last_reported_station_code": "MMCT",
        "last_reported_station_name": "Mumbai Central",
        "last_reported_time": "2026-12-02T17:10:00+05:30",
        "next_station_code": "BRC",
        "next_station_name": "Vadodara Junction",
        "next_station_distance_km": 92.0,
        "next_station_eta": "2026-12-02T21:16:00+05:30",
        "destination_eta": "2026-12-03T08:32:00+05:30",
        "current_delay_minutes": 4,
        "route_progress_percentage": 22.5,
        "speed_kmh": 115.0,
        "is_cancelled": False,
        "is_diverted": False,
        "reported_latitude": 21.4,
        "reported_longitude": 72.9,
        "provenance": {
            "provider_id": "railcore_live_telemetry",
            "retrieval_timestamp_utc": "2026-12-02T11:40:00Z",
            "source_timestamp_utc": "2026-12-02T11:40:00Z",
            "freshness": "LIVE_TELEMETRY",
            "is_stale": False,
            "quality_score": 0.98,
            "environment": "production",
        },
    }
    transport = ASGITransport(app=app)
    prov = RailCoreRailwayProvider(database_fallback=DatabaseRailwayProvider())
    app.dependency_overrides[get_railway_provider] = lambda: prov
    try:
        with patch.object(
            prov,
            "get_live_train_status_result",
            new=AsyncMock(return_value=(sample_live, {"reason": "LIVE_OK"})),
        ):
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/tracking/12951?journey_date=2026-12-02")
                assert response.status_code == 200
                data = response.json()
                assert data["train_number"] == "12951"
                assert data["current_status"] in (
                    "NOT_STARTED",
                    "RESCHEDULED",
                    "AT_STATION",
                    "RUNNING",
                    "DELAYED",
                    "ARRIVED",
                    "CANCELLED",
                    "DIVERTED",
                )
                assert data["current_delay_minutes"] == 4
                assert data["speed_kmh"] == 115.0
                assert "provenance" in data
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_recalculate_journey_alerts():
    transport = ASGITransport(app=app)
    prov = RailCoreRailwayProvider(database_fallback=DatabaseRailwayProvider())
    app.dependency_overrides[get_railway_provider] = lambda: prov
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            reg_res = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "recalc.phase6@example.in",
                    "password": "Password123!",
                    "display_name": "Recalc Passenger",
                },
            )
            assert reg_res.status_code == 201
            token = reg_res.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            create_res = await client.post(
                "/api/v1/journeys",
                json={
                    "train_number": "12951",
                    "boarding_station_code": "MMCT",
                    "destination_station_code": "NDLS",
                    "journey_date": "2026-12-02",
                },
                headers=headers,
            )
            assert create_res.status_code == 201
            journey_id = create_res.json()["journey_id"]

            mocked_live = {
                "train_number": "12951",
                "train_name": "Mumbai Central - New Delhi Tejas Rajdhani Express",
                "journey_date": "2026-12-02",
                "current_status": "RUNNING",
                "current_delay_minutes": 15,
                "destination_eta": "2026-12-03T08:47:00+05:30",
                "live_halts": [
                    {
                        "station_code": "NDLS",
                        "station_name": "New Delhi",
                        "eta": "2026-12-03T08:47:00+05:30",
                        "delay_arrival_minutes": 15,
                        "has_arrived": False,
                        "has_departed": False,
                        "is_diverted": False,
                        "status": "UPCOMING",
                    }
                ],
                "is_cancelled": False,
                "is_diverted": False,
                "provenance": {
                    "provider_id": "railcore_live_telemetry",
                    "retrieval_timestamp_utc": "2026-12-02T12:00:00Z",
                    "source_timestamp_utc": "2026-12-02T12:00:00Z",
                    "freshness": "LIVE_TELEMETRY",
                    "is_stale": False,
                    "quality_score": 0.98,
                    "environment": "production",
                },
            }
            with patch.object(
                prov,
                "get_live_train_status_result",
                new=AsyncMock(return_value=(mocked_live, {"reason": "LIVE_OK"})),
            ):
                response = await client.post(
                    f"/api/v1/tracking/journeys/{journey_id}/recalculate-alerts",
                    headers=headers,
                )
            assert response.status_code == 200
            data = response.json()
            assert data["available"] is True
            assert data["train_number"] == "12951"
            assert data["journey_date"] == "2026-12-02"
            assert data["destination_station_code"] == "NDLS"
            assert data["delay_offset_minutes"] == 15
            assert "45m" in data["alert_triggers_epoch_millis"]
            assert "5m_geofence" in data["alert_triggers_epoch_millis"]
            assert data["alert_triggers_epoch_millis"]["45m"] < data["alert_triggers_epoch_millis"]["20m"]
    finally:
        app.dependency_overrides.clear()
