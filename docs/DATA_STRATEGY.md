# RailGuard Railway Data Strategy & Provider Architecture

## 1. Principles of Railway Data Integrity

Railway operational data directly influences passenger actions, safety, and schedules. Misrepresenting inaccurate or invented train locations can cause missed trains or stranded passengers. RailGuard establishes four non-negotiable principles:

1. **Zero Hallucination Guarantee**: Neither the backend nor the AI assistant will ever invent, synthesize, or estimate real-time train positions without citing a verified data source.
2. **Explicit Provenance on Every Payload**: Every API response transmitting train schedules, delays, or coordinates contains full metadata regarding its origin, acquisition time, freshness status, and environment.
3. **No Silently Substituted Mocks in Production**: Mock data adapters are strictly isolated to `development`, `testing`, and explicitly labelled `sandbox` environments. If production feeds are disrupted, the system explicitly reports an `UNAVAILABLE` or `STALE` status rather than faking live trains.
4. **Decoupled Provider Adapters**: All external data access is abstracted behind uniform interfaces to enable multi-provider failover without modifying business logic.

---

## 2. Ingestion Priority Hierarchy

When responding to live tracking or schedule queries, the backend executes the following strict resolution pipeline:

```text
┌────────────────────────────────────────────────────────┐
│  Tier 1: Fresh Official / Authorized Primary Provider  │  (Latency < 2.5s, Age < 120s)
└───────────────────────────┬────────────────────────────┘
                            │ (Failure / Circuit Open)
                            ▼
┌────────────────────────────────────────────────────────┐
│  Tier 2: Secondary Authorized Railway Data Provider    │  (Fallback feed)
└───────────────────────────┬────────────────────────────┘
                            │ (Failure / Unavailable)
                            ▼
┌────────────────────────────────────────────────────────┐
│  Tier 3: Cached Real Data (Explicitly Stale)           │  (Marked is_stale: true, age shown)
└───────────────────────────┬────────────────────────────┘
                            │ (Cache Expired / Empty)
                            ▼
┌────────────────────────────────────────────────────────┐
│  Tier 4: Graceful Unavailable State                    │  (Clear error code, retry window)
└────────────────────────────────────────────────────────┘
```

> **Note on Sandbox/Mock Feeds**: Only active when `ENVIRONMENT=development` or `USE_MOCK_RAILWAY_PROVIDER=true`. Responses will carry `environment: "sandbox"` and `provider_id: "mock_provider"`.

---

## 3. Data Provenance Schema

All railway domain models extend the standard `DataProvenance` schema:

```python
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field

class DataFreshness(str, Enum):
    REALTIME = "REALTIME"      # Age <= 60 seconds
    FRESH = "FRESH"            # Age <= 180 seconds
    STALE = "STALE"            # Age > 180 seconds, valid cached record
    HISTORICAL = "HISTORICAL"  # Static schedule / timetable data
    UNKNOWN = "UNKNOWN"

class EnvironmentClassification(str, Enum):
    PRODUCTION = "production"
    STAGING = "staging"
    SANDBOX = "sandbox"

class DataProvenance(BaseModel):
    provider_id: str = Field(..., description="Unique slug of source provider (e.g. 'ir_official_api')")
    retrieval_timestamp_utc: datetime = Field(..., description="UTC timestamp when RailGuard fetched data")
    source_timestamp_utc: datetime | None = Field(None, description="Original timestamp reported by upstream railway feed")
    freshness: DataFreshness = Field(..., description="Calculated freshness classification")
    is_stale: boolean = Field(..., description="True if data age exceeds permissible live threshold")
    quality_score: float = Field(..., ge=0.0, le=1.0, description="Confidence metric based on jitter and completeness")
    environment: EnvironmentClassification = Field(..., description="Environment indicator")
```

---

## 4. Provider Adapter Architecture

All providers implement the `BaseRailwayProvider` abstract interface:

```python
from abc import ABC, abstractmethod
from typing import List, Optional
from app.schemas.railway import Train, TrainSchedule, LiveTrainStatus

class BaseRailwayProvider(ABC):
    @property
    @abstractmethod
    def provider_id(self) -> str:
        """Unique identifier for telemetry and logging."""
        pass

    @abstractmethod
    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        """Fetch static train metadata and route information."""
        pass

    @abstractmethod
    async def get_live_train_status(self, train_number: str, journey_date: str) -> Optional[LiveTrainStatus]:
        """Fetch current live running status, delay minutes, and station updates."""
        pass

    @abstractmethod
    async def get_station_schedule(self, station_code: str) -> List[TrainSchedule]:
        """Fetch arrivals and departures for a station."""
        pass

    @abstractmethod
    async def check_health(self) -> bool:
        """Perform proactive heartbeat check against upstream API."""
        pass
```

### Circuit Breaker Configuration
- **Failure Threshold**: 3 consecutive HTTP 5xx errors or network timeouts (> 3000ms).
- **Open State Duration**: 60 seconds before testing recovery (`HALF_OPEN` state).
- **Fallback Action**: Immediately route subsequent requests to `SecondaryRailwayProvider` without blocking worker threads.

---

## 5. Caching & Invalidation Strategy (Redis + MongoDB)

| Data Category | Storage | TTL | Invalidation Trigger |
| :--- | :--- | :--- | :--- |
| **Static Station Directory** | MongoDB / Redis | 7 Days | Manual admin sync or weekly background refresh |
| **Train Schedules & Routes** | MongoDB / Redis | 24 Hours | Nightly schedule sync job |
| **Live Train Running Status** | Redis Cache | 45 Seconds | Cache-aside on polling; invalidated on fresh provider push |
| **Passenger Active Journey** | MongoDB & Local Room | Journey Duration | Cleared on journey completion + 24 hours |
| **Station Geofence Polygons** | Redis (GEO / Hash) | 30 Days | Admin update |

---

## 6. Railway GPS vs. Passenger GPS Separation

RailGuard enforces a strict conceptual and visual boundary between:
1. **Train Operational Position**: Reported by the railway dispatch system or train telemetry. May be delayed by 2–5 minutes.
2. **Passenger Phone Position**: Derived from the device's high-accuracy GNSS hardware.

**UX Guardrail**: The interactive map uses distinct icons and labels:
- Blue pulsing circle: *"Your Phone Location (High Accuracy GPS)"*
- Solid train locomotive icon: *"Train Operational Status (Reported by Railway at 14:32 UTC)"*
- When the two diverge significantly (e.g., passenger disembarked while train continues), the system prompts: *"Are you still on board train 12951?"*
