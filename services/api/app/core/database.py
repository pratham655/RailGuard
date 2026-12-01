import logging
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from app.core.config import settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages asynchronous MongoDB connection lifecycle and health."""

    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None
    is_connected: bool = False
    last_error: Optional[str] = None

    async def connect(self) -> None:
        """Initialize Motor client with resilient timeouts."""
        try:
            logger.info("Initializing MongoDB connection to %s", settings.MONGODB_URI)
            self.client = AsyncIOMotorClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=2000,
                connectTimeoutMS=2000,
            )
            self.db = self.client[settings.MONGODB_DATABASE_NAME]

            # Fast ping check to verify connectivity
            await self.client.admin.command("ping")
            self.is_connected = True
            self.last_error = None
            logger.info("Successfully connected to MongoDB database '%s'", settings.MONGODB_DATABASE_NAME)

            # Initialize domain collection indexes
            await self._init_indexes()
        except (ConnectionFailure, ServerSelectionTimeoutError, Exception) as exc:
            self.is_connected = False
            self.last_error = str(exc)
            logger.warning(
                "MongoDB unavailable at %s (%s). System will operate in resilient degraded/sandbox mode.",
                settings.MONGODB_URI,
                exc,
            )

    async def disconnect(self) -> None:
        """Close Motor client connections."""
        if self.client:
            logger.info("Closing MongoDB connection")
            self.client.close()
            self.client = None
            self.db = None
            self.is_connected = False

    async def check_health(self) -> dict:
        """Return structured database diagnostic health dictionary."""
        if not self.is_connected or self.client is None:
            return {
                "status": "degraded",
                "details": f"Database offline or unreachable: {self.last_error or 'Not connected'}. Operating in fallback mode.",
            }
        try:
            await self.client.admin.command("ping")
            return {
                "status": "operational",
                "details": f"Connected to {settings.MONGODB_DATABASE_NAME}",
            }
        except Exception as exc:
            self.is_connected = False
            self.last_error = str(exc)
            return {
                "status": "degraded",
                "details": f"Ping failed: {exc}",
            }

    async def _init_indexes(self) -> None:
        """Create required indexes for collections."""
        if self.db is None:
            return
        try:
            # Station indexes
            await self.db.stations.create_index("code", unique=True)
            await self.db.stations.create_index([("name", "text"), ("city", "text")])
            await self.db.stations.create_index([("location", "2dsphere")])

            # Train indexes
            await self.db.trains.create_index("train_number", unique=True)
            await self.db.trains.create_index("train_name")

            # Route indexes
            await self.db.train_routes.create_index([("train_number", 1), ("station_code", 1)])

            # Journey indexes
            await self.db.journeys.create_index([("journey_id", 1)], unique=True)
            await self.db.journeys.create_index([("user_id", 1), ("is_active", 1)])

            # User & Auth indexes
            await self.db.users.create_index("user_id", unique=True)
            await self.db.users.create_index("normalized_email", unique=True)
            await self.db.users.create_index("google_sub", sparse=True)
            await self.db.user_sessions.create_index("session_id", unique=True)
            await self.db.user_sessions.create_index("refresh_token_hash")
            await self.db.user_sessions.create_index([("user_id", 1), ("is_revoked", 1)])
            await self.db.password_resets.create_index("reset_token_hash", unique=True)
            logger.info("MongoDB domain indexes verified")
        except Exception as exc:
            logger.warning("Could not build all MongoDB indexes: %s", exc)


db_manager = DatabaseManager()


def get_database() -> Optional[AsyncIOMotorDatabase]:
    """Dependency helper to get the database instance."""
    return db_manager.db
