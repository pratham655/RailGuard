from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.provenance import DataProvenance


class FamilyShareCreate(BaseModel):
    journey_id: str
    duration_hours: int = Field(default=24, ge=1, le=72, description="Sharing link validity duration")
    recipient_label: Optional[str] = Field(None, description="e.g. 'Family Group', 'Parents'")


class FamilyShareRecord(BaseModel):
    share_token: str = Field(..., description="Unique ephemeral UUID share token")
    journey_id: str
    user_id: str
    train_number: str
    train_name: str
    journey_date: Optional[str] = None
    boarding_station: str
    destination_station: str
    current_status: Optional[str] = None
    current_delay_minutes: Optional[int] = None
    destination_eta: Optional[str] = None
    created_at_utc: str
    expires_at_utc: str
    is_revoked: bool = False
    recipient_label: Optional[str] = None
    shareable_url: str


class PublicFamilyTrackingView(BaseModel):
    share_token: str
    train_number: str
    train_name: str
    journey_date: Optional[str] = None
    boarding_station: str
    destination_station: str
    current_status: str = "UNAVAILABLE"
    current_station: Optional[str] = None
    next_station: Optional[str] = None
    destination_eta: Optional[str] = None
    current_delay_minutes: Optional[int] = None
    last_reported_time_utc: Optional[str] = None
    expires_at_utc: str
    is_active: bool
    is_stale: bool = False
    unavailable_reason: Optional[str] = None
    cancellation_message: Optional[str] = None
    diversion_details: Optional[str] = None
    data_freshness: str = "UNAVAILABLE"
    telemetry_provenance: Optional[DataProvenance] = None
    privacy_notice: str = "Passenger-controlled live journey sharing. Historical breadcrumbs purged automatically."
