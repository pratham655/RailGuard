from typing import Dict, Optional
from pydantic import BaseModel, Field

from app.schemas.provenance import DataProvenance


class LiveTrainStatus(BaseModel):
    train_number: str = Field(..., description="e.g. '12951'")
    train_name: str
    journey_date: str
    current_status: str = Field(default="RUNNING", description="'RUNNING', 'STATIONARY', 'DELAYED', 'ARRIVED'")
    last_reported_station_code: str
    last_reported_station_name: str
    last_reported_time: str
    next_station_code: str
    next_station_name: str
    next_station_distance_km: float
    next_station_eta: str
    destination_eta: str
    current_delay_minutes: int = 0
    route_progress_percentage: float = 0.0
    speed_kmh: float = 0.0
    is_cancelled: bool = False
    is_diverted: bool = False
    reported_latitude: Optional[float] = None
    reported_longitude: Optional[float] = None
    provenance: DataProvenance


class DynamicAlertReschedule(BaseModel):
    journey_id: str
    train_number: str
    original_eta_utc: str
    recalculated_eta_utc: str
    delay_offset_minutes: int
    alert_triggers_epoch_millis: Dict[str, int]
    reschedule_reason: str
