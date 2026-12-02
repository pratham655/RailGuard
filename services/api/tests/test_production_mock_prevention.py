import pytest
from unittest.mock import patch

from app.core.config import settings, validate_production_settings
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


def _configure_valid_production_settings():
    return (
        patch.object(settings, "ENVIRONMENT", "production"),
        patch.object(settings, "SECRET_KEY", "s" * 48),
        patch.object(settings, "ALLOWED_ORIGINS", ["https://railguard.example"]),
        patch.object(settings, "PUBLIC_WEB_URL", "https://railguard.example"),
        patch.object(settings, "RAILWAY_DATA_PROVIDER", "database"),
        patch.object(settings, "USE_MOCK_RAILWAY_PROVIDER", False),
    )


def test_production_settings_accept_secure_database_only_configuration():
    patches = _configure_valid_production_settings()
    for item in patches:
        item.start()
    try:
        validate_production_settings()
    finally:
        for item in reversed(patches):
            item.stop()


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("SECRET_KEY", "insecure_dev_secret_key_railguard_change_in_production", "SECRET_KEY"),
        ("SECRET_KEY", "short", "at least 32"),
        ("ALLOWED_ORIGINS", ["*"], "wildcard"),
        ("ALLOWED_ORIGINS", ["http://localhost:3000"], "localhost"),
        ("PUBLIC_WEB_URL", "http://localhost:3000", "PUBLIC_WEB_URL"),
        ("RAILWAY_DATA_PROVIDER", "sandbox", "RAILWAY_DATA_PROVIDER"),
        ("USE_MOCK_RAILWAY_PROVIDER", True, "USE_MOCK_RAILWAY_PROVIDER"),
    ],
)
def test_production_settings_reject_unsafe_configuration(field, value, message):
    patches = _configure_valid_production_settings()
    for item in patches:
        item.start()
    try:
        with patch.object(settings, field, value):
            with pytest.raises(RuntimeError, match=message):
                validate_production_settings()
    finally:
        for item in reversed(patches):
            item.stop()
