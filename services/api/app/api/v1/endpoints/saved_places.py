from typing import List
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.endpoints.auth import get_current_user
from app.repositories.saved_places import SavedPlaceRepository, get_saved_place_repository
from app.schemas.saved_places import SavedPlaceCreate, SavedPlaceRecord
from app.schemas.user import UserResponse

router = APIRouter()


@router.get(
    "",
    response_model=List[SavedPlaceRecord],
    status_code=status.HTTP_200_OK,
    summary="List authenticated passenger's saved places",
)
async def list_saved_places(
    current_user: UserResponse = Depends(get_current_user),
    repo: SavedPlaceRepository = Depends(get_saved_place_repository),
) -> List[SavedPlaceRecord]:
    return await repo.list_by_user(current_user.user_id)


@router.post(
    "",
    response_model=SavedPlaceRecord,
    status_code=status.HTTP_201_CREATED,
    summary="Save a destination place for the authenticated passenger",
)
async def save_place(
    payload: SavedPlaceCreate,
    current_user: UserResponse = Depends(get_current_user),
    repo: SavedPlaceRepository = Depends(get_saved_place_repository),
) -> SavedPlaceRecord:
    return await repo.upsert_place(current_user.user_id, payload)


@router.delete(
    "/{place_id}",
    status_code=status.HTTP_200_OK,
    summary="Remove a saved place owned by the authenticated passenger",
)
async def delete_saved_place(
    place_id: str,
    current_user: UserResponse = Depends(get_current_user),
    repo: SavedPlaceRepository = Depends(get_saved_place_repository),
):
    deleted = await repo.delete_place(current_user.user_id, place_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved place not found for this account.",
        )
    return {"status": "deleted", "id": place_id}
