import logging
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.database import db_manager, sanitize_error_text
from app.core.security import hash_token
from app.schemas.user import (
    AccessibilityPreferences,
    NotificationPreferences,
    UserInDB,
    UserRegister,
    UserResponse,
)

logger = logging.getLogger(__name__)


class UserRepository:
    """Manages passenger user persistence, sessions, and credentials."""

    def __init__(self):
        # In-memory stores for testing or resilient fallback when MongoDB is offline
        self._users_memory: Dict[str, Dict[str, Any]] = {}
        self._sessions_memory: Dict[str, Dict[str, Any]] = {}
        self._resets_memory: Dict[str, Dict[str, Any]] = {}

    def _to_user_response(self, user_dict: Dict[str, Any]) -> UserResponse:
        return UserResponse(
            user_id=user_dict["user_id"],
            email=user_dict["email"],
            display_name=user_dict["display_name"],
            auth_provider=user_dict.get("auth_provider", "local"),
            is_email_verified=user_dict.get("is_email_verified", False),
            preferred_language=user_dict.get("preferred_language", "en"),
            notification_preferences=NotificationPreferences(**user_dict.get("notification_preferences", {})),
            accessibility_preferences=AccessibilityPreferences(**user_dict.get("accessibility_preferences", {})),
            created_at_utc=user_dict.get("created_at_utc", datetime.now(timezone.utc).isoformat()),
        )

    @staticmethod
    def _ensure_db_in_production() -> bool:
        use_db = db_manager.is_connected and db_manager.db is not None
        if settings.ENVIRONMENT.strip().lower() == "production" and not use_db:
            raise RuntimeError("Database unavailable: MongoDB connection is required in production.")
        return use_db

    async def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        normalized = email.strip().lower()
        if self._ensure_db_in_production():
            doc = await db_manager.db.users.find_one({"normalized_email": normalized})
            if doc:
                doc.pop("_id", None)
                return doc
            return None
        return self._users_memory.get(normalized)

    async def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        if self._ensure_db_in_production():
            doc = await db_manager.db.users.find_one({"user_id": user_id})
            if doc:
                doc.pop("_id", None)
                return doc
            return None

        for u in self._users_memory.values():
            if u["user_id"] == user_id:
                return u
        return None

    async def get_by_google_sub(self, google_sub: str) -> Optional[Dict[str, Any]]:
        if self._ensure_db_in_production():
            doc = await db_manager.db.users.find_one({"google_sub": google_sub})
            if doc:
                doc.pop("_id", None)
                return doc
            return None

        for u in self._users_memory.values():
            if u.get("google_sub") == google_sub:
                return u
        return None

    async def create_local_user(
        self,
        payload: UserRegister,
        password_hash: str,
        verification_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        normalized_email = payload.email.strip().lower()

        ver_hash = hash_token(verification_token) if verification_token else None
        ver_exp = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat() if verification_token else None

        user_dict = {
            "user_id": user_id,
            "email": payload.email.strip(),
            "normalized_email": normalized_email,
            "display_name": payload.display_name.strip(),
            "password_hash": password_hash,
            "auth_provider": "local",
            "google_sub": None,
            "is_email_verified": False,
            "verification_token_hash": ver_hash,
            "verification_token_expires_utc": ver_exp,
            "preferred_language": payload.preferred_language,
            "notification_preferences": NotificationPreferences().model_dump(),
            "accessibility_preferences": AccessibilityPreferences().model_dump(),
            "created_at_utc": now,
            "updated_at_utc": now,
            "is_active": True,
        }

        if self._ensure_db_in_production():
            await db_manager.db.users.insert_one(user_dict.copy())
        else:
            self._users_memory[normalized_email] = user_dict

        return user_dict

    async def create_google_user(
        self,
        email: str,
        display_name: str,
        google_sub: str,
        preferred_language: str = "en",
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        normalized_email = email.strip().lower()

        user_dict = {
            "user_id": user_id,
            "email": email.strip(),
            "normalized_email": normalized_email,
            "display_name": display_name.strip(),
            "password_hash": None,
            "auth_provider": "google",
            "google_sub": google_sub,
            "is_email_verified": True,  # Google accounts have pre-verified email addresses
            "verification_token_hash": None,
            "verification_token_expires_utc": None,
            "preferred_language": preferred_language,
            "notification_preferences": NotificationPreferences().model_dump(),
            "accessibility_preferences": AccessibilityPreferences().model_dump(),
            "created_at_utc": now,
            "updated_at_utc": now,
            "is_active": True,
        }

        if self._ensure_db_in_production():
            await db_manager.db.users.insert_one(user_dict.copy())
        else:
            self._users_memory[normalized_email] = user_dict

        return user_dict

    async def link_google_account(self, user_id: str, google_sub: str) -> Optional[Dict[str, Any]]:
        update = {
            "google_sub": google_sub,
            "is_email_verified": True,
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        if self._ensure_db_in_production():
            await db_manager.db.users.update_one({"user_id": user_id}, {"$set": update})
            return await self.get_by_id(user_id)
        user = await self.get_by_id(user_id)
        if user:
            user.update(update)
            self._users_memory[user["normalized_email"]] = user
        return user

    async def update_profile(self, user_id: str, update_fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        update_fields["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
        if self._ensure_db_in_production():
            await db_manager.db.users.update_one({"user_id": user_id}, {"$set": update_fields})
            return await self.get_by_id(user_id)
        user = await self.get_by_id(user_id)
        if user:
            user.update(update_fields)
            self._users_memory[user["normalized_email"]] = user
        return user

    async def update_password(self, user_id: str, new_password_hash: str) -> bool:
        update = {
            "password_hash": new_password_hash,
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        if self._ensure_db_in_production():
            res = await db_manager.db.users.update_one({"user_id": user_id}, {"$set": update})
            return res.matched_count > 0
        user = await self.get_by_id(user_id)
        if user:
            user.update(update)
            self._users_memory[user["normalized_email"]] = user
            return True
        return False

    async def verify_email_with_token(self, token: str) -> bool:
        token_h = hash_token(token)
        now_iso = datetime.now(timezone.utc).isoformat()

        if self._ensure_db_in_production():
            user = await db_manager.db.users.find_one({
                "verification_token_hash": token_h,
                "verification_token_expires_utc": {"$gt": now_iso},
            })
            if user:
                await db_manager.db.users.update_one(
                    {"user_id": user["user_id"]},
                    {"$set": {"is_email_verified": True, "verification_token_hash": None, "verification_token_expires_utc": None}}
                )
                return True
            return False

        for u in self._users_memory.values():
            if u.get("verification_token_hash") == token_h:
                if u.get("verification_token_expires_utc", "") > now_iso:
                    u["is_email_verified"] = True
                    u["verification_token_hash"] = None
                    return True
        return False

    # -----------------------------------------------------------------------
    # Session & Refresh Token Lifecycle
    # -----------------------------------------------------------------------

    async def create_session(
        self,
        user_id: str,
        refresh_token: str,
        user_agent: str = "",
        ip_address: str = "",
        days_valid: int = 30,
    ) -> Dict[str, Any]:
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=days_valid)

        session_dict = {
            "session_id": session_id,
            "user_id": user_id,
            "refresh_token_hash": hash_token(refresh_token),
            "user_agent": user_agent,
            "ip_address": ip_address,
            "created_at_utc": now.isoformat(),
            "expires_at_utc": expires.isoformat(),
            "expires_at": expires,
            "is_revoked": False,
        }

        if self._ensure_db_in_production():
            await db_manager.db.user_sessions.insert_one(session_dict.copy())
        else:
            self._sessions_memory[session_id] = session_dict
        return session_dict

    async def validate_refresh_session(self, refresh_token: str) -> Optional[Dict[str, Any]]:
        token_h = hash_token(refresh_token)
        now_iso = datetime.now(timezone.utc).isoformat()

        if self._ensure_db_in_production():
            doc = await db_manager.db.user_sessions.find_one({
                "refresh_token_hash": token_h,
                "is_revoked": False,
                "expires_at_utc": {"$gt": now_iso},
            })
            if doc:
                doc.pop("_id", None)
                return doc
            return None

        for s in self._sessions_memory.values():
            if s["refresh_token_hash"] == token_h and not s["is_revoked"] and s["expires_at_utc"] > now_iso:
                return s
        return None

    async def is_session_active(self, session_id: str, user_id: str) -> bool:
        """Return whether the access token's backing session is still active."""
        now_iso = datetime.now(timezone.utc).isoformat()
        if self._ensure_db_in_production():
            session = await db_manager.db.user_sessions.find_one(
                {
                    "session_id": session_id,
                    "user_id": user_id,
                    "is_revoked": False,
                    "expires_at_utc": {"$gt": now_iso},
                },
                {"_id": 0, "session_id": 1},
            )
            return session is not None

        session = self._sessions_memory.get(session_id)
        return bool(
            session
            and session.get("user_id") == user_id
            and not session.get("is_revoked")
            and session.get("expires_at_utc", "") > now_iso
        )

    async def rotate_refresh_session(
        self,
        session_id: str,
        old_refresh_token: str,
        new_refresh_token: str,
    ) -> Optional[Dict[str, Any]]:
        """Atomically rotate a session's refresh token hash so the previous token cannot be replayed."""
        old_h = hash_token(old_refresh_token)
        new_h = hash_token(new_refresh_token)
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        if self._ensure_db_in_production():
            doc = await db_manager.db.user_sessions.find_one_and_update(
                {
                    "session_id": session_id,
                    "refresh_token_hash": old_h,
                    "is_revoked": False,
                    "expires_at_utc": {"$gt": now_iso},
                },
                {
                    "$set": {
                        "refresh_token_hash": new_h,
                        "rotated_at_utc": now_iso,
                    }
                },
                return_document=True,
            )
            if doc:
                doc.pop("_id", None)
                return doc
            return None

        s = self._sessions_memory.get(session_id)
        if s and s["refresh_token_hash"] == old_h and not s["is_revoked"] and s["expires_at_utc"] > now_iso:
            s["refresh_token_hash"] = new_h
            s["rotated_at_utc"] = now_iso
            return s
        return None

    async def revoke_session_by_token(self, refresh_token: str) -> bool:
        token_h = hash_token(refresh_token)
        for s in self._sessions_memory.values():
            if s["refresh_token_hash"] == token_h:
                s["is_revoked"] = True

        if self._ensure_db_in_production():
            result = await db_manager.db.user_sessions.update_many(
                {"refresh_token_hash": token_h},
                {"$set": {"is_revoked": True}}
            )
            return result.modified_count > 0

        for s in self._sessions_memory.values():
            if s["refresh_token_hash"] == token_h and s["is_revoked"]:
                return True
        return False

    async def revoke_all_user_sessions(self, user_id: str) -> int:
        mem_count = 0
        for s in self._sessions_memory.values():
            if s["user_id"] == user_id and not s["is_revoked"]:
                s["is_revoked"] = True
                mem_count += 1

        if self._ensure_db_in_production():
            res = await db_manager.db.user_sessions.update_many(
                {"user_id": user_id},
                {"$set": {"is_revoked": True}}
            )
            return res.modified_count

        return mem_count

    # -----------------------------------------------------------------------
    # Password Reset Flow
    # -----------------------------------------------------------------------

    async def create_password_reset(self, user_id: str, reset_token: str, hours_valid: int = 1) -> Dict[str, Any]:
        token_h = hash_token(reset_token)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=hours_valid)

        doc = {
            "user_id": user_id,
            "reset_token_hash": token_h,
            "created_at_utc": now.isoformat(),
            "expires_at_utc": expires.isoformat(),
            "expires_at": expires,
            "is_used": False,
        }

        if self._ensure_db_in_production():
            await db_manager.db.password_resets.insert_one(doc.copy())
        else:
            self._resets_memory[token_h] = doc
        return doc

    async def consume_password_reset(self, reset_token: str) -> Optional[str]:
        token_h = hash_token(reset_token)
        now_iso = datetime.now(timezone.utc).isoformat()

        if self._ensure_db_in_production():
            doc = await db_manager.db.password_resets.find_one_and_update(
                {"reset_token_hash": token_h, "is_used": False, "expires_at_utc": {"$gt": now_iso}},
                {"$set": {"is_used": True}},
            )
            if doc:
                return doc["user_id"]
            return None

        doc_mem = self._resets_memory.get(token_h)
        if doc_mem and not doc_mem["is_used"] and doc_mem["expires_at_utc"] > now_iso:
            doc_mem["is_used"] = True
            return doc_mem["user_id"]
        return None

    # -----------------------------------------------------------------------
    # Account Deletion & GDPR Purge
    # -----------------------------------------------------------------------

    async def delete_user_and_purge_data(self, user_id: str) -> bool:
        """Purge user profile, sessions, password resets, journeys, shares, and incidents."""
        if self._ensure_db_in_production():
            await db_manager.db.users.delete_one({"user_id": user_id})
            await db_manager.db.user_sessions.delete_many({"user_id": user_id})
            await db_manager.db.password_resets.delete_many({"user_id": user_id})
            await db_manager.db.journeys.delete_many({"user_id": user_id})
            await db_manager.db.family_shares.delete_many({"user_id": user_id})
            await db_manager.db.emergency_incidents.delete_many({"user_id": user_id})

        # Memory purge for dev/offline test isolation
        to_del = [email for email, u in self._users_memory.items() if u["user_id"] == user_id]
        for email in to_del:
            del self._users_memory[email]
        sess_del = [sid for sid, s in self._sessions_memory.items() if s["user_id"] == user_id]
        for sid in sess_del:
            del self._sessions_memory[sid]
        rst_del = [rh for rh, r in self._resets_memory.items() if r["user_id"] == user_id]
        for rh in rst_del:
            del self._resets_memory[rh]
        return True


_user_repo = UserRepository()


def get_user_repository() -> UserRepository:
    return _user_repo
