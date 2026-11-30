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


def get_railway_provider() -> BaseRailwayProvider:
    """Return configured railway provider adapter instance with strict production safety boundaries.

    In production:
    - Sandbox provider is strictly forbidden.
    - If mock provider flag is True, an immediate RuntimeError is raised.
    - If RAILWAY_DATA_PROVIDER is 'railcore', validates RAILCORE_KEY and returns RailCoreRailwayProvider.
    - If live API credentials are configured, returns LiveRapidAPIRailwayProvider.
    - Otherwise returns DatabaseRailwayProvider (verified schedule).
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
            if not settings.RAILCORE_KEY:
                raise RuntimeError(
                    "CRITICAL CONFIGURATION ERROR: RAILCORE_KEY missing while RAILWAY_DATA_PROVIDER is 'railcore'"
                )
            logger.info("Production Railway Provider: RailCore Live Provider active.")
            return _railcore_instance

        if settings.PRIMARY_RAILWAY_API_KEY:
            logger.info("Production Railway Provider: Live RapidAPI IRCTC Provider active.")
            return _live_rapidapi_instance
        else:
            logger.info("Production Railway Provider: Database Verified Schedule Provider active.")
            return _db_provider_instance

    # Development or Testing environment
    if provider_type == "railcore":
        return _railcore_instance
    elif provider_type == "live_rapidapi" and settings.PRIMARY_RAILWAY_API_KEY:
        return _live_rapidapi_instance
    elif provider_type == "database":
        return _db_provider_instance
    elif settings.USE_MOCK_RAILWAY_PROVIDER:
        return _sandbox_instance
    else:
        return _db_provider_instance
