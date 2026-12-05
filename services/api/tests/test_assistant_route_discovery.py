from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.api.v1.endpoints.assistant import (
    _discover_route_matches,
    _parse_origin_destination,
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
