from unittest.mock import patch
import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.endpoints.assistant import _assistant_rate_limits
from app.core.config import settings
from app.main import app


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
def _reset_local_test_state():
    _assistant_rate_limits.clear()
    yield
    _assistant_rate_limits.clear()
    _voice_rate_limits.clear()


@pytest.mark.asyncio
async def test_local_ollama_chat_and_stream_without_calling_openrouter(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "ollama")
    monkeypatch.setattr(settings, "OLLAMA_MODEL", "qwen2.5:3b")
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "sk-or-should-never-be-called")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "AIza-should-never-be-called")

    requested_urls = []

    async def ollama_handler(method, url, **kwargs):
        requested_urls.append(url)
        assert "openrouter.ai" not in url
        assert "generativelanguage" not in url
        if url.endswith("/api/tags"):
            return _MockResponse(status_code=200, json_data={"models": [{"name": "qwen2.5:3b"}]})
        return _MockResponse(
            status_code=200,
            json_data={
                "model": "qwen2.5:3b",
                "message": {"role": "assistant", "content": "Train 12951 runs between MMCT and NDLS."},
            },
        )

    def ollama_stream_handler(method, url, **kwargs):
        requested_urls.append(url)
        return _MockResponse(
            status_code=200,
            lines=[
                '{"model":"qwen2.5:3b","message":{"content":"Hello from "},"done":false}',
                '{"model":"qwen2.5:3b","message":{"content":"local Ollama!"},"done":true}',
            ],
        )

    transport = ASGITransport(app=app)
    with patch("app.providers.ai_chat.httpx.AsyncClient", _make_mock_async_client(ollama_handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            models_res = await client.get("/api/v1/assistant/models")
            assert models_res.status_code == 200
            mdata = models_res.json()
            assert mdata["provider_id"] == "ollama"
            assert mdata["ollama_reachable"] is True
            assert mdata["configured_model_verified"] is True

            chat_res = await client.post("/api/v1/assistant/chat", json={"message": "Tell me about 12951"})
            assert chat_res.status_code == 200
            cdata = chat_res.json()
            assert cdata["provider_id"] == "ollama"
            assert cdata["model_used"] == "qwen2.5:3b"
            assert cdata["used_local_llm"] is True
            assert cdata["used_external_llm"] is False

    with patch("app.providers.ai_chat.httpx.AsyncClient", _make_mock_async_client(ollama_stream_handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            s_res = await client.post("/api/v1/assistant/chat/stream", json={"message": "Hi"})
            assert s_res.status_code == 200
            assert '"provider_id": "ollama"' in s_res.text
            assert '"used_local_llm": true' in s_res.text
            assert '"used_external_llm": false' in s_res.text
            assert "local Ollama!" in s_res.text

    assert all("openrouter.ai" not in u for u in requested_urls)


@pytest.mark.asyncio
async def test_local_ollama_offline_never_falls_back_to_openrouter(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "ollama")
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "sk-or-must-not-be-used")

    async def unreachable_handler(method, url, **kwargs):
        assert "openrouter.ai" not in url
        raise httpx.ConnectError("Connection refused localhost:11434")

    transport = ASGITransport(app=app)
    with patch("app.providers.ai_chat.httpx.AsyncClient", _make_mock_async_client(unreachable_handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post("/api/v1/assistant/chat", json={"message": "Is train 12951 delayed?"})
            assert res.status_code == 200
            data = res.json()
            assert data["provider_id"] == "railguard_verified_grounding_engine"
            assert data["used_external_llm"] is False
            assert data["used_local_llm"] is False
            assert data["fallback_reason"] == "ollama_server_unreachable"
            assert "12951" in data["response"]


@pytest.mark.asyncio
async def test_next_station_does_not_trigger_destination_discovery(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "ollama")
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", None)

    async def unreachable_handler(method, url, **kwargs):
        raise httpx.ConnectError("offline")

    transport = ASGITransport(app=app)
    with patch("app.providers.ai_chat.httpx.AsyncClient", _make_mock_async_client(unreachable_handler)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/v1/assistant/chat",
                json={
                    "message": "What is its next station?",
                    "conversation_history": [{"role": "user", "content": "Is train 12951 delayed?"}],
                },
            )
            assert res.status_code == 200
            data = res.json()
            assert "get_destination_discovery_provider" not in data["tools_called"]
            assert data["verified_facts_used"]["train_number"] == "12951"


@pytest.mark.asyncio
@pytest.mark.asyncio
