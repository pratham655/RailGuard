import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.database import db_manager, sanitize_error_text
from app.core.security import hash_token
from app.providers.base import BaseRailwayProvider
from app.schemas.family import FamilyShareCreate, FamilyShareRecord, PublicFamilyTrackingView
from app.schemas.provenance import DataProvenance
from app.utils.ist_time import current_ist_date_str

logger = logging.getLogger(__name__)


class FamilyConnectRepository:
    """Manages ephemeral, privacy-preserving family sharing tokens."""

    def __init__(self):
        self._shares: Dict[str, dict] = {}

    @staticmethod
    def _ensure_db_in_production() -> bool:
        use_db = db_manager.is_connected and db_manager.db is not None
        if settings.ENVIRONMENT.strip().lower() == "production" and not use_db:
            raise RuntimeError("Database unavailable: MongoDB connection is required in production.")
        return use_db

    async def create_share(
        self,
        user_id: str,
        payload: FamilyShareCreate,
        train_number: str,
        train_name: str,
        boarding: str,
        destination: str,
        journey_date: Optional[str] = None,
    ) -> FamilyShareRecord:
        token = secrets.token_urlsafe(24)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=payload.duration_hours)

        record = FamilyShareRecord(
            share_token=token,
            journey_id=payload.journey_id,
            user_id=user_id,
            train_number=train_number,
            train_name=train_name,
            journey_date=journey_date or current_ist_date_str(now),
            boarding_station=boarding,
            destination_station=destination,
            current_status=None,
            current_delay_minutes=None,
            destination_eta=None,
            created_at_utc=now.isoformat(),
            expires_at_utc=expires.isoformat(),
            is_revoked=False,
            recipient_label=payload.recipient_label,
            shareable_url=f"{settings.PUBLIC_WEB_URL.rstrip('/')}/share/{token}",
        )

        data = record.model_dump()
        data["share_token_hash"] = hash_token(token)
        data["expires_at"] = expires

        if self._ensure_db_in_production():
            try:
                await db_manager.db.family_shares.update_one(
                    {"share_token_hash": data["share_token_hash"]},
                    {"$set": data},
                    upsert=True,
                )
                return record
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database write failure in production: {safe_err}") from exc
                logger.warning("Failed to persist family share to MongoDB (%s), falling back in dev", safe_err)

        self._shares[token] = data
        return record

    async def get_public_view(
        self,
        token: str,
        provider: Optional[BaseRailwayProvider] = None,
    ) -> Optional[PublicFamilyTrackingView]:
        data = None
        token_h = hash_token(token)
        if self._ensure_db_in_production():
            try:
                doc = await db_manager.db.family_shares.find_one(
                    {"$or": [{"share_token_hash": token_h}, {"share_token": token}]}
                )
                if doc:
                    doc.pop("_id", None)
                    data = doc
                else:
                    return None
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database read failure in production: {safe_err}") from exc
                logger.warning("MongoDB find error for family share: %s", safe_err)

        if data is None:
            data = self._shares.get(token)

        if not data or data.get("is_revoked", False):
            return None

        # Check expiry cleanly
        now_utc = datetime.now(timezone.utc)
        expires_raw = data.get("expires_at_utc") or ""
        try:
            expires_dt = datetime.fromisoformat(str(expires_raw).replace("Z", "+00:00"))
            if expires_dt.tzinfo is None:
                expires_dt = expires_dt.replace(tzinfo=timezone.utc)
            if now_utc > expires_dt:
                return None
        except ValueError:
            if now_utc.isoformat() > str(expires_raw):
                return None

        train_num = str(data["train_number"])
        journey_date = data.get("journey_date") or current_ist_date_str(now_utc)
        dest_code = str(data.get("destination_station") or "").upper()

        live_data: Optional[Dict[str, Any]] = None
        meta: Dict[str, Any] = {}
        if provider is not None:
            if hasattr(provider, "get_live_train_status_result"):
                live_data, meta = await provider.get_live_train_status_result(train_num, journey_date)
            else:
                live_data = await provider.get_live_train_status(train_num, journey_date)

        if live_data:
            prov_raw = live_data.get("provenance")
            telemetry_prov: Optional[DataProvenance] = None
            freshness = "LIVE_TELEMETRY"
            if isinstance(prov_raw, dict):
                telemetry_prov = DataProvenance(**prov_raw)
                freshness = telemetry_prov.freshness.value
            elif isinstance(prov_raw, DataProvenance):
                telemetry_prov = prov_raw
                freshness = telemetry_prov.freshness.value

            last_code = live_data.get("last_reported_station_code")
            last_name = live_data.get("last_reported_station_name")
            current_station = (
                f"{last_name} ({last_code})"
                if last_name and last_code
                else (last_name or last_code)
            )
            next_code = live_data.get("next_station_code")
            next_name = live_data.get("next_station_name")
            next_station = (
                f"{next_name} ({next_code})"
                if next_name and next_code
                else (next_name or next_code)
            )

            # Prefer destination halt ETA if present in live_halts
            dest_eta = live_data.get("destination_eta")
            for halt in live_data.get("live_halts") or []:
                if str(halt.get("station_code") or "").upper() == dest_code:
                    dest_eta = halt.get("eta") or halt.get("etd") or dest_eta
                    break

            last_time = (
                (telemetry_prov.source_timestamp_utc if telemetry_prov else None)
                or live_data.get("last_reported_time")
                or (telemetry_prov.retrieval_timestamp_utc if telemetry_prov else None)
            )

            return PublicFamilyTrackingView(
                share_token=token,
                train_number=train_num,
                train_name=live_data.get("train_name") or data["train_name"],
                journey_date=journey_date,
                boarding_station=data["boarding_station"],
                destination_station=data["destination_station"],
                current_status=str(live_data.get("current_status") or "RUNNING"),
                current_station=current_station,
                next_station=next_station,
                destination_eta=dest_eta,
                current_delay_minutes=live_data.get("current_delay_minutes"),
                last_reported_time_utc=last_time,
                expires_at_utc=data["expires_at_utc"],
                is_active=True,
                is_stale=bool(live_data.get("is_stale") or (telemetry_prov.is_stale if telemetry_prov else False)),
                unavailable_reason=live_data.get("unavailable_reason"),
                cancellation_message=live_data.get("cancellation_message"),
                diversion_details=live_data.get("diversion_details"),
                data_freshness=freshness,
                telemetry_provenance=telemetry_prov,
            )

        return PublicFamilyTrackingView(
            share_token=token,
            train_number=train_num,
            train_name=data["train_name"],
            journey_date=journey_date,
            boarding_station=data["boarding_station"],
            destination_station=data["destination_station"],
            current_status="UNAVAILABLE",
            current_station=None,
            next_station=None,
            destination_eta=None,
            current_delay_minutes=None,
            last_reported_time_utc=None,
            expires_at_utc=data["expires_at_utc"],
            is_active=True,
            is_stale=False,
            unavailable_reason=str(meta.get("reason") or "UNAVAILABLE"),
            data_freshness="UNAVAILABLE",
            telemetry_provenance=None,
        )

    async def revoke_share(self, token: str, user_id: str) -> bool:
        token_h = hash_token(token)
        if self._ensure_db_in_production():
            try:
                res = await db_manager.db.family_shares.update_one(
                    {
                        "$or": [{"share_token_hash": token_h}, {"share_token": token}],
                        "user_id": user_id,
                    },
                    {"$set": {"is_revoked": True}},
                )
                if token in self._shares and self._shares[token].get("user_id") == user_id:
                    self._shares[token]["is_revoked"] = True
                return res.matched_count > 0
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database update failure in production: {safe_err}") from exc
                logger.warning("MongoDB revoke error for family share: %s", safe_err)

        if token in self._shares and self._shares[token].get("user_id") == user_id:
            self._shares[token]["is_revoked"] = True
            return True
        return False

    async def list_user_shares(self, user_id: str) -> List[FamilyShareRecord]:
        if self._ensure_db_in_production():
            results: List[FamilyShareRecord] = []
            try:
                cursor = db_manager.db.family_shares.find({"user_id": user_id}).sort("created_at_utc", -1)
                async for doc in cursor:
                    doc.pop("_id", None)
                    doc.pop("share_token_hash", None)
                    doc.pop("expires_at", None)
                    results.append(FamilyShareRecord(**doc))
                return results
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if settings.ENVIRONMENT.strip().lower() == "production":
                    raise RuntimeError(f"Database read failure in production: {safe_err}") from exc
                logger.warning("MongoDB list error for family shares: %s", safe_err)

        results: List[FamilyShareRecord] = []
        for item in self._shares.values():
            if item.get("user_id") == user_id:
                clean = {k: v for k, v in item.items() if k not in ("share_token_hash", "expires_at")}
                results.append(FamilyShareRecord(**clean))
        return results


family_repo = FamilyConnectRepository()


def get_family_repository() -> FamilyConnectRepository:
    return family_repo
