import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_assistant_chat_delay_query():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {"message": "Is my train 12951 running late?"}
        response = await client.post("/api/v1/assistant/chat", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        resp_lower = data["response"].lower()
        assert "12951" in data["response"] or "tejas" in resp_lower or "delay" in resp_lower or "telemetry" in resp_lower
        assert len(data["tools_called"]) >= 1


@pytest.mark.asyncio
async def test_get_coach_layout():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/coach/layouts/LHB_3AC")
        assert response.status_code == 200
        data = response.json()
        assert data["coach_code"] == "B4"
        assert data["total_berths"] == 72
        assert len(data["berths"]) == 72
        assert len(data["facilities"]) >= 4


@pytest.mark.asyncio
async def test_get_station_facilities():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stations/NDLS/facilities")
        assert response.status_code == 200
        data = response.json()
        assert data["station_code"] == "NDLS"
        assert "accessibility" in data
        assert len(data["amenities"]) >= 3
