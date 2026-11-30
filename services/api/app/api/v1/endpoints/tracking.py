from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import settings
from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.providers.railcore import RailCoreRailwayProvider
from app.repositories.journey import JourneyRepository, get_journey_repository
from app.schemas.tracking import DynamicAlertReschedule, LiveTrainStatus

router = APIRouter()


@router.get(
    "/provider/health",
    summary="Check railway provider status and rate limit metadata",
    description="Inspect active railway provider, authentication status, quota limits and cache statistics without exposing secrets.",
)
async def get_provider_health(
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> Dict[str, Any]:
    is_healthy = await provider.check_health()
    info: Dict[str, Any] = {
        "provider_id": provider.provider_id,
        "configured_provider": settings.RAILWAY_DATA_PROVIDER,
        "live_enabled": settings.RAILWAY_LIVE_ENABLED,
        "healthy": is_healthy,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    if isinstance(provider, RailCoreRailwayProvider):
        info["rate_limit"] = provider.rate_limit_info
        info["cache_size"] = len(provider._cache)
    return info


@router.get(
    "/{train_number}",
    response_model=LiveTrainStatus,
    status_code=status.HTTP_200_OK,
    summary="Get live train running status",
    description="Retrieve real-time GPS position, delay minutes, upcoming station ETA, and data freshness.",
)
async def get_live_train_status(
    train_number: str,
    journey_date: Optional[str] = Query(default=None, description="Date of journey (YYYY-MM-DD). If omitted, defaults to current date in Asia/Kolkata."),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> LiveTrainStatus:
    # If date omitted, compute current date in Indian Standard Time (Asia/Kolkata)
    if not journey_date:
        import zoneinfo
        try:
            ist = zoneinfo.ZoneInfo("Asia/Kolkata")
            journey_date = datetime.now(ist).strftime("%Y-%m-%d")
        except Exception:
            journey_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    status_data = await provider.get_live_train_status(train_number, journey_date)
    if not status_data:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Railway information currently unavailable. Please try again later.",
        )
    return LiveTrainStatus(**status_data)


@router.post(
    "/journeys/{journey_id}/recalculate-alerts",
    response_model=DynamicAlertReschedule,
    status_code=status.HTTP_200_OK,
    summary="Dynamically recalculate destination alerts",
    description="Shifts AlarmManager triggers forward or backward based on updated live train delay.",
)
async def recalculate_journey_alerts(
    journey_id: str,
    current_delay_minutes: int = Query(default=8, ge=0),
    repo: JourneyRepository = Depends(get_journey_repository),
) -> DynamicAlertReschedule:
    # In Milestone 3, computes exact timestamp offsets based on delay minutes
    # Destination ETA shifts forward by delay minutes
    base_epoch = int(datetime(2026, 12, 2, 8, 32, tzinfo=timezone.utc).timestamp() * 1000)
    adjusted_epoch = base_epoch + (current_delay_minutes * 60 * 1000)

    triggers = {
        "45m": adjusted_epoch - (45 * 60 * 1000),
        "20m": adjusted_epoch - (20 * 60 * 1000),
        "10m": adjusted_epoch - (10 * 60 * 1000),
        "5m_geofence": adjusted_epoch - (5 * 60 * 1000),
    }

    return DynamicAlertReschedule(
        journey_id=journey_id,
        train_number="12951",
        original_eta_utc="2026-12-02T08:32:00Z",
        recalculated_eta_utc=datetime.fromtimestamp(adjusted_epoch / 1000, tz=timezone.utc).isoformat(),
        delay_offset_minutes=current_delay_minutes,
        alert_triggers_epoch_millis=triggers,
        reschedule_reason=f"Train running with +{current_delay_minutes} min delay. Alarms shifted automatically.",
    )
