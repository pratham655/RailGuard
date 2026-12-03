import pytest
from unittest.mock import patch
from httpx import ASGITransport, AsyncClient
from app.main import app
from app.core.security import create_access_token


@pytest.mark.asyncio
async def test_auth_registration_and_duplicate_handling():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "email": "priya.sharma@example.in",
            "password": "SecurePassword123!",
            "display_name": "Priya Sharma",
            "preferred_language": "hi",
        }

        # 1. Register successfully
        res = await client.post("/api/v1/auth/register", json=payload)
        assert res.status_code == 201
        data = res.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == "priya.sharma@example.in"
        assert data["user"]["display_name"] == "Priya Sharma"
        assert data["user"]["preferred_language"] == "hi"
        assert data["user"]["is_email_verified"] is False
        assert data["user"]["auth_provider"] == "local"

        # 2. Duplicate registration attempt should return 409 Conflict
        dup_res = await client.post("/api/v1/auth/register", json=payload)
        assert dup_res.status_code == 409
        assert "already exists" in dup_res.json()["detail"]


@pytest.mark.asyncio
async def test_auth_login_lifecycle_and_invalid_credentials():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Register user
        reg_payload = {
            "email": "amit.patel@example.in",
            "password": "Password456!",
            "display_name": "Amit Patel",
        }
        await client.post("/api/v1/auth/register", json=reg_payload)

        # 1. Successful login
        login_res = await client.post(
            "/api/v1/auth/login",
            json={"email": "amit.patel@example.in", "password": "Password456!"},
        )
        assert login_res.status_code == 200
        token_data = login_res.json()
        access_token = token_data["access_token"]
        refresh_token = token_data["refresh_token"]
        assert access_token is not None
        assert refresh_token is not None

        # 2. Invalid password
        bad_pw_res = await client.post(
            "/api/v1/auth/login",
            json={"email": "amit.patel@example.in", "password": "WrongPassword!"},
        )
        assert bad_pw_res.status_code == 401
        assert "Invalid email or password" in bad_pw_res.json()["detail"]

        # 3. Non-existent email
        unknown_res = await client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent@example.in", "password": "AnyPassword!"},
        )
        assert unknown_res.status_code == 401

        # 4. Refresh token flow (with rotation)
        refresh_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert refresh_res.status_code == 200
        refresh_data = refresh_res.json()
        assert "access_token" in refresh_data
        rotated_refresh_token = refresh_data["refresh_token"]
        assert rotated_refresh_token != refresh_token

        # Old refresh token cannot be replayed after rotation
        replay_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert replay_res.status_code == 401

        # 5. Logout and session revocation
        logout_res = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": rotated_refresh_token},
        )
        assert logout_res.status_code == 200

        # Subsequent refresh with revoked token should fail
        revoked_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": rotated_refresh_token},
        )
        assert revoked_res.status_code == 401


@pytest.mark.asyncio
async def test_auth_profile_preferences_and_account_deletion():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Register user
        reg_payload = {
            "email": "deepak.verma@example.in",
            "password": "Password789!",
            "display_name": "Deepak Verma",
        }
        reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
        access_token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        # 1. Fetch current profile
        me_res = await client.get("/api/v1/auth/me", headers=headers)
        assert me_res.status_code == 200
        assert me_res.json()["email"] == "deepak.verma@example.in"

        # 2. Update preferences
        update_payload = {
            "display_name": "Deepak V. (Updated)",
            "preferred_language": "ta",
            "notification_preferences": {
                "sms_alerts": True,
                "whatsapp_alerts": True,
                "delay_threshold_minutes": 20,
                "arrival_wake_up_lead_minutes": 60,
            },
            "accessibility_preferences": {
                "wheelchair_assistance_required": True,
                "high_contrast_ui": True,
                "large_text": True,
            },
        }
        put_res = await client.put("/api/v1/auth/me", json=update_payload, headers=headers)
        assert put_res.status_code == 200
        updated = put_res.json()
        assert updated["display_name"] == "Deepak V. (Updated)"
        assert updated["preferred_language"] == "ta"
        assert updated["notification_preferences"]["sms_alerts"] is True
        assert updated["accessibility_preferences"]["wheelchair_assistance_required"] is True

        # 3. Create a journey under this user
        journey_payload = {
            "train_number": "12951",
            "boarding_station_code": "MMCT",
            "destination_station_code": "NDLS",
            "journey_date": "2026-12-10",
        }
        j_res = await client.post("/api/v1/journeys", json=journey_payload, headers=headers)
        assert j_res.status_code == 201
        journey_id = j_res.json()["journey_id"]

        # 4. Account deletion (GDPR purge)
        del_res = await client.delete("/api/v1/auth/me", headers=headers)
        assert del_res.status_code == 200
        assert del_res.json()["status"] == "account_deleted"

        # 5. Accessing profile after deletion should fail
        me_after = await client.get("/api/v1/auth/me", headers=headers)
        assert me_after.status_code == 401

        # 6. Journey should be purged
        j_check = await client.get(f"/api/v1/journeys/{journey_id}", headers=headers)
        assert j_check.status_code == 401


