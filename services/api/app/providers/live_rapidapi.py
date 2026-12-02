import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import settings
from app.providers.base import BaseRailwayProvider
from app.providers.database_provider import DatabaseRailwayProvider
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import Station
from app.schemas.train import Train, TrainRoute

logger = logging.getLogger(__name__)


class LiveRapidAPIRailwayProvider(BaseRailwayProvider):
    """Production provider integrating authorized live Indian Railways running telemetry.

    Features:
    - HTTP Bearer / RapidAPI header authentication.
    - Configurable timeout and automatic retries.
    - In-memory TTL cache to protect upstream quota and prevent redundant requests.
    - Strict zero-fabrication: Never invents random delays or fake locations when offline.
    """

    def __init__(self):
        self._db_provider = DatabaseRailwayProvider()
        self._cache: Dict[str, Dict[str, Any]] = {}

    @property
    def provider_id(self) -> str:
        return "authorized_live_rapidapi_irctc"

    async def search_stations(self, query: str) -> List[Station]:
        return await self._db_provider.search_stations(query)

    async def get_station_by_code(self, station_code: str) -> Optional[Station]:
        return await self._db_provider.get_station_by_code(station_code)

    async def search_trains(self, query: str) -> List[Train]:
        return await self._db_provider.search_trains(query)

    async def search_trains_paginated(self, query: str, page: int = 1, limit: int = 24):
        return await self._db_provider.search_trains_paginated(query, page=page, limit=limit)

    async def discover_trains_paginated(self, **kwargs):
        return await self._db_provider.discover_trains_paginated(**kwargs)

    async def get_catalogue_status(self) -> Dict[str, Any]:
        return await self._db_provider.get_catalogue_status()

    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        return await self._db_provider.get_train_by_number(train_number)

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        return await self._db_provider.get_train_route(train_number)

    async def get_live_train_status(self, train_number: str, journey_date: str) -> Optional[Dict[str, Any]]:
        cache_key = f"{train_number}_{journey_date}"
        now = time.time()

        # Check Cache
        if cache_key in self._cache:
            entry = self._cache[cache_key]
            if now - entry["cached_at"] < settings.RAILWAY_CACHE_TTL_SECONDS:
                logger.debug("Returning cached live telemetry for train %s", train_number)
                cached_data = dict(entry["data"])
                cached_data["provenance"]["freshness"] = DataFreshness.CACHED_VERIFIED_DATA
                cached_data["provenance"]["is_stale"] = False
                return cached_data

        # If credentials are not configured, fail safely with None (never fake)
        if not settings.PRIMARY_RAILWAY_API_KEY:
            logger.info(
                "PRIMARY_RAILWAY_API_KEY is not configured in environment. Live telemetry is unavailable."
            )
            return None

        # Build authorized gateway request
        headers = {
            "x-rapidapi-key": settings.PRIMARY_RAILWAY_API_KEY,
            "x-rapidapi-host": settings.PRIMARY_RAILWAY_API_HOST or "irctc1.p.rapidapi.com",
        }
        api_url = f"{settings.PRIMARY_RAILWAY_API_URL or 'https://irctc1.p.rapidapi.com/api/v1'}/getLiveTrainStatus"
        params = {"trainNo": train_number.strip(), "date": journey_date}

        # Resilient HTTP Client with retry policy
        for attempt in range(1, settings.RAILWAY_PROVIDER_MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(timeout=settings.RAILWAY_PROVIDER_TIMEOUT_SECONDS) as client:
                    response = await client.get(api_url, headers=headers, params=params)
                    if response.status_code == 200:
                        raw = response.json()
                        data = raw.get("data", {})
                        if not data:
                            return None

                        parsed_payload = {
                            "train_number": str(data.get("train_number", train_number)),
                            "train_name": str(data.get("train_name", "")),
                            "journey_date": journey_date,
                            "current_status": str(data.get("status_as_of", "RUNNING")),
                            "last_reported_station_code": str(data.get("current_station_code", "")),
                            "last_reported_station_name": str(data.get("current_station_name", "")),
                            "last_reported_time": str(data.get("current_location_info", {}).get("readable_time", "")),
                            "next_station_code": str(data.get("upcoming_stations", [{}])[0].get("station_code", "")),
                            "next_station_name": str(data.get("upcoming_stations", [{}])[0].get("station_name", "")),
                            "next_station_distance_km": float(data.get("upcoming_stations", [{}])[0].get("distance_from_current_station_km", 0.0)),
                            "next_station_eta": str(data.get("upcoming_stations", [{}])[0].get("eta", "")),
                            "destination_eta": str(data.get("destination_eta", "")),
                            "current_delay_minutes": int(data.get("delay", 0)),
                            "route_progress_percentage": float(data.get("progress_percentage", 0.0)),
                            "speed_kmh": float(data.get("speed", 0.0)),
                            "is_cancelled": bool(data.get("is_cancelled", False)),
                            "is_diverted": bool(data.get("is_diverted", False)),
                            "reported_latitude": data.get("current_location_info", {}).get("latitude"),
                            "reported_longitude": data.get("current_location_info", {}).get("longitude"),
                            "provenance": DataProvenance(
                                provider_id=self.provider_id,
                                freshness=DataFreshness.LIVE_TELEMETRY,
                                is_stale=False,
                                quality_score=1.0,
                                environment=EnvironmentClassification.PRODUCTION,
                            ).model_dump(),
                        }

                        # Save to Cache
                        self._cache[cache_key] = {"cached_at": now, "data": parsed_payload}
                        return parsed_payload
                    elif response.status_code in (401, 403):
                        logger.error("Railway provider API key invalid or unauthorized (HTTP %s)", response.status_code)
                        return None
                    else:
                        logger.warning("Railway provider returned HTTP %s on attempt %d", response.status_code, attempt)
            except Exception as exc:
                logger.warning("Attempt %d failed calling live railway provider: %s", attempt, exc)
                if attempt < settings.RAILWAY_PROVIDER_MAX_RETRIES:
                    await asyncio.sleep(0.5 * attempt)

        # All retries failed
        logger.error("Exhausted retries querying live railway feed for train %s", train_number)
        return None

    async def check_health(self) -> bool:
        if not settings.PRIMARY_RAILWAY_API_KEY:
            return False
        return True
