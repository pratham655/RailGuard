"""Ingest verified Indian Railways data catalogue into MongoDB Atlas.

Usage:
    python scripts/ingest_railway_data.py
"""

import asyncio
import logging
import sys
import os

# Add root of services/api to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.core.database import db_manager
from app.data.verified_indian_railways_catalogue import (
    VERIFIED_STATIONS_DATA,
    VERIFIED_TRAINS_DATA,
)
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import Station
from app.schemas.train import StationHalt, Train, TrainRoute

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("railguard.ingest")


async def run_ingestion() -> dict:
    logger.info("Connecting to MongoDB for railway catalogue ingestion (%s)...", settings.MONGODB_URI)
    await db_manager.connect()

    if not db_manager.is_connected or db_manager.db is None:
        logger.warning(
            "MongoDB is currently offline or unreachable. Catalogue remains verified in application memory."
        )
        return {
            "status": "degraded_in_memory",
            "stations_imported": len(VERIFIED_STATIONS_DATA),
            "trains_imported": len(VERIFIED_TRAINS_DATA),
            "routes_imported": len(VERIFIED_TRAINS_DATA),
            "persistence": "in_memory_catalog",
        }

    prov = DataProvenance(
        provider_id="indian_railways_official_schedule",
        freshness=DataFreshness.VERIFIED_SCHEDULE,
        quality_score=1.0,
        environment=EnvironmentClassification.PRODUCTION,
    )

    stations_count = 0
    trains_count = 0
    routes_count = 0

    # 1. Ingest Stations
    for code, name, city, state, lat, lon, platforms, facs in VERIFIED_STATIONS_DATA:
        station = Station(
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
        data = station.model_dump()
        await db_manager.db.stations.update_one(
            {"code": code.upper()},
            {"$set": data},
            upsert=True,
        )
        stations_count += 1

    # 2. Ingest Trains and Routes
    for item in VERIFIED_TRAINS_DATA:
        train = Train(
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
        train_data = train.model_dump()
        await db_manager.db.trains.update_one(
            {"train_number": train.train_number},
            {"$set": train_data},
            upsert=True,
        )
        trains_count += 1

        # Route
        halts = [StationHalt(**h) for h in item["halts"]]
        route = TrainRoute(
            train_number=item["train_number"],
            train_name=item["train_name"],
            origin_station_code=item["origin_station_code"],
            destination_station_code=item["destination_station_code"],
            halts=halts,
            total_halts=len(halts),
            provenance=prov,
        )
        route_data = route.model_dump()
        await db_manager.db.train_routes.update_one(
            {"train_number": route.train_number},
            {"$set": route_data},
            upsert=True,
        )
        routes_count += 1

    logger.info(
        "Successfully ingested %d stations, %d trains, and %d routes into MongoDB Atlas.",
        stations_count,
        trains_count,
        routes_count,
    )

    await db_manager.disconnect()
    return {
        "status": "success",
        "stations_imported": stations_count,
        "trains_imported": trains_count,
        "routes_imported": routes_count,
        "persistence": "mongodb_atlas",
    }


if __name__ == "__main__":
    result = asyncio.run(run_ingestion())
    print("\nIngestion Result:", result)
