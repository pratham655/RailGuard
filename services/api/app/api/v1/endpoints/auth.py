import logging
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response, status

from app.core.config import settings
from app.core.rate_limiter import enforce_rate_limit
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_secure_token,
    hash_password,
    verify_google_id_token,
    verify_password,
)
from app.repositories.user import UserRepository, get_user_repository
from app.schemas.user import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    GoogleAuthPayload,
    RefreshTokenRequest,
    ResetPasswordRequest,
    UserLogin,
    UserProfileUpdate,
    UserRegister,
    UserResponse,
    VerifyEmailRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter()

def _require_trusted_cookie_origin(request: Request) -> None:
    """Protect requests that authenticate via an ambient refresh cookie."""
    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    allowed_origins = {
        item.strip().rstrip("/") for item in settings.ALLOWED_ORIGINS
    }
    if not origin or origin not in allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Untrusted origin for cookie-authenticated request.",
        )

# ---------------------------------------------------------------------------
# Multi-Worker-Safe Atomic Rate Limiter for Auth Endpoints
# ---------------------------------------------------------------------------


async def check_auth_rate_limit(request: Request, max_requests: int = 10, window_seconds: int = 60):
    """Enforce atomic rate limits per client IP on sensitive authentication routes."""
    await enforce_rate_limit(
        scope="auth",
        request=request,
        max_requests=max_requests,
        window_seconds=window_seconds,
        detail="Too many authentication attempts. Please wait a minute before retrying.",
    )


# ---------------------------------------------------------------------------
# Auth Dependencies: Current User Extraction
# ---------------------------------------------------------------------------

async def get_optional_current_user(
    authorization: Optional[str] = Header(None),
    railguard_access_token: Optional[str] = Cookie(None),
    repo: UserRepository = Depends(get_user_repository),
) -> Optional[UserResponse]:
    """Extract authenticated user if credentials are provided, or return None for guests."""
    token: Optional[str] = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:].strip()
    elif railguard_access_token:
        token = railguard_access_token.strip()

    if not token:
        return None

    payload = decode_access_token(token)
    if not payload:
        return None

    user_id = payload.get("sub")
    session_id = payload.get("sid")
    if not user_id or not session_id:
        return None

    if not await repo.is_session_active(session_id, user_id):
        return None

    user_dict = await repo.get_by_id(user_id)
    if not user_dict or not user_dict.get("is_active", True):
        return None

    return repo._to_user_response(user_dict)


async def get_current_user(
    user: Optional[UserResponse] = Depends(get_optional_current_user),
) -> UserResponse:
    """Enforce authentication. Raises 401 Unauthorized for guests."""
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in to access this feature.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


# Helper to attach HttpOnly secure cookies
def _set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: Optional[str] = None,
):
    # Determine secure cookie flag (True in production, False in local dev without HTTPS)
    is_secure = settings.ENVIRONMENT.lower() == "production"

    response.set_cookie(
        key="railguard_access_token",
        value=access_token,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        max_age=900,  # 15 minutes
        path="/",
    )
    if refresh_token:
        response.set_cookie(
            key="railguard_refresh_token",
            value=refresh_token,
            httponly=True,
            secure=is_secure,
            samesite="lax",
            max_age=30 * 86400,  # 30 days
            path="/",
        )


def _clear_auth_cookies(response: Response):
    response.delete_cookie("railguard_access_token", path="/")
    response.delete_cookie("railguard_refresh_token", path="/")


