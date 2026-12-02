import json
from unittest.mock import AsyncMock, patch
import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.endpoints.assistant import _assistant_rate_limits
from app.core.config import settings
from app.main import app
from app.providers.images import _image_provider


class _MockResponse:
    def __init__(self, status_code=200, json_data=None, content=b"", headers=None, lines=None):
        self.status_code = status_code
        self._json_data = json_data or {}
        self.content = content
        self.headers = headers or {}
        self._lines = lines or []

    def json(self):
        return self._json_data

    async def aiter_lines(self):
        for line in self._lines:
            yield line


class _MockAsyncStreamContext:
    def __init__(self, resp):
        self._resp = resp

    async def __aenter__(self):
        return self._resp

    async def __aexit__(self, exc_type, exc, tb):
        return False


def _make_mock_async_client(handler):
    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, **kwargs):
            return await handler("GET", url, **kwargs)

        async def post(self, url, **kwargs):
            return await handler("POST", url, **kwargs)

        def stream(self, method, url, **kwargs):
            return _MockAsyncStreamContext(handler(method, url, **kwargs))

    return _MockAsyncClient


@pytest.fixture(autouse=True)
def _reset_caches_and_rate_limits():
    _assistant_rate_limits.clear()
    _image_provider._cache.clear()
    yield
    _assistant_rate_limits.clear()
    _voice_rate_limits.clear()
    _image_provider._cache.clear()


