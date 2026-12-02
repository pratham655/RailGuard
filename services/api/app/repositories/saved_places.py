import logging
from datetime import datetime, timezone
from typing import Dict, List

from app.core.config import settings
from app.core.database import db_manager, sanitize_error_text
from app.schemas.saved_places import SavedPlaceCreate, SavedPlaceRecord

logger = logging.getLogger(__name__)


class SavedPlaceRepository:
    """Manages user-isolated saved destination places in MongoDB with dev fallback."""

    def __init__(self):
        self._fallback_store: Dict[str, List[dict]] = {}

    @staticmethod
    def _ensure_db_in_production() -> bool:
        use_db = db_manager.is_connected and db_manager.db is not None
        if settings.ENVIRONMENT.strip().lower() == "production" and not use_db:
            raise RuntimeError("Database unavailable: MongoDB connection is required in production.")
        return use_db

    async def list_by_user(self, user_id: str) -> List[SavedPlaceRecord]:
        if self._ensure_db_in_production():
            try:
                cursor = db_manager.db.saved_places.find({"user_id": user_id}).sort("saved_at_utc", -1)
                results: List[SavedPlaceRecord] = []
                async for doc in cursor:
                    doc.pop("_id", None)
                    results.append(SavedPlaceRecord(**doc))
                return results
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database read failure in production: {safe_err}") from exc
                logger.warning("MongoDB list error for saved_places: %s", safe_err)

        return [SavedPlaceRecord(**item) for item in self._fallback_store.get(user_id, [])]

    async def upsert_place(self, user_id: str, payload: SavedPlaceCreate) -> SavedPlaceRecord:
        record = SavedPlaceRecord(
            id=payload.id.strip(),
            user_id=user_id,
            title=payload.title.strip(),
            station_code=payload.station_code.strip().upper(),
            category=payload.category.strip(),
            summary=payload.summary.strip() if payload.summary else None,
            saved_at_utc=datetime.now(timezone.utc).isoformat(),
        )
        doc = record.model_dump()

        if self._ensure_db_in_production():
            try:
                await db_manager.db.saved_places.update_one(
                    {"user_id": user_id, "id": record.id},
                    {"$set": doc},
                    upsert=True,
                )
                return record
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database write failure in production: {safe_err}") from exc
                logger.warning("MongoDB upsert error for saved_places: %s", safe_err)

        user_list = self._fallback_store.setdefault(user_id, [])
        user_list = [p for p in user_list if p["id"] != record.id]
        user_list.insert(0, doc)
        self._fallback_store[user_id] = user_list
        return record

    async def delete_place(self, user_id: str, place_id: str) -> bool:
        clean_id = place_id.strip()
        if self._ensure_db_in_production():
            try:
                res = await db_manager.db.saved_places.delete_one({"user_id": user_id, "id": clean_id})
                return res.deleted_count > 0
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database delete failure in production: {safe_err}") from exc
                logger.warning("MongoDB delete error for saved_places: %s", safe_err)

        user_list = self._fallback_store.get(user_id, [])
        new_list = [p for p in user_list if p["id"] != clean_id]
        deleted = len(new_list) != len(user_list)
        self._fallback_store[user_id] = new_list
        return deleted


saved_place_repo = SavedPlaceRepository()


def get_saved_place_repository() -> SavedPlaceRepository:
    return saved_place_repo
