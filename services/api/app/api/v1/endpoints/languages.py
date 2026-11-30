from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.schemas.languages import LanguageInfo, UpdateLanguagePayload, UserLanguagePreference

router = APIRouter()

# 12 Initial Indian Language Priorities + Extensible architecture
SUPPORTED_LANGUAGES: List[LanguageInfo] = [
    LanguageInfo(code="en", name="English", native_name="English", direction="ltr", is_scheduled_indian_language=False, voice_support_available=True),
    LanguageInfo(code="hi", name="Hindi", native_name="हिन्दी", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="kn", name="Kannada", native_name="ಕನ್ನಡ", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="ta", name="Tamil", native_name="தமிழ்", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="te", name="Telugu", native_name="తెలుగు", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="ml", name="Malayalam", native_name="മലയാളം", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="mr", name="Marathi", native_name="मराठी", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="bn", name="Bengali", native_name="বাংলা", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="gu", name="Gujarati", native_name="ગુજરાતી", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="pa", name="Punjabi", native_name="ਪੰਜਾਬੀ", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="or", name="Odia", native_name="ଓଡ଼ିଆ", direction="ltr", is_scheduled_indian_language=True, voice_support_available=True),
    LanguageInfo(code="ur", name="Urdu", native_name="اردو", direction="rtl", is_scheduled_indian_language=True, voice_support_available=True),
]

_user_language_preferences: Dict[str, str] = {}


def get_current_user_id(x_passenger_id: Optional[str] = Header(None)) -> str:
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
) -> UserLanguagePreference:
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
) -> UserLanguagePreference:
    code = payload.language_code.strip().lower()
    if not any(lang.code == code for lang in SUPPORTED_LANGUAGES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Language '{code}' is not supported. Supported codes: {[l.code for l in SUPPORTED_LANGUAGES]}",
        )

    _user_language_preferences[user_id] = code
    return UserLanguagePreference(
        user_id=user_id,
        selected_language_code=code,
        updated_at_utc=datetime.now(timezone.utc).isoformat(),
    )