@pytest.mark.asyncio
async def test_media_hero_and_gallery_with_wikimedia_attribution():
    async def handler(method, url, **kwargs):
        return _MockResponse(
            status_code=200,
            json_data={
                "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Vande_Bharat_Express"}},
                "originalimage": {"source": "https://upload.wikimedia.org/wikipedia/commons/test_vande_bharat.jpg"},
                "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/commons/thumb/test_vb.jpg"},
            },
        )

    transport = ASGITransport(app=app)
    with patch("app.providers.images.httpx.AsyncClient", _make_mock_async_client(handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            hero_res = await client.get("/api/v1/media/hero/discovery")
            assert hero_res.status_code == 200
            hero = hero_res.json()
            assert hero["section"] == "discovery"
            assert hero["media"]["is_verified_photo"] is True
            assert "wikimedia.org" in hero["media"]["image_url"]
            assert hero["media"]["license_name"]

            gallery_res = await client.get("/api/v1/media/gallery")
            assert gallery_res.status_code == 200
            gallery = gallery_res.json()
            assert gallery["total"] >= 6
            assert any("Vande Bharat" in item["title"] for item in gallery["items"])


@pytest.mark.asyncio
async def test_media_hero_offline_fallback_is_honest():
    async def failing_handler(method, url, **kwargs):
        raise httpx.ConnectError("Offline sandbox")

    transport = ASGITransport(app=app)
    with patch("app.providers.images.httpx.AsyncClient", _make_mock_async_client(failing_handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/api/v1/media/hero/dashboard")
            assert res.status_code == 200
            data = res.json()
            assert data["media"]["is_verified_photo"] is False
            assert data["media"]["image_url"] is None
            assert "fallback" in data["media"]["attribution_text"].lower()


@pytest.mark.asyncio
async def test_openrouter_assistant_chat_valid_and_grounded(monkeypatch):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "sk-or-test-key-123456")
    monkeypatch.setattr(settings, "OPENROUTER_MODEL", "openai/gpt-4o-mini")

    async def handler(method, url, **kwargs):
        sent_messages = kwargs["json"]["messages"]
        assert "12951" in sent_messages[0]["content"]
        return _MockResponse(
            status_code=200,
            json_data={
                "model": "openai/gpt-4o-mini",
                "choices": [{"message": {"content": "Train 12951 Tejas Rajdhani Express is grounded on backend telemetry."}}],
            },
        )

    transport = ASGITransport(app=app)
    with patch("app.providers.ai_chat.httpx.AsyncClient", _make_mock_async_client(handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/v1/assistant/chat",
                json={"message": "What is status of 12951?", "language_code": "en"},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["used_external_llm"] is True
            assert data["provider_id"] == "openrouter"
            assert "12951" in data["response"]
            assert data["model_used"] == "openai/gpt-4o-mini"


@pytest.mark.asyncio
async def test_openrouter_assistant_invalid_key_graceful_fallback(monkeypatch):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "sk-or-invalid-key")

    async def handler(method, url, **kwargs):
        return _MockResponse(status_code=401, json_data={"error": "Unauthorized"})

    transport = ASGITransport(app=app)
    with patch("app.providers.ai_chat.httpx.AsyncClient", _make_mock_async_client(handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post("/api/v1/assistant/chat", json={"message": "Is train 12951 on time?"})
            assert res.status_code == 200
            data = res.json()
            assert data["used_external_llm"] is False
            assert data["fallback_reason"] == "invalid_api_credentials"
            assert "12951" in data["response"]


@pytest.mark.asyncio
async def test_openrouter_assistant_timeout_graceful_fallback(monkeypatch):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "sk-or-test-key")

    async def handler(method, url, **kwargs):
        raise httpx.ReadTimeout("Timed out")

    transport = ASGITransport(app=app)
    with patch("app.providers.ai_chat.httpx.AsyncClient", _make_mock_async_client(handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post("/api/v1/assistant/chat", json={"message": "Check 12951 telemetry"})
            assert res.status_code == 200
            data = res.json()
            assert data["used_external_llm"] is False
            assert data["fallback_reason"] == "provider_timeout"


@pytest.mark.asyncio
async def test_openrouter_assistant_streaming_sse(monkeypatch):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "sk-or-test-key")

    def stream_handler(method, url, **kwargs):
        return _MockResponse(
            status_code=200,
            lines=[
                'data: {"choices":[{"delta":{"content":"Verified "}}]}',
                'data: {"choices":[{"delta":{"content":"12951 update."}}]}',
                "data: [DONE]",
            ],
        )

    transport = ASGITransport(app=app)
    with patch("app.providers.ai_chat.httpx.AsyncClient", _make_mock_async_client(stream_handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post("/api/v1/assistant/chat/stream", json={"message": "Status for 12951?"})
            assert res.status_code == 200
            assert "text/event-stream" in res.headers["content-type"]
            assert '"type": "delta"' in res.text
            assert '"type": "done"' in res.text
            assert "Verified " in res.text


@pytest.mark.asyncio
@pytest.mark.asyncio
@pytest.mark.asyncio
@pytest.mark.asyncio
@pytest.mark.asyncio
@pytest.mark.asyncio
async def test_assistant_greeting_history_followup_and_provenance(monkeypatch):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", None)
    monkeypatch.setattr(
        "app.providers.railcore.RailCoreRailwayProvider.get_live_train_status",
        AsyncMock(return_value=None),
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Greeting "Hi" requires zero railway tools and returns concise greeting
        greet = await client.post("/api/v1/assistant/chat", json={"message": "Hi"})
        assert greet.status_code == 200
        gdata = greet.json()
        assert gdata["tools_called"] == []
        assert gdata["verified_facts_used"]["is_greeting"] is True
        assert "hello" in gdata["response"].lower()

        # 2. Ask "Is train 12951 delayed?" — missing live telemetry stays UNAVAILABLE & schedule-only
        q1 = await client.post("/api/v1/assistant/chat", json={"message": "Is train 12951 delayed?"})
        assert q1.status_code == 200
        q1_data = q1.json()
        assert q1_data["verified_facts_used"]["train_number"] == "12951"
        assert q1_data["verified_facts_used"]["verified_schedule_available"] is True
        assert q1_data["verified_facts_used"]["live_telemetry_available"] is False
        assert q1_data["verified_facts_used"]["telemetry_status"] == "UNAVAILABLE"
        assert "get_live_railway_telemetry" not in q1_data["tools_called"]
        assert "unavailable" in q1_data["response"].lower()

        # 3. Follow-up "What about Rajdhani Express?" preserves 12951 context via conversation_history
        q2 = await client.post(
            "/api/v1/assistant/chat",
            json={
                "message": "What about Rajdhani Express?",
                "conversation_history": [
                    {"role": "user", "content": "Is train 12951 delayed?"},
                    {"role": "assistant", "content": q1_data["response"]},
                ],
            },
        )
        assert q2.status_code == 200
        q2_data = q2.json()
        assert q2_data["verified_facts_used"]["train_number"] == "12951"
        assert q2_data["verified_facts_used"]["context_resolved_from_history"] is True
        assert "12951" in q2_data["response"]

        # 4. Streaming parity on follow-up
        stream_res = await client.post(
            "/api/v1/assistant/chat/stream",
            json={
                "message": "What about Rajdhani Express?",
                "conversation_history": [
                    {"role": "user", "content": "Is train 12951 delayed?"},
                ],
            },
        )
        assert stream_res.status_code == 200
        assert "12951" in stream_res.text
        assert '"used_external_llm": false' in stream_res.text


@pytest.mark.asyncio
async def test_assistant_ambiguous_train_asks_clarification(monkeypatch):
    from app.providers.factory import get_railway_provider
    from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
    from app.schemas.train import Train

    prov = DataProvenance(
        provider_id="verified_indian_railways_schedule_provider",
        freshness=DataFreshness.VERIFIED_SCHEDULE,
        is_stale=False,
        quality_score=1.0,
        environment=EnvironmentClassification.PRODUCTION,
    )

    class _MultiMatchProvider:
        async def search_trains(self, q):
            return [
                Train(train_number="12951", train_name="Mumbai - New Delhi Tejas Rajdhani Express", train_type="Rajdhani", origin_station_code="MMCT", destination_station_code="NDLS", operating_days=["Daily"], classes=["1A", "2A", "3A"], total_distance_km=1386, provenance=prov),
                Train(train_number="12301", train_name="Howrah - New Delhi Rajdhani Express", train_type="Rajdhani", origin_station_code="HWH", destination_station_code="NDLS", operating_days=["Daily"], classes=["1A", "2A", "3A"], total_distance_km=1451, provenance=prov),
            ]
        async def get_train_by_number(self, num):
            return None
        async def get_train_route(self, num):
            return None
        async def get_live_train_status(self, num, dt):
            return None
        async def get_station_by_code(self, code):
            return None

    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", None)
    app.dependency_overrides[get_railway_provider] = lambda: _MultiMatchProvider()
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post("/api/v1/assistant/chat", json={"message": "What about Rajdhani Express?"})
            assert res.status_code == 200
            data = res.json()
            assert len(data["verified_facts_used"]["ambiguous_trains"]) == 2
            assert "12951" in data["response"] and "12301" in data["response"]
            assert "which" in data["response"].lower()
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
