import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.core.config import settings
from app.core.database import db_manager, sanitize_error_text
from app.schemas.emergency import (
    CoverageScope,
    EmergencyCategory,
    EmergencyContact,
    EmergencyIncident,
    EmergencyIncidentCreate,
    ServiceChannel,
)

logger = logging.getLogger(__name__)


class EmergencyRepository:
    """Manages verified emergency directory and passenger emergency incidents."""

    def __init__(self):
        self._directory: Dict[str, EmergencyContact] = {}
        self._incidents: Dict[str, dict] = {}
        self._seed_verified_national_directory()

    def _seed_verified_national_directory(self) -> None:
        """Seed official Government of India and Indian Railways emergency contacts."""
        contacts = [
            EmergencyContact(
                contact_id="railmadad_139",
                service_name="Indian Railways Integrated Helpline (RailMadad)",
                contact_number="139",
                category=EmergencyCategory.RAILWAY_ASSISTANCE,
                geographic_coverage=CoverageScope.NATIONAL,
                official_source="Ministry of Railways, Government of India",
                last_verified_date="2026-11-01",
                operating_hours="24x7",
                language_availability=["English", "Hindi", "Kannada", "Tamil", "Telugu", "Malayalam", "Marathi", "Bengali", "Gujarati", "Punjabi", "Odia", "Urdu"],
                service_channels=[ServiceChannel.PHONE_CALL, ServiceChannel.SMS, ServiceChannel.WEB_PORTAL],
                web_portal_url="https://railmadad.indianrailways.gov.in",
                is_active=True,
                requires_confirmation=True,
            ),
            EmergencyContact(
                contact_id="erss_112",
                service_name="National Emergency Response Support System (ERSS)",
                contact_number="112",
                category=EmergencyCategory.POLICE_SECURITY,
                geographic_coverage=CoverageScope.NATIONAL,
                official_source="Ministry of Home Affairs, Government of India",
                last_verified_date="2026-11-01",
                operating_hours="24x7",
                language_availability=["English", "Hindi", "Regional Indian Languages"],
                service_channels=[ServiceChannel.PHONE_CALL, ServiceChannel.SMS],
                is_active=True,
                requires_confirmation=True,
            ),
            EmergencyContact(
                contact_id="ambulance_102",
                service_name="National Ambulance Service",
                contact_number="102",
                category=EmergencyCategory.AMBULANCE,
                geographic_coverage=CoverageScope.NATIONAL,
                official_source="Ministry of Health and Family Welfare, Government of India",
                last_verified_date="2026-11-01",
                operating_hours="24x7",
                language_availability=["English", "Hindi", "Regional Languages"],
                service_channels=[ServiceChannel.PHONE_CALL],
                is_active=True,
                requires_confirmation=True,
            ),
            EmergencyContact(
                contact_id="fire_101",
                service_name="National Fire Emergency Service",
                contact_number="101",
                category=EmergencyCategory.FIRE,
                geographic_coverage=CoverageScope.NATIONAL,
                official_source="Directorate General Fire Services, Government of India",
                last_verified_date="2026-11-01",
                operating_hours="24x7",
                language_availability=["English", "Hindi", "Regional Languages"],
                service_channels=[ServiceChannel.PHONE_CALL],
                is_active=True,
                requires_confirmation=True,
            ),
            EmergencyContact(
                contact_id="women_helpline_181",
                service_name="Women's National Helpline",
                contact_number="181",
                category=EmergencyCategory.WOMEN_SAFETY,
                geographic_coverage=CoverageScope.NATIONAL,
                state_or_region="Subject to state operational integration",
                official_source="Ministry of Women and Child Development, Government of India",
                last_verified_date="2026-11-01",
                operating_hours="24x7",
                language_availability=["English", "Hindi", "Regional Languages"],
                service_channels=[ServiceChannel.PHONE_CALL],
                is_active=True,
                requires_confirmation=True,
            ),
            EmergencyContact(
                contact_id="women_police_1091",
                service_name="Women's Dedicated Police Helpline",
                contact_number="1091",
                category=EmergencyCategory.WOMEN_SAFETY,
                geographic_coverage=CoverageScope.NATIONAL,
                official_source="State Police & Central Home Ministry",
                last_verified_date="2026-11-01",
                operating_hours="24x7",
                language_availability=["English", "Hindi", "Regional Languages"],
                service_channels=[ServiceChannel.PHONE_CALL],
                is_active=True,
                requires_confirmation=True,
            ),
            EmergencyContact(
                contact_id="childline_1098",
                service_name="Childline National Emergency Service",
                contact_number="1098",
                category=EmergencyCategory.CHILD_SAFETY,
                geographic_coverage=CoverageScope.NATIONAL,
                official_source="Ministry of Women and Child Development, Government of India",
                last_verified_date="2026-11-01",
                operating_hours="24x7",
                language_availability=["English", "Hindi", "Regional Languages"],
                service_channels=[ServiceChannel.PHONE_CALL],
                is_active=True,
                requires_confirmation=True,
            ),
        ]

        for contact in contacts:
            self._directory[contact.contact_id] = contact

    async def list_contacts(self, category: Optional[EmergencyCategory] = None) -> List[EmergencyContact]:
        contacts = list(self._directory.values())
        if category:
            contacts = [c for c in contacts if c.category == category]
        return contacts

    async def get_contact_by_id(self, contact_id: str) -> Optional[EmergencyContact]:
        return self._directory.get(contact_id.strip())

    async def create_incident(self, user_id: str, payload: EmergencyIncidentCreate) -> EmergencyIncident:
        now_utc = datetime.now(timezone.utc).isoformat()
        incident_id = str(uuid.uuid4())

        # No trusted-contact delivery provider is configured yet. Never represent
        # a requested notification as queued or delivered until a real provider
        # confirms acceptance.
        notified: List[str] = []
        notification_status = "NOT_CONFIGURED" if payload.notify_trusted_contacts else "NOT_REQUESTED"

        incident = EmergencyIncident(
            incident_id=incident_id,
            user_id=user_id,
            category=payload.category,
            train_number=payload.train_number,
            coach=payload.coach,
            berth=payload.berth,
            location_text=payload.current_station_or_location,
            latitude=payload.latitude,
            longitude=payload.longitude,
            description=payload.description,
            status="LOGGED",
            created_at_utc=now_utc,
            trusted_contacts_notified=notified,
            trusted_contacts_notification_status=notification_status,
        )

        data = incident.model_dump()

        # Strict Database Persistence Check
        is_prod = settings.ENVIRONMENT.strip().lower() == "production"
        use_db = db_manager.is_connected and db_manager.db is not None
        if is_prod and not use_db:
            raise RuntimeError("Database unavailable: Cannot persist emergency incident in production.")

        if use_db:
            try:
                await db_manager.db.emergency_incidents.update_one(
                    {"incident_id": incident_id, "user_id": user_id},
                    {"$set": data},
                    upsert=True,
                )
                return incident
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if is_prod:
                    raise RuntimeError(f"Database write failure in production: {safe_err}") from exc
                logger.warning("Failed to save incident to MongoDB (%s), cached locally in dev mode", safe_err)

        self._incidents[incident_id] = data
        return incident

    async def list_incidents_by_user(self, user_id: str) -> List[EmergencyIncident]:
        is_prod = settings.ENVIRONMENT.strip().lower() == "production"
        use_db = db_manager.is_connected and db_manager.db is not None
        if is_prod and not use_db:
            raise RuntimeError("Database unavailable: Cannot list emergency incidents in production.")

        if use_db:
            results: List[EmergencyIncident] = []
            try:
                cursor = db_manager.db.emergency_incidents.find({"user_id": user_id}).sort("created_at_utc", -1)
                async for doc in cursor:
                    doc.pop("_id", None)
                    results.append(EmergencyIncident(**doc))
                return results
            except Exception as exc:
                safe_err = sanitize_error_text(exc)
                if is_prod:
                    raise RuntimeError(f"Database read failure in production: {safe_err}") from exc
                logger.warning("MongoDB find error for incidents: %s", safe_err)

        return [EmergencyIncident(**item) for item in self._incidents.values() if item.get("user_id") == user_id]


emergency_repo = EmergencyRepository()


def get_emergency_repository() -> EmergencyRepository:
    return emergency_repo
