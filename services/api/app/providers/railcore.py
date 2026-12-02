import asyncio
import copy
import logging
import random
import time
import weakref
from collections import OrderedDict, deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional, Tuple
import httpx

from app.core.config import settings
from app.providers.base import BaseRailwayProvider
from app.providers.database_provider import DatabaseRailwayProvider
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import Station
from app.schemas.train import Train, TrainRoute
from app.utils.train_normalization import normalize_train_number

logger = logging.getLogger(__name__)

# Bounded cache & grace settings to conserve free RailCore quota without leaking memory
RAILCORE_CACHE_MAX_ENTRIES = 500
RAILCORE_STALE_GRACE_SECONDS = 1800  # 30 minutes
RAILCORE_NEGATIVE_CACHE_TTL_SECONDS = 720  # 12 minutes (within 10-15 min band)
RAILCORE_CONNECT_TIMEOUT_SECONDS = 5.0


def _to_int_or_none(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _to_float_or_none(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _extract_diversion_details(data: Dict[str, Any], next_stop: Dict[str, Any]) -> Optional[str]:
    div = data.get("diversion")
    if isinstance(div, str) and div.strip():
        return div.strip()
    if isinstance(div, dict):
        for key in ("message", "reason", "details", "summary", "status"):
            v = div.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip()
        if div.get("is_diverted") or div.get("diverted"):
            return "Train diverted from normal route."
    if next_stop.get("is_diverted"):
        return f"Diverted near {next_stop.get('station_name') or next_stop.get('station_code') or 'upcoming section'}."
    return None


class RailCoreRailwayProvider(BaseRailwayProvider):
    """
    RailCore Live Railway Provider.

    Integrates genuine Indian Railways live train running status, GPS coordinates,
    speed, delay, disruption status, and station halts via RailCore IR API.

    Delegates static train search, static routes, and station catalogs to DatabaseRailwayProvider
    to conserve RailCore free-tier API quota.
    """

    def __init__(self, database_fallback: Optional[DatabaseRailwayProvider] = None):
        self._db_provider = database_fallback or DatabaseRailwayProvider()
        self._api_key = settings.RAILCORE_KEY
        self._base_url = settings.RAILCORE_API_BASE_URL.rstrip("/")
        self._timeout = settings.RAILWAY_PROVIDER_TIMEOUT_SECONDS
        self._max_age = settings.RAILCORE_MAX_AGE_SECONDS

        # Bounded LRU TTL cache: key -> {"data": dict, "cached_at": float, "source_timestamp_utc": str | None}
        self._cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        # Bounded negative cache for 400/404 responses (never caches 401/403 auth failures)
        self._negative_cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        # In-flight deduplication locks (weakly referenced so uncached failure keys never leak)
        self._locks: weakref.WeakValueDictionary[str, asyncio.Lock] = weakref.WeakValueDictionary()
        self._recent_errors: Deque[Dict[str, Any]] = deque(maxlen=10)
        self._consecutive_failures: int = 0
        self._auth_failed: bool = False
        self._rate_limit_info: Dict[str, Any] = {
            "remaining": None,
            "limit": None,
            "reset_epoch": None,
            "day_remaining": None,
            "day_limit": None,
            "day_reset_epoch": None,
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

    def _get_httpx_timeout(self) -> httpx.Timeout:
        # Read timeout clamped to 12-15s while connect timeout stays 5s
        configured = _to_float_or_none(self._timeout) or 15.0
        read_timeout = min(15.0, max(12.0, configured))
        return httpx.Timeout(
            connect=RAILCORE_CONNECT_TIMEOUT_SECONDS,
            read=read_timeout,
            write=5.0,
            pool=5.0,
        )

    def _record_error(self, reason: str, message: str, status_code: Optional[int] = None) -> None:
        self._recent_errors.append(
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "reason": reason,
                "status_code": status_code,
                "message": message[:160],
            }
        )

    def _get_block_reason_and_retry(self, now: float) -> Tuple[Optional[str], Optional[int], str]:
        """Check cooldowns and daily quota exhaustion without consuming upstream quota."""
        retry_until = float(self._rate_limit_info.get("retry_after") or 0)
        if retry_until > now:
            secs = max(1, int(retry_until - now))
            return "RATE_LIMITED", secs, f"Upstream RailCore rate limit active. Retry in {secs}s."

        day_rem = _to_int_or_none(self._rate_limit_info.get("day_remaining"))
        day_reset = _to_int_or_none(self._rate_limit_info.get("day_reset_epoch"))
        if day_rem is not None and day_rem <= 0:
            if day_reset is None or now < day_reset:
                secs = max(1, int(day_reset - now)) if day_reset is not None else None
                return (
                    "QUOTA_EXHAUSTED",
                    secs,
                    "Daily free-tier RailCore quota reached. Waiting for daily quota reset.",
                )
            # Reset window elapsed — allow requests to resume
            self._rate_limit_info["day_remaining"] = None

        return None, None, ""

    def get_health_details(self) -> Dict[str, Any]:
        """Report provider health, quota, cooldown, cache stats, and recent errors without consuming API quota."""
        now = time.time()
        key_configured = bool(self._api_key and len(self._api_key.strip()) > 5)
        block_reason, retry_secs, _ = self._get_block_reason_and_retry(now)

        if not key_configured or self._auth_failed:
            health_status = "unavailable"
        elif block_reason in ("RATE_LIMITED", "QUOTA_EXHAUSTED"):
            health_status = "throttled"
        elif self._consecutive_failures > 0:
            health_status = "degraded"
        else:
            health_status = "healthy"

        return {
            "provider_id": self.provider_id,
            "configured_provider": settings.RAILWAY_DATA_PROVIDER,
            "credentials_configured": key_configured,
            "status": health_status,
            "healthy": health_status in ("healthy", "degraded", "throttled") and key_configured and not self._auth_failed,
            "rate_limit": self.rate_limit_info,
            "cooldown_active": block_reason == "RATE_LIMITED",
            "retry_after_seconds": retry_secs,
            "daily_quota_remaining": _to_int_or_none(self._rate_limit_info.get("day_remaining")),
            "daily_quota_limit": _to_int_or_none(self._rate_limit_info.get("day_limit")),
            "daily_quota_reset_epoch": _to_int_or_none(self._rate_limit_info.get("day_reset_epoch")),
            "cache_size": len(self._cache),
            "negative_cache_size": len(self._negative_cache),
            "consecutive_failures": self._consecutive_failures,
            "recent_errors": list(self._recent_errors)[-5:],
        }

    async def check_health(self) -> bool:
        """Check provider credential & auth health without consuming RailCore quota."""
        details = self.get_health_details()
        return bool(details["credentials_configured"] and details["status"] != "unavailable")

    def _put_lru(self, cache: OrderedDict, key: str, value: Dict[str, Any]) -> None:
        if key in cache:
            cache.move_to_end(key)
        cache[key] = value
        while len(cache) > RAILCORE_CACHE_MAX_ENTRIES:
            evicted_key, _ = cache.popitem(last=False)
            self._locks.pop(evicted_key, None)

    @staticmethod
    def _build_cached_payload(
        cached_entry: Dict[str, Any],
        *,
        is_stale: bool,
        unavailable_reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Build a CACHED_VERIFIED_DATA copy preserving the original successful source timestamp."""
        cached_data = copy.deepcopy(cached_entry["data"])
        orig_prov = cached_data.get("provenance") or {}
        source_ts = cached_entry.get("source_timestamp_utc") or orig_prov.get("source_timestamp_utc") or orig_prov.get("retrieval_timestamp_utc")
        cached_data["is_stale"] = is_stale
        cached_data["unavailable_reason"] = unavailable_reason
        cached_data["provenance"] = DataProvenance(
            provider_id="railcore_cache",
            retrieval_timestamp_utc=orig_prov.get("retrieval_timestamp_utc") or datetime.now(timezone.utc).isoformat(),
            source_timestamp_utc=source_ts,
            freshness=DataFreshness.CACHED_VERIFIED_DATA,
            is_stale=is_stale,
            quality_score=0.75 if is_stale else 0.95,
            environment=EnvironmentClassification.PRODUCTION,
        ).model_dump()
        return cached_data

    async def get_live_train_status(self, train_number: str, journey_date: str) -> Optional[Dict[str, Any]]:
        """Backward-compatible wrapper returning mapped status or None when unavailable."""
        data, _ = await self.get_live_train_status_result(train_number, journey_date)
        return data

    async def get_live_train_status_result(
        self, train_number: str, journey_date: str
    ) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
        """
        Fetch real-time train running status from RailCore API with structured failure diagnostics.

        Returns `(status_dict_or_none, metadata_dict)` without fabricating coordinates, speeds, ETAs, or delays.
        """
        clean_train_number = normalize_train_number(train_number)
        if not clean_train_number:
            raw_clean = str(train_number or "").strip()
            msg = f"Invalid train number '{raw_clean}'. Expected a valid numeric train number."
            return None, {
                "reason": "INVALID_TRAIN_NUMBER",
                "message": msg,
                "http_status": 400,
                "retry_after_seconds": None,
            }

        if not self._api_key or len(self._api_key.strip()) <= 5:
            msg = "RailCore API key is not configured."
            return None, {
                "reason": "UNAVAILABLE",
                "message": msg,
                "http_status": 503,
                "retry_after_seconds": None,
            }

        cache_key = f"{clean_train_number}_{journey_date}"
        now = time.time()

        # 1. Negative-cache check (permanent-for-date 400/404 responses, never auth errors)
        neg_entry = self._negative_cache.get(cache_key)
        if neg_entry:
            if (now - neg_entry["cached_at"]) < RAILCORE_NEGATIVE_CACHE_TTL_SECONDS:
                self._negative_cache.move_to_end(cache_key)
                return None, {
                    "reason": neg_entry["reason"],
                    "message": neg_entry["message"],
                    "http_status": neg_entry["http_status"],
                    "retry_after_seconds": None,
                    "negative_cached": True,
                }
            self._negative_cache.pop(cache_key, None)

        # 2. Fresh cache check (must stay strictly < _max_age)
        cached_entry = self._cache.get(cache_key)
        if cached_entry and (now - cached_entry["cached_at"]) < self._max_age:
            self._cache.move_to_end(cache_key)
            return self._build_cached_payload(cached_entry, is_stale=False), {"reason": "CACHE_HIT"}

        # 3. In-flight request deduplication lock (keep strong ref for the duration of async with)
        lock = self._locks.get(cache_key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[cache_key] = lock

        async with lock:
            now = time.time()

            # Check negative cache again under lock
            neg_entry = self._negative_cache.get(cache_key)
            if neg_entry and (now - neg_entry["cached_at"]) < RAILCORE_NEGATIVE_CACHE_TTL_SECONDS:
                self._negative_cache.move_to_end(cache_key)
                return None, {
                    "reason": neg_entry["reason"],
                    "message": neg_entry["message"],
                    "http_status": neg_entry["http_status"],
                    "retry_after_seconds": None,
                    "negative_cached": True,
                }

            # Double-check fresh cache under lock (correctly marked CACHED_VERIFIED_DATA)
            cached_entry = self._cache.get(cache_key)
            if cached_entry and (now - cached_entry["cached_at"]) < self._max_age:
                self._cache.move_to_end(cache_key)
                return self._build_cached_payload(cached_entry, is_stale=False), {"reason": "CACHE_HIT"}

            # Identify stale candidate (eligible only up to 30 minutes when upstream fails or throttles)
            stale_entry: Optional[Dict[str, Any]] = None
            if cached_entry:
                age = now - cached_entry["cached_at"]
                if age <= RAILCORE_STALE_GRACE_SECONDS:
                    stale_entry = cached_entry
                else:
                    self._cache.pop(cache_key, None)

            # 4. Rate-limit & daily-quota guard
            block_reason, retry_secs, block_msg = self._get_block_reason_and_retry(now)
            if block_reason:
                logger.warning("RailCore request blocked (%s) for train %s", block_reason, clean_train_number)
                if stale_entry:
                    return (
                        self._build_cached_payload(stale_entry, is_stale=True, unavailable_reason=block_reason),
                        {"reason": block_reason, "message": block_msg, "retry_after_seconds": retry_secs, "stale_served": True},
                    )
                return None, {
                    "reason": block_reason,
                    "message": block_msg,
                    "http_status": 429,
                    "retry_after_seconds": retry_secs,
                }

            # 5. Upstream HTTP request (max 1 retry for transient timeouts/connect errors/502/503/504)
            url = f"{self._base_url}/trains/{clean_train_number}/live"
            headers = {
                "X-RailCore-Key": self._api_key or "",
                "User-Agent": "RailGuard-LiveTracker/1.0",
                "Accept": "application/json",
            }
            params = {"date": journey_date} if journey_date else {}

            last_meta: Dict[str, Any] = {
                "reason": "NETWORK_ERROR",
                "message": "Unable to reach live railway telemetry provider.",
                "http_status": 503,
                "retry_after_seconds": None,
            }

            for attempt in range(2):
                try:
                    async with httpx.AsyncClient(timeout=self._get_httpx_timeout()) as client:
                        response = await client.get(url, headers=headers, params=params)

                    self._rate_limit_info["last_request_time"] = datetime.now(timezone.utc).isoformat()
                    self._update_rate_limit_headers(response.headers)

                    if response.status_code == 429:
                        retry_after = _to_int_or_none(response.headers.get("Retry-After")) or 30
                        self._rate_limit_info["retry_after"] = time.time() + retry_after
                        self._consecutive_failures += 1
                        msg = f"RailCore rate limit reached. Retry after {retry_after}s."
                        self._record_error("RATE_LIMITED", msg, 429)
                        logger.warning(msg)
                        if stale_entry:
                            return (
                                self._build_cached_payload(stale_entry, is_stale=True, unavailable_reason="RATE_LIMITED"),
                                {"reason": "RATE_LIMITED", "message": msg, "retry_after_seconds": retry_after, "stale_served": True},
                            )
                        return None, {
                            "reason": "RATE_LIMITED",
                            "message": msg,
                            "http_status": 429,
                            "retry_after_seconds": retry_after,
                        }

                    if response.status_code in (401, 403):
                        # Never cache auth failures in negative cache
                        self._auth_failed = True
                        self._consecutive_failures += 1
                        msg = "Live railway telemetry authentication failed."
                        self._record_error("AUTH_ERROR", msg, response.status_code)
                        logger.error("RailCore authentication failure: %d", response.status_code)
                        last_meta = {
                            "reason": "UNAVAILABLE",
                            "message": msg,
                            "http_status": 503,
                            "retry_after_seconds": None,
                        }
                        break

                    if response.status_code == 400:
                        resp_text = getattr(response, "text", "") or ""
                        try:
                            err_json = response.json() or {}
                            err_msg = err_json.get("error", {}).get("message") or resp_text[:200]
                        except Exception:
                            err_msg = resp_text[:200]
                        err_low = err_msg.lower()
                        unlisted = any(
                            phrase in err_low
                            for phrase in ("train catalog", "not in catalog", "pass 'from' and 'to'", "not listed")
                        )
                        reason = "UNLISTED_TRAIN" if unlisted else "INVALID_TRAIN_NUMBER"
                        msg = (
                            f"Train {clean_train_number} is not listed in RailCore live telemetry catalog."
                            if unlisted
                            else f"Live telemetry rejected query for train {clean_train_number}."
                        )
                        self._put_lru(
                            self._negative_cache,
                            cache_key,
                            {"reason": reason, "message": msg, "http_status": 503 if unlisted else 400, "cached_at": time.time()},
                        )
                        return None, {
                            "reason": reason,
                            "message": msg,
                            "http_status": 503 if unlisted else 400,
                            "retry_after_seconds": None,
                        }

                    if response.status_code == 404:
                        msg = f"Train {clean_train_number} is not scheduled or live on {journey_date}."
                        self._put_lru(
                            self._negative_cache,
                            cache_key,
                            {"reason": "NOT_RUNNING_ON_DATE", "message": msg, "http_status": 404, "cached_at": time.time()},
                        )
                        logger.info("RailCore train %s not running on date %s", clean_train_number, journey_date)
                        return None, {
                            "reason": "NOT_RUNNING_ON_DATE",
                            "message": msg,
                            "http_status": 404,
                            "retry_after_seconds": None,
                        }

                    if response.status_code in (502, 503, 504):
                        self._consecutive_failures += 1
                        msg = f"RailCore upstream service returned HTTP {response.status_code}."
                        self._record_error("UPSTREAM_ERROR", msg, response.status_code)
                        last_meta = {
                            "reason": "UPSTREAM_ERROR",
                            "message": msg,
                            "http_status": 503,
                            "retry_after_seconds": None,
                        }
                        if attempt == 0:
                            await asyncio.sleep(random.uniform(0.5, 1.0))
                            continue
                        break

                    if response.status_code != 200:
                        self._consecutive_failures += 1
                        msg = f"RailCore unexpected status HTTP {response.status_code}."
                        self._record_error("UPSTREAM_ERROR", msg, response.status_code)
                        logger.error("RailCore unexpected status %d", response.status_code)
                        last_meta = {
                            "reason": "UPSTREAM_ERROR",
                            "message": msg,
                            "http_status": 503,
                            "retry_after_seconds": None,
                        }
                        break

                    payload = response.json()
                    if not payload.get("success"):
                        err_obj = payload.get("error") or {}
                        err_msg = err_obj.get("message", "Unknown RailCore error")
                        self._consecutive_failures += 1
                        self._record_error("UPSTREAM_ERROR", str(err_msg), 200)
                        logger.warning("RailCore success is false: %s", err_msg)
                        last_meta = {
                            "reason": "UNAVAILABLE",
                            "message": "Live telemetry unavailable from upstream feed.",
                            "http_status": 503,
                            "retry_after_seconds": None,
                        }
                        break

                    raw_data = payload.get("data")
                    if not raw_data:
                        last_meta = {
                            "reason": "NOT_RUNNING_ON_DATE",
                            "message": f"No live run payload returned for train {clean_train_number} on {journey_date}.",
                            "http_status": 404,
                            "retry_after_seconds": None,
                        }
                        break

                    mapped = self._map_railcore_payload(raw_data, payload.get("meta", {}))
                    self._auth_failed = False
                    self._consecutive_failures = 0
                    self._put_lru(
                        self._cache,
                        cache_key,
                        {
                            "data": copy.deepcopy(mapped),
                            "cached_at": time.time(),
                            "source_timestamp_utc": (mapped.get("provenance") or {}).get("source_timestamp_utc"),
                        },
                    )
                    return mapped, {"reason": "LIVE_OK"}

                except httpx.TimeoutException:
                    self._consecutive_failures += 1
                    msg = f"RailCore request timed out for train {clean_train_number}."
                    self._record_error("TIMEOUT", msg)
                    logger.warning("RailCore request timed out (attempt %d) for train %s", attempt + 1, clean_train_number)
                    last_meta = {
                        "reason": "TIMEOUT",
                        "message": "Live telemetry request timed out.",
                        "http_status": 503,
                        "retry_after_seconds": None,
                    }
                    if attempt == 0:
                        await asyncio.sleep(random.uniform(0.5, 1.0))
                        continue
                except httpx.TransportError as exc:
                    self._consecutive_failures += 1
                    msg = f"RailCore connection failure ({type(exc).__name__})."
                    self._record_error("NETWORK_ERROR", msg)
                    logger.warning("RailCore transport failure (attempt %d): %s", attempt + 1, type(exc).__name__)
                    last_meta = {
                        "reason": "NETWORK_ERROR",
                        "message": "Unable to connect to live telemetry provider.",
                        "http_status": 503,
                        "retry_after_seconds": None,
                    }
                    if attempt == 0:
                        await asyncio.sleep(random.uniform(0.5, 1.0))
                        continue
                except Exception as exc:
                    self._consecutive_failures += 1
                    msg = f"RailCore request processing error ({type(exc).__name__})."
                    self._record_error("NETWORK_ERROR", msg)
                    logger.error("RailCore API request failed: %s", type(exc).__name__)
                    last_meta = {
                        "reason": "NETWORK_ERROR",
                        "message": "Live telemetry service error.",
                        "http_status": 503,
                        "retry_after_seconds": None,
                    }
                    break

            if stale_entry:
                return (
                    self._build_cached_payload(
                        stale_entry,
                        is_stale=True,
                        unavailable_reason=last_meta.get("reason"),
                    ),
                    {**last_meta, "stale_served": True},
                )
            return None, last_meta

    def _update_rate_limit_headers(self, headers: Any) -> None:
        if "x-railcore-ratelimit-remaining" in headers:
            self._rate_limit_info["remaining"] = headers.get("x-railcore-ratelimit-remaining")
        if "x-railcore-ratelimit-limit" in headers:
            self._rate_limit_info["limit"] = headers.get("x-railcore-ratelimit-limit")
        if "x-railcore-ratelimit-reset" in headers:
            self._rate_limit_info["reset_epoch"] = headers.get("x-railcore-ratelimit-reset")
        if "x-railcore-ratelimit-day-remaining" in headers:
            self._rate_limit_info["day_remaining"] = headers.get("x-railcore-ratelimit-day-remaining")
        if "x-railcore-ratelimit-day-limit" in headers:
            self._rate_limit_info["day_limit"] = headers.get("x-railcore-ratelimit-day-limit")
        if "x-railcore-ratelimit-day-reset" in headers:
            self._rate_limit_info["day_reset_epoch"] = headers.get("x-railcore-ratelimit-day-reset")

    def _map_railcore_payload(self, data: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
        """Maps genuine RailCore telemetry to LiveTrainStatus without inventing missing fields."""
        train_num = normalize_train_number(data.get("train_number")) or str(data.get("train_number") or "").zfill(5)
        train_name = data.get("train_name") or f"Train {train_num}"
        journey_date = data.get("journey_date") or data.get("start_date") or ""

        cancellation_dict = data.get("cancellation") or {}
        is_cancelled = bool(cancellation_dict.get("fully_cancelled") or False)
        cancellation_message = cancellation_dict.get("message")

        next_stop = data.get("next_stop") or {}
        diversion_details = _extract_diversion_details(data, next_stop)

        raw_status = str(data.get("status") or "").strip().upper()
        is_diverted = bool("DIVERTED" in raw_status or diversion_details)
        delay_mins = _to_int_or_none(data.get("delay_minutes"))
        rescheduled_mins = _to_int_or_none(data.get("rescheduled_minutes"))

        if is_cancelled or "CANCELLED" in raw_status:
            current_status = "CANCELLED"
            is_cancelled = True
        elif "DIVERTED" in raw_status:
            current_status = "DIVERTED"
        elif "RESCHEDULED" in raw_status:
            current_status = "RESCHEDULED"
        elif "NOT_STARTED" in raw_status:
            current_status = "NOT_STARTED"
        elif "TERMINATED" in raw_status or "ARRIVED" in raw_status:
            current_status = "ARRIVED"
        elif "AT_STATION" in raw_status:
            current_status = "AT_STATION"
        elif "DELAYED" in raw_status or (delay_mins is not None and delay_mins > 15):
            current_status = "DELAYED"
        elif "RUNNING" in raw_status or not raw_status:
            current_status = "RUNNING"
        else:
            current_status = raw_status

        curr_code = data.get("current_station_code") or data.get("position_anchor_station_code")
        curr_name = data.get("current_station_name") or curr_code
        last_reported_time = (
            data.get("last_reported_at")
            or (meta.get("freshness") or {}).get("retrieved_at")
            or meta.get("timestamp")
        )

        next_code = next_stop.get("station_code") or data.get("approaching_station_code") or data.get("next_station_code")
        next_name = next_stop.get("station_name") or data.get("approaching_station_name") or next_code

        # Distance calculation — preserve None rather than substituting 0.0
        next_dist: Optional[float] = None
        next_stop_dist = _to_float_or_none(next_stop.get("distance_km"))
        dist_covered = _to_float_or_none(data.get("distance_covered_km"))
        if next_stop_dist is not None and dist_covered is not None:
            next_dist = round(max(0.0, next_stop_dist - dist_covered), 1)
        else:
            approaching_dist = _to_float_or_none(data.get("distance_to_approaching_station_km"))
            if approaching_dist is not None:
                next_dist = round(approaching_dist, 1)

        next_eta = next_stop.get("eta") or None
        next_etd = next_stop.get("etd") or None
        next_sched_arr = next_stop.get("scheduled_arrival") or None
        next_delay = _to_int_or_none(next_stop.get("delay_arrival_minutes"))
        if next_delay is None:
            next_delay = _to_int_or_none(next_stop.get("delay_departure_minutes"))
        platform_num = next_stop.get("platform_number") or next_stop.get("platform")
        platform_str = str(platform_num).strip() if platform_num is not None and str(platform_num).strip() else None

        dest_eta = data.get("eta_destination_at") or None
        route_progress = _to_float_or_none(data.get("progress_percent"))
        if route_progress is not None:
            route_progress = round(route_progress, 1)
        speed = _to_float_or_none(data.get("speed_kmph"))
        if speed is not None:
            speed = round(speed, 1)

        lat = _to_float_or_none(data.get("latitude"))
        lon = _to_float_or_none(data.get("longitude"))

        live_halts: List[Dict[str, Any]] = []
        for idx, st in enumerate(data.get("stations") or []):
            st_code = st.get("station_code") or st.get("code")
            if not st_code:
                continue
            has_arrived = bool(st.get("has_arrived", False))
            has_departed = bool(st.get("has_departed", False))
            stop_div = bool(st.get("is_diverted", False))
            if is_cancelled:
                halt_status = "CANCELLED"
            elif stop_div:
                halt_status = "DIVERTED"
            elif has_departed:
                halt_status = "DEPARTED"
            elif has_arrived:
                halt_status = "AT_STATION"
            else:
                halt_status = "UPCOMING"
            st_plat = st.get("platform_number") or st.get("platform")
            live_halts.append(
                {
                    "station_code": str(st_code).strip().upper(),
                    "station_name": st.get("station_name") or st.get("name") or str(st_code),
                    "sequence": _to_int_or_none(st.get("sequence")) or (idx + 1),
                    "day": _to_int_or_none(st.get("day")),
                    "scheduled_arrival": st.get("scheduled_arrival") or None,
                    "scheduled_departure": st.get("scheduled_departure") or None,
                    "eta": st.get("eta") or None,
                    "etd": st.get("etd") or None,
                    "delay_arrival_minutes": _to_int_or_none(st.get("delay_arrival_minutes")),
                    "delay_departure_minutes": _to_int_or_none(st.get("delay_departure_minutes")),
                    "halt_minutes": _to_int_or_none(st.get("halt_minutes")),
                    "distance_km": _to_float_or_none(st.get("distance_km")),
                    "platform_number": str(st_plat).strip() if st_plat is not None and str(st_plat).strip() else None,
                    "has_arrived": has_arrived,
                    "has_departed": has_departed,
                    "is_diverted": stop_div,
                    "timing_basis": st.get("timing_basis") or None,
                    "status": halt_status,
                }
            )

        source_ts = (meta.get("freshness") or {}).get("retrieved_at") or meta.get("timestamp")
        provenance = DataProvenance(
            provider_id="railcore_live_telemetry",
            retrieval_timestamp_utc=datetime.now(timezone.utc).isoformat(),
            source_timestamp_utc=source_ts,
            freshness=DataFreshness.LIVE_TELEMETRY,
            is_stale=False,
            quality_score=0.98 if (lat is not None and lon is not None) else 0.90,
            environment=EnvironmentClassification.PRODUCTION,
        )

        return {
            "train_number": train_num,
            "train_name": train_name,
            "journey_date": journey_date,
            "current_status": current_status,
            "status_text": data.get("status_text") or None,
            "last_reported_station_code": curr_code,
            "last_reported_station_name": curr_name,
            "last_reported_time": last_reported_time,
            "next_station_code": next_code,
            "next_station_name": next_name,
            "next_station_distance_km": next_dist,
            "next_station_eta": next_eta,
            "next_station_etd": next_etd,
            "next_station_scheduled_arrival": next_sched_arr,
            "next_station_delay_minutes": next_delay,
            "platform_number": platform_str,
            "timing_basis": next_stop.get("timing_basis") or None,
            "destination_eta": dest_eta,
            "current_delay_minutes": delay_mins,
            "rescheduled_minutes": rescheduled_mins,
            "route_progress_percentage": route_progress,
            "speed_kmh": speed,
            "is_cancelled": is_cancelled,
            "is_diverted": is_diverted,
            "cancellation_message": cancellation_message,
            "diversion_details": diversion_details,
            "confidence": data.get("confidence"),
            "is_stale": False,
            "unavailable_reason": None,
            "live_halts": live_halts,
            "reported_latitude": lat,
            "reported_longitude": lon,
            "provenance": provenance.model_dump(),
        }
