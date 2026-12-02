import logging
from typing import Dict, List, Optional

from app.providers.base import BaseRailwayProvider
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import Station
from app.schemas.train import CatalogueStatus, StationHalt, Train, TrainRoute
from app.utils.train_normalization import rank_train_match, train_number_lookup_candidates

logger = logging.getLogger(__name__)


class SandboxRailwayProvider(BaseRailwayProvider):
    """Deterministic railway data provider for development and testing.

    Every response explicitly identifies itself as sandbox provenance to ensure zero
    confusion with authorized production feeds.
    """

    def __init__(self):
        self._stations: Dict[str, Station] = {}
        self._trains: Dict[str, Train] = {}
        self._routes: Dict[str, TrainRoute] = {}
        self._init_sandbox_catalog()

    @property
    def provider_id(self) -> str:
        return "sandbox_railway_adapter"

    def _provenance(self) -> DataProvenance:
        return DataProvenance(
            provider_id=self.provider_id,
            freshness=DataFreshness.SANDBOX,
            is_stale=False,
            quality_score=1.0,
            environment=EnvironmentClassification.SANDBOX,
        )

    def _init_sandbox_catalog(self) -> None:
        """Seed rich, realistic Indian Railways stations, trains, and route halts."""
        prov = self._provenance()

        # 1. Stations
        station_data = [
            ("MMCT", "Mumbai Central", "Mumbai", "Maharashtra", 18.9696, 72.8194, 6, ["WiFi", "Lounge", "Cloak Room", "Wheelchair"]),
            ("BVI", "Borivali", "Mumbai", "Maharashtra", 19.2291, 72.8572, 8, ["WiFi", "Escalator", "Food Court"]),
            ("ST", "Surat", "Surat", "Gujarat", 21.2049, 72.8411, 4, ["WiFi", "Waiting Room", "Wheelchair"]),
            ("BRC", "Vadodara Junction", "Vadodara", "Gujarat", 22.3107, 73.1812, 7, ["WiFi", "Lounge", "Retiring Room", "ATM"]),
            ("RTM", "Ratlam Junction", "Ratlam", "Madhya Pradesh", 23.3427, 75.0482, 7, ["WiFi", "Refreshment Room"]),
            ("KOTA", "Kota Junction", "Kota", "Rajasthan", 25.2201, 75.8711, 5, ["WiFi", "Dormitory", "Wheelchair"]),
            ("NDLS", "New Delhi", "New Delhi", "Delhi", 28.6429, 77.2195, 16, ["WiFi", "Executive Lounge", "Metro Interconnect", "Wheelchair"]),
            ("HWH", "Howrah Junction", "Kolkata", "West Bengal", 22.5839, 88.3426, 23, ["WiFi", "Food Court", "Prepaid Taxi", "Lounge"]),
            ("SBC", "KSR Bengaluru City", "Bengaluru", "Karnataka", 12.9784, 77.5684, 10, ["WiFi", "Lounge", "Metro", "Wheelchair"]),
            ("MAS", "Puratchi Thalaivar Dr. M.G.R. Chennai Central", "Chennai", "Tamil Nadu", 13.0827, 80.2755, 12, ["WiFi", "Lounge", "Cloak Room"]),
            ("MYS", "Mysuru Junction", "Mysuru", "Karnataka", 12.3160, 76.6475, 6, ["WiFi", "Waiting Room"]),
            ("LKO", "Lucknow Charbagh", "Lucknow", "Uttar Pradesh", 26.8322, 80.9221, 9, ["WiFi", "Waiting Hall", "Food Plaza"]),
        ]

        for code, name, city, state, lat, lon, platforms, facs in station_data:
            self._stations[code] = Station(
                code=code,
                name=name,
                city=city,
                state=state,
                latitude=lat,
                longitude=lon,
                platforms_count=platforms,
                facilities=facs,
                provenance=prov,
            )

        # 2. Trains
        self._trains["12951"] = Train(
            train_number="12951",
            train_name="Mumbai Tejas Rajdhani Express",
            train_type="Rajdhani",
            origin_station_code="MMCT",
            destination_station_code="NDLS",
            operating_days=["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"],
            classes=["1A", "2A", "3A"],
            total_distance_km=1386.0,
            provenance=prov,
        )

        self._trains["12004"] = Train(
            train_number="12004",
            train_name="Lucknow Shatabdi Express",
            train_type="Shatabdi",
            origin_station_code="NDLS",
            destination_station_code="LKO",
            operating_days=["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"],
            classes=["CC", "EC"],
            total_distance_km=513.0,
            provenance=prov,
        )

        self._trains["22691"] = Train(
            train_number="22691",
            train_name="Bengaluru Rajdhani Express",
            train_type="Rajdhani",
            origin_station_code="SBC",
            destination_station_code="NDLS",
            operating_days=["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"],
            classes=["1A", "2A", "3A"],
            total_distance_km=2365.0,
            provenance=prov,
        )

        # 3. Train Routes
        halts_12951 = [
            StationHalt(station_code="MMCT", station_name="Mumbai Central", platform="1", scheduled_arrival=None, scheduled_departure="17:00", halt_minutes=0, distance_from_origin_km=0.0, day_count=1),
            StationHalt(station_code="BVI", station_name="Borivali", platform="6", scheduled_arrival="17:22", scheduled_departure="17:24", halt_minutes=2, distance_from_origin_km=30.0, day_count=1),
            StationHalt(station_code="ST", station_name="Surat", platform="1", scheduled_arrival="19:43", scheduled_departure="19:48", halt_minutes=5, distance_from_origin_km=263.0, day_count=1),
            StationHalt(station_code="BRC", station_name="Vadodara Junction", platform="2", scheduled_arrival="21:06", scheduled_departure="21:16", halt_minutes=10, distance_from_origin_km=392.0, day_count=1),
            StationHalt(station_code="RTM", station_name="Ratlam Junction", platform="4", scheduled_arrival="00:25", scheduled_departure="00:28", halt_minutes=3, distance_from_origin_km=653.0, day_count=2),
            StationHalt(station_code="KOTA", station_name="Kota Junction", platform="1", scheduled_arrival="03:15", scheduled_departure="03:20", halt_minutes=5, distance_from_origin_km=920.0, day_count=2),
            StationHalt(station_code="NDLS", station_name="New Delhi", platform="2", scheduled_arrival="08:32", scheduled_departure=None, halt_minutes=0, distance_from_origin_km=1386.0, day_count=2),
        ]
        self._routes["12951"] = TrainRoute(
            train_number="12951",
            train_name="Mumbai Tejas Rajdhani Express",
            origin_station_code="MMCT",
            destination_station_code="NDLS",
            halts=halts_12951,
            total_halts=len(halts_12951),
            provenance=prov,
        )

    async def search_stations(self, query: str) -> List[Station]:
        q = query.strip().upper()
        results: List[Station] = []
        for station in self._stations.values():
            if (
                q in station.code.upper()
                or q in station.name.upper()
                or q in station.city.upper()
                or q in station.state.upper()
            ):
                results.append(station)
        return results

    async def get_station_by_code(self, station_code: str) -> Optional[Station]:
        return self._stations.get(station_code.strip().upper())

    async def get_catalogue_status(self) -> Dict[str, object]:
        return {
            "catalogue_status": CatalogueStatus.STARTER_FALLBACK_ONLY,
            "database_connected": False,
            "database_trains_count": 0,
            "catalogue_trains_count": len(self._trains),
            "status_detail": f"Sandbox adapter active ({len(self._trains)} sandbox schedules).",
        }

    async def search_trains(self, query: str) -> List[Train]:
        results, _, _ = await self.search_trains_paginated(query=query, page=1, limit=50)
        return results

    async def search_trains_paginated(self, query: str, page: int = 1, limit: int = 24):
        q = query.strip()
        q_upper = q.upper()
        candidates = train_number_lookup_candidates(q)
        matches: List[Train] = []
        for train in self._trains.values():
            if (
                train.train_number in candidates
                or q_upper in train.train_number.upper()
                or any(c in train.train_number for c in candidates if c)
                or q_upper in train.train_name.upper()
                or q_upper == train.origin_station_code.upper()
                or q_upper == train.destination_station_code.upper()
            ):
                matches.append(train)
        ranked = sorted(matches, key=lambda t: rank_train_match(t, q))
        total_matching = len(ranked)
        start = max(0, (page - 1) * limit)
        return ranked[start : start + limit], total_matching, await self.get_catalogue_status()

    async def discover_trains_paginated(
        self,
        *,
        q: Optional[str] = None,
        from_station: Optional[str] = None,
        to_station: Optional[str] = None,
        category: Optional[str] = None,
        departure_window: Optional[str] = None,
        max_duration_minutes: Optional[int] = None,
        include_historical: bool = True,
        page: int = 1,
        limit: int = 24,
    ):
        pool = (
            sorted((await self.search_trains_paginated(q, page=1, limit=500))[0], key=lambda t: rank_train_match(t, q))
            if q and q.strip()
            else sorted(self._trains.values(), key=lambda t: t.train_number)
        )
        cat_filter = category.strip().lower() if category and category.strip() and category.lower() != "all" else None
        filtered = [t for t in pool if (not cat_filter or cat_filter in t.train_type.lower())]
        if from_station or to_station or departure_window or max_duration_minutes is not None:
            route_filtered = []
            for train in filtered:
                route = self._routes.get(train.train_number)
                if not route or not route.halts:
                    continue
                halts = route.halts
                origin_idx = next((i for i, h in enumerate(halts) if h.station_code.upper() == from_station.upper()), -1) if from_station else 0
                dest_idx = next((i for i, h in enumerate(halts) if h.station_code.upper() == to_station.upper()), -1) if to_station else len(halts) - 1
                if origin_idx < 0 or dest_idx < 0 or origin_idx >= dest_idx:
                    continue
                dep = halts[origin_idx].scheduled_departure or halts[origin_idx].scheduled_arrival
                arr = halts[dest_idx].scheduled_arrival or halts[dest_idx].scheduled_departure
                if departure_window and dep:
                    hour = int(dep.split(":")[0])
                    windows = {"morning": 5 <= hour < 12, "afternoon": 12 <= hour < 17, "evening": 17 <= hour < 21, "night": hour >= 21 or hour < 5}
                    if departure_window in windows and not windows[departure_window]:
                        continue
                if max_duration_minutes is not None and dep and arr:
                    dh, dm = map(int, dep.split(":"))
                    ah, am = map(int, arr.split(":"))
                    duration = (ah * 60 + am) - (dh * 60 + dm)
                    if duration < 0:
                        duration += 1440
                    if duration > max_duration_minutes:
                        continue
                route_filtered.append(train)
            filtered = route_filtered
        total_matching = len(filtered)
        start = max(0, (page - 1) * limit)
        page_trains = filtered[start : start + limit]
        routes_map = {t.train_number: self._routes[t.train_number] for t in page_trains if t.train_number in self._routes}
        cats = sorted({t.train_type for t in self._trains.values()})
        return page_trains, total_matching, cats, routes_map, await self.get_catalogue_status()

    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        for cand in train_number_lookup_candidates(train_number):
            if cand in self._trains:
                return self._trains[cand]
        return None

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        for cand in train_number_lookup_candidates(train_number):
            if cand in self._routes:
                return self._routes[cand]
        return None

    async def get_live_train_status(self, train_number: str, journey_date: str) -> Optional[dict]:
        """Sandbox schedules never impersonate genuine live railway telemetry."""
        return None

    async def check_health(self) -> bool:
        return True
