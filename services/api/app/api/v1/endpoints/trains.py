import math
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.providers.base import BaseRailwayProvider
from app.providers.database_provider import CatalogueUnavailableError
from app.providers.factory import get_railway_provider
from app.schemas.train import (
    CatalogueStatus,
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


async def _get_status_safe(provider: BaseRailwayProvider) -> Dict[str, Any]:
    if hasattr(provider, "get_catalogue_status"):
        return await provider.get_catalogue_status()
    return {
        "catalogue_status": CatalogueStatus.STARTER_FALLBACK_ONLY,
        "database_connected": False,
        "database_trains_count": 0,
        "catalogue_trains_count": 0,
        "status_detail": "Provider catalogue status unavailable.",
    }


@router.get(
    "/catalogue/status",
    status_code=status.HTTP_200_OK,
    summary="Inspect railway timetable catalogue availability",
    description="Distinguishes MongoDB-backed catalogue vs starter baseline vs unavailable database.",
)
async def get_catalogue_status(
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> Dict[str, Any]:
    return await _get_status_safe(provider)


@router.get(
    "/search",
    response_model=TrainSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search trains",
    description="Search trains by normalized train number (including leading zeros), name, aliases, or station code.",
)
async def search_trains(
    q: str = Query(..., min_length=1, description="Train number, name, or station code"),
    page: int = Query(default=1, ge=1, description="1-based page number"),
    limit: int = Query(default=24, ge=1, le=100, description="Results per page (default 24, max 100)"),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> TrainSearchResponse:
    try:
        if hasattr(provider, "search_trains_paginated"):
            results, total_matching, status_info = await provider.search_trains_paginated(q, page=page, limit=limit)
        else:
            all_res = await provider.search_trains(q)
            total_matching = len(all_res)
            start = (page - 1) * limit
            results = all_res[start : start + limit]
            status_info = await _get_status_safe(provider)
    except CatalogueUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    total_pages = max(1, math.ceil(total_matching / limit)) if total_matching > 0 else 1
    return TrainSearchResponse(
        total=len(results),
        query=q,
        results=results,
        total_matching=total_matching,
        page=page,
        limit=limit,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1,
        catalogue_status=status_info["catalogue_status"],
        catalogue_trains_count=status_info["catalogue_trains_count"],
        status_detail=status_info.get("status_detail"),
    )


@router.get(
    "/discover",
    response_model=TrainDiscoverResponse,
    status_code=status.HTTP_200_OK,
    summary="Discover and filter trains using database-backed timetables",
    description="Filter trains by origin/destination stations, category, departure window, duration, and pagination.",
)
async def discover_trains(
    q: Optional[str] = Query(default=None, description="Optional train number, name, or station code"),
    from_station: Optional[str] = Query(default=None, description="Optional boarding station code"),
    to_station: Optional[str] = Query(default=None, description="Optional destination station code"),
    category: Optional[str] = Query(default=None, description="Optional train category filter (Vande Bharat, Rajdhani, etc.)"),
    departure_window: Optional[str] = Query(default=None, description="morning | afternoon | evening | night"),
    max_duration_minutes: Optional[int] = Query(default=None, ge=30),
    include_historical: bool = Query(default=True, description="Include historical archival 2017 baseline timetables"),
    page: int = Query(default=1, ge=1, description="1-based page number"),
    limit: int = Query(default=24, ge=1, le=100, description="Results per page (default 24, max 100)"),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> TrainDiscoverResponse:
    from_code = from_station.strip().upper() if from_station and from_station.strip() else None
    to_code = to_station.strip().upper() if to_station and to_station.strip() else None
    win_filter = (
        departure_window.strip().lower()
        if departure_window and departure_window.strip() and departure_window.strip().lower() != "all"
        else None
    )
    supports_db_pagination = hasattr(provider, "discover_trains_paginated")
    needs_post_halt_filter = bool(win_filter or max_duration_minutes is not None) and not supports_db_pagination

    try:
        if supports_db_pagination:
            trains_list, total_matching, categories_found, routes_map, status_info = await provider.discover_trains_paginated(
                q=q,
                from_station=from_code,
                to_station=to_code,
                category=category,
                departure_window=win_filter,
                max_duration_minutes=max_duration_minutes,
                include_historical=include_historical,
                page=page,
                limit=limit,
            )
        else:
            raw_trains = await provider.search_trains(q.strip() if q and q.strip() else "a")
            trains_list = raw_trains
            total_matching = len(raw_trains)
            categories_found = sorted({t.train_type for t in raw_trains})
            routes_map = {}
            status_info = await _get_status_safe(provider)
    except CatalogueUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    built_items: List[TrainDiscoverItem] = []
    for train in trains_list:
        route = routes_map.get(train.train_number) or await provider.get_train_route(train.train_number)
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

        if max_duration_minutes is not None and (duration_mins is None or duration_mins > max_duration_minutes):
            continue

        if win_filter:
            if dep_mins is None:
                continue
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
        built_items.append(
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

    if needs_post_halt_filter:
        total_matching = len(built_items)
        start = max(0, (page - 1) * limit)
        page_items = built_items[start : start + limit]
    else:
        page_items = built_items

    total_pages = max(1, math.ceil(total_matching / limit)) if total_matching > 0 else 1
    return TrainDiscoverResponse(
        total=len(page_items),
        categories=categories_found,
        results=page_items,
        total_matching=total_matching,
        page=page,
        limit=limit,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1,
        catalogue_status=status_info["catalogue_status"],
        catalogue_trains_count=status_info["catalogue_trains_count"],
        status_detail=status_info.get("status_detail"),
    )


@router.get(
    "/{train_number}",
    response_model=Train,
    status_code=status.HTTP_200_OK,
    summary="Get train details",
    description="Retrieve train metadata, operating days, and class configurations using normalized train numbers.",
)
async def get_train(
    train_number: str,
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> Train:
    try:
        train = await provider.get_train_by_number(train_number)
    except CatalogueUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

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
    try:
        route = await provider.get_train_route(train_number)
    except CatalogueUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Route for train '{train_number}' was not found.",
        )
    return route
