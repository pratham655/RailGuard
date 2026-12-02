import os
from pathlib import Path
from typing import List
from urllib.parse import urlparse
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base directory for resolving .env files
BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """RailGuard Application Configuration Settings."""

    PROJECT_NAME: str = "RailGuard API"
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    SECRET_KEY: str = "insecure_dev_secret_key_railguard_change_in_production"
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Database & Cache
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DATABASE_NAME: str = "railguard_dev"
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = 5000
    MONGODB_CONNECT_TIMEOUT_MS: int = 10000
    MONGODB_SOCKET_TIMEOUT_MS: int = 10000
    MONGODB_MAX_POOL_SIZE: int = 20
    MONGODB_MIN_POOL_SIZE: int = 1
    REDIS_URL: str = "redis://localhost:6379/0"

    # AI & Voice Provider Selection ('ollama'/'faster_whisper'/'piper' or 'openrouter')
    AI_PROVIDER: str = "openrouter"
    STT_PROVIDER: str = "openrouter"
    TTS_PROVIDER: str = "openrouter"

    # Local Zero-Cost AI Providers (Ollama, faster-whisper, Piper)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:3b"
    OLLAMA_TIMEOUT_SECONDS: float = 45.0
    FASTER_WHISPER_MODEL: str = "small"
    FASTER_WHISPER_DEVICE: str = "cpu"
    FASTER_WHISPER_COMPUTE_TYPE: str = "int8"
    FASTER_WHISPER_MODELS_DIR: str = str(BASE_DIR.parent.parent / "models" / "whisper")
    PIPER_MODELS_DIR: str = str(BASE_DIR.parent.parent / "models" / "piper")
    PIPER_VOICE_EN: str = "en_US-lessac-medium"
    PIPER_VOICE_HI: str = "hi_IN-rohan-medium"

    # AI Gateway (Optional OpenRouter & Voice Agent)
    OPENROUTER_API_KEY: str | None = None
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "anthropic/claude-3.5-sonnet"
    OPENROUTER_STT_MODEL: str = "openai/whisper-large-v3"
    OPENROUTER_TTS_MODEL: str = "openai/gpt-4o-mini-tts"
    OPENROUTER_TTS_VOICE: str = "Zephyr"
    OPENROUTER_TTS_FORMAT: str = "wav"
    AI_PRIMARY_MODEL: str = "anthropic/claude-3.5-sonnet"
    AI_FALLBACK_MODEL: str = "deepseek/deepseek-chat"
    AI_TIMEOUT_SECONDS: float = 15.0
    AI_MAX_TOKENS: int = 700

    # Voice Provider Abstraction & Optional Gemini Live
    VOICE_PROVIDER: str = "openrouter"
    VOICE_MAX_AUDIO_BYTES: int = 10 * 1024 * 1024
    VOICE_MAX_TTS_CHARS: int = 2000
    GEMINI_API_KEY: str | None = None
    GEMINI_LIVE_MODEL: str = "gemini-2.5-flash-native-audio-preview"

    # Railway Integration
    RAILWAY_DATA_PROVIDER: str = "sandbox"
    RAILWAY_LIVE_ENABLED: bool = False
    USE_MOCK_RAILWAY_PROVIDER: bool = True
    PRIMARY_RAILWAY_API_URL: str | None = None
    PRIMARY_RAILWAY_API_KEY: str | None = None
    PRIMARY_RAILWAY_API_HOST: str | None = None
    RAILWAY_PROVIDER_TIMEOUT_SECONDS: float = 6.0
    RAILWAY_PROVIDER_MAX_RETRIES: int = 2
    RAILWAY_CACHE_TTL_SECONDS: int = 60

    # RailCore Live Provider
    RAILCORE_KEY: str | None = None
    RAILCORE_API_BASE_URL: str = "https://ir.railcore.tech/v1"
    RAILCORE_MAX_AGE_SECONDS: int = 120

    # Public Web Base URL for Family Connect & Deep Links
    PUBLIC_WEB_URL: str = "http://localhost:3000"

    # Google OAuth 2.0 / OpenID Connect
    GOOGLE_CLIENT_ID: str | None = None

    # Destination Discovery & Media Providers (Optional External Enrichment)
    DESTINATION_CACHE_TTL_SECONDS: int = 3600
    GOOGLE_PLACES_API_KEY: str | None = None
    OPENTRIPMAP_API_KEY: str | None = None

    model_config = SettingsConfigDict(
        env_file=[
            str(BASE_DIR / ".env"),
            ".env",
        ],
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


def validate_production_settings(config: Settings | None = None) -> None:
    """Fail closed when production is configured with development-only or unsafe values."""
    cfg = config or settings
    if (cfg.ENVIRONMENT or "").strip().lower() != "production":
        return

    secret = (cfg.SECRET_KEY or "").strip()
    if len(secret) < 32 or secret == "insecure_dev_secret_key_railguard_change_in_production":
        raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: SECRET_KEY must be a unique secret of at least 32 characters.")

    origins = cfg.ALLOWED_ORIGINS or []
    if not origins:
        raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: ALLOWED_ORIGINS must contain the deployed web origin.")
    for origin in origins:
        parsed = urlparse(origin.strip())
        if origin.strip() == "*" or not parsed.netloc:
            raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: ALLOWED_ORIGINS must contain explicit HTTPS origins; wildcard and malformed origins are forbidden.")
        if parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
            raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: localhost origins are forbidden in ALLOWED_ORIGINS.")
        if parsed.scheme != "https":
            raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: ALLOWED_ORIGINS must use HTTPS origins.")

    public_url = urlparse((cfg.PUBLIC_WEB_URL or "").strip())
    if public_url.scheme != "https" or not public_url.netloc or public_url.hostname in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: PUBLIC_WEB_URL must be an HTTPS URL for the deployed web application.")

    provider = (cfg.RAILWAY_DATA_PROVIDER or "").strip().lower()
    if cfg.USE_MOCK_RAILWAY_PROVIDER:
        raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: USE_MOCK_RAILWAY_PROVIDER must be False.")
    if provider not in {"database", "railcore", "live_rapidapi"}:
        raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: RAILWAY_DATA_PROVIDER must be database, railcore, or live_rapidapi.")
    if provider == "railcore" and not cfg.RAILCORE_KEY:
        raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: RAILCORE_KEY is required for the railcore provider.")
    if provider == "live_rapidapi" and not cfg.PRIMARY_RAILWAY_API_KEY:
        raise RuntimeError("CRITICAL PRODUCTION CONFIGURATION: PRIMARY_RAILWAY_API_KEY is required for live_rapidapi.")


settings = Settings()
