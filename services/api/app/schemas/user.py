from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

EMAIL_REGEX = r"^[\w\.\+\-]+@[a-zA-Z0-9\.\-]+\.[a-zA-Z]{2,}$"


class NotificationPreferences(BaseModel):
    sms_alerts: bool = False
    whatsapp_alerts: bool = False
    delay_threshold_minutes: int = Field(default=15, ge=5, le=120)
    arrival_wake_up_lead_minutes: int = Field(default=45, ge=10, le=120)


class AccessibilityPreferences(BaseModel):
    wheelchair_assistance_required: bool = False
    high_contrast_ui: bool = False
    large_text: bool = False


class UserRegister(BaseModel):
    email: str = Field(..., pattern=EMAIL_REGEX, description="Valid email address")
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=2, max_length=64)
    preferred_language: str = Field(default="en", max_length=10)


class UserLogin(BaseModel):
    email: str = Field(..., pattern=EMAIL_REGEX)
    password: str


class GoogleAuthPayload(BaseModel):
    id_token: str = Field(..., description="Google OAuth 2.0 / OpenID Connect ID token")
    preferred_language: Optional[str] = "en"


class UserProfileUpdate(BaseModel):
    display_name: Optional[str] = Field(None, min_length=2, max_length=64)
    preferred_language: Optional[str] = Field(None, max_length=10)
    notification_preferences: Optional[NotificationPreferences] = None
    accessibility_preferences: Optional[AccessibilityPreferences] = None


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., pattern=EMAIL_REGEX)


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class UserResponse(BaseModel):
    user_id: str
    email: str
    display_name: str
    auth_provider: str  # "local" | "google"
    is_email_verified: bool
    preferred_language: str
    notification_preferences: NotificationPreferences
    accessibility_preferences: AccessibilityPreferences
    created_at_utc: str


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int = 900
    refresh_token: Optional[str] = None
    user: UserResponse


class UserInDB(BaseModel):
    user_id: str
    email: str
    normalized_email: str
    display_name: str
    password_hash: Optional[str] = None
    auth_provider: str = "local"  # "local" | "google"
    google_sub: Optional[str] = None
    is_email_verified: bool = False
    verification_token_hash: Optional[str] = None
    verification_token_expires_utc: Optional[str] = None
    preferred_language: str = "en"
    notification_preferences: NotificationPreferences = Field(default_factory=NotificationPreferences)
    accessibility_preferences: AccessibilityPreferences = Field(default_factory=AccessibilityPreferences)
    created_at_utc: str
    updated_at_utc: str
    is_active: bool = True
