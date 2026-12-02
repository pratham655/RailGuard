import base64
from email.parser import BytesParser
import logging
import re
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response

from app.api.v1.endpoints.auth import get_optional_current_user
from app.core.config import settings
from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.providers.voice_providers import (
    BaseSpeechToTextProvider,
    BaseTextToSpeechProvider,
    OpenRouterTTSProvider,
    OptionalGeminiLiveProvider,
    PiperTTSProvider,
    VALID_GEMINI_TTS_VOICES,
    VALID_OPENAI_COMPAT_TTS_VOICES,
    VoiceProviderError,
    get_gemini_live_provider,
    get_language_voice_matrix,
    get_stt_provider,
    get_tts_provider,
)
from app.schemas.user import UserResponse
from app.schemas.voice import (
    RealtimeSessionRequest,
    RealtimeSessionResponse,
    SpeechSynthesisRequest,
    TranscriptionBase64Request,
    TranscriptionResponse,
    VoiceAction,
    VoiceInterpretRequest,
    VoiceInterpretResponse,
    VoiceProvidersStatusResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()

_voice_rate_limits: Dict[str, List[float]] = {}


def _enforce_voice_rate_limit(request: Request, max_requests: int = 15, window_seconds: int = 60) -> None:
    ip = request.client.host if request.client else "unknown"
    key = f"{ip}:{request.url.path}"
    now = time.time()
    timestamps = [t for t in _voice_rate_limits.get(key, []) if now - t < window_seconds]
    if len(timestamps) >= max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Voice endpoint rate limit exceeded. Please wait briefly before retrying.",
        )
    timestamps.append(now)
    _voice_rate_limits[key] = timestamps


def _raise_voice_http_error(err: VoiceProviderError) -> None:
    headers = {"Retry-After": err.retry_after} if err.retry_after else None
    raise HTTPException(status_code=err.status_code, detail=err.message, headers=headers)


@router.get(
    "/providers",
    response_model=VoiceProvidersStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect voice provider status, models, and 12-language support",
)
async def get_voice_providers(
    stt_provider: BaseSpeechToTextProvider = Depends(get_stt_provider),
    tts_provider: BaseTextToSpeechProvider = Depends(get_tts_provider),
    gemini_provider: OptionalGeminiLiveProvider = Depends(get_gemini_live_provider),
) -> VoiceProvidersStatusResponse:
    stt_ready, stt_detail = await stt_provider.check_health()
    tts_ready, tts_detail = await tts_provider.check_health()

    checked = False
    stt_models: List[str] = []
    tts_models: List[str] = []
    if isinstance(tts_provider, OpenRouterTTSProvider):
        checked, stt_models, tts_models = await tts_provider.discover_speech_catalog()

    installed_piper: List[str] = []
    if isinstance(tts_provider, PiperTTSProvider):
        installed_piper = tts_provider.list_installed_voices()

    valid_voices = (
        installed_piper
        if isinstance(tts_provider, PiperTTSProvider)
        else VALID_GEMINI_TTS_VOICES
        if settings.OPENROUTER_TTS_MODEL.startswith("google/gemini")
        else VALID_OPENAI_COMPAT_TTS_VOICES
    )

    is_openrouter_active = (
        stt_provider.provider_id == "openrouter_stt"
        and tts_provider.provider_id == "openrouter_tts"
    )

    return VoiceProvidersStatusResponse(
        active_voice_provider=settings.VOICE_PROVIDER if tts_provider.provider_id == "openrouter_tts" else tts_provider.provider_id,
        active_stt_provider=stt_provider.provider_id,
        active_tts_provider=tts_provider.provider_id,
        stt_ready=stt_ready,
        tts_ready=tts_ready,
        stt_health_detail=stt_detail,
        tts_health_detail=tts_detail,
        installed_piper_voices=installed_piper,
        openrouter_configured=stt_provider.is_configured if is_openrouter_active else False,
        openrouter_base_url=settings.OPENROUTER_BASE_URL,
        stt_model=stt_provider.active_model,
        tts_model=tts_provider.active_model,
        tts_voice=settings.PIPER_VOICE_EN if isinstance(tts_provider, PiperTTSProvider) else settings.OPENROUTER_TTS_VOICE,
        valid_tts_voices=valid_voices,
        live_catalog_checked=checked,
        discovered_stt_models=stt_models,
        discovered_tts_models=tts_models,
        gemini_live_configured=gemini_provider.is_configured if (is_openrouter_active or settings.VOICE_PROVIDER == "gemini_live") else False,
        language_support=get_language_voice_matrix(),
    )


