import logging
from app.core.config import settings
from app.providers.base import BaseRailwayProvider
from app.providers.database_provider import DatabaseRailwayProvider
from app.providers.live_rapidapi import LiveRapidAPIRailwayProvider
from app.providers.railcore import RailCoreRailwayProvider
from app.providers.sandbox import SandboxRailwayProvider

logger = logging.getLogger(__name__)

_sandbox_instance = SandboxRailwayProvider()
_db_provider_instance = DatabaseRailwayProvider()
_live_rapidapi_instance = LiveRapidAPIRailwayProvider()
_railcore_instance = RailCoreRailwayProvider(database_fallback=_db_provider_instance)


def _railcore_is_configured() -> bool:
    return bool(settings.RAILCORE_KEY and len(settings.RAILCORE_KEY.strip()) > 5)


def get_railway_provider() -> BaseRailwayProvider:
    """Return the configured railway provider with strict production safety boundaries.

    RailCore is the live telemetry adapter and delegates catalogue/schedule operations
    to DatabaseRailwayProvider. Therefore a database-backed timetable can coexist with
    live RailCore tracking when RAILWAY_LIVE_ENABLED is true and a RailCore key exists.
    """
    env = (settings.ENVIRONMENT or "development").lower()
    provider_type = (settings.RAILWAY_DATA_PROVIDER or "sandbox").lower()

    if env == "production":
        if settings.USE_MOCK_RAILWAY_PROVIDER:
            raise RuntimeError(
                "CRITICAL PRODUCTION SAFETY VIOLATION: USE_MOCK_RAILWAY_PROVIDER is True in production! "
                "Fake railway information is strictly prohibited in production."
            )
        if provider_type == "sandbox":
            raise RuntimeError(
                "CRITICAL PRODUCTION SAFETY VIOLATION: RAILWAY_DATA_PROVIDER cannot be 'sandbox' in production! "
                "Select 'railcore', 'database', or 'live_rapidapi'."
            )

        if provider_type == "railcore":
            if not _railcore_is_configured():
                raise RuntimeError(
                    "CRITICAL CONFIGURATION ERROR: RAILCORE_KEY missing while RAILWAY_DATA_PROVIDER is 'railcore'"
                )
            logger.info("Production Railway Provider: RailCore Live Provider active.")
            return _railcore_instance

        if provider_type == "live_rapidapi" and settings.PRIMARY_RAILWAY_API_KEY:
            logger.info("Production Railway Provider: Live RapidAPI IRCTC Provider active.")
            return _live_rapidapi_instance

        # The database provider is the schedule catalogue, not a live telemetry
        # source. Prefer RailCore when live tracking is enabled and credentials exist.
        if settings.RAILWAY_LIVE_ENABLED and _railcore_is_configured():
            logger.info("Production Railway Provider: RailCore live telemetry active with database schedule fallback.")
            return _railcore_instance

        if settings.PRIMARY_RAILWAY_API_KEY:
            logger.info("Production Railway Provider: Live RapidAPI IRCTC Provider active.")
            return _live_rapidapi_instance

        logger.info("Production Railway Provider: Database Verified Schedule Provider active; live telemetry disabled.")
        return _db_provider_instance

    # Development or Testing environment
    if provider_type == "railcore":
        return _railcore_instance
    if provider_type == "live_rapidapi" and settings.PRIMARY_RAILWAY_API_KEY:
        return _live_rapidapi_instance
    if provider_type == "database":
        if settings.RAILWAY_LIVE_ENABLED and _railcore_is_configured():
            return _railcore_instance
        return _db_provider_instance
    if settings.USE_MOCK_RAILWAY_PROVIDER:
        return _sandbox_instance
    return _db_provider_instance
