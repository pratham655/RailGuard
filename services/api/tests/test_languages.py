import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_list_languages_contains_12_indian_languages():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/languages")
        assert response.status_code == 200
        languages = response.json()
        assert len(languages) >= 12

        codes = [l["code"] for l in languages]
        assert "en" in codes
        assert "hi" in codes  # Hindi
        assert "kn" in codes  # Kannada
        assert "ta" in codes  # Tamil
        assert "te" in codes  # Telugu
        assert "ml" in codes  # Malayalam
        assert "mr" in codes  # Marathi
        assert "bn" in codes  # Bengali
        assert "gu" in codes  # Gujarati
        assert "pa" in codes  # Punjabi
        assert "or" in codes  # Odia
        assert "ur" in codes  # Urdu


@pytest.mark.asyncio
async def test_language_catalog_does_not_advertise_unavailable_voice_support():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/languages")

    assert response.status_code == 200
    languages = response.json()
    assert all(language["voice_support_available"] is False for language in languages)


@pytest.mark.asyncio
async def test_user_language_preference_flow():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = {"X-Passenger-Id": "user_lang_tester"}

        # Initial should default to "en"
        get_res = await client.get("/api/v1/languages/preferences/me", headers=headers)
        assert get_res.status_code == 200
        assert get_res.json()["selected_language_code"] == "en"

        # Update to Hindi
        patch_res = await client.patch(
            "/api/v1/languages/preferences/me",
            json={"language_code": "hi"},
            headers=headers,
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["selected_language_code"] == "hi"

        # Verify updated
        verify_res = await client.get("/api/v1/languages/preferences/me", headers=headers)
        assert verify_res.status_code == 200
        assert verify_res.json()["selected_language_code"] == "hi"


@pytest.mark.asyncio
async def test_invalid_language_code():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        patch_res = await client.patch(
            "/api/v1/languages/preferences/me",
            json={"language_code": "xyz"},
        )
        assert patch_res.status_code == 400


@pytest.mark.asyncio
async def test_production_language_preferences_require_authenticated_passenger(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        get_response = await client.get(
            "/api/v1/languages/preferences/me",
            headers={"X-Passenger-Id": "attacker-selected-user"},
        )
        update_response = await client.patch(
            "/api/v1/languages/preferences/me",
            json={"language_code": "hi"},
            headers={"X-Passenger-Id": "attacker-selected-user"},
        )

    assert get_response.status_code == 401
    assert update_response.status_code == 401
