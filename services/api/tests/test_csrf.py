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
