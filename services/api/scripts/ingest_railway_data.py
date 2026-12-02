"""Ingest verified & Option A open-data Indian Railways dataset into MongoDB Atlas.

Default behavior is SAFE DRY-RUN (`--dry-run`). Production writes require `--apply`.

Usage examples:
    python scripts/ingest_railway_data.py --dry-run
    python scripts/ingest_railway_data.py --download --dry-run
    python scripts/ingest_railway_data.py --apply --database railguard
    python scripts/ingest_railway_data.py --rollback ing_20261201_... --database railguard
"""

import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
import sys

import httpx

# Add root of services/api to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.core.database import db_manager, sanitize_mongo_uri
from app.data.ingestion_pipeline import (
    DATAMEET_STATIONS_URL,
    DEFAULT_BACKUP_DIR,
    DEFAULT_DATASET_VERSION,
    DEFAULT_DOWNLOAD_DIR,
    OGD_2017_TIMETABLE_URL,
    build_option_a_dataset,
    execute_ingestion,
    rollback_ingestion,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("railguard.ingest")


def download_option_a_sources(download_dir: Path = DEFAULT_DOWNLOAD_DIR) -> tuple[Path, Path]:
    """Download CC0 DataMeet stations.json and GODL-India OGD 2017 timetable CSV to ignored directory."""
    download_dir.mkdir(parents=True, exist_ok=True)
    stations_path = download_dir / "stations.json"
    ogd_path = download_dir / "Train_details_22122017.csv"

    targets = [
        (stations_path, DATAMEET_STATIONS_URL, "DataMeet stations.json (CC0)"),
        (ogd_path, OGD_2017_TIMETABLE_URL, "OGD 2017 Train_details_22122017.csv (GODL-India)"),
    ]
    with httpx.Client(follow_redirects=True, timeout=60.0) as client:
        for dest, url, label in targets:
            if dest.exists() and dest.stat().st_size > 0:
                logger.info("Using cached %s (%d bytes)", label, dest.stat().st_size)
                continue
            logger.info("Downloading %s...", label)
            resp = client.get(url)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
            logger.info("Saved %s (%d bytes)", dest.name, len(resp.content))
    return stations_path, ogd_path


async def run_ingestion(
    *,
    dry_run: bool = True,
    curated_only: bool = False,
    download: bool = False,
    database_name: str | None = None,
    dataset_version: str = DEFAULT_DATASET_VERSION,
    stations_path: Path | None = None,
    ogd_path: Path | None = None,
) -> dict:
    if download and not curated_only:
        dl_st, dl_ogd = download_option_a_sources()
        stations_path = stations_path or dl_st
        ogd_path = ogd_path or dl_ogd
    elif not curated_only:
        default_st = DEFAULT_DOWNLOAD_DIR / "stations.json"
        default_ogd = DEFAULT_DOWNLOAD_DIR / "Train_details_22122017.csv"
        if stations_path is None and default_st.exists():
            stations_path = default_st
        if ogd_path is None and default_ogd.exists():
            ogd_path = default_ogd
        if stations_path is None and ogd_path is None:
            curated_only = True

    orig_db = settings.MONGODB_DATABASE_NAME
    if database_name:
        settings.MONGODB_DATABASE_NAME = database_name

    try:
        logger.info(
            "Connecting to MongoDB (%s, db='%s', dry_run=%s)...",
            sanitize_mongo_uri(settings.MONGODB_URI),
            settings.MONGODB_DATABASE_NAME,
            dry_run,
        )
        await db_manager.connect()

        stations_map, trains_map, routes_map, report = build_option_a_dataset(
            stations_json_path=stations_path,
            ogd_csv_path=ogd_path,
            dataset_version=dataset_version,
            dry_run=dry_run,
            curated_only=curated_only,
        )

        if not db_manager.is_connected or db_manager.db is None:
            if not dry_run:
                raise RuntimeError("MongoDB is unreachable; cannot execute non-dry-run ingestion.")
            logger.warning("MongoDB offline during dry-run; reporting validation & storage estimates without DB priority scan.")
            await execute_ingestion(None, stations_map, trains_map, routes_map, report)
        else:
            await execute_ingestion(db_manager.db, stations_map, trains_map, routes_map, report)

        return report.to_dict()
    finally:
        await db_manager.disconnect()
        settings.MONGODB_DATABASE_NAME = orig_db


async def run_rollback(run_id: str, database_name: str | None = None) -> dict:
    orig_db = settings.MONGODB_DATABASE_NAME
    if database_name:
        settings.MONGODB_DATABASE_NAME = database_name
    try:
        backup_path = DEFAULT_BACKUP_DIR / f"{run_id}.jsonl.gz"
        logger.info(
            "Connecting to MongoDB (%s, db='%s') for rollback of run '%s'...",
            sanitize_mongo_uri(settings.MONGODB_URI),
            settings.MONGODB_DATABASE_NAME,
            run_id,
        )
        await db_manager.connect()
        if not db_manager.is_connected or db_manager.db is None:
            raise RuntimeError("MongoDB connection required for rollback.")
        return await rollback_ingestion(db_manager.db, backup_path)
    finally:
        await db_manager.disconnect()
        settings.MONGODB_DATABASE_NAME = orig_db


def main() -> None:
    parser = argparse.ArgumentParser(description="RailGuard Option A Railway Dataset Ingestion Pipeline")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Validate, check conflicts, and estimate M0 storage without DB writes (default)")
    mode.add_argument("--apply", action="store_true", help="Execute idempotent upserts into MongoDB")
    mode.add_argument("--rollback", type=str, metavar="RUN_ID", help="Roll back a specific ingestion run ID from compressed backup")
    parser.add_argument("--download", action="store_true", help="Download Option A open-data sources into gitignored downloads/")
    parser.add_argument("--curated-only", action="store_true", help="Ingest curated VERIFIED_STATIONS_DATA/VERIFIED_TRAINS_DATA only")
    parser.add_argument("--database", type=str, default=None, help="Target database override (e.g. railguard_test)")
    parser.add_argument("--version", type=str, default=DEFAULT_DATASET_VERSION, help="Dataset version tag")
    args = parser.parse_args()

    if args.rollback:
        res = asyncio.run(run_rollback(args.rollback, database_name=args.database))
        print(json.dumps({"rollback": res}, indent=2))
        return

    dry_run = not args.apply
    result = asyncio.run(
        run_ingestion(
            dry_run=dry_run,
            curated_only=args.curated_only,
            download=args.download,
            database_name=args.database,
            dataset_version=args.version,
        )
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
