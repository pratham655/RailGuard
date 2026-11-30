from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.providers.base import BaseRailwayProvider
from app.providers.factory import get_railway_provider
from app.schemas.train import Train, TrainRoute, TrainSearchResponse

router = APIRouter()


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
