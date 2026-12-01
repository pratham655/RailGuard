from fastapi import APIRouter, Depends, status

from app.providers.images import (
    BaseImageProvider,
    HeroMediaItem,
    RailwayGalleryResponse,
    get_image_provider,
)

router = APIRouter()


@router.get(
    "/hero/{section}",
    response_model=HeroMediaItem,
    status_code=status.HTTP_200_OK,
    summary="Get attributed hero photography for a RailGuard section",
    description="Fetches licensed railway photography and source metadata via the centralized backend image provider.",
)
async def get_hero_media(
    section: str,
    image_provider: BaseImageProvider = Depends(get_image_provider),
) -> HeroMediaItem:
    return await image_provider.get_section_hero(section)


@router.get(
    "/gallery",
    response_model=RailwayGalleryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get scenic & rolling stock Indian Railways photography gallery",
    description="Returns curated, attributed Indian Railways imagery (Vande Bharat, Rajdhani, Shatabdi, Konkan, Mountain Rail, Heritage Stations, LHB Coaches).",
)
async def get_railway_gallery(
    image_provider: BaseImageProvider = Depends(get_image_provider),
) -> RailwayGalleryResponse:
    return await image_provider.get_inspiration_gallery()
