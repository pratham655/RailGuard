import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_root_health_endpoint():
    """Verify root /health endpoint returns 200 and healthy status."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "RailGuard API"
        assert "version" in data


@pytest.mark.asyncio
async def test_api_v1_health_endpoint():
    """Verify /api/v1/health returns detailed component diagnostic statuses."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp_utc" in data
        assert "services" in data
        assert "api" in data["services"]
        assert data["services"]["api"]["status"] == "operational"
        assert data["services"]["railway_provider"]["status"] == "operational"


@pytest.mark.asyncio
async def test_api_root_endpoint_returns_service_landing_payload():
    """Verify the public API root provides useful service and documentation links."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "RailGuard API"
    assert data["status"] == "operational"
    assert "version" in data
    assert data["docs"] == "/docs"
    assert data["health"] == "/health"
