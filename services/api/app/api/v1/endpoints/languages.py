from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.api.v1.endpoints.auth import get_optional_current_user
from app.core.config import settings
from app.repositories.user import UserRepository, get_user_repository
from app.schemas.languages import LanguageInfo, UpdateLanguagePayload, UserLanguagePreference
from app.schemas.user import UserResponse

router = APIRouter()

# Text localization is available; voice interaction is not currently shipped.
SUPPORTED_LANGUAGES: List[LanguageInfo] = [
    LanguageInfo(code="en", name="English", native_name="English", direction="ltr", is_scheduled_indian_language=False, voice_support_available=False),
    LanguageInfo(code="hi", name="Hindi", native_name="हिन्दी", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="kn", name="Kannada", native_name="ಕನ್ನಡ", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="ta", name="Tamil", native_name="தமிழ்", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="te", name="Telugu", native_name="తెలుగు", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="ml", name="Malayalam", native_name="മലയാളം", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="mr", name="Marathi", native_name="मराठी", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="bn", name="Bengali", native_name="বাংলা", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="gu", name="Gujarati", native_name="ગુજરાતી", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="pa", name="Punjabi", native_name="ਪੰਜਾਬੀ", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="or", name="Odia", native_name="ଓଡ଼ିଆ", direction="ltr", is_scheduled_indian_language=True, voice_support_available=False),
    LanguageInfo(code="ur", name="Urdu", native_name="اردو", direction="rtl", is_scheduled_indian_language=True, voice_support_available=False),
]

_user_language_preferences: Dict[str, str] = {}


def get_current_user_id(
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    x_passenger_id: Optional[str] = Header(None),
) -> str:
    if current_user:
        return current_user.user_id
    if settings.ENVIRONMENT.strip().lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access passenger language preferences.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return x_passenger_id.strip() if x_passenger_id and x_passenger_id.strip() else "passenger_default"


@router.get(
    "",
    response_model=List[LanguageInfo],
    status_code=status.HTTP_200_OK,
    summary="List supported languages",
    description="Retrieve all 12 initial supported Indian languages with native scripts and text directions.",
)
async def list_languages() -> List[LanguageInfo]:
    return SUPPORTED_LANGUAGES


@router.get(
    "/preferences/me",
    response_model=UserLanguagePreference,
    status_code=status.HTTP_200_OK,
    summary="Get user language preference",
    description="Retrieve current user's active interface language selection.",
)
async def get_user_language(
    user_id: str = Depends(get_current_user_id),
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    repo: UserRepository = Depends(get_user_repository),
) -> UserLanguagePreference:
    if current_user:
        user = await repo.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Passenger account not found.")
        selected = user.get("preferred_language", "en")
    else:
        selected = _user_language_preferences.get(user_id, "en")
    return UserLanguagePreference(
        user_id=user_id,
        selected_language_code=selected,
        updated_at_utc=datetime.now(timezone.utc).isoformat(),
    )


@router.patch(
    "/preferences/me",
    response_model=UserLanguagePreference,
    status_code=status.HTTP_200_OK,
    summary="Update user language preference",
    description="Update active interface language code across sessions.",
)
async def update_user_language(
    payload: UpdateLanguagePayload,
    user_id: str = Depends(get_current_user_id),
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    repo: UserRepository = Depends(get_user_repository),
) -> UserLanguagePreference:
    code = payload.language_code.strip().lower()
    if not any(lang.code == code for lang in SUPPORTED_LANGUAGES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Language '{code}' is not supported. Supported codes: {[l.code for l in SUPPORTED_LANGUAGES]}",
        )

    if current_user:
        updated_user = await repo.update_profile(user_id, {"preferred_language": code})
        if not updated_user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Passenger account not found.")
    else:
        # Explicit development/test identities remain isolated in process-local storage.
        _user_language_preferences[user_id] = code
    return UserLanguagePreference(
        user_id=user_id,
        selected_language_code=code,
        updated_at_utc=datetime.now(timezone.utc).isoformat(),
    )
