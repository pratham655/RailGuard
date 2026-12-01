import asyncio
import base64
import io
import logging
from pathlib import Path
import threading
import time
import uuid
import wave
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple
import httpx

from app.core.config import settings
from app.schemas.voice import (
    LanguageVoiceSupport,
    RealtimeSessionResponse,
    TranscriptionResponse,
)

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEYS = {"", "your_openrouter_api_key_here", "changeme", "none", "null"}

SUPPORTED_AUDIO_FORMATS = {"wav", "mp3", "webm", "ogg", "m4a", "flac", "mpeg", "mp4"}

VALID_OPENAI_COMPAT_TTS_VOICES = ["alloy", "ash", "ballad", "coral", "echo", "fable", "onyx", "nova", "sage", "shimmer"]
VALID_GEMINI_TTS_VOICES = ["Zephyr", "Puck", "Charon", "Kore", "Fenrir", "Leda", "Orus", "Aoede"]

_SUPPORTED_LANGUAGE_NAMES: List[Tuple[str, str]] = [
    ("en", "English"),
    ("hi", "Hindi"),
    ("kn", "Kannada"),
    ("ta", "Tamil"),
    ("te", "Telugu"),
    ("ml", "Malayalam"),
    ("mr", "Marathi"),
    ("bn", "Bengali"),
    ("gu", "Gujarati"),
    ("pa", "Punjabi"),
    ("or", "Odia"),
    ("ur", "Urdu"),
]


class VoiceProviderError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        retry_after: Optional[str] = None,
    ):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retry_after = retry_after
        super().__init__(message)


def validate_stt_audio(audio_bytes: bytes, audio_format: str) -> str:
    fmt = audio_format.strip().lower().lstrip(".")
    if fmt not in SUPPORTED_AUDIO_FORMATS:
        raise VoiceProviderError(
            415,
            "unsupported_audio_format",
            f"Audio format '{fmt}' is unsupported. Accepted formats: {', '.join(sorted(SUPPORTED_AUDIO_FORMATS))}.",
        )
    if len(audio_bytes) == 0:
        raise VoiceProviderError(400, "empty_audio", "Audio recording payload cannot be empty.")
    if len(audio_bytes) > settings.VOICE_MAX_AUDIO_BYTES:
        raise VoiceProviderError(
            413,
            "audio_too_large",
            f"Audio size exceeds maximum allowed {settings.VOICE_MAX_AUDIO_BYTES // (1024 * 1024)} MB limit.",
        )
    return fmt


def validate_tts_text(text: str) -> str:
    clean_text = text.strip()
    if not clean_text:
        raise VoiceProviderError(400, "empty_tts_text", "Speech text cannot be empty.")
    if len(clean_text) > settings.VOICE_MAX_TTS_CHARS:
        raise VoiceProviderError(
            413,
            "text_too_long",
            f"Text exceeds {settings.VOICE_MAX_TTS_CHARS} character speech limit.",
        )
    return clean_text


def _friendly_model_name(model_id: str) -> str:
    m = (model_id or "").strip()
    if not m:
        return "OpenRouter Audio"
    lower = m.lower()
    if "chirp" in lower:
        return "Google Chirp 3"
    if "gemini" in lower and "tts" in lower:
        return "Gemini Flash Lite TTS"
    if "whisper" in lower:
        return "OpenAI Whisper"
    return m


