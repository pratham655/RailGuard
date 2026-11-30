from typing import List, Optional
from pydantic import BaseModel, Field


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
    boarding_station: str
    destination_station: str
    current_status: str
    current_delay_minutes: int
    destination_eta: str
    created_at_utc: str
    expires_at_utc: str
    is_revoked: bool = False
    recipient_label: Optional[str] = None
    shareable_url: str


class PublicFamilyTrackingView(BaseModel):
    share_token: str
    train_number: str
    train_name: str
    boarding_station: str
    destination_station: str
    current_station: str
    destination_eta: str
    current_delay_minutes: int
    last_reported_time_utc: str
    expires_at_utc: str
    is_active: bool
    data_freshness: str
    privacy_notice: str = "Passenger-controlled live journey sharing. Historical breadcrumbs purged automatically."
