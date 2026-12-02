from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.provenance import DataProvenance


class LiveStationHalt(BaseModel):
    station_code: str
    station_name: str
    sequence: Optional[int] = None
    day: Optional[int] = None
    scheduled_arrival: Optional[str] = None
    scheduled_departure: Optional[str] = None
    eta: Optional[str] = None
    etd: Optional[str] = None
    delay_arrival_minutes: Optional[int] = None
    delay_departure_minutes: Optional[int] = None
    halt_minutes: Optional[int] = None
    distance_km: Optional[float] = None
    platform_number: Optional[str] = None
    has_arrived: bool = False
    has_departed: bool = False
    is_diverted: bool = False
    timing_basis: Optional[str] = None
    status: str = Field(
        default="UPCOMING",
        description="'DEPARTED', 'AT_STATION', 'UPCOMING', 'CANCELLED', 'DIVERTED'",
    )


class LiveTrainStatus(BaseModel):
    train_number: str = Field(..., description="e.g. '12951'")
    train_name: str
    journey_date: str
    current_status: str = Field(
        default="RUNNING",
        description="'NOT_STARTED', 'RESCHEDULED', 'AT_STATION', 'STATIONARY', 'RUNNING', 'DELAYED', 'ARRIVED', 'CANCELLED', 'DIVERTED'",
    )
    status_text: Optional[str] = None
    last_reported_station_code: Optional[str] = None
    last_reported_station_name: Optional[str] = None
    last_reported_time: Optional[str] = None
    next_station_code: Optional[str] = None
    next_station_name: Optional[str] = None
    next_station_distance_km: Optional[float] = None
    next_station_eta: Optional[str] = None
    next_station_etd: Optional[str] = None
    next_station_scheduled_arrival: Optional[str] = None
    next_station_delay_minutes: Optional[int] = None
    platform_number: Optional[str] = None
    timing_basis: Optional[str] = None
    destination_eta: Optional[str] = None
    current_delay_minutes: Optional[int] = None
    rescheduled_minutes: Optional[int] = None
    route_progress_percentage: Optional[float] = None
    speed_kmh: Optional[float] = None
    is_cancelled: bool = False
    is_diverted: bool = False
    cancellation_message: Optional[str] = None
    diversion_details: Optional[str] = None
    confidence: Optional[Any] = None
    is_stale: bool = False
    unavailable_reason: Optional[str] = None
    live_halts: List[LiveStationHalt] = Field(default_factory=list)
    reported_latitude: Optional[float] = None
    reported_longitude: Optional[float] = None
    provenance: DataProvenance


class DynamicAlertReschedule(BaseModel):
    journey_id: str
    train_number: str
    journey_date: Optional[str] = None
    boarding_station_code: Optional[str] = None
    destination_station_code: Optional[str] = None
    available: bool = True
    unavailable_reason: Optional[str] = None
    original_eta_utc: Optional[str] = None
    recalculated_eta_utc: Optional[str] = None
    delay_offset_minutes: Optional[int] = None
    alert_triggers_epoch_millis: Dict[str, int] = Field(default_factory=dict)
    reschedule_reason: str
    telemetry_provenance: Optional[DataProvenance] = None
