from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.schemas.station import Station, StationSearchResponse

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
    status_code=status.HTTP_200_OK,
    summary="Get detailed station facilities and accessibility navigation",
    description="Retrieve platform walking instructions, wheelchair ramps, waiting halls, and food plazas.",
)
async def get_station_facilities(
    station_code: str,
    provider: BaseRailwayProvider = Depends(get_railway_provider),
):
    station = await provider.get_station_by_code(station_code)
    if not station:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Station '{station_code}' not found.",
        )

    return {
        "station_code": station.code,
        "station_name": station.name,
        "platforms_count": station.platforms_count,
        "accessibility": {
            "wheelchair_ramps": True,
            "tactile_paths": True,
            "escalators_platforms": ["Platform 1", "Platform 2/3"],
            "elevators": ["Platform 1 to Foot Overbridge 2"],
        },
        "amenities": [
            {"name": "IRCTC Executive Lounge", "location": "Platform 1 near Main Concourse", "operating_hours": "24x7"},
            {"name": "Cloak Room", "location": "Platform 1 near Exit 2", "operating_hours": "24x7"},
            {"name": "Jan Aahar / Food Plaza", "location": "Platform 1 & Platform 2", "operating_hours": "06:00 - 23:00"},
            {"name": "First Aid Medical Booth", "location": "Platform 1 Station Master Office", "operating_hours": "24x7"},
            {"name": "Prepaid Auto & Taxi Stand", "location": "Main Entrance Gate 1", "operating_hours": "24x7"},
        ],
        "coach_positioning_guide": (
            "Standard Superfast Train 12951 halts with Coach B4 approximately at Platform Pillar #14. "
            "Follow digital overhead coach guidance displays on platform."
        ),
    }
