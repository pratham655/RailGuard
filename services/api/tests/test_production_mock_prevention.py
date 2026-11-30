import pytest
from unittest.mock import patch

from app.core.config import settings
from app.providers.database_provider import DatabaseRailwayProvider
from app.providers.factory import get_railway_provider


def test_production_fails_fast_if_mock_flag_is_true():
    with patch.object(settings, "ENVIRONMENT", "production"):
        with patch.object(settings, "USE_MOCK_RAILWAY_PROVIDER", True):
            with pytest.raises(RuntimeError) as exc_info:
                get_railway_provider()
            assert "CRITICAL PRODUCTION SAFETY VIOLATION" in str(exc_info.value)
            assert "USE_MOCK_RAILWAY_PROVIDER is True in production" in str(exc_info.value)


def test_production_fails_fast_if_sandbox_provider_is_configured():
    with patch.object(settings, "ENVIRONMENT", "production"):
        with patch.object(settings, "USE_MOCK_RAILWAY_PROVIDER", False):
            with patch.object(settings, "RAILWAY_DATA_PROVIDER", "sandbox"):
                with pytest.raises(RuntimeError) as exc_info:
                    get_railway_provider()
                assert "CRITICAL PRODUCTION SAFETY VIOLATION" in str(exc_info.value)
                assert "RAILWAY_DATA_PROVIDER cannot be 'sandbox' in production" in str(exc_info.value)


def test_production_selects_database_provider_when_no_live_keys():
    with patch.object(settings, "ENVIRONMENT", "production"):
        with patch.object(settings, "USE_MOCK_RAILWAY_PROVIDER", False):
            with patch.object(settings, "RAILWAY_DATA_PROVIDER", "database"):
                with patch.object(settings, "PRIMARY_RAILWAY_API_KEY", None):
                    provider = get_railway_provider()
                    assert isinstance(provider, DatabaseRailwayProvider)
                    assert provider.provider_id == "verified_indian_railways_schedule_provider"
