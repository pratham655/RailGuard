import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_search_trains_success():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/trains/search?q=12951")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        assert data["results"][0]["train_number"] == "12951"
        assert "Tejas Rajdhani" in data["results"][0]["train_name"]
        # Verify provenance
        assert data["results"][0]["provenance"]["provider_id"] in [
            "sandbox_railway_adapter",
            "verified_indian_railways_schedule_provider",
        ]


@pytest.mark.asyncio
async def test_get_train_by_number():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/trains/12951")
        assert response.status_code == 200
        data = response.json()
        assert data["train_number"] == "12951"
        assert data["origin_station_code"] == "MMCT"
        assert data["destination_station_code"] == "NDLS"


@pytest.mark.asyncio
async def test_get_train_not_found():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/trains/999999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_get_train_route():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/trains/12951/route")
        assert response.status_code == 200
        data = response.json()
        assert data["train_number"] == "12951"
        assert len(data["halts"]) >= 5
        # Verify first and last halt sequence
        assert data["halts"][0]["station_code"] == "MMCT"
        assert data["halts"][-1]["station_code"] == "NDLS"
