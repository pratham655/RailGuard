from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.repositories.family import FamilyConnectRepository, get_family_repository
from app.schemas.family import FamilyShareCreate, FamilyShareRecord, PublicFamilyTrackingView

router = APIRouter()


def get_current_user_id(x_passenger_id: Optional[str] = Header(None)) -> str:
    return x_passenger_id.strip() if x_passenger_id and x_passenger_id.strip() else "passenger_default"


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
) -> FamilyShareRecord:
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
