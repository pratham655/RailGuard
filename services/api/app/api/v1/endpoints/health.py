from datetime import datetime, timezone
from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.database import db_manager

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
    return HealthResponse(
        status="healthy",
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
