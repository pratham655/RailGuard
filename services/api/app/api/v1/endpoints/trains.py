from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.schemas.train import (
    Train,
    TrainDiscoverItem,
    TrainDiscoverResponse,
    TrainRoute,
    TrainSearchResponse,
)

router = APIRouter()


def _parse_hhmm(time_str: Optional[str]) -> Optional[int]:
    if not time_str or ":" not in time_str:
        return None
    try:
        parts = time_str.strip().split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except (ValueError, IndexError):
        return None


def _format_duration(minutes: Optional[int]) -> Optional[str]:
    if minutes is None or minutes < 0:
        return None
    hrs, mins = divmod(minutes, 60)
    return f"{hrs}h {mins:02d}m"


@router.get(
    "/search",
    response_model=TrainSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search trains",
    description="Search trains by train number, name, origin, or destination station code.",
)
async def search_trains(
    q: str = Query(..., min_length=1, description="Train number or partial name"),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> TrainSearchResponse:
    results = await provider.search_trains(q)
    return TrainSearchResponse(total=len(results), query=q, results=results)


@router.get(
    "/discover",
    response_model=TrainDiscoverResponse,
    status_code=status.HTTP_200_OK,
    summary="Discover and filter trains using verified timetables",
    description="Filter trains by origin/destination stations, category, departure window, and duration.",
)
async def discover_trains(
    q: Optional[str] = Query(default=None, description="Optional train number, name, or station code"),
    from_station: Optional[str] = Query(default=None, description="Optional boarding station code"),
    to_station: Optional[str] = Query(default=None, description="Optional destination station code"),
    category: Optional[str] = Query(default=None, description="Optional train category filter (Vande Bharat, Rajdhani, etc.)"),
    departure_window: Optional[str] = Query(default=None, description="morning | afternoon | evening | night"),
    max_duration_minutes: Optional[int] = Query(default=None, ge=30),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> TrainDiscoverResponse:
    # Gather trains from provider cleanly without duplicating static train catalogs in routes
    trains_map: Dict[str, Train] = {}
    if q and q.strip():
        for t in await provider.search_trains(q.strip()):
            trains_map[t.train_number] = t
    elif from_station and from_station.strip():
        # Search using boarding code + fallback general queries so connecting intermediate stops match
        for token in [from_station.strip(), "Express", "Rajdhani", "Shatabdi", "Vande Bharat", "Duronto", "Mail"]:
            for t in await provider.search_trains(token):
                trains_map[t.train_number] = t
    else:
        for token in ["Express", "Rajdhani", "Shatabdi", "Vande Bharat", "Duronto", "Garib", "Mail"]:
            for t in await provider.search_trains(token):
                trains_map[t.train_number] = t

    from_code = from_station.strip().upper() if from_station and from_station.strip() else None
    to_code = to_station.strip().upper() if to_station and to_station.strip() else None
    cat_filter = category.strip().lower() if category and category.strip() and category.lower() != "all" else None
    win_filter = departure_window.strip().lower() if departure_window and departure_window.strip() else None

    categories_found = sorted({t.train_type for t in trains_map.values()})
    items: List[TrainDiscoverItem] = []

    for train in trains_map.values():
        if cat_filter and cat_filter not in train.train_type.lower():
            continue

        route = await provider.get_train_route(train.train_number)
        if not route or not route.halts:
            continue

        halts = route.halts
        b_idx = 0
        d_idx = len(halts) - 1

        if from_code:
            b_idx = next((i for i, h in enumerate(halts) if h.station_code.upper() == from_code), -1)
            if b_idx == -1:
                continue
        if to_code:
            d_idx = next((i for i, h in enumerate(halts) if h.station_code.upper() == to_code), -1)
            if d_idx == -1:
                continue
        if from_code and to_code and b_idx >= d_idx:
            continue

        board_halt = halts[b_idx]
        dest_halt = halts[d_idx]
        dep_time = board_halt.scheduled_departure or board_halt.scheduled_arrival
        arr_time = dest_halt.scheduled_arrival or dest_halt.scheduled_departure

        dep_mins = _parse_hhmm(dep_time)
        arr_mins = _parse_hhmm(arr_time)
        duration_mins: Optional[int] = None
        if dep_mins is not None and arr_mins is not None:
            day_diff = max(0, (dest_halt.day_count or 1) - (board_halt.day_count or 1))
            raw_diff = (day_diff * 1440) + arr_mins - dep_mins
            if raw_diff < 0:
                raw_diff += 1440
            duration_mins = raw_diff

        if max_duration_minutes is not None and duration_mins is not None and duration_mins > max_duration_minutes:
            continue

        if win_filter and dep_mins is not None:
            hr = dep_mins // 60
            if win_filter == "morning" and not (5 <= hr < 12):
                continue
            elif win_filter == "afternoon" and not (12 <= hr < 17):
                continue
            elif win_filter == "evening" and not (17 <= hr < 21):
                continue
            elif win_filter == "night" and not (hr >= 21 or hr < 5):
                continue

        seg_dist = round(max(0.0, dest_halt.distance_from_origin_km - board_halt.distance_from_origin_km), 1)
        items.append(
            TrainDiscoverItem(
                **train.model_dump(),
                departure_time=dep_time,
                arrival_time=arr_time,
                duration_minutes=duration_mins,
                duration_label=_format_duration(duration_mins),
                boarding_station_code=board_halt.station_code,
                boarding_station_name=board_halt.station_name,
                alighting_station_code=dest_halt.station_code,
                alighting_station_name=dest_halt.station_name,
                segment_distance_km=seg_dist or train.total_distance_km,
                halts_count=len(halts),
                available_categories=categories_found,
            )
        )

    return TrainDiscoverResponse(total=len(items), categories=categories_found, results=items)


@router.get(
    "/{train_number}",
    response_model=Train,
    status_code=status.HTTP_200_OK,
    summary="Get train details",
    description="Retrieve train metadata, operating days, and class configurations.",
)
async def get_train(
    train_number: str,
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> Train:
    train = await provider.get_train_by_number(train_number)
    if not train:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Train with number '{train_number}' was not found in railway directory.",
        )
    return train


@router.get(
    "/{train_number}/route",
    response_model=TrainRoute,
    status_code=status.HTTP_200_OK,
    summary="Get train route halts",
    description="Retrieve complete timetable, intermediate station halts, and arrival/departure schedule.",
)
async def get_train_route(
    train_number: str,
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> TrainRoute:
    route = await provider.get_train_route(train_number)
    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Route for train '{train_number}' was not found.",
        )
    return route