def _parse_multipart_audio(content_type: str, body: bytes) -> tuple[bytes, str, Optional[str]]:
    """Parse multipart/form-data without requiring python-multipart at runtime."""
    raw = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1") + body
    msg = BytesParser().parsebytes(raw)
    audio_bytes = b""
    ext = "webm"
    language_code: Optional[str] = None

    if msg.is_multipart():
        for part in msg.get_payload():
            field_name = part.get_param("name", header="content-disposition")
            if field_name == "file":
                filename = part.get_filename() or "recording.webm"
                if "." in filename:
                    ext = filename.rsplit(".", 1)[-1].lower()
                else:
                    part_ct = (part.get_content_type() or "").lower()
                    if "/" in part_ct:
                        ext = part_ct.split("/")[-1].split(";")[0].strip()
                payload = part.get_payload(decode=True)
                if payload is not None:
                    audio_bytes = payload
            elif field_name == "language_code":
                payload = part.get_payload(decode=True) or b""
                decoded = payload.decode("utf-8", errors="ignore").strip()
                if decoded:
                    language_code = decoded
    return audio_bytes, ext, language_code


@router.post(
    "/transcribe",
    response_model=TranscriptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Transcribe voice recording via active Speech-to-Text provider (local faster-whisper or OpenRouter)",
    description="Accepts multipart audio upload or raw audio stream (up to 10MB). Audio bytes are never logged or retained.",
)
async def transcribe_audio_upload(
    request: Request,
    language_code: Optional[str] = None,
    audio_format: Optional[str] = None,
    stt_provider: BaseSpeechToTextProvider = Depends(get_stt_provider),
) -> TranscriptionResponse:
    _enforce_voice_rate_limit(request)

    body = await request.body()
    # Reject oversized payloads early before parsing large multipart buffers
    if len(body) > settings.VOICE_MAX_AUDIO_BYTES + 65536:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Audio upload exceeds maximum allowed {settings.VOICE_MAX_AUDIO_BYTES // (1024 * 1024)} MB limit.",
        )

    content_type = request.headers.get("content-type", "")
    ext = (audio_format or "webm").strip().lower().lstrip(".")
    resolved_lang = language_code

    if "multipart/form-data" in content_type.lower():
        audio_bytes, parsed_ext, parsed_lang = _parse_multipart_audio(content_type, body)
        ext = parsed_ext
        if parsed_lang:
            resolved_lang = parsed_lang
    elif "application/json" in content_type.lower():
        try:
            payload_json = TranscriptionBase64Request(**(await request.json()))
            audio_bytes = base64.b64decode(payload_json.audio_base64, validate=True)
            ext = payload_json.audio_format
            resolved_lang = payload_json.language_code or resolved_lang
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON audio payload.")
    else:
        audio_bytes = body
        if not audio_format and content_type.startswith("audio/"):
            ext = content_type.split("/", 1)[1].split(";")[0].strip().lower()

    # Log usage metadata ONLY (size & format, never audio contents or secrets)
    logger.info("Voice transcribe request received: format=%s bytes=%d lang=%s", ext, len(audio_bytes), resolved_lang)

    try:
        return await stt_provider.transcribe(audio_bytes=audio_bytes, audio_format=ext, language_code=resolved_lang)
    except VoiceProviderError as err:
        _raise_voice_http_error(err)


@router.post(
    "/transcribe/base64",
    response_model=TranscriptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Transcribe base64-encoded audio via active Speech-to-Text provider",
)
async def transcribe_audio_base64(
    payload: TranscriptionBase64Request,
    request: Request,
    stt_provider: BaseSpeechToTextProvider = Depends(get_stt_provider),
) -> TranscriptionResponse:
    _enforce_voice_rate_limit(request)
    try:
        audio_bytes = base64.b64decode(payload.audio_base64, validate=True)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid base64 audio payload.")

    try:
        return await stt_provider.transcribe(
            audio_bytes=audio_bytes,
            audio_format=payload.audio_format,
            language_code=payload.language_code,
        )
    except VoiceProviderError as err:
        _raise_voice_http_error(err)