# ---------------------------------------------------------------------------
# Authentication Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register new passenger account",
)
async def register(
    payload: UserRegister,
    request: Request,
    response: Response,
    repo: UserRepository = Depends(get_user_repository),
) -> AuthTokenResponse:
    await check_auth_rate_limit(request, max_requests=6, window_seconds=60)

    # Check for existing account
    existing = await repo.get_by_email(payload.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    pwd_hash = hash_password(payload.password)
    verification_token = generate_secure_token("ver")

    user_dict = await repo.create_local_user(
        payload=payload,
        password_hash=pwd_hash,
        verification_token=verification_token,
    )

    # Create the backing session before issuing a session-bound access token.
    refresh_token = generate_secure_token("rfs")
    user_agent = request.headers.get("user-agent", "")
    client_ip = request.client.host if request.client else ""
    session = await repo.create_session(
        user_id=user_dict["user_id"],
        refresh_token=refresh_token,
        user_agent=user_agent,
        ip_address=client_ip,
    )
    access_token = create_access_token(
        user_id=user_dict["user_id"],
        email=user_dict["email"],
        extra_claims={"sid": session["session_id"]},
    )

    _set_auth_cookies(response, access_token, refresh_token)

    return AuthTokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in_seconds=900,
        refresh_token=refresh_token,
        user=repo._to_user_response(user_dict),
    )


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Authenticate passenger with email and password",
)
async def login(
    payload: UserLogin,
    request: Request,
    response: Response,
    repo: UserRepository = Depends(get_user_repository),
) -> AuthTokenResponse:
    await check_auth_rate_limit(request, max_requests=10, window_seconds=60)

    user_dict = await repo.get_by_email(payload.email)
    if not user_dict or not user_dict.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Check if user registered via Google OAuth without a password
    if not user_dict.get("password_hash"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This account was created with Google Sign-In. Please sign in with Google.",
        )

    if not verify_password(payload.password, user_dict["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    refresh_token = generate_secure_token("rfs")
    user_agent = request.headers.get("user-agent", "")
    client_ip = request.client.host if request.client else ""
    session = await repo.create_session(
        user_id=user_dict["user_id"],
        refresh_token=refresh_token,
        user_agent=user_agent,
        ip_address=client_ip,
    )
    access_token = create_access_token(
        user_id=user_dict["user_id"],
        email=user_dict["email"],
        extra_claims={"sid": session["session_id"]},
    )

    _set_auth_cookies(response, access_token, refresh_token)

    return AuthTokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in_seconds=900,
        refresh_token=refresh_token,
        user=repo._to_user_response(user_dict),
    )


@router.post(
    "/google",
    response_model=AuthTokenResponse,
    summary="Authenticate passenger via Google OAuth 2.0 / OpenID Connect",
)
async def google_auth(
    payload: GoogleAuthPayload,
    request: Request,
    response: Response,
    repo: UserRepository = Depends(get_user_repository),
) -> AuthTokenResponse:
    await check_auth_rate_limit(request, max_requests=15, window_seconds=60)

    google_data = await verify_google_id_token(payload.id_token)
    if not google_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google identity token.",
        )
    if google_data.get("email_verified") is not True:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google account email must be verified.",
        )

    google_sub = google_data["google_sub"]
    email = google_data["email"]
    display_name = google_data.get("display_name", email.split("@")[0])

    # Check if user already exists by google_sub or email
    user_dict = await repo.get_by_google_sub(google_sub)
    if not user_dict:
        user_dict = await repo.get_by_email(email)
        if user_dict:
            # Link Google sub to existing account
            user_dict = await repo.link_google_account(user_dict["user_id"], google_sub)
        else:
            # Provision new account via Google
            user_dict = await repo.create_google_user(
                email=email,
                display_name=display_name,
                google_sub=google_sub,
                preferred_language=payload.preferred_language or "en",
            )

    if not user_dict or not user_dict.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Passenger account is inactive or disabled.",
        )

    refresh_token = generate_secure_token("rfs")
    user_agent = request.headers.get("user-agent", "")
    client_ip = request.client.host if request.client else ""
    session = await repo.create_session(
        user_id=user_dict["user_id"],
        refresh_token=refresh_token,
        user_agent=user_agent,
        ip_address=client_ip,
    )
    access_token = create_access_token(
        user_id=user_dict["user_id"],
        email=user_dict["email"],
        extra_claims={"sid": session["session_id"]},
    )

    _set_auth_cookies(response, access_token, refresh_token)

    return AuthTokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in_seconds=900,
        refresh_token=refresh_token,
        user=repo._to_user_response(user_dict),
    )


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    summary="Refresh access token using active session",
)
async def refresh_token(
    request: Request,
    payload: Optional[RefreshTokenRequest] = None,
    railguard_refresh_token: Optional[str] = Cookie(None),
    response: Response = None,
    repo: UserRepository = Depends(get_user_repository),
) -> AuthTokenResponse:
    await check_auth_rate_limit(request, max_requests=10, window_seconds=60)
    body_token = payload.refresh_token if (payload and payload.refresh_token) else None
    if not body_token and railguard_refresh_token:
        _require_trusted_cookie_origin(request)
    token = body_token or railguard_refresh_token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required.",
        )

    session = await repo.validate_refresh_session(token)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired or invalid.",
        )

    user_dict = await repo.get_by_id(session["user_id"])
    if not user_dict or not user_dict.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive.",
        )

    new_refresh_token = generate_secure_token("rfs")
    rotated = await repo.rotate_refresh_session(
        session_id=session["session_id"],
        old_refresh_token=token,
        new_refresh_token=new_refresh_token,
    )
    if not rotated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired or already rotated.",
        )
    access_token = create_access_token(
        user_id=user_dict["user_id"],
        email=user_dict["email"],
        extra_claims={"sid": rotated["session_id"]},
    )

    if response:
        _set_auth_cookies(response, access_token, new_refresh_token)

    return AuthTokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in_seconds=900,
        refresh_token=new_refresh_token,
        user=repo._to_user_response(user_dict),
    )


