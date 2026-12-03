import logging
import re
import time
from typing import Any, Dict, Optional
from urllib.parse import urlparse
import certifi
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import ConnectionFailure, OperationFailure, ServerSelectionTimeoutError

from app.core.config import settings

logger = logging.getLogger(__name__)

_URI_CREDENTIALS_RE = re.compile(r"(mongodb(?:\+srv)?://)([^:@/\s]+)(?::([^@/\s]*))?@")


def sanitize_mongo_uri(uri: Optional[str]) -> str:
    """Return scheme and redacted target description without revealing user, password, or full URI."""
    raw = (uri or "").strip()
    if not raw:
        return "unconfigured"
    parsed = urlparse(raw)
    scheme = parsed.scheme or "mongodb"
    if "mongodb+srv" in scheme:
        return "mongodb+srv://***@atlas-cluster"
    return f"{scheme}://***@configured-host"


def sanitize_error_text(error: Any) -> str:
    """Scrub any embedded MongoDB URI credentials from exception messages before logging or returning."""
    msg = str(error or "")
    return _URI_CREDENTIALS_RE.sub(r"\1***:***@", msg)


class DatabaseManager:
    """Manages asynchronous MongoDB / Atlas connection lifecycle, pooling, timeouts, and health."""

    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None
    is_connected: bool = False
    last_error: Optional[str] = None
    is_atlas: bool = False

    def _build_client_kwargs(self, uri: str) -> Dict[str, Any]:
        kwargs: Dict[str, Any] = {
            "serverSelectionTimeoutMS": settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
            "connectTimeoutMS": settings.MONGODB_CONNECT_TIMEOUT_MS,
            "socketTimeoutMS": settings.MONGODB_SOCKET_TIMEOUT_MS,
            "maxPoolSize": settings.MONGODB_MAX_POOL_SIZE,
            "minPoolSize": settings.MONGODB_MIN_POOL_SIZE,
            "retryWrites": True,
            "appName": "RailGuard-API",
        }
        lower_uri = uri.lower()
        if lower_uri.startswith("mongodb+srv://") or "tls=true" in lower_uri or "ssl=true" in lower_uri:
            kwargs["tls"] = True
            kwargs["tlsCAFile"] = certifi.where()
        return kwargs

    async def connect(self) -> None:
        """Initialize Motor client with Atlas-safe TLS, pooling, timeouts, and production guard."""
        uri = (settings.MONGODB_URI or "").strip()
        db_name = (settings.MONGODB_DATABASE_NAME or "").strip()
        is_prod = settings.ENVIRONMENT.strip().lower() == "production"
        target_label = sanitize_mongo_uri(uri)
        self.is_atlas = uri.lower().startswith("mongodb+srv://")

        if not uri or not db_name:
            self.is_connected = False
            self.last_error = "MONGODB_URI or MONGODB_DATABASE_NAME is not configured."
            if is_prod:
                raise RuntimeError(f"CRITICAL PRODUCTION DATABASE ERROR: {self.last_error}")
            logger.warning("MongoDB configuration missing in %s mode.", settings.ENVIRONMENT)
            return

        if is_prod and ("localhost" in uri.lower() or "127.0.0.1" in uri.lower()):
            self.is_connected = False
            self.last_error = "Localhost MONGODB_URI is disallowed in production."
            raise RuntimeError(f"CRITICAL PRODUCTION DATABASE ERROR: {self.last_error}")

        try:
            logger.info(
                "Initializing MongoDB connection (%s, database='%s', maxPoolSize=%d)",
                target_label,
                db_name,
                settings.MONGODB_MAX_POOL_SIZE,
            )
            client = AsyncIOMotorClient(uri, **self._build_client_kwargs(uri))
            self.client = client
            self.db = client[db_name]

            # Lightweight connectivity verification
            await self.client.admin.command("ping")
            self.is_connected = True
            self.last_error = None
            logger.info("Successfully connected to MongoDB database '%s'", db_name)

            # Initialize domain collection indexes cleanly
            await self._init_indexes()
        except (ConnectionFailure, ServerSelectionTimeoutError, OperationFailure, Exception) as exc:
            safe_err = sanitize_error_text(exc)
            if self.client is not None:
                try:
                    self.client.close()
                except Exception:
                    pass
            self.client = None
            self.db = None
            self.is_connected = False
            self.last_error = f"{type(exc).__name__}: {safe_err}"
            logger.warning("MongoDB connection failed for %s: %s", target_label, self.last_error)

            if is_prod:
                raise RuntimeError(
                    f"CRITICAL PRODUCTION DATABASE FAILURE: Unable to connect to MongoDB ({self.last_error}). "
                    "In-memory fallback is strictly disabled in production."
                ) from exc

    async def disconnect(self) -> None:
        """Close Motor client connections cleanly on shutdown."""
        if self.client is not None:
            logger.info("Closing MongoDB connection")
            self.client.close()
        self.client = None
        self.db = None
        self.is_connected = False

    async def check_health(self) -> dict:
        """Return structured database diagnostic health dictionary without leaking secrets."""
        is_prod = settings.ENVIRONMENT.strip().lower() == "production"
        mode_note = "Production persistence required." if is_prod else "Operating in development degraded/fallback mode."

        if not self.is_connected or self.client is None:
            return {
                "status": "unavailable" if is_prod else "degraded",
                "details": f"Database offline or unreachable ({self.last_error or 'Not connected'}). {mode_note}",
            }

        t0 = time.perf_counter()
        try:
            await self.client.admin.command("ping")
            ping_ms = round((time.perf_counter() - t0) * 1000, 2)
            cluster_kind = "MongoDB Atlas" if self.is_atlas else "MongoDB"
            return {
                "status": "operational",
                "details": f"Connected to {cluster_kind} database '{settings.MONGODB_DATABASE_NAME}' (ping {ping_ms} ms)",
            }
        except Exception as exc:
            safe_err = sanitize_error_text(exc)
            self.is_connected = False
            self.last_error = f"{type(exc).__name__}: {safe_err}"
            return {
                "status": "unavailable" if is_prod else "degraded",
                "details": f"Database ping failed ({self.last_error}). {mode_note}",
            }

    async def _init_indexes(self) -> None:
        """Create required indexes for collections idempotently."""
        if self.db is None:
            return
        try:
            await self.db.stations.create_index("code", unique=True)
            await self.db.stations.create_index([("name", "text"), ("city", "text")])
            await self.db.stations.create_index([("city", 1), ("name", 1)])
            await self.db.stations.create_index([("location", "2dsphere")])

            await self.db.trains.create_index("train_number", unique=True)
            await self.db.trains.create_index("train_name")
            await self.db.trains.create_index("train_type")
            await self.db.trains.create_index("aliases")
            await self.db.trains.create_index("origin_station_code")
            await self.db.trains.create_index("destination_station_code")
            await self.db.trains.create_index([("source_priority", -1), ("train_number", 1)])
            await self.db.trains.create_index([("is_historical_archival", 1), ("source_priority", -1), ("train_number", 1)])

            await self.db.train_routes.create_index("train_number", unique=True)
            await self.db.train_routes.create_index("halts.station_code")
            await self.db.train_routes.create_index([("source_priority", -1), ("train_number", 1)])
            await self.db.train_routes.create_index([("is_historical_archival", 1), ("source_priority", -1), ("train_number", 1)])

            await self.db.journeys.create_index([("journey_id", 1)], unique=True)
            await self.db.journeys.create_index([("user_id", 1), ("is_active", 1)])

            await self.db.users.create_index("user_id", unique=True)
            await self.db.users.create_index("normalized_email", unique=True)
            await self.db.users.create_index("google_sub", sparse=True)
            await self.db.user_sessions.create_index("session_id", unique=True)
            await self.db.user_sessions.create_index("refresh_token_hash")
            await self.db.user_sessions.create_index([("user_id", 1), ("is_revoked", 1)])
            await self.db.user_sessions.create_index("expires_at", expireAfterSeconds=0)
            await self.db.password_resets.create_index("reset_token_hash", unique=True)
            await self.db.password_resets.create_index("expires_at", expireAfterSeconds=0)

            await self.db.family_shares.create_index("share_token", unique=True)
            await self.db.family_shares.create_index("share_token_hash", unique=True, sparse=True)
            await self.db.family_shares.create_index([("user_id", 1), ("created_at_utc", -1)])
            await self.db.family_shares.create_index("expires_at", expireAfterSeconds=0)
            await self.db.emergency_incidents.create_index("incident_id", unique=True)
            await self.db.emergency_incidents.create_index([("user_id", 1), ("created_at_utc", -1)])

            # Expire fixed-window rate-limit buckets after their retention period.
            await self.db.rate_limits.create_index("expires_at", expireAfterSeconds=0)
            logger.info("MongoDB domain indexes verified")
        except Exception as exc:
            logger.warning("Could not verify all MongoDB indexes: %s", sanitize_error_text(exc))


db_manager = DatabaseManager()


def get_database() -> Optional[AsyncIOMotorDatabase]:
    """Dependency helper to get the database instance (fails fast if disconnected in production)."""
    if settings.ENVIRONMENT.strip().lower() == "production" and (not db_manager.is_connected or db_manager.db is None):
        raise RuntimeError("Database unavailable: MongoDB connection is required in production.")
    return db_manager.db