@pytest.mark.asyncio
async def test_password_recovery_and_reset_flow():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Register user
        reg_payload = {
            "email": "kavita.nair@example.in",
            "password": "OldPassword123!",
            "display_name": "Kavita Nair",
        }
        await client.post("/api/v1/auth/register", json=reg_payload)

        # 1. Request password reset
        forgot_res = await client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "kavita.nair@example.in"},
        )
        assert forgot_res.status_code == 200
        dev_token = forgot_res.json().get("dev_reset_token")
        assert dev_token is not None

        # 2. Reset password using token
        reset_res = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": dev_token, "new_password": "NewSecurePassword999!"},
        )
        assert reset_res.status_code == 200

        # 3. Old password should fail
        old_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "kavita.nair@example.in", "password": "OldPassword123!"},
        )
        assert old_login.status_code == 401

        # 4. New password succeeds
        new_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "kavita.nair@example.in", "password": "NewSecurePassword999!"},
        )
        assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_google_oauth_login_and_account_provisioning():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Mock Google tokeninfo verification to avoid external network calls during unit test
        mock_google_info = {
            "google_sub": "google_uid_987654321",
            "email": "raj.kumar@gmail.com",
            "display_name": "Raj Kumar",
            "email_verified": True,
        }

        with patch("app.api.v1.endpoints.auth.verify_google_id_token", return_value=mock_google_info):
            # 1. Google sign-in provisions account
            res = await client.post(
                "/api/v1/auth/google",
                json={"id_token": "valid_mock_google_token", "preferred_language": "mr"},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["user"]["email"] == "raj.kumar@gmail.com"
            assert data["user"]["auth_provider"] == "google"
            assert data["user"]["is_email_verified"] is True
            assert data["user"]["preferred_language"] == "mr"

        # 2. Google sign-in with invalid token should return 401
        with patch("app.api.v1.endpoints.auth.verify_google_id_token", return_value=None):
            bad_res = await client.post(
                "/api/v1/auth/google",
                json={"id_token": "invalid_or_expired_token"},
            )
            assert bad_res.status_code == 401


@pytest.mark.asyncio
async def test_guest_browsing_remains_unrestricted():
    """Verify that unauthenticated guests can search trains, inspect routes, and query stations."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Train search without credentials
        trains_res = await client.get("/api/v1/trains/search?q=20607")
        assert trains_res.status_code == 200
        assert len(trains_res.json()["results"]) >= 1

        # 2. Train route inspection without credentials
        route_res = await client.get("/api/v1/trains/20607/route")
        assert route_res.status_code == 200

        # 3. Station search without credentials
        station_res = await client.get("/api/v1/stations/search?q=Chennai")
        assert station_res.status_code == 200

        # 4. Emergency contacts without credentials
        em_res = await client.get("/api/v1/emergency/contacts")
        assert em_res.status_code == 200


@pytest.mark.asyncio
async def test_protected_routes_require_authentication():
    """Verify that attempting to create personal journeys without credentials raises 401."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create journey without any auth header or token
        payload = {
            "train_number": "12951",
            "boarding_station_code": "MMCT",
            "destination_station_code": "NDLS",
            "journey_date": "2026-12-15",
        }
        res = await client.post("/api/v1/journeys", json=payload)
        assert res.status_code == 401
        assert "Authentication required" in res.json()["detail"]

        # Listing personal journeys without credentials should also raise 401
        list_res = await client.get("/api/v1/journeys")
        assert list_res.status_code == 401


@pytest.mark.asyncio
async def test_google_oauth_rejects_unverified_email():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        unverified_google_info = {
            "google_sub": "google_uid_unverified_123",
            "email": "unverified.user@gmail.com",
            "display_name": "Unverified User",
            "email_verified": False,
        }

        with patch(
            "app.api.v1.endpoints.auth.verify_google_id_token",
            return_value=unverified_google_info,
        ):
            response = await client.post(
                "/api/v1/auth/google",
                json={"id_token": "mock_unverified_token"},
            )

        assert response.status_code == 401
        assert response.json()["detail"] == "Google account email must be verified."


@pytest.mark.asyncio
async def test_refresh_endpoint_is_rate_limited_before_token_validation():
    from uuid import uuid4

    transport = ASGITransport(app=app)
    # Use a unique client identity so this assertion is isolated from other
    # tests and from prior MongoDB-backed rate-limit buckets.
    headers = {"X-Forwarded-For": f"198.51.100.{uuid4().int % 200 + 1}"}
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        responses = []
        for _ in range(10):
            responses.append(
                await client.post(
                    "/api/v1/auth/refresh",
                    json={"refresh_token": "invalid-refresh-token"},
                    headers=headers,
                )
            )
        assert all(response.status_code == 401 for response in responses)

        limited = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid-refresh-token"},
            headers=headers,
        )
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) > 0


@pytest.mark.asyncio
async def test_logout_immediately_revokes_access_token():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        registration = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "session-revoke@example.in",
                "password": "SecurePassword123!",
                "display_name": "Session Revocation",
            },
        )
        assert registration.status_code == 201
        tokens = registration.json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        before_logout = await client.get("/api/v1/auth/me", headers=headers)
        assert before_logout.status_code == 200

        logout = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert logout.status_code == 200

        after_logout = await client.get("/api/v1/auth/me", headers=headers)
        assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_access_token_without_session_claim_is_rejected():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        registration = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "legacy-token@example.in",
                "password": "SecurePassword123!",
                "display_name": "Legacy Token",
            },
        )
        assert registration.status_code == 201
        user_id = registration.json()["user"]["user_id"]
        legacy_token = create_access_token(
            user_id=user_id,
            email="legacy-token@example.in",
        )
        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {legacy_token}"},
        )
        assert response.status_code == 401
