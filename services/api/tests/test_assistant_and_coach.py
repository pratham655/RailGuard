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



@pytest.mark.asyncio
async def test_train_name_search_requires_multiple_word_matches_when_phrase_has_no_result():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from app.api.v1.endpoints.assistant import _search_trains_by_message_terms

    ranikhet = SimpleNamespace(train_number="15013", train_name="RANIKHET EXP")
    chennamma = SimpleNamespace(train_number="16589", train_name="Kittur Rani Chennamma Express")

    async def search(query):
        if query == "kittur rani chennamma":
            return []
        if query == "rani":
            return [ranikhet, chennamma]
        if query == "chennamma":
            return [chennamma]
        return []

    provider = SimpleNamespace(search_trains=AsyncMock(side_effect=search))
    results = await _search_trains_by_message_terms("Kittur Rani Chennamma Express", provider)

    assert [train.train_number for train in results] == ["16589"]


def test_journey_intent_detects_origin_destination_follow_up():
    from app.api.v1.endpoints.assistant import _is_journey_intent

    assert _is_journey_intent("I'm travelling from Chennai to Mysuru.")
    assert not _is_journey_intent("What is the next station?")


def test_deterministic_journey_reply_handles_missing_next_stop_and_negative_delay():
    from types import SimpleNamespace
    from app.api.v1.endpoints.assistant import _deterministic_grounded_reply

    train = SimpleNamespace(
        train_number="20607",
        train_name="MGR Chennai Central - Mysuru Vande Bharat Express",
        train_type="Vande Bharat",
        origin_station_code="MAS",
        destination_station_code="MYS",
        total_distance_km=497.0,
        classes=["CC", "EC"],
        operating_days=["MON", "TUE"],
    )
    reply = _deterministic_grounded_reply(
        "I'm travelling from Chennai to Mysuru.",
        "20607",
        train,
        {"current_status": "AT_STATION", "current_delay_minutes": -14},
        None,
        None,
        None,
        {
            "context_resolved_from_history": True,
            "journey_intent": True,
            "telemetry_status": "CACHED_VERIFIED_DATA",
            "scheduled_halts": [{"name": "Katpadi Junction", "code": "KPD"}],
            "classes": ["CC", "EC"],
            "next_station": None,
            "data_freshness": "VERIFIED_SCHEDULE",
            "operating_days_verified": True,
            "is_historical_archival": False,
            "dataset_version": "railguard-curated-v1",
        },
    )

    assert "20607" in reply
    assert "MAS to MYS" in reply
    assert "Katpadi Junction (KPD)" in reply
    assert "14 min early" in reply
    assert "does not currently provide the next stop" in reply
    assert "+-14" not in reply



def test_family_connect_intent_is_detected_for_natural_sharing_questions():
    from app.api.v1.endpoints.assistant import _is_family_connect_intent

    assert _is_family_connect_intent("How can I share my live train journey with my family using RailGuard?")
    assert _is_family_connect_intent("How do I generate a Family Connect sharing link?")
    assert not _is_family_connect_intent("What is the current running status of Train 20607?")


def test_family_connect_reply_explains_railguard_flow_without_generic_fallback():
    from app.api.v1.endpoints.assistant import _deterministic_grounded_reply

    reply = _deterministic_grounded_reply(
        "How can I share my live train journey with my family using RailGuard?",
        None, None, None, None, None, None,
        {"family_connect_intent": True, "is_greeting": False},
    )

    assert "Family Connect" in reply
    assert "My Journeys" in reply
    assert "share" in reply.lower()
    assert "link" in reply.lower()
    assert "Ask me about a specific train number" not in reply


def test_unresolved_train_name_returns_specific_directory_limitation():
    from app.api.v1.endpoints.assistant import _deterministic_grounded_reply

    reply = _deterministic_grounded_reply(
        "Does Kittur Rani Chennamma Express stop at Bengaluru?",
        None, None, None, None, None, None,
        {"train_name_query": True, "requested_train_name": "Kittur Rani Chennamma Express"},
    )

    assert "Kittur Rani Chennamma Express" in reply
    assert "verified railway directory" in reply
    assert "Ask me about a specific train number" not in reply



def test_new_origin_destination_search_is_not_a_train_follow_up():
    from app.api.v1.endpoints.assistant import _is_route_search_query

    assert _is_route_search_query("What trains are available from Yeshwantpur Junction to Chennai Central?")
    assert _is_route_search_query("Find train options from Bengaluru to Mysuru")
    assert not _is_route_search_query("What is the next station for that train?")


def test_train_status_takes_precedence_over_station_facilities_in_same_context():
    from types import SimpleNamespace
    from app.api.v1.endpoints.assistant import _deterministic_grounded_reply

    train = SimpleNamespace(
        train_number="20607", train_name="MGR Chennai Central - Mysuru Vande Bharat Express",
        train_type="Vande Bharat", origin_station_code="MAS", destination_station_code="MYS",
        total_distance_km=497.0, classes=["CC", "EC"], operating_days=["MON", "TUE"],
    )
    station = SimpleNamespace(name="KSR Bengaluru City", code="SBC", platforms_count=10, facilities=["WiFi"])
    reply = _deterministic_grounded_reply(
        "What is the current running status of train 20607?", "20607", train,
        {"current_status": "NOT_STARTED", "current_delay_minutes": None}, station, None, None,
        {"telemetry_status": "LIVE_TELEMETRY", "next_station": None, "data_freshness": "VERIFIED_SCHEDULE"},
    )
    assert "20607" in reply
    assert "KSR Bengaluru" not in reply
