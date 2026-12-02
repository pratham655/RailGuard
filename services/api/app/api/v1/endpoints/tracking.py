from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse

from app.api.v1.endpoints.journeys import get_current_user_id
from app.core.config import settings
from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.providers.railcore import RailCoreRailwayProvider
from app.repositories.journey import JourneyRepository, get_journey_repository
from app.schemas.provenance import DataProvenance
from app.schemas.tracking import DynamicAlertReschedule, LiveTrainStatus
from app.utils.ist_time import current_ist_date_str

router = APIRouter()


def _parse_iso_to_utc(raw: Optional[str]) -> Optional[datetime]:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _map_reason_to_http_status(reason: str, default_status: Optional[int] = None) -> int:
    if default_status in (400, 404, 429, 503):
        return int(default_status)
    mapping = {
        "INVALID_TRAIN_NUMBER": status.HTTP_400_BAD_REQUEST,
        "NOT_RUNNING_ON_DATE": status.HTTP_404_NOT_FOUND,
        "RATE_LIMITED": status.HTTP_429_TOO_MANY_REQUESTS,
        "QUOTA_EXHAUSTED": status.HTTP_429_TOO_MANY_REQUESTS,
    }
    return mapping.get(reason, status.HTTP_503_SERVICE_UNAVAILABLE)


async def _get_route_provenance_summary(
    provider: BaseRailwayProvider, train_number: str
) -> Optional[Dict[str, Any]]:
    try:
        route = await provider.get_train_route(train_number)
    except Exception:
        return None
    if not route:
        return None
    return {
        "train_number": route.train_number,
        "freshness": route.data_freshness or route.provenance.freshness.value,
        "is_historical_archival": bool(route.is_historical_archival),
        "dataset_version": route.dataset_version,
        "source": route.source or route.provenance.provider_id,
    }


