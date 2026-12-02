from unittest.mock import AsyncMock, patch
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app
from app.providers.database_provider import DatabaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.providers.railcore import RailCoreRailwayProvider


@pytest.mark.asyncio
async def test_family_share_lifecycle_with_honest_live_and_unavailable_telemetry():
    transport = ASGITransport(app=app)
    prov = RailCoreRailwayProvider(database_fallback=DatabaseRailwayProvider())
    app.dependency_overrides[get_railway_provider] = lambda: prov
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers_owner = {"X-Passenger-Id": "passenger_family_owner"}
            headers_other = {"X-Passenger-Id": "passenger_family_other"}

            # 0. Nonexistent journey -> 404 (never silently falls back to fake train 12951)
            missing_res = await client.post(
                "/api/v1/family/shares",
                json={"journey_id": "nonexistent_journey_id", "duration_hours": 12},
                headers=headers_owner,
            )
            assert missing_res.status_code == 404

            # Create real journey
            j_res = await client.post(
                "/api/v1/journeys",
                json={
                    "train_number": "12951",
                    "boarding_station_code": "MMCT",
                    "destination_station_code": "NDLS",
                    "journey_date": "2026-12-02",
                },
                headers=headers_owner,
            )
            assert j_res.status_code == 201
            jid = j_res.json()["journey_id"]

            # Cross-user share -> 403
            forbidden_res = await client.post(
                "/api/v1/family/shares",
                json={"journey_id": jid, "duration_hours": 6},
                headers=headers_other,
            )
            assert forbidden_res.status_code == 403

            # 1. Create Share
            create_res = await client.post(
                "/api/v1/family/shares",
                json={"journey_id": jid, "duration_hours": 12, "recipient_label": "Parents"},
                headers=headers_owner,
            )
            assert create_res.status_code == 201
            share_data = create_res.json()
            assert share_data["current_delay_minutes"] is None
            assert share_data["destination_eta"] is None
            token = share_data["share_token"]
            assert token in share_data["shareable_url"]

            # 2a. Public Viewer with genuine live telemetry (No passenger auth required)
            mocked_live = {
                "train_number": "12951",
                "train_name": "Mumbai Central - New Delhi Tejas Rajdhani Express",
                "journey_date": "2026-12-02",
                "current_status": "DELAYED",
                "last_reported_station_code": "ST",
                "last_reported_station_name": "Surat",
                "last_reported_time": "2026-12-02T19:48:00+05:30",
                "next_station_code": "BRC",
                "next_station_name": "Vadodara Junction",
                "destination_eta": "2026-12-03T08:50:00+05:30",
                "current_delay_minutes": 18,
                "is_stale": False,
                "provenance": {
                    "provider_id": "railcore_live_telemetry",
                    "retrieval_timestamp_utc": "2026-12-02T14:20:00Z",
                    "source_timestamp_utc": "2026-12-02T14:19:00Z",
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
                view_res = await client.get(f"/api/v1/family/shares/{token}")
            assert view_res.status_code == 200
            view_data = view_res.json()
            assert view_data["train_number"] == "12951"
            assert view_data["current_station"] == "Surat (ST)"
            assert view_data["next_station"] == "Vadodara Junction (BRC)"
            assert view_data["current_delay_minutes"] == 18
            assert view_data["data_freshness"] == "LIVE_TELEMETRY"
            for pii_key in ("user_id", "pnr", "coach", "berth", "email"):
                assert pii_key not in view_data

            # 2b. Public Viewer when telemetry unavailable -> honest UNAVAILABLE, never fabricated
            with patch.object(
                prov,
                "get_live_train_status_result",
                new=AsyncMock(return_value=(None, {"reason": "RATE_LIMITED"})),
            ):
                unavail_res = await client.get(f"/api/v1/family/shares/{token}")
            assert unavail_res.status_code == 200
            unavail_data = unavail_res.json()
            assert unavail_data["current_status"] == "UNAVAILABLE"
            assert unavail_data["current_station"] is None
            assert unavail_data["destination_eta"] is None
            assert unavail_data["current_delay_minutes"] is None
            assert unavail_data["unavailable_reason"] == "RATE_LIMITED"
            assert unavail_data["data_freshness"] == "UNAVAILABLE"

            # 3. Revoke Share
            revoke_res = await client.post(f"/api/v1/family/shares/{token}/revoke", headers=headers_owner)
            assert revoke_res.status_code == 200

            # 4. Public Viewer should now receive 404
            expired_res = await client.get(f"/api/v1/family/shares/{token}")
            assert expired_res.status_code == 404
    finally:
        app.dependency_overrides.clear()
