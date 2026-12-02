import logging
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from pymongo.errors import ServerSelectionTimeoutError

from app.core.config import settings
from app.core.database import (
    DatabaseManager,
    db_manager,
    get_database,
    sanitize_error_text,
    sanitize_mongo_uri,
)


def test_uri_and_error_sanitization_never_leaks_credentials():
    secret_uri = "mongodb+srv://railguard_user:Sup3rS3cretPass!@railguard-free.abcde.mongodb.net/?retryWrites=true&w=majority"
    redacted = sanitize_mongo_uri(secret_uri)
    assert "railguard_user" not in redacted
    assert "Sup3rS3cretPass" not in redacted
    assert "railguard-free.abcde.mongodb.net" not in redacted
    assert "mongodb+srv" in redacted

    err_text = sanitize_error_text(f"Authentication failed on {secret_uri}")
    assert "Sup3rS3cretPass" not in err_text
    assert "railguard_user" not in err_text
    assert "***:***@" in err_text


@pytest.mark.asyncio
async def test_database_health_check_reporting():
    """Verify check_health returns a structured dict even if db is disconnected."""
    status = await db_manager.check_health()
    assert "status" in status
    assert "details" in status
    assert status["status"] in ["operational", "degraded", "unavailable", "standby"]


@pytest.mark.asyncio
async def test_database_connect_lifecycle_pooling_and_graceful_shutdown(caplog):
    mgr = DatabaseManager()
    mock_client = MagicMock()
    mock_client.admin = MagicMock()
    mock_client.admin.command = AsyncMock(return_value={"ok": 1.0})
    mock_db = MagicMock()
    for coll in ("stations", "trains", "train_routes", "journeys", "users", "user_sessions", "password_resets", "family_shares", "emergency_incidents"):
        coll_mock = MagicMock()
        coll_mock.create_index = AsyncMock(return_value="idx_ok")
        setattr(mock_db, coll, coll_mock)
    mock_client.__getitem__.return_value = mock_db

    fake_atlas_uri = "mongodb+srv://atlasAdmin:SecretAtlasPwd99@railguard-free.xyz.mongodb.net/"

    with caplog.at_level(logging.INFO):
        with patch.object(settings, "MONGODB_URI", fake_atlas_uri), \
             patch.object(settings, "MONGODB_DATABASE_NAME", "railguard"), \
             patch.object(settings, "ENVIRONMENT", "development"), \
             patch("app.core.database.AsyncIOMotorClient", return_value=mock_client) as motor_ctor:
            await mgr.connect()

            assert mgr.is_connected is True
            assert mgr.is_atlas is True
            mock_client.admin.command.assert_awaited_with("ping")

            # Verify TLS, timeout & pooling kwargs passed to existing Motor client
            _, ctor_kwargs = motor_ctor.call_args
            assert ctor_kwargs["maxPoolSize"] == settings.MONGODB_MAX_POOL_SIZE
            assert ctor_kwargs["minPoolSize"] == settings.MONGODB_MIN_POOL_SIZE
            assert ctor_kwargs["serverSelectionTimeoutMS"] == settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS
            assert ctor_kwargs["connectTimeoutMS"] == settings.MONGODB_CONNECT_TIMEOUT_MS
            assert ctor_kwargs["socketTimeoutMS"] == settings.MONGODB_SOCKET_TIMEOUT_MS
            assert ctor_kwargs["tls"] is True

            health = await mgr.check_health()
            assert health["status"] == "operational"
            assert "railguard" in health["details"]
            assert "SecretAtlasPwd99" not in health["details"]

            await mgr.disconnect()
            mock_client.close.assert_called_once()
            assert mgr.is_connected is False
            assert mgr.client is None
            assert mgr.db is None

    # Confirm secret URI/password never entered logs
    assert "SecretAtlasPwd99" not in caplog.text
    assert "atlasAdmin" not in caplog.text


@pytest.mark.asyncio
async def test_production_fails_fast_when_mongodb_unreachable_or_localhost():
    mgr = DatabaseManager()
    mock_client = MagicMock()
    mock_client.admin = MagicMock()
    mock_client.admin.command = AsyncMock(side_effect=ServerSelectionTimeoutError("DNS lookup failed for mongodb+srv://u:p@h"))

    with patch.object(settings, "ENVIRONMENT", "production"), \
         patch.object(settings, "MONGODB_URI", "mongodb+srv://u:p@h.mongodb.net/"), \
         patch("app.core.database.AsyncIOMotorClient", return_value=mock_client):
        with pytest.raises(RuntimeError) as exc_info:
            await mgr.connect()
        assert "CRITICAL PRODUCTION DATABASE FAILURE" in str(exc_info.value)
        assert "u:p@" not in str(exc_info.value)
        assert mgr.is_connected is False
        mock_client.close.assert_called_once()

        with pytest.raises(RuntimeError):
            get_database()

    # Also reject localhost URI in production
    with patch.object(settings, "ENVIRONMENT", "production"), \
         patch.object(settings, "MONGODB_URI", "mongodb://localhost:27017"):
        with pytest.raises(RuntimeError) as local_exc:
            await mgr.connect()
        assert "Localhost MONGODB_URI is disallowed" in str(local_exc.value)