def _handle_openrouter_http_error(res: httpx.Response, capability: str, model: str) -> VoiceProviderError:
    """Extract safe OpenRouter diagnostic metadata (never logs secrets or audio)."""
    retry_after = res.headers.get("Retry-After")
    err_msg = ""
    limit_source = ""
    reason = ""

    try:
        body = res.json()
        err_obj = body.get("error") if isinstance(body, dict) else None
        if isinstance(err_obj, dict):
            err_msg = str(err_obj.get("message") or "").strip()
            meta = err_obj.get("metadata")
            if isinstance(meta, dict):
                limit_source = str(meta.get("limit_source") or "").strip()
                reason = str(meta.get("reason") or "").strip()
    except Exception:
        pass

    logger.warning(
        "OpenRouter %s failed: status=%d model=%s limit_source=%s reason=%s retry_after=%s",
        capability,
        res.status_code,
        model,
        limit_source or "none",
        reason or "none",
        retry_after or "none",
    )

    if res.status_code in (401, 403):
        return VoiceProviderError(
            401,
            "invalid_credentials",
            f"OpenRouter authentication failed for {capability} ({model}). Check server API key configuration.",
        )

    if res.status_code == 402:
        detail_parts = []
        if limit_source:
            detail_parts.append(f"source={limit_source}")
        if reason:
            detail_parts.append(f"reason={reason}")
        diag_suffix = f" ({', '.join(detail_parts)})" if detail_parts else ""
        if "inflight" in limit_source.lower() or "inflight" in reason.lower() or retry_after:
            wait_note = f" Retry after {retry_after}s." if retry_after else " Please wait briefly before retrying."
            return VoiceProviderError(
                402,
                "inflight_budget_exceeded",
                f"OpenRouter temporary spending/in-flight budget reached for {model}{diag_suffix}.{wait_note}",
                retry_after=retry_after,
            )
        base_msg = err_msg or f"OpenRouter account balance or key spending limit blocked {capability} on {model}."
        return VoiceProviderError(
            402,
            "insufficient_credits",
            f"{base_msg}{diag_suffix}. Voice text input remains available.",
        )

    if res.status_code == 429:
        wait_note = f" Retry after {retry_after}s." if retry_after else ""
        return VoiceProviderError(
            429,
            "rate_limited",
            f"OpenRouter rate limit reached for {capability} ({model}).{wait_note}",
            retry_after=retry_after,
        )

    if res.status_code >= 500:
        return VoiceProviderError(
            503,
            "provider_unavailable",
            f"OpenRouter {capability} service is temporarily unavailable (HTTP {res.status_code}). Use text input below.",
        )

    return VoiceProviderError(
        502,
        f"upstream_{capability}_error",
        f"OpenRouter {capability} rejected request for {model} (HTTP {res.status_code}).",
    )


class BaseSpeechToTextProvider(ABC):
    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        pass

    @property
    @abstractmethod
    def active_model(self) -> str:
        pass

    @abstractmethod
    async def check_health(self) -> Tuple[bool, str]:
        pass

    @abstractmethod
    async def transcribe(
        self,
        audio_bytes: bytes,
        audio_format: str,
        language_code: Optional[str] = None,
    ) -> TranscriptionResponse:
        pass


class BaseTextToSpeechProvider(ABC):
    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        pass

    @property
    @abstractmethod
    def active_model(self) -> str:
        pass

    @abstractmethod
    async def check_health(self) -> Tuple[bool, str]:
        pass

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        language_code: str = "en",
        voice: Optional[str] = None,
        response_format: Optional[str] = None,
    ) -> Tuple[bytes, str, str]:
        """Return (audio_bytes, media_type, model_used)."""
        pass


class BaseRealtimeVoiceProvider(ABC):
    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        pass

    @abstractmethod
    async def create_ephemeral_session(self, language_code: str = "en") -> RealtimeSessionResponse:
        pass


