from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from httpx import ASGITransport, AsyncClient
from app.core.rate_limiter import clear_local_rate_limits
from app.main import app


@pytest.mark.asyncio
async def test_ops_health_endpoint_sanitized_no_secrets_or_pii():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/health/ops")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] in ("operational", "degraded")
    assert "database" in body
    assert "telemetry_provider" in body
    raw_text = res.text.lower()
    assert "mongodb+srv://" not in raw_text
    assert "railcore_key" not in raw_text
    assert "password" not in raw_text


@pytest.mark.asyncio
async def test_atomic_rate_limiter_enforces_429_with_retry_after():
    clear_local_rate_limits()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 5 allowed on forgot-password; 6th must return 429 + Retry-After
        for _ in range(5):
            r = await client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "nobody.ratelimit@example.in"},
            )
            assert r.status_code == 200

        blocked = await client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "nobody.ratelimit@example.in"},
        )
        assert blocked.status_code == 429
        assert int(blocked.headers.get("retry-after", "0")) >= 1
    clear_local_rate_limits()


@pytest.mark.asyncio
async def test_atomic_rate_limiter_uses_mongodb_find_one_and_update_when_connected():
    mock_db = MagicMock()
    mock_db.rate_limits.find_one_and_update = AsyncMock(return_value={"count": 61})
    with patch("app.core.rate_limiter.db_manager") as mock_mgr:
        mock_mgr.is_connected = True
        mock_mgr.db = mock_db
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/api/v1/family/shares/any_token")
        assert res.status_code == 429
        assert int(res.headers.get("retry-after", "0")) >= 1
        mock_db.rate_limits.find_one_and_update.assert_awaited_once()


@pytest.mark.asyncio
async def test_saved_places_user_isolation_and_crud():
    clear_local_rate_limits()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Unauthenticated rejected
        assert (await client.get("/api/v1/saved-places")).status_code == 401

        u1 = await client.post(
            "/api/v1/auth/register",
            json={"email": "places.a@example.in", "password": "Password123!", "display_name": "Alice"},
        )
        u2 = await client.post(
            "/api/v1/auth/register",
            json={"email": "places.b@example.in", "password": "Password123!", "display_name": "Bob"},
        )
        h1 = {"Authorization": f"Bearer {u1.json()['access_token']}"}
        h2 = {"Authorization": f"Bearer {u2.json()['access_token']}"}

        # User A saves a place
        create_res = await client.post(
            "/api/v1/saved-places",
            json={
                "id": "mys_palace",
                "title": "Mysore Palace",
                "station_code": "MYS",
                "category": "Heritage",
                "summary": "Historic royal residence",
            },
            headers=h1,
        )
        assert create_res.status_code == 201
        assert create_res.json()["station_code"] == "MYS"

        # User B list does not see User A's place and cannot delete it
        b_list = await client.get("/api/v1/saved-places", headers=h2)
        assert b_list.status_code == 200
        assert b_list.json() == []
        assert (await client.delete("/api/v1/saved-places/mys_palace", headers=h2)).status_code == 404

        # User A lists and deletes cleanly
        a_list = await client.get("/api/v1/saved-places", headers=h1)
        assert len(a_list.json()) == 1
        assert (await client.delete("/api/v1/saved-places/mys_palace", headers=h1)).status_code == 200
        assert (await client.get("/api/v1/saved-places", headers=h1)).json() == []
