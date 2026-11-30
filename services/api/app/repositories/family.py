import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from app.core.config import settings
from app.core.database import db_manager
from app.schemas.family import FamilyShareCreate, FamilyShareRecord, PublicFamilyTrackingView


class FamilyConnectRepository:
    """Manages ephemeral, privacy-preserving family sharing tokens."""

    def __init__(self):
        self._shares: Dict[str, dict] = {}

    async def create_share(
        self,
        user_id: str,
        payload: FamilyShareCreate,
        train_number: str = "12951",
        train_name: str = "Mumbai Tejas Rajdhani Express",
        boarding: str = "MMCT",
        destination: str = "NDLS",
    ) -> FamilyShareRecord:
        token = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=payload.duration_hours)

        record = FamilyShareRecord(
            share_token=token,
            journey_id=payload.journey_id,
            user_id=user_id,
            train_number=train_number,
            train_name=train_name,
            boarding_station=boarding,
            destination_station=destination,
            current_status="RUNNING",
            current_delay_minutes=8,
            destination_eta="08:32 Tomorrow",
            created_at_utc=now.isoformat(),
            expires_at_utc=expires.isoformat(),
            is_revoked=False,
            recipient_label=payload.recipient_label,
            shareable_url=f"{settings.PUBLIC_WEB_URL.rstrip('/')}/share/{token}",
        )

        data = record.model_dump()
        self._shares[token] = data

        if db_manager.is_connected and db_manager.db is not None:
            try:
                await db_manager.db.family_shares.update_one(
                    {"share_token": token},
                    {"$set": data},
                    upsert=True,
                )
            except Exception:
                pass

        return record

    async def get_public_view(self, token: str) -> Optional[PublicFamilyTrackingView]:
        data = None
        if db_manager.is_connected and db_manager.db is not None:
            try:
                doc = await db_manager.db.family_shares.find_one({"share_token": token})
                if doc:
                    doc.pop("_id", None)
                    data = doc
            except Exception:
                pass

        if not data:
            data = self._shares.get(token)

        if not data or data.get("is_revoked", False):
            return None

        # Check expiry
        now_iso = datetime.now(timezone.utc).isoformat()
        if now_iso > data.get("expires_at_utc", ""):
            return None

        return PublicFamilyTrackingView(
            share_token=token,
            train_number=data["train_number"],
            train_name=data["train_name"],
            boarding_station=data["boarding_station"],
            destination_station=data["destination_station"],
            current_station="Vadodara Junction (BRC)",
            destination_eta=data["destination_eta"],
            current_delay_minutes=data["current_delay_minutes"],
            last_reported_time_utc=now_iso,
            expires_at_utc=data["expires_at_utc"],
            is_active=True,
            data_freshness="FRESH",
        )

    async def revoke_share(self, token: str, user_id: str) -> bool:
        if token in self._shares:
            if self._shares[token].get("user_id") == user_id:
                self._shares[token]["is_revoked"] = True

        if db_manager.is_connected and db_manager.db is not None:
            try:
                await db_manager.db.family_shares.update_one(
                    {"share_token": token, "user_id": user_id},
                    {"$set": {"is_revoked": True}},
                )
            except Exception:
                pass

        return True

    async def list_user_shares(self, user_id: str) -> List[FamilyShareRecord]:
        results: List[FamilyShareRecord] = []
        for item in self._shares.values():
            if item.get("user_id") == user_id:
                results.append(FamilyShareRecord(**item))
        return results


family_repo = FamilyConnectRepository()


def get_family_repository() -> FamilyConnectRepository:
    return family_repo
