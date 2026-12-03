import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_cookie_authenticated_mutation_rejects_untrusted_origin():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/logout",
            headers={
                "Cookie": "railguard_refresh_token=opaque-refresh-token",
                "Origin": "https://attacker.example",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Untrusted origin for cookie-authenticated request."


@pytest.mark.asyncio
async def test_cookie_authenticated_mutation_rejects_missing_origin():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/logout",
            headers={"Cookie": "railguard_refresh_token=opaque-refresh-token"},
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Untrusted origin for cookie-authenticated request."


@pytest.mark.asyncio
async def test_safe_get_with_auth_cookie_is_not_blocked_by_csrf_guard():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/health",
            headers={"Cookie": "railguard_access_token=opaque-access-token"},
        )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_cookie_authenticated_mutation_accepts_configured_origin():
    from unittest.mock import AsyncMock
    from app.repositories.user import get_user_repository

    fake_repo = type("FakeUserRepository", (), {})()
    fake_repo.revoke_session_by_token = AsyncMock(return_value=True)
    app.dependency_overrides[get_user_repository] = lambda: fake_repo

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/logout",
                headers={
                    "Cookie": "railguard_refresh_token=opaque-refresh-token",
                    "Origin": "http://localhost:3000",
                },
            )
        assert response.status_code == 200
        assert response.json()["status"] == "logged_out"
    finally:
        app.dependency_overrides.pop(get_user_repository, None)


@pytest.mark.asyncio
async def test_bearer_authenticated_mutation_is_not_blocked_by_cookie_csrf_guard():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/journeys",
            json={
                "train_number": "12951",
                "boarding_station_code": "MMCT",
                "destination_station_code": "NDLS",
                "journey_date": "2026-12-02",
            },
            headers={
                "Cookie": "railguard_access_token=stale-cookie-token",
                "Authorization": "Bearer bearer-token-present",
            },
        )

    # The request may fail authentication because the token is intentionally
    # invalid, but it must not be rejected by the CSRF origin middleware.
    assert response.status_code != 403
    assert response.json().get("detail") != "Untrusted origin for cookie-authenticated request."


@pytest.mark.asyncio
async def test_public_login_is_not_blocked_by_stale_auth_cookie():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.in", "password": "not-a-real-password"},
            headers={
                "Cookie": "railguard_access_token=stale-cookie-token",
                "X-Forwarded-For": "198.51.100.77",
            },
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


@pytest.mark.asyncio
async def test_refresh_with_body_token_ignores_stale_auth_cookie():
    from unittest.mock import AsyncMock
    from app.repositories.user import get_user_repository

    fake_repo = type("FakeUserRepository", (), {})()
    fake_repo.validate_refresh_session = AsyncMock(return_value=None)
    app.dependency_overrides[get_user_repository] = lambda: fake_repo

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": "explicit-body-token"},
                headers={"Cookie": "railguard_access_token=stale-access-cookie"},
            )
        assert response.status_code == 401
        assert response.json()["detail"] == "Refresh token expired or invalid."
    finally:
        app.dependency_overrides.pop(get_user_repository, None)


@pytest.mark.asyncio
async def test_cookie_only_refresh_requires_trusted_origin():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/refresh",
            headers={"Cookie": "railguard_refresh_token=cookie-refresh-token"},
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Untrusted origin for cookie-authenticated request."


@pytest.mark.asyncio
async def test_cookie_only_logout_requires_trusted_origin():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/logout",
            headers={"Cookie": "railguard_refresh_token=cookie-refresh-token"},
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Untrusted origin for cookie-authenticated request."
