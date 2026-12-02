"""Shared pytest fixtures for test state isolation."""

import pytest

from app.api.v1.endpoints.assistant import _assistant_rate_limits
from app.api.v1.endpoints.voice import _voice_rate_limits
from app.core.rate_limiter import clear_local_rate_limits


@pytest.fixture(autouse=True)
def _reset_in_memory_rate_limiters():
    """Ensure auth, assistant, and voice rate-limiter state never leaks across tests."""
    clear_local_rate_limits()
    _assistant_rate_limits.clear()
    _voice_rate_limits.clear()
    yield
    clear_local_rate_limits()
    _assistant_rate_limits.clear()
    _voice_rate_limits.clear()
