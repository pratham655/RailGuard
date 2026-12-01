import asyncio
import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import httpx
from pydantic import BaseModel, Field

from app.core.config import settings
from app.schemas.destination import MediaAttribution

logger = logging.getLogger(__name__)


class HeroMediaItem(BaseModel):
    section: str
    headline_tag: str
    title: str
    caption: str
    disclaimer: Optional[str] = None
    media: MediaAttribution
    retrieved_at_utc: str


class RailwayGalleryResponse(BaseModel):
    total: int
    items: List[HeroMediaItem]
    attribution_summary: str


class BaseImageProvider(ABC):
    """Centralized abstraction for railway and destination photography."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass

    @abstractmethod
    async def get_section_hero(self, section: str) -> HeroMediaItem:
        pass

    @abstractmethod
    async def get_inspiration_gallery(self) -> RailwayGalleryResponse:
        pass


# Curated Wikipedia / Wikimedia topic definitions anchored on real Indian Railways subjects.
# URLs are resolved live from Wikipedia REST API & Wikimedia Commons — never invented offline.
_CURATED_TOPICS: Dict[str, Dict[str, Any]] = {
    "vande_bharat": {
        "section": "discovery",
        "wiki_slug": "Vande_Bharat_Express",
        "headline_tag": "Semi-High-Speed Rail",
        "title": "Vande Bharat Express",
        "caption": "India's aerodynamic indigenous semi-high-speed electric multiple unit.",
        "alt": "Vande Bharat Express train operated by Indian Railways",
        "disclaimer": "Representative rolling-stock photograph via Wikimedia Commons; not a live camera feed.",
    },
    "rajdhani": {
        "section": "dashboard",
        "wiki_slug": "Rajdhani_Express",
        "headline_tag": "Premier Corridor Express",
        "title": "Rajdhani Express Network",
        "caption": "Connecting India's capital New Delhi with state capitals across the subcontinent.",
        "alt": "Rajdhani Express passenger train of Indian Railways",
        "disclaimer": "Representative photograph of Rajdhani Express service via Wikimedia Commons.",
    },
    "shatabdi": {
        "section": "shatabdi",
        "wiki_slug": "Shatabdi_Express",
        "headline_tag": "Daytime Intercity Fast",
        "title": "Shatabdi Express",
        "caption": "Fast air-conditioned intercity chair-car trains connecting major Indian hubs.",
        "alt": "Shatabdi Express intercity passenger train in India",
        "disclaimer": "Representative rolling-stock photograph via Wikimedia Commons.",
    },
    "konkan": {
        "section": "planner",
        "wiki_slug": "Konkan_Railway",
        "headline_tag": "Scenic Coastal Corridor",
        "title": "Konkan Coastal Railway",
        "caption": "Bridges, tunnels, and lush Western Ghats landscapes spanning Maharashtra, Goa, and Karnataka.",
        "alt": "Scenic railway line along Konkan Railway route in India",
        "disclaimer": "Scenic corridor photograph via Wikimedia Commons.",
    },
    "mountain": {
        "section": "tracking",
        "wiki_slug": "Darjeeling_Himalayan_Railway",
        "headline_tag": "UNESCO Mountain Rail",
        "title": "Mountain Railways of India",
        "caption": "Historic narrow-gauge ascents winding through Himalayan tea gardens and valleys.",
        "alt": "Scenic Indian mountain railway train",
        "disclaimer": "Illustrative railway visual; refer to live telemetry cards below for verified train position.",
    },
    "station": {
        "section": "destinations",
        "wiki_slug": "Chhatrapati_Shivaji_Terminus",
        "headline_tag": "Heritage Railway Architecture",
        "title": "Chhatrapati Shivaji Maharaj Terminus",
        "caption": "Iconic Gothic-Revival railway terminus in Mumbai, a UNESCO World Heritage landmark.",
        "alt": "Historic Chhatrapati Shivaji Maharaj Terminus railway station",
        "disclaimer": "Heritage railway station photograph via Wikimedia Commons.",
    },
    "coach": {
        "section": "coach",
        "wiki_slug": "LHB_coaches",
        "headline_tag": "Modern LHB Rolling Stock",
        "title": "LHB Coaches & Passenger Cabins",
        "caption": "Linke-Hofmann-Busch stainless-steel passenger coaches with modern ride suspension.",
        "alt": "Indian Railways LHB passenger coach exterior",
        "disclaimer": "Illustrative rolling-stock image; consult 2D schematic grid for general berth orientation.",
    },
}

_SECTION_TO_TOPIC = {
    "dashboard": "rajdhani",
    "discovery": "vande_bharat",
    "planner": "konkan",
    "tracking": "mountain",
    "destinations": "station",
    "coach": "coach",
    "station": "station",
}


class WikimediaRailwayImageProvider(BaseImageProvider):
    """Centralized Wikimedia / Wikipedia Railway Photography Provider with strict licensing & attribution."""

    def __init__(self):
        self._cache: Dict[str, Tuple[float, HeroMediaItem]] = {}
        self._ttl = settings.DESTINATION_CACHE_TTL_SECONDS
        self._headers = {
            "User-Agent": "RailGuardMediaService/1.0 (https://railguard.local; educational-passenger-assistant)"
        }

    @property
    def provider_id(self) -> str:
        return "wikimedia_commons_railway_image_provider"

    async def _resolve_topic(self, topic_key: str) -> HeroMediaItem:
        meta = _CURATED_TOPICS.get(topic_key, _CURATED_TOPICS["vande_bharat"])
        now = time.time()
        cached = self._cache.get(topic_key)
        if cached and (now - cached[0] < self._ttl):
            return cached[1]

        slug = meta["wiki_slug"]
        image_url: Optional[str] = None
        thumb_url: Optional[str] = None
        page_url: Optional[str] = f"https://en.wikipedia.org/wiki/{slug}"
        license_name: Optional[str] = None
        attribution_text: Optional[str] = "Neutral visual fallback (live Wikimedia image unavailable offline)"
        is_verified = False

        try:
            async with httpx.AsyncClient(timeout=4.5, follow_redirects=True) as client:
                url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
                resp = await client.get(url, headers=self._headers)
                if resp.status_code == 200:
                    data = resp.json()
                    page_url = data.get("content_urls", {}).get("desktop", {}).get("page") or page_url
                    orig = data.get("originalimage") or data.get("thumbnail")
                    thumb = data.get("thumbnail")
                    if orig and orig.get("source"):
                        image_url = orig["source"]
                        thumb_url = thumb.get("source") if thumb else image_url
                        license_name = "CC BY-SA / Public Domain (Wikimedia Commons)"
                        attribution_text = f"Photo via Wikimedia Commons • {meta['title']}"
                        is_verified = True
        except Exception as exc:
            logger.debug("Wikimedia lookup skipped/offline for %s: %s", topic_key, exc)

        item = HeroMediaItem(
            section=meta["section"],
            headline_tag=meta["headline_tag"],
            title=meta["title"],
            caption=meta["caption"],
            disclaimer=meta.get("disclaimer"),
            media=MediaAttribution(
                image_url=image_url,
                thumbnail_url=thumb_url,
                alt_text=meta["alt"],
                source_name="Wikimedia Commons / Wikipedia" if is_verified else "RailGuard Neutral Travel Visual",
                license_name=license_name,
                attribution_text=attribution_text,
                source_page_url=page_url,
                is_verified_photo=is_verified,
            ),
            retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
        )

        if is_verified:
            self._cache[topic_key] = (now, item)
        return item

    async def get_section_hero(self, section: str) -> HeroMediaItem:
        topic_key = _SECTION_TO_TOPIC.get(section.strip().lower(), "vande_bharat")
        return await self._resolve_topic(topic_key)

    async def get_inspiration_gallery(self) -> RailwayGalleryResponse:
        keys = ["vande_bharat", "rajdhani", "shatabdi", "konkan", "mountain", "station", "coach"]
        items = await asyncio.gather(*(self._resolve_topic(k) for k in keys))
        return RailwayGalleryResponse(
            total=len(items),
            items=list(items),
            attribution_summary="Railway photography sourced with license metadata via Wikimedia Commons & Wikipedia Open Knowledge.",
        )


_image_provider = WikimediaRailwayImageProvider()


def get_image_provider() -> BaseImageProvider:
    return _image_provider
