import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_seat_dispute_endpoint():
    """Verify seat dispute submission returns non-confrontational safety roadmap."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "train_number": "12951",
            "journey_date": "2026-12-05",
            "coach": "B4",
            "berth": "34",
            "dispute_type": "OCCUPIED_RESERVED_BERTH",
            "pnr": "2458910243",
            "description": "Passenger with waiting ticket refuses to vacate berth 34 after Vadodara.",
        }
        response = await client.post("/api/v1/assistance/seat-dispute", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert "reference_id" in data
        assert "DISP-" in data["reference_id"]
        assert "do not physically confront" in data["safety_directive"].lower()
        assert data["railmadad_helpline"] == "139"
        assert len(data["immediate_actions"]) >= 3

