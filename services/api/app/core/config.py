import os
from pathlib import Path
from typing import List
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
    REDIS_URL: str = "redis://localhost:6379/0"

    # AI Gateway
    OPENROUTER_API_KEY: str | None = None
    AI_PRIMARY_MODEL: str = "anthropic/claude-3.5-sonnet"
    AI_FALLBACK_MODEL: str = "deepseek/deepseek-chat"

    # Railway Integration
    RAILWAY_DATA_PROVIDER: str = "sandbox"  # 'sandbox', 'database', 'live_rapidapi', 'railcore', 'authorized_live'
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

    model_config = SettingsConfigDict(
        env_file=[
            str(BASE_DIR / ".env"),
            ".env",
        ],
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
