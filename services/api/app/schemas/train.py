from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.provenance import DataProvenance


class StationHalt(BaseModel):
    station_code: str = Field(..., description="Station IR code")
    station_name: str = Field(..., description="Station display name")
    platform: Optional[str] = Field(None, description="Platform number if known")
    scheduled_arrival: Optional[str] = Field(None, description="HH:MM format or None for origin")
    scheduled_departure: Optional[str] = Field(None, description="HH:MM format or None for destination")
    halt_minutes: int = Field(default=0, ge=0)
    distance_from_origin_km: float = Field(default=0.0, ge=0.0)
    day_count: int = Field(default=1, ge=1)


class TrainBase(BaseModel):
    train_number: str = Field(..., min_length=3, max_length=10, description="Train identifier, e.g. '12951'")
    train_name: str = Field(..., min_length=2, description="Train display name")
    train_type: str = Field(default="Express", description="Train category (Rajdhani, Superfast, Mail)")
    origin_station_code: str
    destination_station_code: str
    operating_days: List[str] = Field(default_factory=lambda: ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"])
    classes: List[str] = Field(default_factory=lambda: ["1A", "2A", "3A", "SL"])
    total_distance_km: float = Field(default=0.0, ge=0.0)


class Train(TrainBase):
    provenance: DataProvenance


class TrainRoute(BaseModel):
    train_number: str
    train_name: str
    origin_station_code: str
    destination_station_code: str
    halts: List[StationHalt]
    total_halts: int
    provenance: DataProvenance


class TrainSearchResponse(BaseModel):
    total: int
    query: str
    results: List[Train]


class TrainDiscoverItem(Train):
    departure_time: Optional[str] = None
    arrival_time: Optional[str] = None
    duration_minutes: Optional[int] = None
    duration_label: Optional[str] = None
    boarding_station_code: str
    boarding_station_name: Optional[str] = None
    alighting_station_code: str
    alighting_station_name: Optional[str] = None
    segment_distance_km: Optional[float] = None
    halts_count: int = 0
    available_categories: List[str] = Field(default_factory=list)


class TrainDiscoverResponse(BaseModel):
    total: int
    categories: List[str] = Field(default_factory=list)
    results: List[TrainDiscoverItem]
