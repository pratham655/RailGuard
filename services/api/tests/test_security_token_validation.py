import base64
import hashlib
import hmac
import json
import time

import pytest

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token


def _signed_token(header: dict, payload: dict) -> str:
    def encode(value: dict) -> str:
        raw = json.dumps(value, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    unsigned = f"{encode(header)}.{encode(payload)}"
    signature = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        unsigned.encode("ascii"),
        hashlib.sha256,
    ).digest()
    signature_b64 = base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
    return f"{unsigned}.{signature_b64}"


def _payload(**overrides) -> dict:
    now = int(time.time())
    payload = {
        "sub": "usr_security_test",
        "email": "security-test@example.in",
        "iat": now,
        "exp": now + 300,
        "type": "access",
        "sid": "sess_security_test",
    }
    payload.update(overrides)
    return payload


def test_valid_access_token_decodes():
    token = create_access_token(
        "usr_security_test",
        "security-test@example.in",
        extra_claims={"sid": "sess_security_test"},
    )
    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["type"] == "access"


@pytest.mark.parametrize(
    "header",
    [
        {"alg": "none", "typ": "JWT"},
        {"alg": "HS384", "typ": "JWT"},
        {"alg": "HS256", "typ": "NOT-JWT"},
        {},
    ],
)
def test_rejects_unexpected_jwt_header(header):
    token = _signed_token(header, _payload())
    assert decode_access_token(token) is None


def test_rejects_non_access_token_type():
    token = _signed_token(
        {"alg": "HS256", "typ": "JWT"},
        _payload(type="refresh"),
    )
    assert decode_access_token(token) is None


@pytest.mark.parametrize(
    "payload",
    [
        _payload_without_exp := {
            "sub": "usr_security_test",
            "email": "security-test@example.in",
            "iat": int(time.time()),
            "type": "access",
            "sid": "sess_security_test",
        },
        _payload(sub=None),
        _payload(type=None),
        _payload(exp="not-a-timestamp"),
    ],
)
def test_rejects_missing_or_invalid_required_claims(payload):
    token = _signed_token({"alg": "HS256", "typ": "JWT"}, payload)
    assert decode_access_token(token) is None


def test_rejects_expired_access_token():
    token = _signed_token(
        {"alg": "HS256", "typ": "JWT"},
        _payload(exp=int(time.time()) - 10),
    )
    assert decode_access_token(token) is None