class FasterWhisperSTTProvider(BaseSpeechToTextProvider):
    """100% free local Speech-to-Text via faster-whisper + CTranslate2 (CPU int8)."""

    def __init__(self):
        self._model = None
        self._loaded_model_name: Optional[str] = None
        self._lock = threading.Lock()
        self.last_load_seconds: Optional[float] = None

    @property
    def provider_id(self) -> str:
        return "faster_whisper"

    @property
    def active_model(self) -> str:
        return (settings.FASTER_WHISPER_MODEL or "small").strip()

    def _model_dir_path(self) -> Path:
        return Path(settings.FASTER_WHISPER_MODELS_DIR)

    def _has_local_weights(self) -> bool:
        root = self._model_dir_path()
        if not root.exists():
            return False
        # Check for completed Whisper CTranslate2 model.bin files under models/whisper
        for p in root.rglob("model.bin"):
            if p.is_file() and p.stat().st_size > 1_000_000:
                return True
        return False

    @property
    def is_configured(self) -> bool:
        try:
            import faster_whisper  # noqa: F401
            return self._has_local_weights()
        except ImportError:
            return False

    async def check_health(self) -> Tuple[bool, str]:
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            return False, "Python package 'faster-whisper' is not installed in backend environment."

        if not self._has_local_weights():
            return False, f"Local faster-whisper '{self.active_model}' model files not found in {self._model_dir_path()}."
        return True, f"Ready (faster-whisper '{self.active_model}' on {settings.FASTER_WHISPER_DEVICE}/{settings.FASTER_WHISPER_COMPUTE_TYPE})."

    def _get_or_load_model(self):
        with self._lock:
            target = self.active_model
            if self._model is not None and self._loaded_model_name == target:
                return self._model

            try:
                from faster_whisper import WhisperModel
            except ImportError:
                raise VoiceProviderError(
                    503,
                    "local_stt_not_installed",
                    "Local faster-whisper runtime is unavailable on the server. Use typed input below.",
                )

            if not self._has_local_weights():
                raise VoiceProviderError(
                    503,
                    "local_stt_model_missing",
                    f"Local faster-whisper model '{target}' is not downloaded in {self._model_dir_path()}. Use typed input below.",
                )

            t0 = time.perf_counter()
            self._model = WhisperModel(
                target,
                device=settings.FASTER_WHISPER_DEVICE,
                compute_type=settings.FASTER_WHISPER_COMPUTE_TYPE,
                download_root=str(self._model_dir_path()),
                local_files_only=True,
            )
            self._loaded_model_name = target
            self.last_load_seconds = round(time.perf_counter() - t0, 3)
            logger.info("Loaded faster-whisper model=%s in %.2fs", target, self.last_load_seconds)
            return self._model

    def _decode_audio_to_float32_16k(self, audio_bytes: bytes):
        """Decode WAV/WEBM/OGG/MP3/M4A bytes purely in-memory to 16kHz mono float32 ndarray."""
        import av
        import numpy as np

        resampler = av.audio.resampler.AudioResampler(format="flt", layout="mono", rate=16000)
        chunks = []
        with av.open(io.BytesIO(audio_bytes), mode="r") as container:
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if not audio_streams:
                raise ValueError("No audio stream found in upload.")
            for frame in container.decode(audio_streams[0]):
                for resampled in resampler.resample(frame):
                    arr = resampled.to_ndarray()
                    chunks.append(arr.reshape(-1).astype(np.float32, copy=False))
            for resampled in resampler.resample(None):
                arr = resampled.to_ndarray()
                chunks.append(arr.reshape(-1).astype(np.float32, copy=False))

        if not chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(chunks)

    def _transcribe_sync(self, audio_bytes: bytes, language_code: Optional[str]) -> Tuple[str, str, Optional[float]]:
        model = self._get_or_load_model()
        lang_arg = language_code.strip().lower() if language_code and language_code.strip() else None
        audio_array = self._decode_audio_to_float32_16k(audio_bytes)
        if audio_array.size == 0:
            return "", lang_arg or "en", 0.0

        segments, info = model.transcribe(
            audio_array,
            language=lang_arg,
            beam_size=1,
            vad_filter=True,
        )
        parts = [seg.text.strip() for seg in segments if seg.text and seg.text.strip()]
        transcript = " ".join(parts).strip()
        detected = getattr(info, "language", None) or lang_arg or "en"
        duration = getattr(info, "duration", None)
        return transcript, detected, duration

    async def transcribe(
        self,
        audio_bytes: bytes,
        audio_format: str,
        language_code: Optional[str] = None,
    ) -> TranscriptionResponse:
        fmt = validate_stt_audio(audio_bytes, audio_format)
        t0 = time.perf_counter()
        try:
            transcript, detected, duration = await asyncio.to_thread(
                self._transcribe_sync, audio_bytes, language_code
            )
        except VoiceProviderError:
            raise
        except Exception as exc:
            logger.warning("Local faster-whisper transcription error (%s): format=%s bytes=%d", type(exc).__name__, fmt, len(audio_bytes))
            raise VoiceProviderError(
                422,
                "local_stt_decode_failed",
                "Could not decode speech from recording locally. Please speak clearly or use typed input.",
            )

        if not transcript:
            raise VoiceProviderError(422, "empty_transcript", "No recognizable speech detected in recording.")

        elapsed = round(time.perf_counter() - t0, 3)
        logger.info("Local STT completed: model=%s format=%s bytes=%d elapsed=%.2fs", self.active_model, fmt, len(audio_bytes), elapsed)

        return TranscriptionResponse(
            text=transcript,
            detected_language=detected,
            provider_id=self.provider_id,
            model_used=f"faster-whisper/{self.active_model} ({settings.FASTER_WHISPER_COMPUTE_TYPE})",
            confidence_note="Transcribed locally via faster-whisper on server. Zero external audio API calls; raw audio never persisted.",
            duration_seconds=round(float(duration), 2) if duration is not None else None,
        )


