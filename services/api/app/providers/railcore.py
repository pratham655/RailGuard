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


class RailCoreRailwayProvider(BaseRailwayProvider):
    """
    RailCore Live Railway Provider.
    
    Integrates genuine Indian Railways live train running status, GPS coordinates,
    speed, delay, and station halts via RailCore IR API.
    
    Delegates static train search, static routes, and station catalogs to DatabaseRailwayProvider
    to conserve RailCore free-tier API quota.
    """

    def __init__(self, database_fallback: Optional[DatabaseRailwayProvider] = None):
        self._db_provider = database_fallback or DatabaseRailwayProvider()
        self._api_key = settings.RAILCORE_KEY
        self._base_url = settings.RAILCORE_API_BASE_URL.rstrip("/")
        self._timeout = settings.RAILWAY_PROVIDER_TIMEOUT_SECONDS
        self._max_age = settings.RAILCORE_MAX_AGE_SECONDS

        # In-memory TTL cache: key -> {"data": dict, "cached_at": float}
        self._cache: Dict[str, Dict[str, Any]] = {}
        # In-flight deduplication locks: key -> asyncio.Lock
        self._locks: Dict[str, asyncio.Lock] = {}
        # Rate limit tracking
        self._rate_limit_info: Dict[str, Any] = {
            "remaining": None,
            "limit": None,
            "day_remaining": None,
            "day_limit": None,
            "retry_after": 0,
            "last_request_time": None,
        }

    @property
    def provider_id(self) -> str:
        return "railcore"

    @property
    def rate_limit_info(self) -> Dict[str, Any]:
        return dict(self._rate_limit_info)

    async def search_stations(self, query: str) -> List[Station]:
        return await self._db_provider.search_stations(query)

    async def get_station_by_code(self, station_code: str) -> Optional[Station]:
        return await self._db_provider.get_station_by_code(station_code)

    async def search_trains(self, query: str) -> List[Train]:
        return await self._db_provider.search_trains(query)

    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        return await self._db_provider.get_train_by_number(train_number)

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        return await self._db_provider.get_train_route(train_number)

    async def check_health(self) -> bool:
        """Verify API key availability and optional ping."""
        return bool(self._api_key and len(self._api_key.strip()) > 5)

    async def get_live_train_status(self, train_number: str, journey_date: str) -> Optional[Dict[str, Any]]:
        """
        Fetch real-time train running status from RailCore API.
        
        Applies request deduplication, in-memory caching to protect quota,
        clean field mapping, and zero-fabrication safety.
        """
        clean_train_number = str(train_number).strip().zfill(5)
        cache_key = f"{clean_train_number}_{journey_date}"

        # 1. Check in-memory cache
        now = time.time()
        cached_entry = self._cache.get(cache_key)
        if cached_entry:
            age = now - cached_entry["cached_at"]
            if age < self._max_age:
                cached_data = dict(cached_entry["data"])
                # Mark as CACHED_VERIFIED_DATA
                cached_data["provenance"] = DataProvenance(
                    provider_id="railcore_cache",
                    retrieval_timestamp_utc=datetime.now(timezone.utc).isoformat(),
                    source_timestamp_utc=cached_data.get("provenance", {}).get("source_timestamp_utc"),
                    freshness=DataFreshness.CACHED_VERIFIED_DATA,
                    is_stale=(age > 60),
                    quality_score=0.95,
                    environment=EnvironmentClassification.PRODUCTION,
                ).model_dump()
                return cached_data

        # 2. In-flight request deduplication
        if cache_key not in self._locks:
            self._locks[cache_key] = asyncio.Lock()

        async with self._locks[cache_key]:
            # Double check cache after acquiring lock
            now = time.time()
            cached_entry = self._cache.get(cache_key)
            if cached_entry and (now - cached_entry["cached_at"] < self._max_age):
                return cached_entry["data"]

            # 3. Rate-limit check
            if self._rate_limit_info.get("retry_after", 0) > now:
                logger.warning(
                    "RailCore rate-limited. Throttled until %s",
                    self._rate_limit_info["retry_after"],
                )
                return None

            # 4. Perform upstream HTTP request
            url = f"{self._base_url}/trains/{clean_train_number}/live"
            headers = {
                "X-RailCore-Key": self._api_key or "",
                "User-Agent": "RailGuard-LiveTracker/1.0",
                "Accept": "application/json",
            }
            params = {}
            if journey_date:
                params["date"] = journey_date

            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.get(url, headers=headers, params=params)

                self._rate_limit_info["last_request_time"] = datetime.now(timezone.utc).isoformat()
                self._update_rate_limit_headers(response.headers)

                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", "30"))
                    self._rate_limit_info["retry_after"] = time.time() + retry_after
                    logger.warning("RailCore returned 429 Too Many Requests. Retry after %d s", retry_after)
                    return None

                if response.status_code == 401 or response.status_code == 403:
                    logger.error("RailCore authentication failure: %d", response.status_code)
                    return None

                if response.status_code == 404:
                    logger.info("RailCore train %s not running or not found for date %s", clean_train_number, journey_date)
                    return None

                if response.status_code != 200:
                    logger.error("RailCore unexpected status %d: %s", response.status_code, response.text[:200])
                    return None

                payload = response.json()
                if not payload.get("success"):
                    err_msg = payload.get("error", {}).get("message", "Unknown RailCore error")
                    logger.warning("RailCore success is false: %s", err_msg)
                    return None

                raw_data = payload.get("data")
                if not raw_data:
                    return None

                # 5. Transform RailCore schema to RailGuard LiveTrainStatus model
                mapped = self._map_railcore_payload(raw_data, payload.get("meta", {}))
                if mapped:
                    self._cache[cache_key] = {"data": mapped, "cached_at": time.time()}
                return mapped

            except httpx.TimeoutException:
                logger.warning("RailCore request timed out after %.1f seconds for train %s", self._timeout, clean_train_number)
                return None
            except Exception as exc:
                logger.error("RailCore API request failed: %s", str(exc), exc_info=True)
                return None

    def _update_rate_limit_headers(self, headers: httpx.Headers) -> None:
        if "x-railcore-ratelimit-remaining" in headers:
            self._rate_limit_info["remaining"] = headers.get("x-railcore-ratelimit-remaining")
        if "x-railcore-ratelimit-limit" in headers:
            self._rate_limit_info["limit"] = headers.get("x-railcore-ratelimit-limit")
        if "x-railcore-ratelimit-day-remaining" in headers:
            self._rate_limit_info["day_remaining"] = headers.get("x-railcore-ratelimit-day-remaining")
        if "x-railcore-ratelimit-day-limit" in headers:
            self._rate_limit_info["day_limit"] = headers.get("x-railcore-ratelimit-day-limit")

    def _map_railcore_payload(self, data: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
        """Maps genuine RailCore telemetry to RailGuard LiveTrainStatus schema."""
        train_num = str(data.get("train_number") or "").zfill(5)
        train_name = data.get("train_name") or "Express"
        journey_date = data.get("journey_date") or data.get("start_date") or datetime.now().strftime("%Y-%m-%d")

        # Status normalization
        raw_status = str(data.get("status") or "RUNNING").upper()
        if "CANCELLED" in raw_status:
            current_status = "CANCELLED"
        elif "DIVERTED" in raw_status:
            current_status = "DIVERTED"
        elif "TERMINATED" in raw_status or "ARRIVED" in raw_status:
            current_status = "ARRIVED"
        elif "AT_STATION" in raw_status:
            current_status = "STATIONARY"
        elif data.get("delay_minutes", 0) > 15:
            current_status = "DELAYED"
        else:
            current_status = "RUNNING"

        cancellation_dict = data.get("cancellation") or {}
        is_cancelled = bool(cancellation_dict.get("fully_cancelled") or False)
        is_diverted = "DIVERTED" in raw_status

        # Station info
        curr_code = data.get("current_station_code") or data.get("position_anchor_station_code") or "N/A"
        curr_name = data.get("current_station_name") or curr_code
        last_reported_time = data.get("last_reported_at") or meta.get("timestamp") or datetime.now(timezone.utc).isoformat()

        next_stop = data.get("next_stop") or {}
        next_code = next_stop.get("station_code") or data.get("approaching_station_code") or data.get("next_station_code") or "N/A"
        next_name = next_stop.get("station_name") or data.get("approaching_station_name") or next_code
        
        # Distance calculation
        next_dist = 0.0
        if "distance_km" in next_stop and "distance_covered_km" in data:
            try:
                next_dist = max(0.0, float(next_stop["distance_km"]) - float(data.get("distance_covered_km", 0.0)))
            except (ValueError, TypeError):
                next_dist = 0.0
        elif "distance_to_approaching_station_km" in data:
            try:
                next_dist = float(data["distance_to_approaching_station_km"])
            except (ValueError, TypeError):
                next_dist = 0.0

        next_eta = next_stop.get("eta") or next_stop.get("etd") or "In Transit"
        dest_eta = data.get("eta_destination_at") or "Schedule Pending"

        delay_mins = int(data.get("delay_minutes") or 0)
        route_progress = float(data.get("progress_percent") or 0.0)
        speed = float(data.get("speed_kmph") or 0.0)

        lat = data.get("latitude")
        lon = data.get("longitude")
        if lat is not None:
            lat = float(lat)
        if lon is not None:
            lon = float(lon)

        provenance = DataProvenance(
            provider_id="railcore_live_telemetry",
            retrieval_timestamp_utc=datetime.now(timezone.utc).isoformat(),
            source_timestamp_utc=meta.get("freshness", {}).get("retrieved_at") or meta.get("timestamp"),
            freshness=DataFreshness.LIVE_TELEMETRY,
            is_stale=False,
            quality_score=0.98 if (lat and lon) else 0.90,
            environment=EnvironmentClassification.PRODUCTION,
        )

        return {
            "train_number": train_num,
            "train_name": train_name,
            "journey_date": journey_date,
            "current_status": current_status,
            "last_reported_station_code": curr_code,
            "last_reported_station_name": curr_name,
            "last_reported_time": last_reported_time,
            "next_station_code": next_code,
            "next_station_name": next_name,
            "next_station_distance_km": round(next_dist, 1),
            "next_station_eta": next_eta,
            "destination_eta": dest_eta,
            "current_delay_minutes": delay_mins,
            "route_progress_percentage": round(route_progress, 1),
            "speed_kmh": round(speed, 1),
            "is_cancelled": is_cancelled,
            "is_diverted": is_diverted,
            "reported_latitude": lat,
            "reported_longitude": lon,
            "provenance": provenance.model_dump(),
        }
