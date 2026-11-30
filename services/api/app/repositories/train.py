import logging
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from fastapi import Depends

from app.core.database import get_database
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.train import StationHalt, Train, TrainRoute

logger = logging.getLogger(__name__)


class TrainRepository:
    """MongoDB Repository for verified Indian Railways trains and timetables."""

    def __init__(self, db: Optional[AsyncIOMotorDatabase]):
        self.db = db

    async def search_trains(self, query: str, limit: int = 50) -> List[Train]:
        if self.db is None:
            return []
        q = query.strip()
        filter_query = {
            "$or": [
                {"train_number": {"$regex": f"^{q}", "$options": "i"}},
                {"train_name": {"$regex": q, "$options": "i"}},
                {"origin_station_code": {"$regex": f"^{q}", "$options": "i"}},
                {"destination_station_code": {"$regex": f"^{q}", "$options": "i"}},
            ]
        }
        cursor = self.db.trains.find(filter_query).limit(limit)
        results: List[Train] = []
        async for doc in cursor:
            doc.pop("_id", None)
            results.append(Train(**doc))
        return results

    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        if self.db is None:
            return None
        doc = await self.db.trains.find_one({"train_number": train_number.strip()})
        if not doc:
            return None
        doc.pop("_id", None)
        return Train(**doc)

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        if self.db is None:
            return None
        doc = await self.db.train_routes.find_one({"train_number": train_number.strip()})
        if not doc:
            return None
        doc.pop("_id", None)
        return TrainRoute(**doc)

    async def upsert_train(self, train: Train) -> None:
        if self.db is None:
            return
        data = train.model_dump()
        await self.db.trains.update_one(
            {"train_number": train.train_number},
            {"$set": data},
            upsert=True,
        )

    async def upsert_route(self, route: TrainRoute) -> None:
        if self.db is None:
            return
        data = route.model_dump()
        await self.db.train_routes.update_one(
            {"train_number": route.train_number},
            {"$set": data},
            upsert=True,
        )

    async def count_trains(self) -> int:
        if self.db is None:
            return 0
        return await self.db.trains.count_documents({})

    async def count_routes(self) -> int:
        if self.db is None:
            return 0
        return await self.db.train_routes.count_documents({})


def get_train_repository(
    db: Optional[AsyncIOMotorDatabase] = Depends(get_database),
) -> TrainRepository:
    return TrainRepository(db)