class PiperTTSProvider(BaseTextToSpeechProvider):
    """100% free local ONNX Text-to-Speech via Piper generating clean audio/wav streams."""

    def __init__(self):
        self._voices: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self.last_load_seconds: Optional[float] = None

    @property
    def provider_id(self) -> str:
        return "piper"

    @property
    def active_model(self) -> str:
        return (settings.PIPER_VOICE_EN or "en_US-lessac-medium").strip()

    def _models_dir(self) -> Path:
        return Path(settings.PIPER_MODELS_DIR)

    def list_installed_voices(self) -> List[str]:
        root = self._models_dir()
        if not root.exists():
            return []
        found: List[str] = []
        for onnx_file in sorted(root.glob("*.onnx")):
            cfg_file = Path(f"{onnx_file}.json")
            if onnx_file.is_file() and cfg_file.is_file():
                found.append(onnx_file.stem)
        return found

    def resolve_voice_for_language(self, language_code: str, requested_voice: Optional[str]) -> Optional[str]:
        installed = set(self.list_installed_voices())
        if requested_voice and requested_voice.strip() in installed:
            return requested_voice.strip()

        lang = (language_code or "en").strip().lower()
        if lang == "en" and settings.PIPER_VOICE_EN in installed:
            return settings.PIPER_VOICE_EN
        if lang == "hi" and settings.PIPER_VOICE_HI in installed:
            return settings.PIPER_VOICE_HI
        # Do not silently pretend unrelated regional Indian scripts speak natively if no model exists
        for v in sorted(installed):
            if v.lower().startswith(f"{lang}_"):
                return v
        return None

    @property
    def is_configured(self) -> bool:
        try:
            import piper  # noqa: F401
            return len(self.list_installed_voices()) > 0
        except ImportError:
            return False

    async def check_health(self) -> Tuple[bool, str]:
        try:
            import piper  # noqa: F401
        except ImportError:
            return False, "Python package 'piper-tts' is not installed in backend environment."

        voices = self.list_installed_voices()
        if not voices:
            return False, f"No verified Piper .onnx + .onnx.json voice models found in {self._models_dir()}."
        return True, f"Ready (Piper installed voices: {', '.join(voices)})."

    def _get_or_load_voice(self, voice_name: str):
        with self._lock:
            if voice_name in self._voices:
                return self._voices[voice_name]

            try:
                from piper import PiperVoice
            except ImportError:
                raise VoiceProviderError(
                    503,
                    "local_tts_not_installed",
                    "Local Piper TTS package is unavailable on the server. Displaying written response.",
                )

            onnx_path = self._models_dir() / f"{voice_name}.onnx"
            cfg_path = self._models_dir() / f"{voice_name}.onnx.json"
            if not onnx_path.exists() or not cfg_path.exists():
                raise VoiceProviderError(
                    503,
                    "local_tts_model_missing",
                    f"Piper voice files for '{voice_name}' were not found in {self._models_dir()}.",
                )

            t0 = time.perf_counter()
            loaded = PiperVoice.load(onnx_path, config_path=cfg_path, use_cuda=False)
            self._voices[voice_name] = loaded
            self.last_load_seconds = round(time.perf_counter() - t0, 3)
            logger.info("Loaded Piper voice=%s in %.2fs", voice_name, self.last_load_seconds)
            return loaded

    def _synthesize_wav_sync(self, text: str, voice_name: str) -> bytes:
        voice = self._get_or_load_voice(voice_name)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            voice.synthesize_wav(text, wf)
        return buf.getvalue()

    async def synthesize(
        self,
        text: str,
        language_code: str = "en",
        voice: Optional[str] = None,
        response_format: Optional[str] = None,
    ) -> Tuple[bytes, str, str]:
        clean_text = validate_tts_text(text)

        try:
            import piper  # noqa: F401
        except ImportError:
            raise VoiceProviderError(
                503,
                "local_tts_not_installed",
                "Local Piper TTS package is not installed. Displaying written response.",
            )

        installed = self.list_installed_voices()
        if not installed:
            raise VoiceProviderError(
                503,
                "local_tts_models_missing",
                "No verified Piper voice models found locally. Displaying written response.",
            )

        lang = (language_code or "en").strip().lower()
        selected_voice = self.resolve_voice_for_language(lang, voice)
        if not selected_voice:
            lang_name = dict(_SUPPORTED_LANGUAGE_NAMES).get(lang, lang.upper())
            raise VoiceProviderError(
                422,
                "piper_voice_not_installed",
                f"No local Piper voice model is installed for {lang_name}. Showing written text fallback instead.",
            )

        t0 = time.perf_counter()
        try:
            wav_bytes = await asyncio.to_thread(self._synthesize_wav_sync, clean_text, selected_voice)
        except VoiceProviderError:
            raise
        except Exception as exc:
            logger.warning("Piper synthesis error (%s) voice=%s", type(exc).__name__, selected_voice)
            raise VoiceProviderError(
                503,
                "local_tts_synthesis_failed",
                "Local speech synthesis failed. Displaying written response instead.",
            )

        elapsed = round(time.perf_counter() - t0, 3)
        logger.info("Local Piper TTS completed: voice=%s bytes=%d elapsed=%.2fs", selected_voice, len(wav_bytes), elapsed)
        return wav_bytes, "audio/wav", f"piper/{selected_voice}"


