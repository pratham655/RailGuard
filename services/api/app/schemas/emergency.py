from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class EmergencyCategory(str, Enum):
    RAILWAY_ASSISTANCE = "RAILWAY_ASSISTANCE"
    POLICE_SECURITY = "POLICE_SECURITY"
    MEDICAL = "MEDICAL"
    AMBULANCE = "AMBULANCE"
    FIRE = "FIRE"
    WOMEN_SAFETY = "WOMEN_SAFETY"
    CHILD_SAFETY = "CHILD_SAFETY"
    SEAT_OCCUPATION = "SEAT_OCCUPATION"
    HARASSMENT = "HARASSMENT"
    THEFT_LOST = "THEFT_LOST"
    ACCESSIBILITY = "ACCESSIBILITY"
    OTHER_GRIEVANCE = "OTHER_GRIEVANCE"


class ServiceChannel(str, Enum):
    PHONE_CALL = "PHONE_CALL"
    SMS = "SMS"
    WEB_PORTAL = "WEB_PORTAL"


class CoverageScope(str, Enum):
    NATIONAL = "NATIONAL"
    STATE_SPECIFIC = "STATE_SPECIFIC"


class EmergencyContact(BaseModel):
    contact_id: str = Field(..., description="Unique slug for the emergency service")
    service_name: str = Field(..., description="Official title of the emergency agency")
    contact_number: str = Field(..., description="Telephone helpline digits")
    category: EmergencyCategory
    geographic_coverage: CoverageScope
    state_or_region: Optional[str] = None
    official_source: str = Field(..., description="Government or railway body responsible")
    last_verified_date: str = Field(..., description="YYYY-MM-DD verification timestamp")
    operating_hours: str = Field(default="24x7")
    language_availability: List[str] = Field(default_factory=lambda: ["English", "Hindi"])
    service_channels: List[ServiceChannel] = Field(default_factory=lambda: [ServiceChannel.PHONE_CALL])
    web_portal_url: Optional[str] = None
    is_active: bool = True
    requires_confirmation: bool = True


class EmergencyIncidentCreate(BaseModel):
    category: EmergencyCategory
    train_number: Optional[str] = None
    coach: Optional[str] = None
    berth: Optional[str] = None
    current_station_or_location: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: str = Field(..., min_length=3, description="Incident description")
    notify_trusted_contacts: bool = False
    contact_phone: Optional[str] = None


class EmergencyIncident(BaseModel):
    incident_id: str
    user_id: str
    category: EmergencyCategory
    train_number: Optional[str] = None
    coach: Optional[str] = None
    berth: Optional[str] = None
    location_text: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: str
    status: str = "LOGGED"
    created_at_utc: str
    trusted_contacts_notified: List[str] = Field(default_factory=list)
    trusted_contacts_notification_status: str = "NOT_REQUESTED"