@router.post(
    "/speak",
    summary="Synthesize speech WAV audio via active Text-to-Speech provider (local Piper or OpenRouter)",
    description="Converts text response into spoken audio using local Piper ONNX or OpenRouter /audio/speech.",
)
async def synthesize_speech(
    payload: SpeechSynthesisRequest,
    request: Request,
    tts_provider: BaseTextToSpeechProvider = Depends(get_tts_provider),
):
    _enforce_voice_rate_limit(request)
    try:
        audio_bytes, media_type, model_used = await tts_provider.synthesize(
            text=payload.text,
            language_code=payload.language_code,
            voice=payload.voice,
            response_format=payload.response_format,
        )
        lang_info = next((l for l in get_language_voice_matrix() if l.code == payload.language_code), None)
        fallback_note = lang_info.note if lang_info else "Experimental regional language synthesis."

        resolved_fmt = (
            "wav"
            if "wav" in media_type
            else "mp3"
            if "mpeg" in media_type or "mp3" in media_type
            else "opus"
            if "opus" in media_type
            else "pcm"
            if "pcm" in media_type or "l16" in media_type
            else payload.response_format
        )

        resolved_voice = (
            tts_provider.resolve_voice_for_language(payload.language_code, payload.voice)
            if isinstance(tts_provider, PiperTTSProvider)
            else (payload.voice or settings.OPENROUTER_TTS_VOICE)
        )

        return Response(
            content=audio_bytes,
            media_type=media_type,
            headers={
                "X-Voice-Provider": tts_provider.provider_id,
                "X-Voice-Model": model_used,
                "X-Voice-Name": resolved_voice or settings.PIPER_VOICE_EN,
                "X-Audio-Format": resolved_fmt,
                "X-AI-Voice-Disclosure": "AI-generated voice response",
                "X-Language-Support-Note": fallback_note,
            },
        )
    except VoiceProviderError as err:
        _raise_voice_http_error(err)


@router.post(
    "/realtime/session",
    response_model=RealtimeSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Create optional Gemini Live real-time voice session",
    description="Broker endpoint for optional Gemini Live speech-to-speech provider. Keeps GEMINI_API_KEY strictly on server.",
)
async def create_realtime_voice_session(
    payload: RealtimeSessionRequest,
    request: Request,
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    gemini_provider: OptionalGeminiLiveProvider = Depends(get_gemini_live_provider),
) -> RealtimeSessionResponse:
    _enforce_voice_rate_limit(request, max_requests=6)
    try:
        return await gemini_provider.create_ephemeral_session(payload.language_code)
    except VoiceProviderError as err:
        _raise_voice_http_error(err)