class OpenRouterSpeechProvider(BaseSpeechToTextProvider):
    """Optional cloud OpenRouter STT provider using POST /api/v1/audio/transcriptions."""

    @property
    def provider_id(self) -> str:
        return "openrouter_stt"

    @property
    def active_model(self) -> str:
        return settings.OPENROUTER_STT_MODEL

    @property
    def is_configured(self) -> bool:
        key = (settings.OPENROUTER_API_KEY or "").strip()
        return bool(key) and key.lower() not in _PLACEHOLDER_KEYS

    async def check_health(self) -> Tuple[bool, str]:
        if not self.is_configured:
            return False, "OPENROUTER_API_KEY not configured."
        return True, f"Configured ({self.active_model} via OpenRouter)"

    async def transcribe(
        self,
        audio_bytes: bytes,
        audio_format: str,
        language_code: Optional[str] = None,
    ) -> TranscriptionResponse:
        fmt = validate_stt_audio(audio_bytes, audio_format)

        if not self.is_configured:
            raise VoiceProviderError(
                503,
                "openrouter_not_configured",
                "OpenRouter API key is not configured on backend. Configure OPENROUTER_API_KEY or switch STT_PROVIDER=faster_whisper.",
            )

        base_url = settings.OPENROUTER_BASE_URL.rstrip("/")
        model = self.active_model

        payload: Dict[str, Any] = {
            "model": model,
            "input_audio": {
                "data": base64.b64encode(audio_bytes).decode("ascii"),
                "format": "mp3" if fmt == "mpeg" else fmt,
            },
        }
        if language_code and language_code.strip():
            payload["language"] = language_code.strip().lower()

        headers = {
            "Authorization": f"Bearer {(settings.OPENROUTER_API_KEY or '').strip()}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.PUBLIC_WEB_URL,
            "X-Title": "RailGuard Voice Agent",
        }

        try:
            async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
                res = await client.post(f"{base_url}/audio/transcriptions", headers=headers, json=payload)

            if res.status_code != 200:
                raise _handle_openrouter_http_error(res, "stt", model)

            data = res.json()
            text = (data.get("text") or "").strip()
            if not text:
                raise VoiceProviderError(422, "empty_transcript", "No recognizable speech detected in recording.")

            return TranscriptionResponse(
                text=text,
                detected_language=data.get("language") or language_code,
                provider_id=self.provider_id,
                model_used=data.get("model") or model,
                confidence_note=f"Transcribed via OpenRouter ({data.get('model') or model}). Raw audio is never retained or logged.",
                duration_seconds=data.get("duration"),
            )
        except VoiceProviderError:
            raise
        except httpx.TimeoutException:
            raise VoiceProviderError(504, "stt_timeout", "Speech transcription timed out. Please speak shorter phrases or type your query.")
        except Exception:
            raise VoiceProviderError(503, "stt_connection_error", "Could not reach OpenRouter transcription service. Use text input below.")