@router.post(
    "/logout",
    summary="Revoke session and clear cookies",
)
async def logout(
    request: Request,
    payload: Optional[RefreshTokenRequest] = None,
    railguard_refresh_token: Optional[str] = Cookie(None),
    response: Response = None,
    repo: UserRepository = Depends(get_user_repository),
):
    body_token = payload.refresh_token if (payload and payload.refresh_token) else None
    if not body_token and railguard_refresh_token:
        _require_trusted_cookie_origin(request)
    token = body_token or railguard_refresh_token
    if token:
        await repo.revoke_session_by_token(token)

    if response:
        _clear_auth_cookies(response)

    return {"status": "logged_out", "message": "Session successfully revoked."}


@router.post(
    "/verify-email",
    summary="Verify passenger email address",
)
async def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    repo: UserRepository = Depends(get_user_repository),
):
    await check_auth_rate_limit(request, max_requests=5, window_seconds=60)
    success = await repo.verify_email_with_token(payload.token)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired email verification token.",
        )
    return {"status": "verified", "message": "Email address verified successfully."}


@router.post(
    "/forgot-password",
    summary="Initiate secure password reset",
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    repo: UserRepository = Depends(get_user_repository),
):
    await check_auth_rate_limit(request, max_requests=5, window_seconds=60)

    user_dict = await repo.get_by_email(payload.email)
    # Always return success to prevent email enumeration timing attacks
    if user_dict and user_dict.get("is_active", True):
        reset_token = generate_secure_token("rst")
        await repo.create_password_reset(user_dict["user_id"], reset_token)
        logger.info("Password reset token generated for user %s", user_dict["user_id"])
        # In a staging/dev environment, return or log token for automated verification
        return {
            "status": "reset_email_queued",
            "message": "If an account exists with this email, password reset instructions have been dispatched.",
            "dev_reset_token": reset_token if settings.ENVIRONMENT != "production" else None,
        }

    return {
        "status": "reset_email_queued",
        "message": "If an account exists with this email, password reset instructions have been dispatched.",
    }


@router.post(
    "/reset-password",
    summary="Reset password using valid reset token",
)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    repo: UserRepository = Depends(get_user_repository),
):
    await check_auth_rate_limit(request, max_requests=5, window_seconds=60)

    user_id = await repo.consume_password_reset(payload.token)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    new_hash = hash_password(payload.new_password)
    await repo.update_password(user_id, new_hash)
    # Revoke all existing sessions on password change for security
    await repo.revoke_all_user_sessions(user_id)

    return {"status": "password_updated", "message": "Password updated successfully. Please sign in with your new password."}


# ---------------------------------------------------------------------------
# Authenticated Profile Management
# ---------------------------------------------------------------------------

@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get authenticated passenger profile",
)
async def get_me(
    current_user: UserResponse = Depends(get_current_user),
) -> UserResponse:
    return current_user


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update passenger profile, notifications & preferences",
)
async def update_me(
    payload: UserProfileUpdate,
    current_user: UserResponse = Depends(get_current_user),
    repo: UserRepository = Depends(get_user_repository),
) -> UserResponse:
    updates = {}
    if payload.display_name is not None:
        updates["display_name"] = payload.display_name.strip()
    if payload.preferred_language is not None:
        updates["preferred_language"] = payload.preferred_language
    if payload.notification_preferences is not None:
        updates["notification_preferences"] = payload.notification_preferences.model_dump()
    if payload.accessibility_preferences is not None:
        updates["accessibility_preferences"] = payload.accessibility_preferences.model_dump()

    updated_user = await repo.update_profile(current_user.user_id, updates)
    return repo._to_user_response(updated_user)


@router.delete(
    "/me",
    summary="Delete passenger account and purge associated personal data",
)
async def delete_me(
    response: Response,
    current_user: UserResponse = Depends(get_current_user),
    repo: UserRepository = Depends(get_user_repository),
):
    await repo.delete_user_and_purge_data(current_user.user_id)
    _clear_auth_cookies(response)
    return {
        "status": "account_deleted",
        "message": "Passenger account, journey history, and active sessions have been permanently purged.",
    }
