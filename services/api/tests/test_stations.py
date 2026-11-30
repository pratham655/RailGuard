import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_search_stations_by_code_and_city():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Search by code
        res_code = await client.get("/api/v1/stations/search?q=NDLS")
        assert res_code.status_code == 200
        data_code = res_code.json()
        assert data_code["total"] >= 1
        assert any(s["code"] == "NDLS" for s in data_code["results"])

        # Search by city
        res_city = await client.get("/api/v1/stations/search?q=Mumbai")
        assert res_city.status_code == 200
        data_city = res_city.json()
        assert data_city["total"] >= 1
        assert any(s["city"] == "Mumbai" for s in data_city["results"])


@pytest.mark.asyncio
async def test_get_station_by_code():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stations/BRC")
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == "BRC"
        assert "Vadodara" in data["name"]
        assert data["latitude"] > 0
        assert data["longitude"] > 0


@pytest.mark.asyncio
async def test_get_station_not_found():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stations/UNKNOWN_STATION")
        assert response.status_code == 404
