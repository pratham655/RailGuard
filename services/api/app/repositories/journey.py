import logging
from typing import Any, Dict, List, Optional
from app.core.config import settings
from app.core.database import db_manager, sanitize_error_text
from app.schemas.journey import Journey

logger = logging.getLogger(__name__)


class JourneyRepository:
    """Manages journey document persistence in MongoDB Atlas with strict production validation."""

    def __init__(self):
        # In-memory storage cache used for development and local testing only
        self._fallback_store: Dict[str, dict] = {}

    @staticmethod
    def _ensure_db_in_production() -> bool:
        use_db = db_manager.is_connected and db_manager.db is not None
        if settings.ENVIRONMENT.strip().lower() == "production" and not use_db:
            raise RuntimeError("Database unavailable: MongoDB connection is required in production.")
        return use_db

    async def save(self, journey: Journey) -> Journey:
        data = journey.model_dump()

        if self._ensure_db_in_production():
            try:
                await db_manager.db.journeys.update_one(
                    {"journey_id": journey.journey_id, "user_id": journey.user_id},
                    {"$set": data},
                    upsert=True,
                )
                return journey
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database write failure in production: {safe_err}") from exc
                logger.warning("Failed to save journey to MongoDB (%s), persisted in dev memory cache", safe_err)

        self._fallback_store[journey.journey_id] = data
        return journey

    async def get_by_id(self, journey_id: str, user_id: str) -> Optional[Journey]:
        if self._ensure_db_in_production():
            try:
                doc = await db_manager.db.journeys.find_one({"journey_id": journey_id, "user_id": user_id})
                if doc:
                    doc.pop("_id", None)
                    return Journey(**doc)
                return None
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database read failure in production: {safe_err}") from exc
                logger.warning("MongoDB find error (%s), checking fallback store", safe_err)

        item = self._fallback_store.get(journey_id)
        if item and item.get("user_id") == user_id:
            return Journey(**item)
        return None

    async def exists(self, journey_id: str) -> bool:
        """Check whether a journey ID exists regardless of owner (for 403 vs 404 distinction)."""
        if self._ensure_db_in_production():
            try:
                doc = await db_manager.db.journeys.find_one({"journey_id": journey_id}, {"_id": 1})
                if doc:
                    return True
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database read failure in production: {safe_err}") from exc
        return journey_id in self._fallback_store

    async def list_by_user(self, user_id: str) -> List[Journey]:
        if self._ensure_db_in_production():
            results: List[Journey] = []
            try:
                cursor = db_manager.db.journeys.find({"user_id": user_id}).sort("created_at_utc", -1)
                async for doc in cursor:
                    doc.pop("_id", None)
                    results.append(Journey(**doc))
                return results
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database list failure in production: {safe_err}") from exc
                logger.warning("MongoDB list error (%s), checking fallback store", safe_err)

        return [Journey(**item) for item in self._fallback_store.values() if item.get("user_id") == user_id]

    async def update_by_id(self, journey_id: str, user_id: str, updates: Dict[str, Any]) -> Optional[Journey]:
        if not updates:
            return await self.get_by_id(journey_id, user_id)

        if self._ensure_db_in_production():
            try:
                doc = await db_manager.db.journeys.find_one_and_update(
                    {"journey_id": journey_id, "user_id": user_id},
                    {"$set": updates},
                    return_document=True,
                )
                if doc:
                    doc.pop("_id", None)
                    return Journey(**doc)
                return None
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database update failure in production: {safe_err}") from exc
                logger.warning("MongoDB update error (%s), checking fallback store", safe_err)

        item = self._fallback_store.get(journey_id)
        if item and item.get("user_id") == user_id:
            item.update(updates)
            return Journey(**item)
        return None

    async def delete_by_id(self, journey_id: str, user_id: str) -> bool:
        if self._ensure_db_in_production():
            try:
                res = await db_manager.db.journeys.delete_one({"journey_id": journey_id, "user_id": user_id})
                self._fallback_store.pop(journey_id, None)
                return res.deleted_count > 0
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database delete failure in production: {safe_err}") from exc
                logger.warning("MongoDB delete error (%s)", safe_err)

        item = self._fallback_store.get(journey_id)
        if item and item.get("user_id") == user_id:
            del self._fallback_store[journey_id]
            return True
        return False


journey_repo = JourneyRepository()


def get_journey_repository() -> JourneyRepository:
    return journey_repo
