import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_family_share_lifecycle():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = {"X-Passenger-Id": "passenger_family_tester"}

        # 1. Create Share
        create_res = await client.post(
            "/api/v1/family/shares",
            json={"journey_id": "test_journey_uuid", "duration_hours": 12, "recipient_label": "Parents"},
            headers=headers,
        )
        assert create_res.status_code == 201
        share_data = create_res.json()
        token = share_data["share_token"]
        assert "shareable_url" in share_data
        assert token in share_data["shareable_url"]

        # 2. Public Viewer Access (No passenger authentication required)
        view_res = await client.get(f"/api/v1/family/shares/{token}")
        assert view_res.status_code == 200
        view_data = view_res.json()
        assert view_data["train_number"] == "12951"
        assert "Vadodara" in view_data["current_station"]
        # Verify no PII is leaked
        assert "user_id" not in view_data
        assert "pnr" not in view_data

        # 3. Revoke Share
        revoke_res = await client.post(f"/api/v1/family/shares/{token}/revoke", headers=headers)
        assert revoke_res.status_code == 200

        # 4. Public Viewer should now receive 404
        expired_res = await client.get(f"/api/v1/family/shares/{token}")
        assert expired_res.status_code == 404
