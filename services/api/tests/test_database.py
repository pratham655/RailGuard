import pytest
from app.core.database import db_manager


@pytest.mark.asyncio
async def test_database_health_check_reporting():
    """Verify check_health returns a structured dict even if db is disconnected."""
    status = await db_manager.check_health()
    assert "status" in status
    assert "details" in status
    assert status["status"] in ["operational", "degraded", "standby"]
