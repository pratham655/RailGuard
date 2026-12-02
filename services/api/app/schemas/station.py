from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.provenance import DataProvenance


class GeoLocation(BaseModel):
    type: str = "Point"
    coordinates: List[float] = Field(..., description="[longitude, latitude]")


class StationBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=10, description="Station code (e.g. NDLS, MMCT)")
    name: str = Field(..., min_length=1, description="Station full name")
    city: Optional[str] = Field(default=None, description="City or district if verified")
    state: Optional[str] = Field(default=None, description="State or province if verified")
    zone: Optional[str] = Field(default=None, description="Indian Railways zone code if known")
    address: Optional[str] = Field(default=None, description="Station address if known")
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    location: Optional[GeoLocation] = Field(default=None, description="GeoJSON Point for 2dsphere index when coords exist")
    platforms_count: Optional[int] = Field(default=None, ge=1)
    facilities: List[str] = Field(default_factory=list)
    coords_verified: bool = Field(default=True, description="True only when latitude/longitude exist from verified source")
    is_historical_archival: bool = Field(default=False)
    dataset_version: Optional[str] = Field(default=None)
    last_verified_utc: Optional[str] = Field(default=None)
    source_priority: int = Field(default=0)


class Station(StationBase):
    provenance: DataProvenance


class StationSearchResponse(BaseModel):
    total: int
    query: str
    results: List[Station]


class StationAmenityDetail(BaseModel):
    name: str
    location: str
    operating_hours: str


class StationAccessibilityInfo(BaseModel):
    wheelchair_ramps: Optional[bool] = None
    tactile_paths: Optional[bool] = None
    escalators_available: Optional[bool] = None
    divyangjan_support: str


class StationFacilitiesResponse(BaseModel):
    station_code: str
    station_name: str
    city: Optional[str] = None
    state: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    platforms_count: Optional[int] = None
    coords_verified: bool = True
    is_historical_archival: bool = False
    facilities: List[str] = Field(default_factory=list)
    facilities_verified: bool = False
    facilities_status: str = Field(
        default="UNAVAILABLE",
        description="AVAILABLE when verified station facility records exist; UNAVAILABLE when empty/unverified",
    )
    wheelchair_accessible: Optional[bool] = None
    medical_booth: Optional[bool] = None
    cloak_room: Optional[bool] = None
    food_plaza: Optional[bool] = None
    escalators_available: Optional[bool] = None
    lounge_available: Optional[bool] = None
    accessibility: StationAccessibilityInfo
    amenities: List[StationAmenityDetail] = Field(default_factory=list)
    coach_position_indicators: str
    coach_positioning_guide: str
    provenance: DataProvenance
