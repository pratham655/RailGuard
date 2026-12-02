from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.provenance import DataProvenance


class MediaAttribution(BaseModel):
    image_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    alt_text: str
    source_name: str
    license_name: Optional[str] = None
    attribution_text: Optional[str] = None
    source_page_url: Optional[str] = None
    is_verified_photo: bool = False


class AttractionItem(BaseModel):
    id: str
    title: str
    category: str = Field(..., description="landmark, heritage, museum, park, cultural, market, food")
    summary: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    straight_line_distance_km: Optional[float] = Field(
        None, description="Haversine distance in km computed from station coordinates"
    )
    estimated_travel_note: Optional[str] = Field(
        None, description="Verified travel note or null if routing API unavailable"
    )
    opening_hours: Optional[str] = Field(
        None, description="Verified opening hours only if returned by external provider"
    )
    entry_fee: Optional[str] = Field(
        None, description="Verified entry fee only if returned by external provider"
    )
    official_url: Optional[str] = None
    accessibility_info: Optional[str] = None
    image: Optional[MediaAttribution] = None
    source_label: str


class LocalExperienceItem(BaseModel):
    id: str
    title: str
    experience_type: str = Field(..., description="culinary, cultural, market, festival")
    description: str
    source_label: str
    official_url: Optional[str] = None
    image: Optional[MediaAttribution] = None


class ProviderCapabilities(BaseModel):
    wikimedia_open_knowledge: bool = True
    commercial_places_configured: bool = False
    open_trip_map_configured: bool = False
    external_fetch_status: str = "OPERATIONAL"  # OPERATIONAL | OFFLINE_OR_TIMEOUT | DISABLED
    missing_credentials_note: Optional[str] = None


class DestinationDiscoveryResponse(BaseModel):
    station_code: str
    station_name: str
    city: str
    state: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    platforms_count: Optional[int] = None
    overview_title: str
    overview_summary: Optional[str] = None
    hero_image: Optional[MediaAttribution] = None
    wiki_url: Optional[str] = None
    attractions: List[AttractionItem] = Field(default_factory=list)
    local_experiences: List[LocalExperienceItem] = Field(default_factory=list)
    gallery: List[MediaAttribution] = Field(default_factory=list)
    capabilities: ProviderCapabilities
    provenance: DataProvenance


class TrainCategoryMediaResponse(BaseModel):
    train_type: str
    title: str
    description: Optional[str] = None
    media: MediaAttribution
    provenance: DataProvenance
