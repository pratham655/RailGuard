from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field


class DataFreshness(str, Enum):
    VERIFIED_SCHEDULE = "VERIFIED_SCHEDULE"
    LIVE_TELEMETRY = "LIVE_TELEMETRY"
    CACHED_VERIFIED_DATA = "CACHED_VERIFIED_DATA"
    PHONE_GPS = "PHONE_GPS"
    AI_ESTIMATE = "AI_ESTIMATE"
    SANDBOX_MOCK = "SANDBOX_MOCK"
    UNAVAILABLE = "UNAVAILABLE"
    # Legacy backwards compatibility
    REALTIME = "REALTIME"
    FRESH = "FRESH"
    STALE = "STALE"
    HISTORICAL = "HISTORICAL"
    SANDBOX = "SANDBOX_MOCK"
    UNKNOWN = "UNKNOWN"


class EnvironmentClassification(str, Enum):
    PRODUCTION = "production"
    STAGING = "staging"
    SANDBOX = "sandbox"
    DEVELOPMENT = "development"


class DataProvenance(BaseModel):
    provider_id: str = Field(..., description="Unique slug of source provider (e.g. 'sandbox_provider')")
    retrieval_timestamp_utc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="UTC timestamp when data was fetched or generated",
    )
    source_timestamp_utc: str | None = Field(
        None, description="Original source update timestamp if provided by upstream railway feed"
    )
    freshness: DataFreshness = Field(default=DataFreshness.FRESH)
    is_stale: bool = Field(default=False)
    quality_score: float = Field(default=1.0, ge=0.0, le=1.0)
    environment: EnvironmentClassification = Field(default=EnvironmentClassification.SANDBOX)