class OpenRouterTTSProvider(BaseTextToSpeechProvider):
    """Optional cloud OpenRouter TTS provider using POST /api/v1/audio/speech."""

    @property
    def provider_id(self) -> str:
        return "openrouter_tts"

    @property
    def active_model(self) -> str:
        return settings.OPENROUTER_TTS_MODEL

    @property
    def is_configured(self) -> bool:
        key = (settings.OPENROUTER_API_KEY or "").strip()
        return bool(key) and key.lower() not in _PLACEHOLDER_KEYS

    async def check_health(self) -> Tuple[bool, str]:
        if not self.is_configured:
            return False, "OPENROUTER_API_KEY not configured."
        return True, f"Configured ({self.active_model} via OpenRouter)"

    async def synthesize(
        self,
        text: str,
        language_code: str = "en",
        voice: Optional[str] = None,
        response_format: Optional[str] = None,
    ) -> Tuple[bytes, str, str]:
        clean_text = validate_tts_text(text)

        if not self.is_configured:
            raise VoiceProviderError(
                503,
                "openrouter_not_configured",
                "OpenRouter API key is not configured for Text-to-Speech. Displaying written response instead.",
            )

        base_url = settings.OPENROUTER_BASE_URL.rstrip("/")
        model = self.active_model
        chosen_voice = (voice or settings.OPENROUTER_TTS_VOICE).strip()
        resolved_format = (response_format or settings.OPENROUTER_TTS_FORMAT or "wav").strip().lower()

        if model.startswith("openai/") and chosen_voice not in VALID_OPENAI_COMPAT_TTS_VOICES:
            chosen_voice = "alloy"
        if model.startswith("google/gemini") and resolved_format == "mp3":
            resolved_format = "wav"

        payload = {
            "model": model,
            "input": clean_text,
            "voice": chosen_voice,
            "response_format": resolved_format,
        }
        headers = {
            "Authorization": f"Bearer {(settings.OPENROUTER_API_KEY or '').strip()}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.PUBLIC_WEB_URL,
            "X-Title": "RailGuard Voice Agent",
        }

        content_types = {
            "wav": "audio/wav",
            "mp3": "audio/mpeg",
            "opus": "audio/opus",
            "pcm": "audio/pcm",
        }

        try:
            async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
                res = await client.post(f"{base_url}/audio/speech", headers=headers, json=payload)

            if res.status_code != 200:
                raise _handle_openrouter_http_error(res, "tts", model)

            upstream_ct = res.headers.get("content-type", "").split(";")[0].strip().lower()
            media_type = upstream_ct if upstream_ct.startswith("audio/") else content_types.get(resolved_format, "audio/wav")
            return res.content, media_type, model
        except VoiceProviderError:
            raise
        except httpx.TimeoutException:
            raise VoiceProviderError(504, "tts_timeout", "Speech synthesis timed out.")
        except Exception:
            raise VoiceProviderError(503, "tts_connection_error", "Could not reach OpenRouter speech synthesis service.")

    async def discover_speech_catalog(self) -> Tuple[bool, List[str], List[str]]:
        """Query live OpenRouter transcription and speech model catalogs ONLY when OpenRouter is selected."""
        if not self.is_configured:
            return False, [], []
        base_url = settings.OPENROUTER_BASE_URL.rstrip("/")
        headers = {"Authorization": f"Bearer {(settings.OPENROUTER_API_KEY or '').strip()}"}
        stt_models: List[str] = []
        tts_models: List[str] = []
        checked = False
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r_stt = await client.get(f"{base_url}/models", params={"output_modalities": "transcription"}, headers=headers)
                r_tts = await client.get(f"{base_url}/audio/speech/models", headers=headers)
                if r_stt.status_code == 200:
                    checked = True
                    stt_models = [m.get("id") for m in (r_stt.json().get("data") or []) if m.get("id")][:12]
                if r_tts.status_code == 200:
                    checked = True
                    tts_models = [m.get("id") for m in (r_tts.json().get("data") or []) if m.get("id")][:12]
        except Exception:
            pass
        return checked, stt_models, tts_models


