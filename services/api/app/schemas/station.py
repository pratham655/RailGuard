from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.provenance import DataProvenance


class GeoLocation(BaseModel):
    type: str = "Point"
    coordinates: List[float] = Field(..., description="[longitude, latitude]")


class StationBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=10, description="Station code (e.g. NDLS, MMCT)")
    name: str = Field(..., min_length=2, description="Station full name")
    city: str = Field(..., description="City or district")
    state: str = Field(..., description="State or province")
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    platforms_count: int = Field(default=1, ge=1)
    facilities: List[str] = Field(default_factory=list)


class Station(StationBase):
    provenance: DataProvenance


class StationSearchResponse(BaseModel):
    total: int
    query: str
    results: List[Station]
