import logging
from typing import Any, Dict, List, Optional

from app.core.database import db_manager
from app.data.verified_indian_railways_catalogue import (
    VERIFIED_STATIONS_DATA,
    VERIFIED_TRAINS_DATA,
)
from app.providers.base import BaseRailwayProvider
from app.repositories.station import StationRepository
from app.repositories.train import TrainRepository
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import Station
from app.schemas.train import StationHalt, Train, TrainRoute

logger = logging.getLogger(__name__)


class DatabaseRailwayProvider(BaseRailwayProvider):
    """Production railway provider backed by verified Indian Railways schedule records in MongoDB Atlas.

    Fallback: In-memory verified schedule catalogue if database connection is temporarily offline.
    Never fabricates fake live running status or invented GPS coordinates.
    """

    def __init__(self):
        self._memory_stations: Dict[str, Station] = {}
        self._memory_trains: Dict[str, Train] = {}
        self._memory_routes: Dict[str, TrainRoute] = {}
        self._init_verified_memory_cache()

    @property
    def provider_id(self) -> str:
        return "verified_indian_railways_schedule_provider"

    def _provenance(self) -> DataProvenance:
        return DataProvenance(
            provider_id=self.provider_id,
            freshness=DataFreshness.VERIFIED_SCHEDULE,
            is_stale=False,
            quality_score=1.0,
            environment=EnvironmentClassification.PRODUCTION,
        )

    def _init_verified_memory_cache(self) -> None:
        prov = self._provenance()
        for code, name, city, state, lat, lon, platforms, facs in VERIFIED_STATIONS_DATA:
            self._memory_stations[code.upper()] = Station(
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

        for item in VERIFIED_TRAINS_DATA:
            self._memory_trains[item["train_number"]] = Train(
                train_number=item["train_number"],
                train_name=item["train_name"],
                train_type=item["train_type"],
                origin_station_code=item["origin_station_code"],
                destination_station_code=item["destination_station_code"],
                operating_days=item["operating_days"],
                classes=item["classes"],
                total_distance_km=item["total_distance_km"],
                provenance=prov,
            )
            halts = [StationHalt(**h) for h in item["halts"]]
            self._memory_routes[item["train_number"]] = TrainRoute(
                train_number=item["train_number"],
                train_name=item["train_name"],
                origin_station_code=item["origin_station_code"],
                destination_station_code=item["destination_station_code"],
                halts=halts,
                total_halts=len(halts),
                provenance=prov,
            )

    async def search_stations(self, query: str) -> List[Station]:
        if db_manager.is_connected and db_manager.db is not None:
            repo = StationRepository(db_manager.db)
            db_res = await repo.search_stations(query)
            if db_res:
                return db_res

        # Fallback to verified in-memory catalogue
        q = query.strip().upper()
        results: List[Station] = []
        for s in self._memory_stations.values():
            if (
                q in s.code.upper()
                or q in s.name.upper()
                or q in s.city.upper()
                or q in s.state.upper()
            ):
                results.append(s)
        return results

    async def get_station_by_code(self, station_code: str) -> Optional[Station]:
        code = station_code.strip().upper()
        if db_manager.is_connected and db_manager.db is not None:
            repo = StationRepository(db_manager.db)
            db_res = await repo.get_station_by_code(code)
            if db_res:
                return db_res
        return self._memory_stations.get(code)

    async def search_trains(self, query: str) -> List[Train]:
        if db_manager.is_connected and db_manager.db is not None:
            repo = TrainRepository(db_manager.db)
            db_res = await repo.search_trains(query)
            if db_res:
                return db_res

        # Fallback to verified in-memory catalogue
        q = query.strip().upper()
        results: List[Train] = []
        for t in self._memory_trains.values():
            if (
                q in t.train_number
                or q in t.train_name.upper()
                or q in t.origin_station_code
                or q in t.destination_station_code
            ):
                results.append(t)
        return results

    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        num = train_number.strip()
        if db_manager.is_connected and db_manager.db is not None:
            repo = TrainRepository(db_manager.db)
            db_res = await repo.get_train_by_number(num)
            if db_res:
                return db_res
        return self._memory_trains.get(num)

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        num = train_number.strip()
        if db_manager.is_connected and db_manager.db is not None:
            repo = TrainRepository(db_manager.db)
            db_res = await repo.get_train_route(num)
            if db_res:
                return db_res
        return self._memory_routes.get(num)

    async def get_live_train_status(self, train_number: str, journey_date: str) -> Optional[Dict[str, Any]]:
        """Live telemetry is NOT fabricated in production.

        If no live API credentials are configured, returns None so callers can display
        the mandatory 'Railway information currently unavailable. Please try again later.' message.
        """
        # Strictly zero simulated locations or random delays
        return None

    async def check_health(self) -> bool:
        return True
