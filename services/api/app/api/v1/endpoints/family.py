from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.api.v1.endpoints.auth import get_optional_current_user
from app.repositories.family import FamilyConnectRepository, get_family_repository
from app.repositories.journey import JourneyRepository, get_journey_repository
from app.schemas.family import FamilyShareCreate, FamilyShareRecord, PublicFamilyTrackingView
from app.schemas.user import UserResponse

router = APIRouter()


async def get_current_user_id(
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    x_passenger_id: Optional[str] = Header(None),
) -> str:
    """Extract authenticated passenger ID from JWT/cookie, fallback to test header, or raise 401."""
    if current_user:
        return current_user.user_id
    if x_passenger_id and x_passenger_id.strip():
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
    description="Generate a secure, time-limited tracking link that family members can open without an account.",
)
async def create_family_share(
    payload: FamilyShareCreate,
    user_id: str = Depends(get_current_user_id),
    repo: FamilyConnectRepository = Depends(get_family_repository),
    journey_repo: JourneyRepository = Depends(get_journey_repository),
) -> FamilyShareRecord:
    journey = await journey_repo.get_by_id(payload.journey_id, user_id)
    if journey:
        return await repo.create_share(
            user_id=user_id,
            payload=payload,
            train_number=journey.train_number,
            train_name=journey.train_name,
            boarding=journey.boarding_station.station_code,
            destination=journey.destination_station.station_code,
        )
    return await repo.create_share(user_id, payload)


@router.get(
    "/shares/{token}",
    response_model=PublicFamilyTrackingView,
    status_code=status.HTTP_200_OK,
    summary="Public family journey view",
    description="Sanitized real-time train location and delay. Accessible via ephemeral token without passenger PII.",
)
async def get_family_tracking_view(
    token: str,
    repo: FamilyConnectRepository = Depends(get_family_repository),
) -> PublicFamilyTrackingView:
    view = await repo.get_public_view(token)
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
    await repo.revoke_share(token, user_id)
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
