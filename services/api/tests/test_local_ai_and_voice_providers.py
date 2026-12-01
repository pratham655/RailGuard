import base64
from pathlib import Path
from unittest.mock import patch
import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.endpoints.assistant import _assistant_rate_limits
from app.api.v1.endpoints.voice import _voice_rate_limits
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
    _voice_rate_limits.clear()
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
async def test_local_voice_providers_never_call_openrouter_when_selected(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STT_PROVIDER", "faster_whisper")
    monkeypatch.setattr(settings, "TTS_PROVIDER", "piper")
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "sk-or-must-never-be-called")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "AIza-must-never-be-called")
    monkeypatch.setattr(settings, "FASTER_WHISPER_MODELS_DIR", str(tmp_path / "empty_whisper"))
    monkeypatch.setattr(settings, "PIPER_MODELS_DIR", str(tmp_path / "empty_piper"))

    async def fail_if_any_http(method, url, **kwargs):
        raise AssertionError(f"Unexpected outbound HTTP call in local mode: {url}")

    transport = ASGITransport(app=app)
    with patch("app.providers.voice_providers.httpx.AsyncClient", _make_mock_async_client(fail_if_any_http)):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            prov = await client.get("/api/v1/voice/providers")
            assert prov.status_code == 200
            pdata = prov.json()
            assert pdata["active_stt_provider"] == "faster_whisper"
            assert pdata["active_tts_provider"] == "piper"
            assert pdata["openrouter_configured"] is False
            assert pdata["stt_ready"] is False
            assert pdata["tts_ready"] is False
            hi_row = next(l for l in pdata["language_support"] if l["code"] == "hi")
            assert hi_row["tts_support_level"] == "text_fallback_recommended"
            assert "not downloaded" in hi_row["note"]

            # Missing local model returns clear 503 instead of calling OpenRouter
            stt_res = await client.post(
                "/api/v1/voice/transcribe/base64",
                json={
                    "audio_base64": base64.b64encode(b"RIFF....fake-wav").decode("ascii"),
                    "audio_format": "wav",
                    "language_code": "en",
                },
            )
            assert stt_res.status_code == 503
            assert "faster-whisper" in stt_res.json()["detail"].lower()

            tts_res = await client.post(
                "/api/v1/voice/speak",
                json={"text": "Hello RailGuard.", "language_code": "en"},
            )
            assert tts_res.status_code == 503
            assert "piper" in tts_res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_local_piper_real_en_and_hi_wav_synthesis_and_real_whisper_transcription(monkeypatch):
    piper_dir = Path(settings.PIPER_MODELS_DIR)
    whisper_dir = Path(settings.FASTER_WHISPER_MODELS_DIR)
    if not (piper_dir / f"{settings.PIPER_VOICE_EN}.onnx").exists() or not any(whisper_dir.rglob("model.bin")):
        pytest.skip("Local Piper or Whisper weights not present in models/ directory.")

    monkeypatch.setattr(settings, "STT_PROVIDER", "faster_whisper")
    monkeypatch.setattr(settings, "TTS_PROVIDER", "piper")
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", None)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Verify Hindi & English advertised accurately in /providers
        prov = await client.get("/api/v1/voice/providers")
        assert prov.status_code == 200
        pdata = prov.json()
        assert pdata["stt_ready"] is True
        assert pdata["tts_ready"] is True
        assert settings.PIPER_VOICE_EN in pdata["installed_piper_voices"]
        assert settings.PIPER_VOICE_HI in pdata["installed_piper_voices"]
        hi_row = next(l for l in pdata["language_support"] if l["code"] == "hi")
        assert hi_row["tts_support_level"] == "full"

        # 2. Synthesize real English WAV via Piper
        tts_en = await client.post(
            "/api/v1/voice/speak",
            json={"text": "Train twelve thousand nine hundred fifty one is on time.", "language_code": "en"},
        )
        assert tts_en.status_code == 200
        assert "audio/wav" in tts_en.headers["content-type"]
        assert tts_en.headers["x-voice-provider"] == "piper"
        assert tts_en.content.startswith(b"RIFF")

        # 3. Synthesize real Hindi WAV via Piper
        tts_hi = await client.post(
            "/api/v1/voice/speak",
            json={"text": "नमस्ते, ट्रेन समय पर है।", "language_code": "hi"},
        )
        assert tts_hi.status_code == 200
        assert tts_hi.content.startswith(b"RIFF")

        # 4. Language without local voice (Tamil) cleanly declines instead of faking audio
        tts_ta = await client.post(
            "/api/v1/voice/speak",
            json={"text": "வணக்கம்", "language_code": "ta"},
        )
        assert tts_ta.status_code == 422

        # 5. Transcribe real English WAV through faster-whisper endpoint
        stt_wav = await client.post(
            "/api/v1/voice/transcribe",
            files={"file": ("speech.wav", tts_en.content, "audio/wav")},
            data={"language_code": "en"},
        )
        assert stt_wav.status_code == 200
        assert stt_wav.json()["provider_id"] == "faster_whisper"
        wav_txt = stt_wav.json()["text"].lower()
        assert "12951" in wav_txt or "time" in wav_txt

        # 6. Encode the real English WAV into a WEBM container and verify WEBM STT too
        import io
        import av
        webm_buf = io.BytesIO()
        with av.open(io.BytesIO(tts_en.content), mode="r") as in_c:
            in_stream = in_c.streams.audio[0]
            with av.open(webm_buf, mode="w", format="webm") as out_c:
                out_stream = out_c.add_stream("libopus", rate=48000)
                resampler = av.audio.resampler.AudioResampler(format="s16", layout="stereo", rate=48000)
                for frame in in_c.decode(in_stream):
                    for r_frame in resampler.resample(frame):
                        for pkt in out_stream.encode(r_frame):
                            out_c.mux(pkt)
                for r_frame in resampler.resample(None):
                    for pkt in out_stream.encode(r_frame):
                        out_c.mux(pkt)
                for pkt in out_stream.encode(None):
                    out_c.mux(pkt)

        stt_webm = await client.post(
            "/api/v1/voice/transcribe",
            files={"file": ("clip.webm", webm_buf.getvalue(), "audio/webm")},
            data={"language_code": "en"},
        )
        assert stt_webm.status_code == 200
        assert stt_webm.json()["provider_id"] == "faster_whisper"
        webm_txt = stt_webm.json()["text"].lower()
        assert "12951" in webm_txt or "time" in webm_txt
