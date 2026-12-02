import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.api.v1.endpoints.auth import get_optional_current_user
from app.core.config import settings
from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.repositories.journey import JourneyRepository, get_journey_repository
from app.schemas.journey import Journey, JourneyCreate, JourneyUpdate
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.user import UserResponse

router = APIRouter()


async def get_current_user_id(
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    x_passenger_id: Optional[str] = Header(None),
) -> str:
    """Extract authenticated passenger ID from JWT/cookie, fallback to test header in non-prod, or raise 401."""
    if current_user:
        return current_user.user_id
    if settings.ENVIRONMENT.strip().lower() != "production" and x_passenger_id and x_passenger_id.strip():
        return x_passenger_id.strip()
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required to manage personal journeys.",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post(
    "",
    response_model=Journey,
    status_code=status.HTTP_201_CREATED,
    summary="Create passenger journey",
    description="Validate train route sequence, setup destination alert preferences, and register an active journey.",
)
async def create_journey(
    payload: JourneyCreate,
    user_id: str = Depends(get_current_user_id),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
    repo: JourneyRepository = Depends(get_journey_repository),
) -> Journey:
    # 1. Validate train existence
    train = await provider.get_train_by_number(payload.train_number)
    if not train:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Train '{payload.train_number}' does not exist.",
        )

    # 2. Validate train route and halt order
    route = await provider.get_train_route(payload.train_number)
    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Schedule route for train '{payload.train_number}' is unavailable.",
        )

    boarding_halt = None
    destination_halt = None
    boarding_idx = -1
    destination_idx = -1

    for idx, halt in enumerate(route.halts):
        if halt.station_code.upper() == payload.boarding_station_code.strip().upper():
            boarding_halt = halt
            boarding_idx = idx
        if halt.station_code.upper() == payload.destination_station_code.strip().upper():
            destination_halt = halt
            destination_idx = idx

    if not boarding_halt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Boarding station '{payload.boarding_station_code}' is not on the route for train {payload.train_number}.",
        )

    if not destination_halt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Destination station '{payload.destination_station_code}' is not on the route for train {payload.train_number}.",
        )

    if boarding_idx >= destination_idx:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Boarding station '{payload.boarding_station_code}' (halt #{boarding_idx+1}) "
                f"must precede destination station '{payload.destination_station_code}' (halt #{destination_idx+1}) on train route."
            ),
        )

    now_utc = datetime.now(timezone.utc).isoformat()
    scheduled_arr = f"{payload.journey_date}T{destination_halt.scheduled_arrival or '08:00'}:00Z"

    journey = Journey(
        journey_id=str(uuid.uuid4()),
        user_id=user_id,
        train_number=train.train_number,
        train_name=train.train_name,
        boarding_station=boarding_halt,
        destination_station=destination_halt,
        journey_date=payload.journey_date,
        scheduled_arrival_utc=scheduled_arr,
        estimated_arrival_utc=scheduled_arr,
        current_delay_minutes=0,
        is_active=True,
        created_at_utc=now_utc,
        coach=payload.coach,
        berth=payload.berth,
        pnr=payload.pnr,
        alert_preferences=payload.alert_preferences,
        provenance=DataProvenance(
            provider_id=provider.provider_id,
            freshness=DataFreshness.FRESH,
            is_stale=False,
            quality_score=1.0,
            environment=EnvironmentClassification.SANDBOX,
        ),
    )

    await repo.save(journey)
    return journey


@router.get(
    "",
    response_model=List[Journey],
    status_code=status.HTTP_200_OK,
    summary="List passenger journeys",
    description="Retrieve all journeys created by the current passenger.",
)
async def list_journeys(
    user_id: str = Depends(get_current_user_id),
    repo: JourneyRepository = Depends(get_journey_repository),
) -> List[Journey]:
    return await repo.list_by_user(user_id)


@router.get(
    "/{journey_id}",
    response_model=Journey,
    status_code=status.HTTP_200_OK,
    summary="Get journey details",
    description="Retrieve journey details, active alarms status, and arrival schedule.",
)
async def get_journey(
    journey_id: str,
    user_id: str = Depends(get_current_user_id),
    repo: JourneyRepository = Depends(get_journey_repository),
) -> Journey:
    journey = await repo.get_by_id(journey_id, user_id)
    if not journey:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Journey with ID '{journey_id}' was not found.",
        )
    return journey


@router.patch(
    "/{journey_id}",
    response_model=Journey,
    status_code=status.HTTP_200_OK,
    summary="Update passenger journey",
    description="Update coach, berth, PNR, active status, or alert preferences for a journey owned by the passenger.",
)
async def update_journey(
    journey_id: str,
    payload: JourneyUpdate,
    user_id: str = Depends(get_current_user_id),
    repo: JourneyRepository = Depends(get_journey_repository),
) -> Journey:
    updates = {}
    if payload.coach is not None:
        updates["coach"] = payload.coach
    if payload.berth is not None:
        updates["berth"] = payload.berth
    if payload.pnr is not None:
        updates["pnr"] = payload.pnr
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active
    if payload.current_delay_minutes is not None:
        updates["current_delay_minutes"] = payload.current_delay_minutes
    if payload.alert_preferences is not None:
        updates["alert_preferences"] = payload.alert_preferences.model_dump()

    updated = await repo.update_by_id(journey_id, user_id, updates)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Journey with ID '{journey_id}' was not found or belongs to another passenger.",
        )
    return updated


@router.delete(
    "/{journey_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete passenger journey",
    description="Remove a personal journey belonging to the authenticated passenger.",
)
async def delete_journey(
    journey_id: str,
    user_id: str = Depends(get_current_user_id),
    repo: JourneyRepository = Depends(get_journey_repository),
):
    deleted = await repo.delete_by_id(journey_id, user_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Journey with ID '{journey_id}' was not found or belongs to another passenger.",
        )
    return {"status": "deleted", "journey_id": journey_id}
