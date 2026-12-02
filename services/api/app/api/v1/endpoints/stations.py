from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.schemas.station import (
    Station,
    StationAccessibilityInfo,
    StationAmenityDetail,
    StationFacilitiesResponse,
    StationSearchResponse,
)

router = APIRouter()


@router.get(
    "/search",
    response_model=StationSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search railway stations",
    description="Search stations by station code, name, city, or state.",
)
async def search_stations(
    q: str = Query(..., min_length=1, description="Station code, name, or city"),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> StationSearchResponse:
    results = await provider.search_stations(q)
    return StationSearchResponse(total=len(results), query=q, results=results)


@router.get(
    "/{station_code}",
    response_model=Station,
    status_code=status.HTTP_200_OK,
    summary="Get station information",
    description="Retrieve station location coordinates, platforms count, and amenities.",
)
async def get_station(
    station_code: str,
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> Station:
    station = await provider.get_station_by_code(station_code)
    if not station:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Station '{station_code}' was not found in directory.",
        )
    return station


@router.get(
    "/{station_code}/facilities",
    response_model=StationFacilitiesResponse,
    status_code=status.HTTP_200_OK,
    summary="Get detailed station facilities and accessibility navigation",
    description="Retrieve station amenities, platform counts, and accessibility features backed by supported station records without fabricating missing facilities.",
)
async def get_station_facilities(
    station_code: str,
    provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> StationFacilitiesResponse:
    station = await provider.get_station_by_code(station_code)
    if not station:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Station '{station_code}' not found.",
        )

    raw_facilities = [f.strip() for f in (station.facilities or []) if f and f.strip()]
    facilities_verified = len(raw_facilities) > 0
    fac_lower = [f.lower() for f in raw_facilities]

    if facilities_verified:
        has_wheelchair: Optional[bool] = any("wheelchair" in f for f in fac_lower)
        has_medical: Optional[bool] = any(
            k in f for f in fac_lower for k in ("medical", "first aid", "clinic", "hospital", "pharmacy", "health")
        )
        has_escalator: Optional[bool] = any("escalator" in f or "lift" in f for f in fac_lower)
        has_lounge: Optional[bool] = any("lounge" in f or "waiting" in f or "hotel" in f for f in fac_lower)
        has_food: Optional[bool] = any("food" in f or "refreshment" in f for f in fac_lower)
        has_cloak: Optional[bool] = any("cloak" in f or "retiring" in f or "dormitory" in f for f in fac_lower)
        has_tactile: Optional[bool] = (
            True if any("tactile" in f for f in fac_lower) else None
        )
        location_suffix = (
            f"Concourse / Platforms (1–{station.platforms_count})"
            if station.platforms_count
            else "Concourse / Platforms"
        )
        amenities = [
            StationAmenityDetail(
                name=f,
                location=f"{station.name} {location_suffix}",
                operating_hours="Listed Station Facility (Check Station Display)",
            )
            for f in raw_facilities
        ]
    else:
        # Empty facilities list means facility records are unavailable — do not infer or fabricate amenities.
        has_wheelchair = None
        has_medical = None
        has_escalator = None
        has_lounge = None
        has_food = None
        has_cloak = None
        has_tactile = None
        amenities = []

    platform_summary = (
        f"{station.name} ({station.code}) has {station.platforms_count} listed platform(s)."
        if station.platforms_count is not None
        else f"Platform count for {station.name} ({station.code}) is unavailable in the directory."
    )

    return StationFacilitiesResponse(
        station_code=station.code,
        station_name=station.name,
        city=station.city,
        state=station.state,
        latitude=station.latitude,
        longitude=station.longitude,
        platforms_count=station.platforms_count,
        coords_verified=bool(
            getattr(station, "coords_verified", True)
            and station.latitude is not None
            and station.longitude is not None
        ),
        is_historical_archival=bool(getattr(station, "is_historical_archival", False)),
        facilities=raw_facilities,
        facilities_verified=facilities_verified,
        facilities_status="AVAILABLE" if facilities_verified else "UNAVAILABLE",
        wheelchair_accessible=has_wheelchair,
        medical_booth=has_medical,
        cloak_room=has_cloak,
        food_plaza=has_food,
        escalators_available=has_escalator,
        lounge_available=has_lounge,
        accessibility=StationAccessibilityInfo(
            wheelchair_ramps=has_wheelchair,
            tactile_paths=has_tactile,
            escalators_available=has_escalator,
            divyangjan_support="Request wheelchair assistance at the Station Master Office or RailMadad 139 before arrival.",
        ),
        amenities=amenities,
        coach_position_indicators=(
            f"{platform_summary} "
            "Check overhead electronic coach-position LED displays on your assigned departure platform 15 minutes prior to arrival."
        ),
        coach_positioning_guide=(
            f"Coach halt positions at {station.name} ({station.code}) vary by train composition and rake direction. "
            "Always confirm your coach sequence via platform digital indicator boards or NTES."
        ),
        provenance=station.provenance,
    )
