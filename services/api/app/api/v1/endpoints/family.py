from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.v1.endpoints.auth import get_optional_current_user
from app.core.config import settings
from app.core.rate_limiter import enforce_rate_limit
from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.repositories.family import FamilyConnectRepository, get_family_repository
from app.repositories.journey import JourneyRepository, get_journey_repository
from app.schemas.family import FamilyShareCreate, FamilyShareRecord, PublicFamilyTrackingView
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
        detail="Authentication required to manage Family Connect sharing sessions.",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post(
    "/shares",
    response_model=FamilyShareRecord,
    status_code=status.HTTP_201_CREATED,
    summary="Create ephemeral Family Connect tracking link",
    description="Generate a secure, time-limited tracking link for an owned journey that family members can open without an account.",
)
async def create_family_share(
    payload: FamilyShareCreate,
    user_id: str = Depends(get_current_user_id),
    repo: FamilyConnectRepository = Depends(get_family_repository),
    journey_repo: JourneyRepository = Depends(get_journey_repository),
) -> FamilyShareRecord:
    journey = await journey_repo.get_by_id(payload.journey_id, user_id)
    if not journey:
        if await journey_repo.exists(payload.journey_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot share a journey belonging to another passenger.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Journey '{payload.journey_id}' not found.",
        )

    return await repo.create_share(
        user_id=user_id,
        payload=payload,
        train_number=journey.train_number,
        train_name=journey.train_name,
        boarding=journey.boarding_station.station_code,
        destination=journey.destination_station.station_code,
        journey_date=journey.journey_date,
    )


@router.get(
    "/shares/{token}",
    response_model=PublicFamilyTrackingView,
    status_code=status.HTTP_200_OK,
    summary="Public family journey view",
    description="Sanitized real-time train location and delay without fabricated defaults or passenger PII.",
)
async def get_family_tracking_view(
    token: str,
    request: Request,
    repo: FamilyConnectRepository = Depends(get_family_repository),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> PublicFamilyTrackingView:
    await enforce_rate_limit(
        scope="family_public",
        request=request,
        max_requests=60,
        window_seconds=60,
        detail="Too many requests to public tracking link. Please wait a minute before retrying.",
    )
    view = await repo.get_public_view(token, provider=provider)
    if not view:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Family sharing link has expired, was revoked, or does not exist.",
        )
    return view


@router.post(
    "/shares/{token}/revoke",
    status_code=status.HTTP_200_OK,
    summary="Revoke active Family Connect link",
    description="Instantly disables the sharing link, blocking all subsequent family viewer access.",
)
async def revoke_family_share(
    token: str,
    user_id: str = Depends(get_current_user_id),
    repo: FamilyConnectRepository = Depends(get_family_repository),
):
    revoked = await repo.revoke_share(token, user_id)
    if not revoked:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Family link was not found or belongs to another passenger.",
        )
    return {"status": "revoked", "share_token": token, "message": "Family link access revoked immediately."}


@router.get(
    "/shares",
    response_model=List[FamilyShareRecord],
    status_code=status.HTTP_200_OK,
    summary="List active family shares",
    description="Retrieve list of active and past journey sharing tokens created by the passenger.",
)
async def list_family_shares(
    user_id: str = Depends(get_current_user_id),
    repo: FamilyConnectRepository = Depends(get_family_repository),
) -> List[FamilyShareRecord]:
    return await repo.list_user_shares(user_id)
