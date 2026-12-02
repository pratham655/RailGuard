from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.provenance import DataProvenance
from app.schemas.train import StationHalt


class AlertPreferences(BaseModel):
    alert_45m: bool = Field(default=True, description="45-minute preparation alert")
    alert_20m: bool = Field(default=True, description="20-minute packing alert")
    alert_10m: bool = Field(default=True, description="10-minute door alert")
    alert_5m_geofence: bool = Field(default=True, description="5-minute station geofence wake-up")


class JourneyCreate(BaseModel):
    train_number: str = Field(..., min_length=3, description="Train number (e.g. '12951')")
    boarding_station_code: str = Field(..., min_length=2, description="Boarding station code")
    destination_station_code: str = Field(..., min_length=2, description="Destination station code")
    journey_date: str = Field(..., description="Date of journey (YYYY-MM-DD)")
    coach: Optional[str] = Field(None, description="Coach number, e.g. 'B4'")
    berth: Optional[str] = Field(None, description="Berth number, e.g. '34'")
    pnr: Optional[str] = Field(None, description="10-digit PNR reference if available")
    alert_preferences: AlertPreferences = Field(default_factory=AlertPreferences)


class JourneyUpdate(BaseModel):
    coach: Optional[str] = Field(None, description="Updated coach number")
    berth: Optional[str] = Field(None, description="Updated berth number")
    pnr: Optional[str] = Field(None, description="Updated 10-digit PNR reference")
    is_active: Optional[bool] = None
    current_delay_minutes: Optional[int] = Field(None, ge=0)
    alert_preferences: Optional[AlertPreferences] = None


class Journey(BaseModel):
    journey_id: str = Field(..., description="Unique journey identifier (UUID)")
    user_id: str = Field(..., description="Passenger account identifier")
    train_number: str
    train_name: str
    boarding_station: StationHalt
    destination_station: StationHalt
    journey_date: str
    scheduled_arrival_utc: str
    estimated_arrival_utc: str
    current_delay_minutes: int = 0
    is_active: bool = True
    created_at_utc: str
    coach: Optional[str] = None
    berth: Optional[str] = None
    pnr: Optional[str] = None
    alert_preferences: AlertPreferences
    provenance: DataProvenance
