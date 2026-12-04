from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status

from app.api.v1.endpoints.auth import get_optional_current_user
from app.core.config import settings
from app.repositories.emergency import EmergencyRepository, get_emergency_repository
from app.schemas.emergency import EmergencyCategory, EmergencyContact, EmergencyIncident, EmergencyIncidentCreate
from app.schemas.user import UserResponse

router = APIRouter()


async def get_current_user_id(
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    x_passenger_id: Optional[str] = Header(None),
) -> str:
    if current_user:
        return current_user.user_id
    if settings.ENVIRONMENT.strip().lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access passenger emergency incidents.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if x_passenger_id and x_passenger_id.strip():
        return x_passenger_id.strip()
    return "passenger_default"


@router.get(
    "/contacts",
    response_model=List[EmergencyContact],
    status_code=status.HTTP_200_OK,
    summary="List verified emergency contacts",
    description="Retrieve verified national and state-specific emergency railway, police, and medical contacts.",
)
async def list_emergency_contacts(
    category: Optional[EmergencyCategory] = Query(None, description="Filter by emergency category"),
    repo: EmergencyRepository = Depends(get_emergency_repository),
) -> List[EmergencyContact]:
    return await repo.list_contacts(category)


@router.get(
    "/contacts/{contact_id}",
    response_model=EmergencyContact,
    status_code=status.HTTP_200_OK,
    summary="Get verified emergency contact details",
    description="Retrieve official verification date, coverage scope, operating hours, and channels.",
)
async def get_emergency_contact(
    contact_id: str,
    repo: EmergencyRepository = Depends(get_emergency_repository),
) -> EmergencyContact:
    contact = await repo.get_contact_by_id(contact_id)
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Emergency service '{contact_id}' not found in verified directory.",
        )
    return contact


@router.post(
    "/incidents",
    response_model=EmergencyIncident,
    status_code=status.HTTP_201_CREATED,
    summary="Log emergency incident",
    description="Record an emergency situation with passenger location, coach details, and optional trusted contact alert.",
)
async def report_emergency_incident(
    payload: EmergencyIncidentCreate,
    user_id: str = Depends(get_current_user_id),
    repo: EmergencyRepository = Depends(get_emergency_repository),
) -> EmergencyIncident:
    try:
        return await repo.create_incident(user_id, payload)
    except RuntimeError as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(err),
        )


@router.get(
    "/incidents",
    response_model=List[EmergencyIncident],
    status_code=status.HTTP_200_OK,
    summary="List passenger reported incidents",
    description="Retrieve history of emergency incident reports filed by the passenger.",
)
async def list_user_incidents(
    user_id: str = Depends(get_current_user_id),
    repo: EmergencyRepository = Depends(get_emergency_repository),
) -> List[EmergencyIncident]:
    return await repo.list_incidents_by_user(user_id)
