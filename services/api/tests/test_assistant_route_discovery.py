from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.api.v1.endpoints.assistant import (
    _discover_route_matches,
    _parse_origin_destination,
    _is_route_search_query,
)


def test_parse_origin_destination_is_not_station_specific():
    assert _parse_origin_destination(
        "Find trains available from Alpha Junction to Beta Central. Show timings."
    ) == ("Alpha Junction", "Beta Central")


@pytest.mark.asyncio
async def test_route_discovery_uses_resolved_station_codes_and_provider_catalogue():
    origin = SimpleNamespace(code="AAA", name="Alpha Junction", city="Alpha")
    destination = SimpleNamespace(code="BBB", name="Beta Central", city="Beta")
    train = SimpleNamespace(
        train_number="54321",
        train_name="Intercity Express",
        train_type="Express",
        operating_days=["Mon", "Wed", "Fri"],
        operating_days_verified=True,
        is_historical_archival=False,
        data_freshness="VERIFIED_SCHEDULE",
        source="test_catalogue",
        provenance=SimpleNamespace(freshness=SimpleNamespace(value="VERIFIED_SCHEDULE"), provider_id="test_catalogue"),
    )
    route = SimpleNamespace(halts=[
        SimpleNamespace(station_code="AAA", station_name="Alpha Junction", scheduled_departure="08:10", scheduled_arrival=None),
        SimpleNamespace(station_code="BBB", station_name="Beta Central", scheduled_departure=None, scheduled_arrival="11:40"),
    ])
    provider = SimpleNamespace(
        search_stations=AsyncMock(side_effect=[[origin], [destination]]),
        discover_trains_paginated=AsyncMock(return_value=(
            [train], 1, ["Express"], {"54321": route},
            {"catalogue_status": "DATABASE_BACKED", "status_detail": "catalogue ready"},
        )),
        get_train_route=AsyncMock(),
    )

    result = await _discover_route_matches(
        "Find trains from Alpha Junction to Beta Central", provider
    )

    assert result["status"] == "ok"
    assert result["origin"]["code"] == "AAA"
    assert result["destination"]["code"] == "BBB"
    assert result["results"] == [{
        "train_number": "54321",
        "train_name": "Intercity Express",
        "train_type": "Express",
        "origin_code": "AAA",
        "origin_name": "Alpha Junction",
        "destination_code": "BBB",
        "destination_name": "Beta Central",
        "departure_time": "08:10",
        "arrival_time": "11:40",
        "operating_days": ["Mon", "Wed", "Fri"],
        "operating_days_verified": True,
        "is_historical_archival": False,
        "data_freshness": "VERIFIED_SCHEDULE",
        "source": "test_catalogue",
        "intermediate_stations": [],
    }]
    provider.discover_trains_paginated.assert_awaited_once_with(
        from_station="AAA",
        to_station="BBB",
        include_historical=True,
        page=1,
        limit=50,
    )


@pytest.mark.asyncio
async def test_route_discovery_does_not_guess_when_station_name_is_ambiguous():
    first = SimpleNamespace(code="AAA", name="Central Station", city="Metro")
    second = SimpleNamespace(code="AAB", name="Central Terminal", city="Metro")
    provider = SimpleNamespace(
        search_stations=AsyncMock(side_effect=[[first, second], []]),
        discover_trains_paginated=AsyncMock(),
    )

    result = await _discover_route_matches("Find trains from Central to Unknown", provider)

    assert result["status"] == "station_unresolved"
    provider.discover_trains_paginated.assert_not_awaited()



def test_station_facilities_query_extracts_full_station_name_without_fixed_station_list():
    from app.api.v1.endpoints.assistant import _extract_station_query

    assert _extract_station_query(
        "I'm travelling through Alpha Junction. Explain passenger facilities."
    ) == "Alpha Junction"


def test_station_facilities_intent_is_recognized_for_natural_language_requests():
    from app.api.v1.endpoints.assistant import _is_station_facilities_query

    assert _is_station_facilities_query(
        "I'm travelling through Alpha Junction. Explain passenger facilities including waiting rooms and parking."
    )


def test_stream_and_non_stream_share_deterministic_intent_for_route_search():
    from app.api.v1.endpoints.assistant import _is_deterministic_grounding_intent

    facts = {"route_search_intent": True}
    assert _is_deterministic_grounding_intent(facts, "Find trains from Alpha Junction to Beta Central")


def test_station_facilities_are_deterministic_even_when_station_is_not_resolved():
    from app.api.v1.endpoints.assistant import _is_deterministic_grounding_intent

    facts = {"station_facilities_query": True}
    assert _is_deterministic_grounding_intent(
        facts,
        "I'm travelling through Alpha Junction. Explain passenger facilities."
    )


@pytest.mark.asyncio
async def test_station_resolution_collapses_duplicate_alias_records_to_richer_canonical_record():
    from app.api.v1.endpoints.assistant import _resolve_station_query

    legacy = SimpleNamespace(code="BCT", name="Mumbai Central", city=None, source_priority=100, latitude=None, longitude=None)
    current = SimpleNamespace(code="MMCT", name="Mumbai Central", city="Mumbai", source_priority=100, latitude=18.9696, longitude=72.8194)
    provider = SimpleNamespace(search_stations=AsyncMock(return_value=[legacy, current]))

    station, options = await _resolve_station_query("Mumbai Central", provider)

    assert station.code == "MMCT"
    assert [item.code for item in options] == ["MMCT"]


@pytest.mark.asyncio
async def test_station_resolution_keeps_same_named_stations_in_different_cities_ambiguous():
    from app.api.v1.endpoints.assistant import _resolve_station_query

    mumbai = SimpleNamespace(code="AAA", name="Central Station", city="Mumbai", source_priority=100, latitude=1.0, longitude=1.0)
    chennai = SimpleNamespace(code="BBB", name="Central Station", city="Chennai", source_priority=100, latitude=2.0, longitude=2.0)
    provider = SimpleNamespace(search_stations=AsyncMock(return_value=[mumbai, chennai]))

    station, options = await _resolve_station_query("Central Station", provider)

    assert station is None
    assert {item.code for item in options} == {"AAA", "BBB"}


def test_parse_origin_destination_supports_between_station_questions():
    assert _parse_origin_destination(
        "What are the major stations between Bengaluru and Mysuru?"
    ) == ("Bengaluru", "Mysuru")


def test_major_stations_between_is_recognized_as_route_discovery():
    assert _is_route_search_query(
        "What are the major stations between Bengaluru and Mysuru?"
    )


def test_next_available_query_is_recognized_for_current_schedule_only():
    from app.api.v1.endpoints.assistant import _is_next_available_query

    assert _is_next_available_query(
        "What is the next available train from Chennai Central to Mysuru?"
    )
    assert not _is_next_available_query(
        "Find trains from Chennai Central to Mysuru."
    )


@pytest.mark.asyncio
async def test_city_query_prefers_unique_configured_primary_station_hub():
    from app.api.v1.endpoints.assistant import _resolve_station_query

    stations = [
        SimpleNamespace(code="SBC", name="KSR Bengaluru City", city="Bengaluru", source_priority=100),
        SimpleNamespace(code="SMVB", name="SMVT Bengaluru", city="Bengaluru", source_priority=100),
        SimpleNamespace(code="YPR", name="Yesvantpur Junction", city="Bengaluru", source_priority=100),
    ]
    provider = SimpleNamespace(search_stations=AsyncMock(return_value=stations))

    station, options = await _resolve_station_query("Bengaluru", provider)

    assert station.code == "SBC"
    assert [item.code for item in options] == ["SBC"]
