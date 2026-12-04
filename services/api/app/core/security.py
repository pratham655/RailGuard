import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from typing import Any, Dict, Optional, Tuple

from app.core.config import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Password Hashing (RFC 7914 scrypt: OWASP Recommended Memory-Hard KDF)
# Format: $scrypt$ln=<log_n>,r=<r>,p=<p>$<salt_b64>$<hash_b64>
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Hash password using scrypt (memory-hard, resistant to GPU/ASIC attacks)."""
    salt = secrets.token_bytes(16)
    # n=16384 (2^14), r=8, p=1 (standard OWASP recommendation for interactive logins)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
        maxmem=32 * 1024 * 1024,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    hash_b64 = base64.b64encode(derived).decode("ascii")
    return f"$scrypt$ln=14,r=8,p=1${salt_b64}${hash_b64}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against scrypt hash with constant-time comparison."""
    try:
        parts = hashed_password.split("$")
        if len(parts) != 5 or parts[1] != "scrypt":
            return False

        params = parts[2]  # ln=14,r=8,p=1
        salt_b64 = parts[3]
        hash_b64 = parts[4]

        # Parse parameters
        param_dict = dict(item.split("=") for item in params.split(","))
        n = 2 ** int(param_dict.get("ln", 14))
        r = int(param_dict.get("r", 8))
        p = int(param_dict.get("p", 1))

        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected_hash = base64.b64decode(hash_b64.encode("ascii"))

        computed = hashlib.scrypt(
            plain_password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            maxmem=32 * 1024 * 1024,
        )

        return hmac.compare_digest(computed, expected_hash)
    except Exception as exc:
        logger.warning("Error verifying password hash: %s", exc)
        return False


# ---------------------------------------------------------------------------
# JWT Creation & Verification (RFC 7519 HMAC-SHA256)
# ---------------------------------------------------------------------------

def _b64url_encode(data: bytes) -> str:
    """Encode bytes to standard URL-safe Base64 without padding."""
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(data_str: str) -> bytes:
    """Decode URL-safe Base64 string with automatic padding restoration."""
    padding = 4 - (len(data_str) % 4)
    if padding != 4:
        data_str += "=" * padding
    return base64.urlsafe_b64decode(data_str.encode("ascii"))


def create_access_token(
    user_id: str,
    email: str,
    expires_delta_seconds: int = 900,  # 15 minutes
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Create a signed JWT access token using HMAC-SHA256."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "email": email,
        "iat": now,
        "exp": now + expires_delta_seconds,
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)

    header_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")

    unsigned_token = f"{_b64url_encode(header_bytes)}.{_b64url_encode(payload_bytes)}"
    signature = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        unsigned_token.encode("ascii"),
        hashlib.sha256,
    ).digest()

    return f"{unsigned_token}.{_b64url_encode(signature)}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode an HS256 JWT and enforce the access-token header and claim contract."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None

        header_b64, payload_b64, signature_b64 = parts
        unsigned_token = f"{header_b64}.{payload_b64}"

        # Verify signature in constant time before trusting any token content.
        expected_sig = hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            unsigned_token.encode("ascii"),
            hashlib.sha256,
        ).digest()
        actual_sig = _b64url_decode(signature_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None

        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if not isinstance(header, dict) or not isinstance(payload, dict):
            return None

        # This verifier issues and accepts only HS256 access tokens. Never infer
        # the accepted algorithm from an untrusted JWT header.
        if header.get("alg") != "HS256" or header.get("typ") != "JWT":
            return None
        if payload.get("type") != "access":
            return None

        subject = payload.get("sub")
        expires_at = payload.get("exp")
        issued_at = payload.get("iat")
        if not isinstance(subject, str) or not subject.strip():
            return None
        if type(expires_at) is not int or type(issued_at) is not int:
            return None

        now = int(time.time())
        if expires_at <= now or issued_at > now:
            return None

        return payload
    except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.debug("Failed decoding access token: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Refresh Tokens & Secure Opaque Tokens
# ---------------------------------------------------------------------------

def generate_secure_token(prefix: str = "tok") -> str:
    """Generate a high-entropy URL-safe token."""
    raw = secrets.token_urlsafe(32)
    return f"{prefix}_{raw}"


def hash_token(token: str) -> str:
    """Hash an opaque token using SHA-256 for secure database lookup."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Google OAuth 2.0 / OpenID Connect ID Token Verification
# ---------------------------------------------------------------------------

async def verify_google_id_token(id_token: str) -> Optional[Dict[str, Any]]:
    """Validate a Google OpenID Connect ID token using Google's tokeninfo API."""
    import httpx

    try:
        url = "https://oauth2.googleapis.com/tokeninfo"
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url, params={"id_token": id_token})
            if resp.status_code != 200:
                logger.warning("Google tokeninfo returned status %d: %s", resp.status_code, resp.text)
                return None
            info = resp.json()

        # Validate standard OpenID claims
        issuer = info.get("iss", "")
        if issuer not in ("accounts.google.com", "https://accounts.google.com"):
            logger.warning("Invalid Google token issuer: %s", issuer)
            return None

        # Expiry check
        exp = int(info.get("exp", 0))
        if exp < int(time.time()):
            logger.warning("Google token expired at %d", exp)
            return None

        # Audience validation is mandatory: without an expected client ID, do not
        # accept Google identity tokens because their intended application is unknown.
        expected_audience = (settings.GOOGLE_CLIENT_ID or "").strip()
        if not expected_audience:
            logger.error("Google OAuth is disabled because GOOGLE_CLIENT_ID is not configured.")
            return None
        aud = info.get("aud", "")
        if aud != expected_audience:
            logger.warning("Google token audience mismatch.")
            return None

        email = info.get("email")
        sub = info.get("sub")
        if not email or not sub:
            return None

        return {
            "google_sub": sub,
            "email": email,
            "display_name": info.get("name") or email.split("@")[0],
            "email_verified": info.get("email_verified") in (True, "true"),
        }
    except Exception as exc:
        logger.error("Exception during Google ID token verification: %s", exc)
        return None