class OptionalGeminiLiveProvider(BaseRealtimeVoiceProvider):
    """Future / optional low-latency bidirectional voice provider broker."""

    @property
    def provider_id(self) -> str:
        return "gemini_live"

    @property
    def is_configured(self) -> bool:
        key = (settings.GEMINI_API_KEY or "").strip()
        return bool(key) and key.lower() not in _PLACEHOLDER_KEYS

    async def create_ephemeral_session(self, language_code: str = "en") -> RealtimeSessionResponse:
        if not self.is_configured:
            raise VoiceProviderError(
                503,
                "gemini_live_not_configured",
                "Optional Gemini Live provider requires GEMINI_API_KEY in backend environment.",
            )
        if settings.VOICE_PROVIDER.lower() != "gemini_live":
            raise VoiceProviderError(
                409,
                "gemini_live_not_enabled",
                "VOICE_PROVIDER is not set to 'gemini_live'. Set VOICE_PROVIDER=gemini_live in backend configuration to enable.",
            )

        return RealtimeSessionResponse(
            provider="gemini_live",
            session_id=f"glive_{uuid.uuid4().hex[:16]}",
            model=settings.GEMINI_LIVE_MODEL,
            status="broker_ready_server_side",
            expires_in_seconds=300,
            capabilities=["bidirectional_pcm_audio", "barge_in_interruption"],
            disclaimer="Permanent GEMINI_API_KEY stays strictly on backend.",
        )


_faster_whisper_stt_provider = FasterWhisperSTTProvider()
_piper_tts_provider = PiperTTSProvider()
_openrouter_stt_provider = OpenRouterSpeechProvider()
_openrouter_tts_provider = OpenRouterTTSProvider()
_gemini_live_provider = OptionalGeminiLiveProvider()


def get_stt_provider() -> BaseSpeechToTextProvider:
    if (settings.STT_PROVIDER or "openrouter").strip().lower() == "faster_whisper":
        return _faster_whisper_stt_provider
    return _openrouter_stt_provider


def get_tts_provider() -> BaseTextToSpeechProvider:
    if (settings.TTS_PROVIDER or "openrouter").strip().lower() == "piper":
        return _piper_tts_provider
    return _openrouter_tts_provider


def get_gemini_live_provider() -> OptionalGeminiLiveProvider:
    return _gemini_live_provider


