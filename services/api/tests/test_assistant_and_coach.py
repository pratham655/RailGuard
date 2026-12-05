import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_assistant_chat_delay_query():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {"message": "Is my train 12951 running late?"}
        response = await client.post("/api/v1/assistant/chat", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        resp_lower = data["response"].lower()
        assert "12951" in data["response"] or "tejas" in resp_lower or "delay" in resp_lower or "telemetry" in resp_lower
        assert len(data["tools_called"]) >= 1


@pytest.mark.asyncio
async def test_get_coach_layout():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/coach/layouts/LHB_3AC")
        assert response.status_code == 200
        data = response.json()
        assert data["coach_code"] == "B4"
        assert data["total_berths"] == 72
        assert len(data["berths"]) == 72
        assert len(data["facilities"]) >= 4


@pytest.mark.asyncio
async def test_get_station_facilities():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stations/NDLS/facilities")
        assert response.status_code == 200
        data = response.json()
        assert data["station_code"] == "NDLS"
        assert "accessibility" in data
        assert len(data["amenities"]) >= 3



@pytest.mark.asyncio
async def test_assistant_history_ignores_train_numbers_from_assistant_replies():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from app.api.v1.endpoints.assistant import _find_recent_train_in_history
    from app.schemas.assistant import ChatMessage

    provider = SimpleNamespace(get_train_by_number=AsyncMock(return_value=SimpleNamespace(train_number="12002")))
    history = [
        ChatMessage(role="user", content="What facilities are at NDLS station?"),
        ChatMessage(role="assistant", content="Multiple matches found: 12002 (Shatabdi Express)."),
    ]

    result = await _find_recent_train_in_history(history, provider)

    assert result is None
    provider.get_train_by_number.assert_not_awaited()


@pytest.mark.asyncio
async def test_assistant_history_uses_last_user_mentioned_train_not_assistant_suggestions():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from app.api.v1.endpoints.assistant import _find_recent_train_in_history
    from app.schemas.assistant import ChatMessage

    expected_train = SimpleNamespace(train_number="12618")
    provider = SimpleNamespace(get_train_by_number=AsyncMock(side_effect=lambda number: expected_train if number == "12618" else None))
    history = [
        ChatMessage(role="user", content="Check train 12618"),
        ChatMessage(role="assistant", content="You may also mean train 12002."),
    ]

    result = await _find_recent_train_in_history(history, provider)

    assert result is expected_train
    provider.get_train_by_number.assert_awaited_once_with("12618")
