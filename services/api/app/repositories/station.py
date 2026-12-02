import logging
import re
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from fastapi import Depends

from app.core.database import get_database
from app.schemas.station import Station

logger = logging.getLogger(__name__)


class StationRepository:
    """MongoDB Repository for verified Indian Railways stations and junction facilities."""

    def __init__(self, db: Optional[AsyncIOMotorDatabase]):
        self.db = db

    async def search_stations(self, query: str, limit: int = 50) -> List[Station]:
        if self.db is None:
            return []
        q = query.strip()
        escaped_q = re.escape(q)
        filter_query = {
            "$or": [
                {"code": {"$regex": f"^{escaped_q}", "$options": "i"}},
                {"name": {"$regex": escaped_q, "$options": "i"}},
                {"city": {"$regex": escaped_q, "$options": "i"}},
                {"state": {"$regex": escaped_q, "$options": "i"}},
            ]
        }
        cursor = self.db.stations.find(filter_query).limit(limit)
        results: List[Station] = []
        async for doc in cursor:
            doc.pop("_id", None)
            results.append(Station(**doc))
        return results

    async def get_station_by_code(self, code: str) -> Optional[Station]:
        if self.db is None:
            return None
        doc = await self.db.stations.find_one({"code": code.strip().upper()})
        if not doc:
            return None
        doc.pop("_id", None)
        return Station(**doc)

    async def get_stations_by_codes(self, codes: List[str]) -> List[Station]:
        """Batch fetch stations by code list in a single MongoDB query."""
        if self.db is None or not codes:
            return []
        norm_codes = [c.strip().upper() for c in codes if c and c.strip()]
        if not norm_codes:
            return []
        cursor = self.db.stations.find({"code": {"$in": norm_codes}})
        results: List[Station] = []
        async for doc in cursor:
            doc.pop("_id", None)
            results.append(Station(**doc))
        return results

    async def upsert_station(self, station: Station) -> None:
        if self.db is None:
            return
        data = station.model_dump()
        await self.db.stations.update_one(
            {"code": station.code.upper()},
            {"$set": data},
            upsert=True,
        )

    async def count_stations(self) -> int:
        if self.db is None:
            return 0
        return await self.db.stations.count_documents({})


def get_station_repository(
    db: Optional[AsyncIOMotorDatabase] = Depends(get_database),
) -> StationRepository:
    return StationRepository(db)
