import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_create_journey_success():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "train_number": "12951",
            "boarding_station_code": "MMCT",
            "destination_station_code": "NDLS",
            "journey_date": "2026-12-05",
            "coach": "B4",
            "berth": "34",
            "pnr": "2458910243",
            "alert_preferences": {
                "alert_45m": True,
                "alert_20m": True,
                "alert_10m": True,
                "alert_5m_geofence": True,
            },
        }
        headers = {"X-Passenger-Id": "test_passenger_101"}
        response = await client.post("/api/v1/journeys", json=payload, headers=headers)
        assert response.status_code == 201
        data = response.json()
        assert "journey_id" in data
        assert data["user_id"] == "test_passenger_101"
        assert data["train_number"] == "12951"
        assert data["boarding_station"]["station_code"] == "MMCT"
        assert data["destination_station"]["station_code"] == "NDLS"
        assert data["is_active"] is True
        assert data["coach"] == "B4"
        assert data["berth"] == "34"

        journey_id = data["journey_id"]

        # Verify retrieval by ID
        get_res = await client.get(f"/api/v1/journeys/{journey_id}", headers=headers)
        assert get_res.status_code == 200
        assert get_res.json()["journey_id"] == journey_id

        # Verify user listing
        list_res = await client.get("/api/v1/journeys", headers=headers)
        assert list_res.status_code == 200
        assert len(list_res.json()) >= 1


@pytest.mark.asyncio
async def test_create_journey_invalid_halt_order():
    """Verify that selecting destination before boarding returns HTTP 400."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # NDLS is destination of 12951, MMCT is origin; NDLS -> MMCT is reverse direction!
        payload = {
            "train_number": "12951",
            "boarding_station_code": "NDLS",
            "destination_station_code": "MMCT",
            "journey_date": "2026-12-05",
        }
        headers = {"X-Passenger-Id": "test_passenger_101"}
        response = await client.post("/api/v1/journeys", json=payload, headers=headers)
        assert response.status_code == 400
        assert "must precede" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_journey_station_not_on_route():
    """Verify selecting a station not on the route returns HTTP 400."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "train_number": "12951",
            "boarding_station_code": "MMCT",
            "destination_station_code": "HWH",  # HWH (Howrah) is not on Mumbai Rajdhani route
            "journey_date": "2026-12-05",
        }
        headers = {"X-Passenger-Id": "test_passenger_101"}
        response = await client.post("/api/v1/journeys", json=payload, headers=headers)
        assert response.status_code == 400
        assert "not on the route" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_get_journey_not_found():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = {"X-Passenger-Id": "test_passenger_101"}
        response = await client.get("/api/v1/journeys/non_existent_journey_id", headers=headers)
        assert response.status_code == 404
