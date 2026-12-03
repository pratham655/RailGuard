import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.core import rate_limiter
from app.core.rate_limiter import clear_local_rate_limits, enforce_rate_limit


def make_request(path: str = "/api/v1/assistant/chat") -> Request:
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("198.51.100.24", 12345),
        "server": ("testserver", 80),
    })


@pytest.fixture(autouse=True)
def reset_rate_limiter(monkeypatch):
    clear_local_rate_limits()
    monkeypatch.setattr(rate_limiter.db_manager, "is_connected", False)
    monkeypatch.setattr(rate_limiter.db_manager, "db", None)
    yield
    clear_local_rate_limits()


@pytest.mark.asyncio
async def test_assistant_rate_limit_uses_shared_limiter_and_returns_retry_after():
    request = make_request()

    for _ in range(20):
        await enforce_rate_limit(
            scope="assistant_chat",
            request=request,
            max_requests=20,
            window_seconds=60,
            detail="Assistant rate limit reached.",
        )

    with pytest.raises(HTTPException) as exc:
        await enforce_rate_limit(
            scope="assistant_chat",
            request=request,
            max_requests=20,
            window_seconds=60,
            detail="Assistant rate limit reached.",
        )

    assert exc.value.status_code == 429
    assert int(exc.value.headers["Retry-After"]) > 0


@pytest.mark.asyncio
async def test_assistant_rate_limit_buckets_are_isolated_by_endpoint_path():
    chat_request = make_request("/api/v1/assistant/chat")
    stream_request = make_request("/api/v1/assistant/chat/stream")

    for _ in range(20):
        await enforce_rate_limit(
            scope="assistant_chat",
            request=chat_request,
            max_requests=20,
            window_seconds=60,
        )

    # The streaming endpoint has its own path bucket and should not inherit chat usage.
    await enforce_rate_limit(
        scope="assistant_chat",
        request=stream_request,
        max_requests=20,
        window_seconds=60,
    )
