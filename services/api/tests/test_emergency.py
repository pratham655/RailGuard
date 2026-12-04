import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_list_emergency_contacts():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/emergency/contacts")
        assert response.status_code == 200
        contacts = response.json()
        assert len(contacts) >= 7

        # Verify critical helplines are present
        numbers = [c["contact_number"] for c in contacts]
        assert "139" in numbers  # RailMadad
        assert "112" in numbers  # Police/ERSS
        assert "102" in numbers  # Ambulance
        assert "101" in numbers  # Fire
        assert "181" in numbers  # Women helpline

        # Verify source verification metadata
        railmadad = next(c for c in contacts if c["contact_number"] == "139")
        assert "Ministry of Railways" in railmadad["official_source"]
        assert "last_verified_date" in railmadad
        assert railmadad["requires_confirmation"] is True


@pytest.mark.asyncio
async def test_get_emergency_contact_by_id():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/emergency/contacts/railmadad_139")
        assert response.status_code == 200
        data = response.json()
        assert data["contact_number"] == "139"
        assert data["geographic_coverage"] == "NATIONAL"


@pytest.mark.asyncio
async def test_report_emergency_incident():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "category": "WOMEN_SAFETY",
            "train_number": "12951",
            "coach": "B4",
            "berth": "34",
            "current_station_or_location": "Approaching Surat (ST)",
            "description": "Suspicious person loitering and making passenger uncomfortable in coach B4.",
            "notify_trusted_contacts": True,
        }
        headers = {"X-Passenger-Id": "passenger_test_emergency"}
        response = await client.post("/api/v1/emergency/incidents", json=payload, headers=headers)
        assert response.status_code == 201
        data = response.json()
        assert "incident_id" in data
        assert data["user_id"] == "passenger_test_emergency"
        assert data["category"] == "WOMEN_SAFETY"
        assert data["status"] == "LOGGED"
        assert data["trusted_contacts_notified"] == []
        assert data["trusted_contacts_notification_status"] == "NOT_CONFIGURED"

        # Verify passenger can list incidents
        list_res = await client.get("/api/v1/emergency/incidents", headers=headers)
        assert list_res.status_code == 200
        assert len(list_res.json()) >= 1


@pytest.mark.asyncio
async def test_production_incident_endpoints_require_authenticated_passenger(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        list_response = await client.get("/api/v1/emergency/incidents")
        create_response = await client.post(
            "/api/v1/emergency/incidents",
            json={"category": "OTHER_GRIEVANCE", "description": "Unauthenticated production incident"},
        )

    assert list_response.status_code == 401
    assert create_response.status_code == 401
