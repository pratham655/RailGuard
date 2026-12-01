from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.providers.base import BaseRailwayProvider
from app.providers.destination import BaseDestinationProvider, get_destination_provider
from app.providers.factory import get_railway_provider
from app.schemas.destination import DestinationDiscoveryResponse, TrainCategoryMediaResponse
from app.schemas.station import Station

router = APIRouter()


@router.get(
    "/by-station/{station_code}",
    response_model=DestinationDiscoveryResponse,
    status_code=status.HTTP_200_OK,
    summary="Explore destination guide for a railway station",
    description="Retrieve grounded city overview, nearby landmarks, straight-line distances from station, culinary/cultural experiences, and attributed photos.",
)
async def explore_destination_by_station(
    station_code: str,
    railway_provider: BaseRailwayProvider = Depends(get_railway_provider),
    dest_provider: BaseDestinationProvider = Depends(get_destination_provider),
) -> DestinationDiscoveryResponse:
    station = await railway_provider.get_station_by_code(station_code)
    if not station:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Railway station '{station_code}' not found in verified directory.",
        )

    return await dest_provider.get_destination_by_station(station)


@router.get(
    "/search",
    response_model=List[Station],
    status_code=status.HTTP_200_OK,
    summary="Search featured destination stations",
    description="Search supported Indian railway destination hubs by city, state, or station code.",
)
async def search_destinations(
    q: str = Query(default="", description="Optional city, state, or station code filter"),
    railway_provider: BaseRailwayProvider = Depends(get_railway_provider),
) -> List[Station]:
    query = q.strip() if q and q.strip() else "a"
    if not q.strip():
        # Query common major vowels/codes across station directory and deduplicate cleanly
        seen = {}
        for token in ["NDLS", "MMCT", "MYS", "MAS", "SBC", "BSB", "HWH", "ADI", "AGC", "PURI", "TVC", "JSM", "ASR"]:
            matches = await railway_provider.search_stations(token)
            for m in matches:
                seen[m.code] = m
        return list(seen.values())
    return await railway_provider.search_stations(query)


@router.get(
    "/media/trains/{train_type}",
    response_model=TrainCategoryMediaResponse,
    status_code=status.HTTP_200_OK,
    summary="Get attributed train category rolling-stock media",
    description="Retrieve attributed Wikimedia rolling-stock imagery for a train service category, or honest fallback metadata.",
)
async def get_train_media(
    train_type: str,
    dest_provider: BaseDestinationProvider = Depends(get_destination_provider),
) -> TrainCategoryMediaResponse:
    return await dest_provider.get_train_category_media(train_type)
