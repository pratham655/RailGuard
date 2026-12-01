import logging
from typing import Dict, List, Optional
from app.core.config import settings
from app.core.database import db_manager
from app.schemas.journey import Journey

logger = logging.getLogger(__name__)


class JourneyRepository:
    """Manages journey document persistence in MongoDB Atlas with strict production validation."""

    def __init__(self):
        # In-memory storage cache used for development and local testing only
        self._fallback_store: Dict[str, dict] = {}

    async def save(self, journey: Journey) -> Journey:
        data = journey.model_dump()

        # Strict Database Rule: Never silently fall back to in-memory storage in production
        if settings.ENVIRONMENT == "production" and not db_manager.is_connected:
            raise RuntimeError("Database unavailable: Cannot persist journey in production.")

        self._fallback_store[journey.journey_id] = data

        if db_manager.is_connected and db_manager.db is not None:
            try:
                await db_manager.db.journeys.update_one(
                    {"journey_id": journey.journey_id},
                    {"$set": data},
                    upsert=True,
                )
            except Exception as exc:
                if settings.ENVIRONMENT == "production":
                    raise RuntimeError(f"Database write failure in production: {exc}")
                logger.warning("Failed to save journey to MongoDB (%s), persisted in dev memory cache", exc)
        return journey

    async def get_by_id(self, journey_id: str, user_id: str) -> Optional[Journey]:
        if db_manager.is_connected and db_manager.db is not None:
            try:
                doc = await db_manager.db.journeys.find_one({"journey_id": journey_id, "user_id": user_id})
                if doc:
                    doc.pop("_id", None)
                    return Journey(**doc)
            except Exception as exc:
                logger.warning("MongoDB find error (%s), checking fallback store", exc)

        item = self._fallback_store.get(journey_id)
        if item and item.get("user_id") == user_id:
            return Journey(**item)
        return None

    async def list_by_user(self, user_id: str) -> List[Journey]:
        results: List[Journey] = []
        if db_manager.is_connected and db_manager.db is not None:
            try:
                cursor = db_manager.db.journeys.find({"user_id": user_id}).sort("created_at_utc", -1)
                async for doc in cursor:
                    doc.pop("_id", None)
                    results.append(Journey(**doc))
                if results:
                    return results
            except Exception as exc:
                logger.warning("MongoDB list error (%s), checking fallback store", exc)

        for item in self._fallback_store.values():
            if item.get("user_id") == user_id:
                results.append(Journey(**item))
        return results

    async def delete_by_id(self, journey_id: str, user_id: str) -> bool:
        deleted = False
        if db_manager.is_connected and db_manager.db is not None:
            try:
                res = await db_manager.db.journeys.delete_one({"journey_id": journey_id, "user_id": user_id})
                if res.deleted_count > 0:
                    deleted = True
            except Exception as exc:
                logger.warning("MongoDB delete error (%s)", exc)

        item = self._fallback_store.get(journey_id)
        if item and item.get("user_id") == user_id:
            del self._fallback_store[journey_id]
            deleted = True
        return deleted


journey_repo = JourneyRepository()


def get_journey_repository() -> JourneyRepository:
    return journey_repo
