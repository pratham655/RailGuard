"""Shared pytest fixtures for test state isolation."""

import pytest

from app.core.rate_limiter import clear_local_rate_limits


@pytest.fixture(autouse=True)
def _reset_in_memory_rate_limiters():
    """Ensure local fallback rate-limit state never leaks across tests."""
    clear_local_rate_limits()
    yield
    clear_local_rate_limits()
