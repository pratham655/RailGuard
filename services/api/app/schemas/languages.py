from typing import List, Optional
from pydantic import BaseModel, Field


class LanguageInfo(BaseModel):
    code: str = Field(..., description="ISO 639-1 language code (e.g. 'en', 'hi', 'kn')")
    name: str = Field(..., description="English name of the language")
    native_name: str = Field(..., description="Native script representation")
    direction: str = Field(default="ltr", description="'ltr' or 'rtl'")
    is_scheduled_indian_language: bool = True
    voice_support_available: bool = Field(
        default=False,
        description="Whether voice interaction is currently implemented and enabled for this language.",
    )


class UserLanguagePreference(BaseModel):
    user_id: str
    selected_language_code: str = "en"
    updated_at_utc: str


class UpdateLanguagePayload(BaseModel):
    language_code: str = Field(..., min_length=2, max_length=5, description="Language code (e.g. 'hi')")