@router.get(
    "/provider/health",
    summary="Check railway provider status and rate limit metadata",
    description="Inspect active railway provider, credential status, quota limits, cooldown, recent errors, and cache statistics without consuming API quota.",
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
        "status": "healthy" if is_healthy else "unavailable",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    if hasattr(provider, "get_health_details"):
        details = provider.get_health_details()
        info.update(details)
    elif isinstance(provider, RailCoreRailwayProvider):
        info["rate_limit"] = provider.rate_limit_info
        info["cache_size"] = len(provider._cache)

    if hasattr(provider, "get_catalogue_status"):
        info["catalogue"] = await provider.get_catalogue_status()
    return info


@router.get(
    "/{train_number}",
    response_model=LiveTrainStatus,
    status_code=status.HTTP_200_OK,
    summary="Get live train running status",
    description="Retrieve real-time GPS position, delay minutes, upcoming station ETA, disruption status, and data provenance.",
)
async def get_live_train_status(
    train_number: str,
    journey_date: Optional[str] = Query(
        default=None,
        description="Date of journey (YYYY-MM-DD). If omitted, defaults to current date in Indian Standard Time (UTC+05:30).",
    ),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> Any:
    if not journey_date:
        journey_date = current_ist_date_str()

    if hasattr(provider, "get_live_train_status_result"):
        status_data, meta = await provider.get_live_train_status_result(train_number, journey_date)
    else:
        status_data = await provider.get_live_train_status(train_number, journey_date)
        meta = {}

    if not status_data:
        reason = str(meta.get("reason") or "UNAVAILABLE")
        http_code = _map_reason_to_http_status(reason, meta.get("http_status"))
        message = str(meta.get("message") or "Railway live telemetry currently unavailable. Please try again later.")
        if http_code == status.HTTP_503_SERVICE_UNAVAILABLE and "unavailable" not in message.lower():
            message = f"Live telemetry unavailable: {message}"
        retry_after = meta.get("retry_after_seconds")
        route_prov = (
            await _get_route_provenance_summary(provider, train_number)
            if reason != "INVALID_TRAIN_NUMBER"
            else None
        )
        headers = {"Retry-After": str(retry_after)} if retry_after else None
        return JSONResponse(
            status_code=http_code,
            headers=headers,
            content={
                "detail": message,
                "error": {
                    "reason": reason,
                    "message": message,
                    "retry_after_seconds": retry_after,
                    "telemetry_freshness": "UNAVAILABLE",
                    "route_provenance": route_prov,
                },
            },
        )

    return LiveTrainStatus(**status_data)


@router.post(
    "/journeys/{journey_id}/recalculate-alerts",
    response_model=DynamicAlertReschedule,
    status_code=status.HTTP_200_OK,
    summary="Dynamically recalculate destination alerts",
    description="Validates ownership and shifts active journey triggers using live telemetry ETA when available.",
)
async def recalculate_journey_alerts(
    journey_id: str,
    current_delay_minutes: Optional[int] = Query(default=None, ge=0),
    user_id: str = Depends(get_current_user_id),
    repo: JourneyRepository = Depends(get_journey_repository),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> DynamicAlertReschedule:
    journey = await repo.get_by_id(journey_id, user_id)
    if not journey:
        if await repo.exists(journey_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you do not own this journey.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Journey '{journey_id}' not found.",
        )

    if hasattr(provider, "get_live_train_status_result"):
        live_data, meta = await provider.get_live_train_status_result(journey.train_number, journey.journey_date)
    else:
        live_data = await provider.get_live_train_status(journey.train_number, journey.journey_date)
        meta = {}

    dest_code = journey.destination_station.station_code.upper()
    sched_dt = _parse_iso_to_utc(journey.scheduled_arrival_utc)

    live_eta_dt: Optional[datetime] = None
    live_delay: Optional[int] = None
    telemetry_prov: Optional[DataProvenance] = None

    if live_data:
        prov_raw = live_data.get("provenance")
        if isinstance(prov_raw, dict):
            telemetry_prov = DataProvenance(**prov_raw)
        elif isinstance(prov_raw, DataProvenance):
            telemetry_prov = prov_raw

        # Prefer exact destination halt ETA from live_halts if present
        for halt in live_data.get("live_halts") or []:
            if str(halt.get("station_code") or "").upper() == dest_code:
                live_eta_dt = _parse_iso_to_utc(halt.get("eta") or halt.get("etd"))
                live_delay = halt.get("delay_arrival_minutes")
                if live_delay is None:
                    live_delay = halt.get("delay_departure_minutes")
                break

        if live_eta_dt is None and str(live_data.get("next_station_code") or "").upper() == dest_code:
            live_eta_dt = _parse_iso_to_utc(live_data.get("next_station_eta"))
            if live_delay is None:
                live_delay = live_data.get("next_station_delay_minutes")

        if live_eta_dt is None:
            # Use destination_eta only when journey alighting matches full train destination or no stop match exists
            candidate_dest = _parse_iso_to_utc(live_data.get("destination_eta"))
            if candidate_dest is not None and not live_data.get("live_halts"):
                live_eta_dt = candidate_dest

        if live_delay is None:
            live_delay = live_data.get("current_delay_minutes")

        if live_eta_dt is None and sched_dt is not None and live_delay is not None:
            live_eta_dt = sched_dt + timedelta(minutes=int(live_delay))

    if live_eta_dt is None:
        return DynamicAlertReschedule(
            journey_id=journey.journey_id,
            train_number=journey.train_number,
            journey_date=journey.journey_date,
            boarding_station_code=journey.boarding_station.station_code,
            destination_station_code=journey.destination_station.station_code,
            available=False,
            unavailable_reason=str(meta.get("reason") or "LIVE_ETA_UNAVAILABLE"),
            original_eta_utc=journey.scheduled_arrival_utc,
            recalculated_eta_utc=None,
            delay_offset_minutes=live_delay,
            alert_triggers_epoch_millis={},
            reschedule_reason=(
                "Live ETA is currently unavailable from railway telemetry feeds; alert triggers were not recalculated."
            ),
            telemetry_provenance=telemetry_prov,
        )

    adjusted_epoch = int(live_eta_dt.timestamp() * 1000)
    if live_delay is not None:
        computed_delay = int(live_delay)
    elif sched_dt is not None:
        computed_delay = int((live_eta_dt - sched_dt).total_seconds() // 60)
    else:
        computed_delay = current_delay_minutes or 0

    prefs = journey.alert_preferences
    triggers: Dict[str, int] = {}
    if prefs.alert_45m:
        triggers["45m"] = adjusted_epoch - (45 * 60 * 1000)
    if prefs.alert_20m:
        triggers["20m"] = adjusted_epoch - (20 * 60 * 1000)
    if prefs.alert_10m:
        triggers["10m"] = adjusted_epoch - (10 * 60 * 1000)
    if prefs.alert_5m_geofence:
        triggers["5m_geofence"] = adjusted_epoch - (5 * 60 * 1000)

    recalculated_iso = live_eta_dt.isoformat().replace("+00:00", "Z")
    await repo.update_by_id(
        journey.journey_id,
        user_id,
        {
            "estimated_arrival_utc": recalculated_iso,
            "current_delay_minutes": max(0, computed_delay),
        },
    )

    delay_text = f"+{computed_delay} min" if computed_delay > 0 else "on schedule"
    return DynamicAlertReschedule(
        journey_id=journey.journey_id,
        train_number=journey.train_number,
        journey_date=journey.journey_date,
        boarding_station_code=journey.boarding_station.station_code,
        destination_station_code=journey.destination_station.station_code,
        available=True,
        unavailable_reason=None,
        original_eta_utc=journey.scheduled_arrival_utc,
        recalculated_eta_utc=recalculated_iso,
        delay_offset_minutes=computed_delay,
        alert_triggers_epoch_millis=triggers,
        reschedule_reason=(
            f"Alerts recalculated for Train {journey.train_number} to {journey.destination_station.station_code} "
            f"({delay_text}) using live railway telemetry."
        ),
        telemetry_provenance=telemetry_prov,
    )
