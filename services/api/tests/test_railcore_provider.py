import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.core.config import settings
from app.providers.railcore import RailCoreRailwayProvider
from app.schemas.provenance import DataFreshness


@pytest.fixture(autouse=True)
def configured_test_railcore_key(monkeypatch):
    """Use a non-secret dummy key so provider tests exercise mocked HTTP, never live quota."""
    monkeypatch.setattr(settings, "RAILCORE_KEY", "test-railcore-key")


@pytest.fixture
def mock_db_provider():
    provider = MagicMock()
    provider.search_stations = AsyncMock(return_value=[])
    provider.get_station_by_code = AsyncMock(return_value=None)
    provider.search_trains = AsyncMock(return_value=[])
    provider.get_train_by_number = AsyncMock(return_value=None)
    provider.get_train_route = AsyncMock(return_value=None)
    return provider


@pytest.mark.asyncio
async def test_railcore_provider_initialization(mock_db_provider):
    provider = RailCoreRailwayProvider(database_fallback=mock_db_provider)
    assert provider.provider_id == "railcore"
    assert await provider.check_health() is True


@pytest.mark.asyncio
async def test_railcore_successful_live_status_mapping(mock_db_provider):
    provider = RailCoreRailwayProvider(database_fallback=mock_db_provider)

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.headers = {
        "x-railcore-ratelimit-remaining": "8",
        "x-railcore-ratelimit-limit": "10",
        "x-railcore-ratelimit-day-remaining": "94",
        "x-railcore-ratelimit-day-limit": "100",
    }
    mock_response.json.return_value = {
        "success": True,
        "data": {
            "train_number": "12951",
            "train_name": "New Delhi Tejas Rajdhani Express",
            "journey_date": "2026-11-30",
            "status": "AT_STATION",
            "current_station_code": "KIM",
            "current_station_name": "Kim",
            "next_station_code": "BRC",
            "delay_minutes": 13,
            "latitude": 21.411146,
            "longitude": 72.93147,
            "speed_kmph": 118.0,
            "distance_covered_km": 300.0,
            "next_stop": {
                "station_code": "BRC",
                "station_name": "Vadodara Junction",
                "distance_km": 393.0,
                "eta": "2026-11-30T21:16:50.466+05:30",
            },
            "eta_destination_at": "2026-12-01T08:33:38.000+05:30",
            "cancellation": {
                "status": "NOT_CANCELLED",
                "fully_cancelled": False,
            },
        },
        "meta": {
            "api_version": "v1",
            "request_id": "req_test_123",
            "freshness": {
                "mode": "live",
                "retrieved_at": "2026-11-30T14:45:35.702Z",
            },
        },
    }

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        result = await provider.get_live_train_status("12951", "2026-11-30")

    assert result is not None
    assert result["train_number"] == "12951"
    assert result["current_status"] == "AT_STATION"
    assert result["last_reported_station_code"] == "KIM"
    assert result["next_station_code"] == "BRC"
    assert result["platform_number"] is None
    assert result["current_delay_minutes"] == 13
    assert result["speed_kmh"] == 118.0
    assert result["reported_latitude"] == 21.411146
    assert result["reported_longitude"] == 72.93147
    assert result["provenance"]["freshness"] == DataFreshness.LIVE_TELEMETRY


@pytest.mark.asyncio
async def test_railcore_rate_limit_and_caching(mock_db_provider):
    provider = RailCoreRailwayProvider(database_fallback=mock_db_provider)

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.headers = {}
    mock_response.json.return_value = {
        "success": True,
        "data": {
            "train_number": "12951",
            "train_name": "Test Express",
            "status": "RUNNING",
            "current_station_code": "ST",
            "next_station_code": "BRC",
            "delay_minutes": 5,
        },
        "meta": {},
    }

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        res1 = await provider.get_live_train_status("12951", "2026-11-30")
        assert res1 is not None

        res2 = await provider.get_live_train_status("12951", "2026-11-30")
        assert res2 is not None
        assert res2["provenance"]["freshness"] == DataFreshness.CACHED_VERIFIED_DATA
        assert mock_get.call_count == 1


@pytest.mark.asyncio
async def test_railcore_upstream_error_handling(mock_db_provider):
    provider = RailCoreRailwayProvider(database_fallback=mock_db_provider)

    mock_404 = MagicMock()
    mock_404.status_code = 404
    mock_404.headers = {}

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_404
        res = await provider.get_live_train_status("99999", "2026-11-30")
        assert res is None

    mock_429 = MagicMock()
    mock_429.status_code = 429
    mock_429.headers = {"Retry-After": "60"}

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_429
        res = await provider.get_live_train_status("12951", "2026-11-30")
        assert res is None
        assert provider.rate_limit_info["retry_after"] > 0
