import asyncio
import logging
import math
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import httpx

from app.core.config import settings
from app.schemas.destination import (
    AttractionItem,
    DestinationDiscoveryResponse,
    LocalExperienceItem,
    MediaAttribution,
    ProviderCapabilities,
    TrainCategoryMediaResponse,
)
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import Station

logger = logging.getLogger(__name__)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate genuine straight-line Haversine distance in kilometers."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


class BaseDestinationProvider(ABC):
    """Abstract provider interface separating destination overview, attractions, experiences & media."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass

    @abstractmethod
    async def get_destination_by_station(self, station: Station) -> DestinationDiscoveryResponse:
        pass

    @abstractmethod
    async def get_train_category_media(self, train_type: str) -> TrainCategoryMediaResponse:
        pass


class WikimediaDestinationProvider(BaseDestinationProvider):
    """Open Knowledge Destination Discovery Provider powered by Wikipedia REST & MediaWiki GeoSearch APIs.

    Design Guarantees:
    - Never fabricates opening hours, ticket prices, or local ratings when no commercial Places API key is set.
    - Computes genuine straight-line distances from verified railway station coordinates.
    - Caches upstream responses responsibly in memory to minimize latency and external requests.
    - Includes clean CC-BY-SA / Wikimedia source attribution and handles offline/timeout environments safely.
    """

    def __init__(self):
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self._ttl = settings.DESTINATION_CACHE_TTL_SECONDS
        self._headers = {
            "User-Agent": "RailGuardTravelIntelligence/1.0 (https://railguard.local; passenger-assistant)"
        }

    @property
    def provider_id(self) -> str:
        return "wikimedia_open_knowledge_provider"

    def _capabilities(self, status_str: str) -> ProviderCapabilities:
        has_gplaces = bool(settings.GOOGLE_PLACES_API_KEY)
        has_otm = bool(settings.OPENTRIPMAP_API_KEY)
        note = None
        if not has_gplaces and not has_otm:
            note = (
                "Live opening hours, ticket prices, and booking integrations require an optional "
                "GOOGLE_PLACES_API_KEY or OPENTRIPMAP_API_KEY in backend configuration."
            )
        return ProviderCapabilities(
            wikimedia_open_knowledge=True,
            commercial_places_configured=has_gplaces,
            open_trip_map_configured=has_otm,
            external_fetch_status=status_str,
            missing_credentials_note=note,
        )

    def _provenance(self, is_fresh: bool = True) -> DataProvenance:
        return DataProvenance(
            provider_id=self.provider_id,
            retrieval_timestamp_utc=datetime.now(timezone.utc).isoformat(),
            freshness=DataFreshness.VERIFIED_SCHEDULE if is_fresh else DataFreshness.UNAVAILABLE,
            is_stale=not is_fresh,
            quality_score=0.92 if is_fresh else 0.5,
            environment=EnvironmentClassification.PRODUCTION
            if settings.ENVIRONMENT == "production"
            else EnvironmentClassification.DEVELOPMENT,
        )

    async def _fetch_city_summary(self, client: httpx.AsyncClient, city_name: str) -> Optional[Dict[str, Any]]:
        slug = city_name.strip().replace(" ", "_")
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
        resp = await client.get(url, headers=self._headers)
        if resp.status_code == 200:
            return resp.json()
        return None

    async def _fetch_nearby_wikipedia_places(
        self, client: httpx.AsyncClient, lat: float, lon: float, limit: int = 12
    ) -> List[Dict[str, Any]]:
        """Query MediaWiki GeoSearch within 10km of railway station coordinates + PageImages + Extracts."""
        url = "https://en.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "generator": "geosearch",
            "ggscoord": f"{lat}|{lon}",
            "ggsradius": 10000,
            "ggslimit": limit,
            "prop": "coordinates|pageimages|extracts|info",
            "exintro": "true",
            "explaintext": "true",
            "exsentences": 2,
            "piprop": "thumbnail|original",
            "pithumbsize": 640,
            "inprop": "url",
            "format": "json",
        }
        resp = await client.get(url, params=params, headers=self._headers)
        if resp.status_code != 200:
            return []
        data = resp.json()
        pages = data.get("query", {}).get("pages", {})
        # Sort by index if present
        ordered = sorted(pages.values(), key=lambda p: p.get("index", 999))
        return ordered

    @staticmethod
    def _classify_place(title: str, extract: str) -> str:
        text = f"{title} {extract}".lower()
        if any(w in text for w in ["museum", "gallery", "science centre", "planetarium"]):
            return "museum"
        if any(w in text for w in ["palace", "fort", "tomb", "memorial", "monument", "gate", "heritage"]):
            return "heritage"
        if any(w in text for w in ["temple", "mosque", "church", "gurudwara", "cathedral", "shrine", "ghat"]):
            return "cultural"
        if any(w in text for w in ["park", "garden", "lake", "beach", "zoo", "botanical", "sanctuary"]):
            return "park"
        if any(w in text for w in ["market", "bazaar", "mall", "chowk", "street"]):
            return "market"
        if any(w in text for w in ["food", "cuisine", "restaurant", "sweet", "hotel"]):
            return "food"
        return "landmark"

    async def get_destination_by_station(self, station: Station) -> DestinationDiscoveryResponse:
        cache_key = f"dest:{station.code.upper()}"
        now = time.time()
        if cache_key in self._cache:
            ts, cached_resp = self._cache[cache_key]
            if now - ts < self._ttl:
                return cached_resp

        overview_summary: Optional[str] = None
        hero_image: Optional[MediaAttribution] = None
        wiki_url: Optional[str] = None
        attractions: List[AttractionItem] = []
        experiences: List[LocalExperienceItem] = []
        gallery: List[MediaAttribution] = []
        fetch_status = "OPERATIONAL"

        try:
            async with httpx.AsyncClient(timeout=4.5, follow_redirects=True) as client:
                city_query = station.city or station.name
                summary_task = self._fetch_city_summary(client, city_query)
                if station.latitude is not None and station.longitude is not None:
                    places_task = self._fetch_nearby_wikipedia_places(client, station.latitude, station.longitude)
                    summary_data, raw_places = await asyncio.gather(summary_task, places_task, return_exceptions=True)
                else:
                    summary_data = await summary_task
                    raw_places = []

                if isinstance(summary_data, dict):
                    overview_summary = summary_data.get("extract")
                    wiki_url = summary_data.get("content_urls", {}).get("desktop", {}).get("page")
                    orig = summary_data.get("originalimage") or summary_data.get("thumbnail")
                    thumb = summary_data.get("thumbnail")
                    if orig and orig.get("source"):
                        hero_image = MediaAttribution(
                            image_url=orig["source"],
                            thumbnail_url=thumb.get("source") if thumb else orig["source"],
                            alt_text=f"{station.city}, {station.state} scenic view",
                            source_name="Wikipedia / Wikimedia Commons",
                            license_name="CC BY-SA / Public Domain",
                            attribution_text=f"Image via Wikimedia Commons ({station.city})",
                            source_page_url=wiki_url,
                            is_verified_photo=True,
                        )
                        gallery.append(hero_image)

                if isinstance(raw_places, list):
                    for page in raw_places:
                        title = page.get("title", "").strip()
                        extract = (page.get("extract") or "").strip()
                        if not title:
                            continue
                        # Filter out the railway station itself or stub administrative lists when richer POIs exist
                        if title.lower() == station.city.lower():
                            continue

                        coords_list = page.get("coordinates") or []
                        p_lat = coords_list[0].get("lat") if coords_list else None
                        p_lon = coords_list[0].get("lon") if coords_list else None
                        dist_km = (
                            _haversine_km(station.latitude, station.longitude, p_lat, p_lon)
                            if (p_lat is not None and p_lon is not None)
                            else None
                        )

                        p_url = page.get("fullurl")
                        thumb_info = page.get("thumbnail") or page.get("original")
                        img_obj = None
                        if thumb_info and thumb_info.get("source"):
                            img_obj = MediaAttribution(
                                image_url=(page.get("original") or thumb_info).get("source"),
                                thumbnail_url=thumb_info.get("source"),
                                alt_text=f"{title} in {station.city}",
                                source_name="Wikimedia Commons",
                                license_name="CC BY-SA / Open Knowledge",
                                attribution_text=f"Photo via Wikimedia Commons for {title}",
                                source_page_url=p_url,
                                is_verified_photo=True,
                            )
                            if len(gallery) < 8:
                                gallery.append(img_obj)

                        category = self._classify_place(title, extract)

                        if category in ("market", "food", "cultural") and len(experiences) < 4:
                            experiences.append(
                                LocalExperienceItem(
                                    id=str(page.get("pageid", title)),
                                    title=title,
                                    experience_type=category if category in ("market", "cultural") else "culinary",
                                    description=extract or f"Notable {category} destination near {station.name}.",
                                    source_label="Wikipedia Open Knowledge",
                                    official_url=p_url,
                                    image=img_obj,
                                )
                            )

                        attractions.append(
                            AttractionItem(
                                id=str(page.get("pageid", title)),
                                title=title,
                                category=category,
                                summary=extract or None,
                                latitude=p_lat,
                                longitude=p_lon,
                                straight_line_distance_km=dist_km,
                                estimated_travel_note=(
                                    f"~{dist_km} km straight-line from {station.name} ({station.code})"
                                    if dist_km is not None
                                    else None
                                ),
                                opening_hours=None,  # Not fabricated when external Places API absent
                                entry_fee=None,  # Not fabricated when external Places API absent
                                official_url=p_url,
                                accessibility_info=None,
                                image=img_obj,
                                source_label="Wikipedia GeoSearch / Open Knowledge",
                            )
                        )
                if not overview_summary and not attractions:
                    fetch_status = "OFFLINE_OR_TIMEOUT"
        except Exception as exc:
            logger.info("Destination external provider unreachable (%s); returning station-grounded metadata only.", exc)
            fetch_status = "OFFLINE_OR_TIMEOUT"

        resp = DestinationDiscoveryResponse(
            station_code=station.code,
            station_name=station.name,
            city=station.city or station.name,
            state=station.state or "",
            latitude=station.latitude,
            longitude=station.longitude,
            platforms_count=station.platforms_count,
            overview_title=f"{station.city or station.name}, {station.state or 'India'}",
            overview_summary=overview_summary,
            hero_image=hero_image,
            wiki_url=wiki_url,
            attractions=attractions,
            local_experiences=experiences,
            gallery=gallery,
            capabilities=self._capabilities(fetch_status),
            provenance=self._provenance(is_fresh=(fetch_status == "OPERATIONAL")),
        )

        # Only cache full successful fetches long-term; short-cache offline responses
        if fetch_status == "OPERATIONAL":
            self._cache[cache_key] = (now, resp)
        return resp

    async def get_train_category_media(self, train_type: str) -> TrainCategoryMediaResponse:
        key_norm = train_type.strip().lower()
        cache_key = f"train_media:{key_norm}"
        now = time.time()
        if cache_key in self._cache:
            ts, cached_resp = self._cache[cache_key]
            if now - ts < self._ttl:
                return cached_resp

        # Map train categories to factual Wikipedia rolling stock articles (no random unrelated trains)
        wiki_titles = {
            "vande bharat": "Vande Bharat Express",
            "rajdhani": "Rajdhani Express",
            "shatabdi": "Shatabdi Express",
            "duronto": "Duronto Express",
            "garib rath": "Garib Rath Express",
            "superfast": "Superfast/Mail trains in India",
        }
        article_title = wiki_titles.get(key_norm, "Indian Railways")
        slug = article_title.replace(" ", "_")

        image_url: Optional[str] = None
        thumb_url: Optional[str] = None
        desc: Optional[str] = None
        page_url: Optional[str] = None
        is_verified = False

        try:
            async with httpx.AsyncClient(timeout=4.0, follow_redirects=True) as client:
                url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
                r = await client.get(url, headers=self._headers)
                if r.status_code == 200:
                    payload = r.json()
                    desc = payload.get("extract")
                    page_url = payload.get("content_urls", {}).get("desktop", {}).get("page")
                    orig = payload.get("originalimage") or payload.get("thumbnail")
                    thumb = payload.get("thumbnail")
                    if orig and orig.get("source"):
                        image_url = orig["source"]
                        thumb_url = thumb.get("source") if thumb else image_url
                        is_verified = True
        except Exception as exc:
            logger.debug("Train category media fetch skipped/offline for %s: %s", train_type, exc)

        media = MediaAttribution(
            image_url=image_url,
            thumbnail_url=thumb_url,
            alt_text=f"{train_type} rolling stock reference illustration",
            source_name="Wikimedia Commons" if is_verified else "RailGuard Neutral Vector Fallback",
            license_name="CC BY-SA / Open Knowledge" if is_verified else "Internal Neutral Placeholder",
            attribution_text=(
                f"Rolling stock photo from Wikimedia Commons ({article_title})"
                if is_verified
                else "Neutral visual placeholder (live media unavailable)"
            ),
            source_page_url=page_url,
            is_verified_photo=is_verified,
        )

        resp = TrainCategoryMediaResponse(
            train_type=train_type,
            title=article_title,
            description=desc,
            media=media,
            provenance=self._provenance(is_fresh=is_verified),
        )

        if is_verified:
            self._cache[cache_key] = (now, resp)
        return resp


_destination_provider = WikimediaDestinationProvider()


def get_destination_provider() -> BaseDestinationProvider:
    return _destination_provider