@router.post(
    "/interpret",
    response_model=VoiceInterpretResponse,
    status_code=status.HTTP_200_OK,
    summary="Interpret voice query with deterministic safety shortcuts",
    description="Processes passenger speech. Emergency commands route deterministically; railway status queries consult live verified providers cleanly.",
)
async def interpret_voice_query(
    payload: VoiceInterpretRequest,
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> VoiceInterpretResponse:
    text = payload.spoken_text.strip().lower()

    # 1. Medical intent must precede general emergency keywords: phrases such as
    # "heart attack" contain the word "attack" but require ambulance routing.
    medical_terms = ["medical", "doctor", "ambulance", "heart", "bleeding", "sick", "heart attack", "chest pain", "not breathing", "डॉक्टर", "दवा"]
    if any(k in text for k in medical_terms):
        return VoiceInterpretResponse(
            detected_intent="MEDICAL_EMERGENCY",
            is_deterministic_safety_intent=True,
            spoken_response="Medical assistance recognized. Confirm whether to call Ambulance 102 or Railway Assistance 139.",
            display_title="Medical Emergency Assistance",
            display_message="Medical alert recognized. Dial verified emergency services with confirmation.",
            action=VoiceAction(
                action_type="CALL_CONFIRMATION",
                target="tel:102",
                requires_user_confirmation=True,
                confirmation_prompt="Confirm call to National Ambulance 102?",
            ),
            data_payload={"recommended_contacts": ["102", "139"]},
        )

    # 2. Deterministic Emergency & Police Shortcuts. Avoid generic "attack"
    # matching here because medical emergencies can contain that word.
    emergency_terms = ["emergency", "police", "help me", "danger", "threat", "unsafe", "robbery", "assault", "मदद", "पुलिस"]
    if any(k in text for k in emergency_terms):
        return VoiceInterpretResponse(
            detected_intent="EMERGENCY_DISPATCH",
            is_deterministic_safety_intent=True,
            spoken_response="Emergency assistance recognized. Would you like to call National Emergency 112 or Railway Helpline 139?",
            display_title="Emergency Assistance Requested",
            display_message="Safety intent detected. Confirm before dialing verified helplines.",
            action=VoiceAction(
                action_type="CALL_CONFIRMATION",
                target="tel:112",
                requires_user_confirmation=True,
                confirmation_prompt="Confirm immediate call to National Emergency 112?",
            ),
            data_payload={"recommended_contacts": ["112", "139"]},
        )

    # 3. Deterministic Seat / Berth Occupation Shortcuts
    if any(k in text for k in ["seat occupied", "occupying my seat", "someone on my seat", "my berth", "vacate", "wrong coach", "seat dispute", "मेरी सीट"]):
        return VoiceInterpretResponse(
            detected_intent="MEDICAL_EMERGENCY",
            is_deterministic_safety_intent=True,
            spoken_response="Medical assistance recognized. Confirm whether to call Ambulance 102 or Railway Assistance 139.",
            display_title="Medical Emergency Assistance",
            display_message="Medical alert recognized. Dial verified emergency services with confirmation.",
            action=VoiceAction(
                action_type="CALL_CONFIRMATION",
                target="tel:102",
                requires_user_confirmation=True,
                confirmation_prompt="Confirm call to National Ambulance 102?",
            ),
            data_payload={"recommended_contacts": ["102", "139"]},
        )

    # 4. Grounded Train Delay / Status Inquiry (Zero Fabricated Delays)
    train_num_match = re.search(r"\b\d{4,5}\b", text)
    if any(k in text for k in ["delay", "is train late", "running status", "late", "देरी", "status"]):
        if not train_num_match:
            return VoiceInterpretResponse(
                detected_intent="GENERAL_INQUIRY",
                is_deterministic_safety_intent=False,
                spoken_response="Please tell me your train number so I can check its status without guessing.",
                display_title="Train Number Required",
                display_message="No train number was provided. RailGuard will not assume a default train.",
            )
        target_num = train_num_match.group(0)
        train = await provider.get_train_by_number(target_num)
        live = await provider.get_live_train_status(target_num, datetime.now(timezone.utc).strftime("%Y-%m-%d"))

        if live:
            return VoiceInterpretResponse(
                detected_intent="TRAIN_DELAY_CHECK",
                is_deterministic_safety_intent=True,
                spoken_response=f"Train {target_num} ({live.get('train_name')}) is running with {live.get('current_delay_minutes')} minutes delay near {live.get('last_reported_station_name')}.",
                display_title=f"Train {target_num} Live Status",
                display_message=f"Delay: +{live.get('current_delay_minutes')} min • Next stop: {live.get('next_station_name')}",
                data_payload={"train_number": target_num, "delay_minutes": live.get("current_delay_minutes")},
            )
        if train:
            return VoiceInterpretResponse(
                detected_intent="TRAIN_DELAY_CHECK",
                is_deterministic_safety_intent=True,
                spoken_response=f"Live telemetry for train {train.train_number} ({train.train_name}) is unavailable right now. Verified route is {train.origin_station_code} to {train.destination_station_code}.",
                display_title=f"Train {train.train_number} Scheduled Route",
                display_message="Live telemetry feed currently unavailable; consult NTES or station displays.",
                data_payload={"train_number": train.train_number, "telemetry_available": False},
            )

    # 5. Train Search Query Fallback
    if train_num_match or "train" in text or "गाड़ी" in text:
        num = train_num_match.group(0) if train_num_match else None
        if num:
            train = await provider.get_train_by_number(num)
            if train:
                return VoiceInterpretResponse(
                    detected_intent="TRAIN_SEARCH",
                    is_deterministic_safety_intent=True,
                    spoken_response=f"Found train {train.train_number}, {train.train_name}, running from {train.origin_station_code} to {train.destination_station_code}.",
                    display_title=f"Train Search: {train.train_number}",
                    display_message=f"{train.train_name} ({train.origin_station_code} → {train.destination_station_code})",
                    action=VoiceAction(
                        action_type="NAVIGATE",
                        target=f"TRAIN_DETAILS_{train.train_number}",
                        requires_user_confirmation=False,
                    ),
                    data_payload={"train_number": train.train_number},
                )

    return VoiceInterpretResponse(
        detected_intent="GENERAL_INQUIRY",
        is_deterministic_safety_intent=False,
        spoken_response="Try saying 'Emergency help', 'Someone on my seat', or 'Check train 20607'.",
        display_title="RailGuard Voice Assistant",
        display_message="Ask about train schedules, station facilities, or emergency helplines (139 / 112).",
    )
