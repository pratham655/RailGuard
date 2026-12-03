"""Multi-worker-safe atomic rate limiter backed by MongoDB with bounded local fallback."""

import logging
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Dict, Tuple

from fastapi import HTTPException, Request, status
from pymongo import ReturnDocument

from app.core.config import settings
from app.core.database import db_manager, sanitize_error_text

logger = logging.getLogger(__name__)

_LOCAL_BUCKET_CAP = 2000
_local_buckets: OrderedDict[str, Tuple[int, float]] = OrderedDict()


def extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


async def enforce_rate_limit(
    *,
    scope: str,
    request: Request,
    max_requests: int,
    window_seconds: int = 60,
    detail: str = "Too many requests. Please wait before retrying.",
) -> None:
    """Enforce a fixed-window rate limit atomically across workers via MongoDB find_one_and_update."""
    client_ip = extract_client_ip(request)
    path = request.url.path
    now = time.time()
    bucket = int(now // window_seconds)
    bucket_key = f"{scope}:{client_ip}:{path}:{bucket}"
    retry_after = max(1, int(((bucket + 1) * window_seconds) - now))
    is_production = settings.ENVIRONMENT.strip().lower() == "production"

    if is_production and (not db_manager.is_connected or db_manager.db is None):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Request protection is temporarily unavailable. Please retry shortly.",
            headers={"Retry-After": str(retry_after)},
        )

    if db_manager.is_connected and db_manager.db is not None:
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=window_seconds * 2)
        try:
            doc = await db_manager.db.rate_limits.find_one_and_update(
                {"_id": bucket_key},
                {
                    "$inc": {"count": 1},
                    "$setOnInsert": {"expires_at": expires_at, "scope": scope},
                },
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            current_count = int((doc or {}).get("count") or 1)
            if current_count > max_requests:
                logger.warning("Atomic rate limit exceeded for %s (%s on %s)", scope, client_ip, path)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail,
                    headers={"Retry-After": str(retry_after)},
                )
            return
        except HTTPException:
            raise
        except Exception as exc:
            safe_err = sanitize_error_text(exc)
            logger.warning("MongoDB rate limiter operation failed: %s", safe_err)
            if is_production:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Request protection is temporarily unavailable. Please retry shortly.",
                    headers={"Retry-After": str(retry_after)},
                ) from exc

    # Bounded in-memory fallback (development/test offline mode only).
    count, exp_ts = _local_buckets.get(bucket_key, (0, now + window_seconds))
    if now > exp_ts:
        count = 0
        exp_ts = now + window_seconds
    count += 1
    _local_buckets[bucket_key] = (count, exp_ts)
    _local_buckets.move_to_end(bucket_key)
    while len(_local_buckets) > _LOCAL_BUCKET_CAP:
        _local_buckets.popitem(last=False)

    if count > max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers={"Retry-After": str(retry_after)},
        )


def clear_local_rate_limits() -> None:
    """Test helper to reset local in-memory rate limit buckets."""
    _local_buckets.clear()