def get_language_voice_matrix() -> List[LanguageVoiceSupport]:
    """Generate 12-language voice capability matrix accurately from active STT & TTS providers."""
    stt_mode = (settings.STT_PROVIDER or "openrouter").strip().lower()
    tts_mode = (settings.TTS_PROVIDER or "openrouter").strip().lower()

    if stt_mode == "faster_whisper" or tts_mode == "piper":
        installed_piper = set(_piper_tts_provider.list_installed_voices()) if tts_mode == "piper" else set()
        stt_label = f"faster-whisper ({settings.FASTER_WHISPER_MODEL})" if stt_mode == "faster_whisper" else _friendly_model_name(settings.OPENROUTER_STT_MODEL)

        rows: List[LanguageVoiceSupport] = []
        for code, name in _SUPPORTED_LANGUAGE_NAMES:
            if tts_mode == "piper":
                resolved_voice = _piper_tts_provider.resolve_voice_for_language(code, None)
                if resolved_voice:
                    tts_level = "full"
                    tts_note = f"local Piper TTS ({resolved_voice})"
                else:
                    tts_level = "text_fallback_recommended"
                    tts_note = f"no local Piper voice installed for {name} (written text shown)"
            else:
                tts_level = "full" if code in ("en", "hi") else "text_fallback_recommended"
                tts_note = f"{_friendly_model_name(settings.OPENROUTER_TTS_MODEL)} playback"

            stt_ok = code != "or"
            stt_note = f"Local {stt_label} STT" if stt_ok else f"{name} recognition limited; text fallback ready"
            if code == "hi" and tts_mode == "piper" and not any(v.startswith("hi_") for v in installed_piper):
                tts_level = "text_fallback_recommended"
                tts_note = "Hindi Piper voice not downloaded; showing written Hindi text fallback"

            rows.append(
                LanguageVoiceSupport(
                    code=code,
                    name=name,
                    stt_supported=stt_ok,
                    tts_support_level=tts_level,
                    note=f"{stt_note}; {tts_note}.",
                )
            )
        return rows

    # Optional OpenRouter cloud capability labels
    stt_model = settings.OPENROUTER_STT_MODEL
    tts_model = settings.OPENROUTER_TTS_MODEL
    stt_name = _friendly_model_name(stt_model)
    tts_name = _friendly_model_name(tts_model)

    return [
        LanguageVoiceSupport(code="en", name="English", stt_supported=True, tts_support_level="full", note=f"{stt_name} STT ({stt_model}) and {tts_name} ({tts_model}) active."),
        LanguageVoiceSupport(code="hi", name="Hindi", stt_supported=True, tts_support_level="full", note=f"{stt_name} supports Hindi speech recognition alongside {tts_name} playback."),
        LanguageVoiceSupport(code="kn", name="Kannada", stt_supported=True, tts_support_level="experimental_accent", note=f"{stt_name} transcribes Kannada; written text accompanies {tts_name} audio."),
        LanguageVoiceSupport(code="ta", name="Tamil", stt_supported=True, tts_support_level="experimental_accent", note=f"{stt_name} transcribes Tamil; TTS pronunciation depends on {tts_name} support."),
        LanguageVoiceSupport(code="te", name="Telugu", stt_supported=True, tts_support_level="text_fallback_recommended", note=f"STT via {stt_name}; visual text card accompanies spoken audio for clarity."),
        LanguageVoiceSupport(code="ml", name="Malayalam", stt_supported=True, tts_support_level="text_fallback_recommended", note=f"STT via {stt_name}; visual text response shown alongside speech fallback."),
        LanguageVoiceSupport(code="mr", name="Marathi", stt_supported=True, tts_support_level="experimental_accent", note=f"{stt_name} Devanagari transcription supported with multilingual TTS."),
        LanguageVoiceSupport(code="bn", name="Bengali", stt_supported=True, tts_support_level="experimental_accent", note=f"{stt_name} Bengali transcription active with written text card."),
        LanguageVoiceSupport(code="gu", name="Gujarati", stt_supported=True, tts_support_level="text_fallback_recommended", note=f"STT via {stt_name}; written Gujarati fallback shown alongside audio."),
        LanguageVoiceSupport(code="pa", name="Punjabi", stt_supported=True, tts_support_level="text_fallback_recommended", note=f"STT via {stt_name}; accompanied by written Punjabi guidance."),
        LanguageVoiceSupport(code="or", name="Odia", stt_supported=False, tts_support_level="text_fallback_recommended", note="Odia speech recognition varies across models; full Odia text chat fallback enabled."),
        LanguageVoiceSupport(code="ur", name="Urdu", stt_supported=True, tts_support_level="experimental_accent", note=f"{stt_name} Urdu STT supported with RTL interface text alongside spoken reply."),
    ]
