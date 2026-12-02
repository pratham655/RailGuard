from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, model_validator

from app.schemas.provenance import DataProvenance


class CatalogueStatus(str, Enum):
    DATABASE_BACKED = "DATABASE_BACKED"
    STARTER_FALLBACK_ONLY = "STARTER_FALLBACK_ONLY"
    UNAVAILABLE = "UNAVAILABLE"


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
    train_number: str = Field(..., min_length=3, max_length=10, description="5-digit string train identifier preserving leading zeros, e.g. '12951', '02951'")
    train_name: str = Field(..., min_length=2, description="Train display name")
    train_type: str = Field(default="Express", description="Train category (Rajdhani, Superfast, Mail)")
    origin_station_code: str
    destination_station_code: str
    aliases: List[str] = Field(default_factory=list)
    operating_days: List[str] = Field(default_factory=list)
    operating_days_verified: bool = Field(default=True)
    classes: List[str] = Field(default_factory=list)
    total_distance_km: float = Field(default=0.0, ge=0.0)
    is_historical_archival: bool = Field(default=False)
    dataset_version: Optional[str] = Field(default=None)
    last_verified_utc: Optional[str] = Field(default=None)
    source_priority: int = Field(default=0)
    data_freshness: Optional[str] = Field(default=None)
    source: Optional[str] = Field(default=None)


class Train(TrainBase):
    provenance: DataProvenance

    @model_validator(mode="after")
    def _populate_provenance_summary(self) -> "Train":
        if not self.data_freshness:
            self.data_freshness = self.provenance.freshness.value
        if not self.source:
            self.source = self.provenance.provider_id
        if not self.last_verified_utc and self.provenance.source_timestamp_utc:
            self.last_verified_utc = self.provenance.source_timestamp_utc
        return self


class TrainRoute(BaseModel):
    train_number: str
    train_name: str
    origin_station_code: str
    destination_station_code: str
    halts: List[StationHalt]
    total_halts: int
    is_historical_archival: bool = Field(default=False)
    dataset_version: Optional[str] = Field(default=None)
    last_verified_utc: Optional[str] = Field(default=None)
    source_priority: int = Field(default=0)
    data_freshness: Optional[str] = Field(default=None)
    source: Optional[str] = Field(default=None)
    provenance: DataProvenance

    @model_validator(mode="after")
    def _populate_route_provenance(self) -> "TrainRoute":
        if not self.data_freshness:
            self.data_freshness = self.provenance.freshness.value
        if not self.source:
            self.source = self.provenance.provider_id
        if not self.last_verified_utc and self.provenance.source_timestamp_utc:
            self.last_verified_utc = self.provenance.source_timestamp_utc
        return self


class TrainSearchResponse(BaseModel):
    total: int
    query: str
    results: List[Train]
    total_matching: int = 0
    page: int = 1
    limit: int = 24
    total_pages: int = 1
    has_next: bool = False
    has_previous: bool = False
    catalogue_status: CatalogueStatus = CatalogueStatus.STARTER_FALLBACK_ONLY
    catalogue_trains_count: int = 0
    status_detail: Optional[str] = None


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
    total_matching: int = 0
    page: int = 1
    limit: int = 24
    total_pages: int = 1
    has_next: bool = False
    has_previous: bool = False
    catalogue_status: CatalogueStatus = CatalogueStatus.STARTER_FALLBACK_ONLY
    catalogue_trains_count: int = 0
    status_detail: Optional[str] = None
