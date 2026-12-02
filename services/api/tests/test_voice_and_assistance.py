import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_voice_interpret_emergency_shortcut():
    """Verify that speaking 'I need emergency help' returns immediate deterministic safety dispatch."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {"spoken_text": "I need emergency help, call police"}
        response = await client.post("/api/v1/voice/interpret", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["detected_intent"] == "EMERGENCY_DISPATCH"
        assert data["is_deterministic_safety_intent"] is True
        assert data["action"]["action_type"] == "CALL_CONFIRMATION"
        assert data["action"]["target"] == "tel:112"
        assert data["action"]["requires_user_confirmation"] is True


@pytest.mark.asyncio
async def test_voice_interpret_seat_dispute():
    """Verify that speaking 'someone is on my seat' routes to seat dispute resolution."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {"spoken_text": "Someone is occupying my seat and refusing to leave"}
        response = await client.post("/api/v1/voice/interpret", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["detected_intent"] == "SEAT_OCCUPATION_DISPUTE"
        assert data["is_deterministic_safety_intent"] is True
        assert "do not confront" in data["spoken_response"].lower()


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


@pytest.mark.asyncio
async def test_voice_interpret_heart_attack_routes_to_ambulance_before_police():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/voice/interpret",
            json={"spoken_text": "A passenger is having a heart attack, please help"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["detected_intent"] == "MEDICAL_EMERGENCY"
        assert data["action"]["target"] == "tel:102"
        assert data["action"]["requires_user_confirmation"] is True


@pytest.mark.asyncio
async def test_voice_interpret_delay_without_train_number_never_assumes_default_train():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/voice/interpret",
            json={"spoken_text": "Is my train delayed?"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["detected_intent"] == "GENERAL_INQUIRY"
        assert "train number" in data["spoken_response"].lower()
