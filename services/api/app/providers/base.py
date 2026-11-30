from abc import ABC, abstractmethod
from typing import Any, List, Optional

from app.schemas.station import Station
from app.schemas.train import Train, TrainRoute


class BaseRailwayProvider(ABC):
    """Abstract interface defining operations required from any railway data feed."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        """Unique slug identifier for audit logging and provenance."""
        pass

    @abstractmethod
    async def search_stations(self, query: str) -> List[Station]:
        """Search stations by code, city or name."""
        pass

    @abstractmethod
    async def get_station_by_code(self, station_code: str) -> Optional[Station]:
        """Fetch station metadata by unique code."""
        pass

    @abstractmethod
    async def search_trains(self, query: str) -> List[Train]:
        """Search trains by number or partial name."""
        pass

    @abstractmethod
    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        """Retrieve static train overview and metadata."""
        pass

    @abstractmethod
    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        """Retrieve complete station halt sequence and scheduled timetable."""
        pass

    @abstractmethod
    async def get_live_train_status(self, train_number: str, journey_date: str) -> Optional[Any]:
        """Fetch live train running status, reported location, and delays."""
        pass

    @abstractmethod
    async def check_health(self) -> bool:
        """Check provider reachability."""
        pass
