from unittest.mock import MagicMock

import pytest

from app.core.config import settings
from app.providers import factory


def _configure_production(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "USE_MOCK_RAILWAY_PROVIDER", False)
    monkeypatch.setattr(settings, "RAILWAY_DATA_PROVIDER", "database")
    monkeypatch.setattr(settings, "PRIMARY_RAILWAY_API_KEY", None)


def test_database_catalogue_uses_railcore_for_live_tracking_when_enabled(monkeypatch):
    _configure_production(monkeypatch)
    monkeypatch.setattr(settings, "RAILWAY_LIVE_ENABLED", True)
    monkeypatch.setattr(settings, "RAILCORE_KEY", "test-railcore-key")
    railcore = MagicMock()
    monkeypatch.setattr(factory, "_railcore_instance", railcore)

    assert factory.get_railway_provider() is railcore


def test_database_catalogue_stays_database_when_live_tracking_is_disabled(monkeypatch):
    _configure_production(monkeypatch)
    monkeypatch.setattr(settings, "RAILWAY_LIVE_ENABLED", False)
    monkeypatch.setattr(settings, "RAILCORE_KEY", "test-railcore-key")

    assert factory.get_railway_provider() is factory._db_provider_instance


def test_database_catalogue_stays_database_when_railcore_credentials_are_missing(monkeypatch):
    _configure_production(monkeypatch)
    monkeypatch.setattr(settings, "RAILWAY_LIVE_ENABLED", True)
    monkeypatch.setattr(settings, "RAILCORE_KEY", None)

    assert factory.get_railway_provider() is factory._db_provider_instance


def test_explicit_railcore_provider_requires_credentials_in_production(monkeypatch):
    _configure_production(monkeypatch)
    monkeypatch.setattr(settings, "RAILWAY_DATA_PROVIDER", "railcore")
    monkeypatch.setattr(settings, "RAILWAY_LIVE_ENABLED", True)
    monkeypatch.setattr(settings, "RAILCORE_KEY", None)

    with pytest.raises(RuntimeError, match="RAILCORE_KEY missing"):
        factory.get_railway_provider()
