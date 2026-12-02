from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.database import db_manager
from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider

router = APIRouter()


class ComponentStatus(BaseModel):
    status: str = Field(..., json_schema_extra={"example": "operational"})
    details: str | None = None


class HealthResponse(BaseModel):
    status: str = Field(..., json_schema_extra={"example": "healthy"})
    timestamp_utc: str = Field(..., json_schema_extra={"example": "2026-11-30T13:40:00Z"})
    version: str = Field(..., json_schema_extra={"example": "0.1.0"})
    environment: str = Field(..., json_schema_extra={"example": "development"})
    services: dict[str, ComponentStatus]


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Comprehensive API Health Check",
    description="Returns system operational status, UTC timestamp, version and component health.",
)
async def get_health() -> HealthResponse:
    now_utc = datetime.now(timezone.utc).isoformat()
    db_status = await db_manager.check_health()
    overall_status = (
        "degraded"
        if settings.ENVIRONMENT.strip().lower() == "production" and db_status["status"] != "operational"
        else "healthy"
    )
    return HealthResponse(
        status=overall_status,
        timestamp_utc=now_utc,
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        services={
            "api": ComponentStatus(status="operational", details="FastAPI core gateway running"),
            "railway_provider": ComponentStatus(
                status="operational",
                details=f"{settings.RAILWAY_DATA_PROVIDER} provider active",
            ),
            "database": ComponentStatus(
                status=db_status["status"],
                details=db_status["details"],
            ),
        },
    )


@router.get(
    "/health/ops",
    status_code=status.HTTP_200_OK,
    summary="Operational Diagnostics & Provider Readiness",
    description="Sanitized operational diagnostics for database, railway catalogue, and telemetry provider without exposing secrets or PII.",
)
async def get_ops_health(
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> Dict[str, Any]:
    now_utc = datetime.now(timezone.utc).isoformat()
    db_status = await db_manager.check_health()
    catalogue = await provider.get_catalogue_status() if hasattr(provider, "get_catalogue_status") else None
    telemetry_health: Dict[str, Any] = (
        provider.get_health_details()
        if hasattr(provider, "get_health_details")
        else {
            "provider_id": provider.provider_id,
            "configured_provider": settings.RAILWAY_DATA_PROVIDER,
            "healthy": await provider.check_health(),
        }
    )
    overall = (
        "degraded"
        if settings.ENVIRONMENT.strip().lower() == "production" and db_status["status"] != "operational"
        else "operational"
    )
    return {
        "status": overall,
        "timestamp_utc": now_utc,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "database": db_status,
        "catalogue": catalogue,
        "telemetry_provider": telemetry_health,
    }
