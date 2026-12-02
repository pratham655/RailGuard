"""Option A Open-Data Indian Railways Ingestion Pipeline.

Sources (legally clean open-data baseline):
1. DataMeet stations.json (CC0 1.0 Public Domain)
2. Government OGD Platform India Train_details_22122017.csv (GODL-India, 2017 archival)
3. Curated VERIFIED_STATIONS_DATA & VERIFIED_TRAINS_DATA (highest priority: VERIFIED_SCHEDULE)

Strict Guarantees:
- Preserves 5-digit train numbers as strings (including leading zeros).
- Marks 2017 OGD records explicitly as DataFreshness.HISTORICAL + is_historical_archival=True.
- Never invents missing operating_days, classes, or station coordinates.
- Never downgrades a higher-priority verified record with older archival data.
- Keeps ingestion isolated to stations, trains, train_routes, and ingestion_runs only.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import logging
import re
import uuid
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from bson import BSON
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import UpdateOne

from app.data.verified_indian_railways_catalogue import (
    VERIFIED_STATIONS_DATA,
    VERIFIED_TRAINS_DATA,
)
from app.schemas.provenance import (
    DataFreshness,
    DataProvenance,
    EnvironmentClassification,
)
from app.schemas.station import GeoLocation, Station
from app.schemas.train import StationHalt, Train, TrainRoute
from app.utils.train_normalization import normalize_train_number as _shared_normalize_train_number

logger = logging.getLogger(__name__)

# Priority hierarchy: higher rank always wins over older/archival sources
PRIORITY_CURATED_VERIFIED = 100
PRIORITY_AUTHORIZED_API_CACHE = 80
PRIORITY_DATAMEET_STATIONS = 40
PRIORITY_OGD_2017_ARCHIVAL = 20

DEFAULT_DATASET_VERSION = "option-a-baseline-2026-12-v1"
DEFAULT_DOWNLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "downloads" / "railways"
DEFAULT_BACKUP_DIR = DEFAULT_DOWNLOAD_DIR / "backups"

DATAMEET_STATIONS_URL = "https://raw.githubusercontent.com/datameet/railways/master/stations.json"
OGD_2017_TIMETABLE_URL = "https://raw.githubusercontent.com/suryanktiwari/Indian-Railway-Network-Analysis/main/Train_details_22122017.csv"

_STATION_CODE_RE = re.compile(r"^[A-Z0-9]{1,10}$")

_CATEGORY_RULES: List[Tuple[str, str]] = [
    ("VANDE BHARAT", "Vande Bharat"),
    ("RAJDHANI", "Rajdhani"),
    ("SHATABDI", "Shatabdi"),
    ("DURONTO", "Duronto"),
    ("GARIB RATH", "Garib Rath"),
    ("HUMSAFAR", "Humsafar"),
    ("TEJAS", "Tejas"),
    ("JAN SHATABDI", "Jan Shatabdi"),
    ("SAMPARK KRANTI", "Sampark Kranti"),
    ("SF", "Superfast"),
    ("SUPERFAST", "Superfast"),
]


@dataclass
class ValidationReport:
    """Detailed validation, deduplication, provenance, and storage report."""

    dataset_version: str
    run_id: str
    dry_run: bool
    sources: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    stations_total: int = 0
    stations_with_coords: int = 0
    stations_without_coords: int = 0
    stations_ogd_stubs: int = 0
    trains_total: int = 0
    routes_total: int = 0
    halts_total: int = 0
    leading_zero_trains_preserved: int = 0
    duplicate_train_numbers_merged: int = 0
    duplicate_station_codes_merged: int = 0
    duplicate_route_halts_resolved: int = 0
    rejected_csv_rows: int = 0
    rejected_trains: int = 0
    skipped_higher_priority_stations: int = 0
    skipped_higher_priority_trains: int = 0
    skipped_higher_priority_routes: int = 0
    validation_errors: List[str] = field(default_factory=list)
    provenance_distribution: Dict[str, Dict[str, int]] = field(default_factory=dict)
    estimated_bson_bytes: Dict[str, int] = field(default_factory=dict)
    estimated_index_bytes: Dict[str, int] = field(default_factory=dict)
    estimated_total_atlas_mb: float = 0.0
    atlas_m0_limit_mb: float = 512.0
    atlas_m0_utilization_pct: float = 0.0
    backup_path: Optional[str] = None
    applied_counts: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def normalize_train_number(raw: Any) -> Optional[str]:
    """Preserve raw 1-to-5 digit train numbers strictly as 5-digit strings with leading zeros."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s or not s.isdigit() or len(s) > 5:
        return None
    return _shared_normalize_train_number(s)


def _infer_train_type_from_name(name: str) -> str:
    upper = (name or "").upper()
    for token, label in _CATEGORY_RULES:
        if token in upper:
            return label
    return "Express"


def _parse_hhmm(raw: Any) -> Optional[str]:
    s = str(raw or "").strip()
    if not s or s.upper() in ("NA", "NONE", "NULL", "--"):
        return None
    parts = s.split(":")
    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
        hh, mm = int(parts[0]), int(parts[1])
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return f"{hh:02d}:{mm:02d}"
    return None


def _hhmm_to_minutes(hhmm: Optional[str]) -> Optional[int]:
    if not hhmm or ":" not in hhmm:
        return None
    h, m = hhmm.split(":", 1)
    return int(h) * 60 + int(m)


def _clean_opt_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    return s if s and s.upper() not in ("NULL", "NONE", "NA") else None


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_datameet_stations(
    stations_json_path: Path,
    dataset_version: str,
    now_iso: str,
    report: ValidationReport,
) -> Dict[str, Dict[str, Any]]:
    payload = json.loads(stations_json_path.read_text(encoding="utf-8"))
    features = payload.get("features") or []
    stations: Dict[str, Dict[str, Any]] = {}
    null_coords = 0

    report.sources["datameet_stations"] = {
        "name": "DataMeet Indian Railways stations.json",
        "url": DATAMEET_STATIONS_URL,
        "license": "CC0-1.0 (Public Domain Dedication)",
        "file_bytes": stations_json_path.stat().st_size,
        "sha256": _file_sha256(stations_json_path),
        "raw_features": len(features),
    }

    prov = DataProvenance(
        provider_id="datameet_railways_stations_cc0",
        retrieval_timestamp_utc=now_iso,
        source_timestamp_utc="2016-08-01T00:00:00Z",
        freshness=DataFreshness.HISTORICAL,
        is_stale=True,
        quality_score=0.75,
        environment=EnvironmentClassification.PRODUCTION,
    ).model_dump()

    for idx, feat in enumerate(features):
        props = feat.get("properties") or {}
        code = (props.get("code") or "").strip().upper()
        name = _clean_opt_str(props.get("name"))
        if not code or not name or not _STATION_CODE_RE.match(code):
            if len(report.validation_errors) < 50:
                report.validation_errors.append(f"DataMeet feature #{idx}: invalid code/name ({code!r}, {name!r})")
            continue

        if code in stations:
            report.duplicate_station_codes_merged += 1
            continue

        lat: Optional[float] = None
        lon: Optional[float] = None
        location_doc: Optional[Dict[str, Any]] = None
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") if isinstance(geom, dict) else None
        if isinstance(coords, list) and len(coords) >= 2:
            try:
                raw_lon, raw_lat = float(coords[0]), float(coords[1])
                if -90.0 <= raw_lat <= 90.0 and -180.0 <= raw_lon <= 180.0 and not (raw_lat == 0.0 and raw_lon == 0.0):
                    lat, lon = raw_lat, raw_lon
                    location_doc = GeoLocation(type="Point", coordinates=[lon, lat]).model_dump()
            except (TypeError, ValueError):
                pass
        if lat is None or lon is None:
            null_coords += 1

        st_model = Station(
            code=code,
            name=name,
            city=None,  # DataMeet does not expose separate city field; never fabricate
            state=_clean_opt_str(props.get("state")),
            zone=_clean_opt_str(props.get("zone")),
            address=_clean_opt_str(props.get("address")),
            latitude=lat,
            longitude=lon,
            location=GeoLocation(**location_doc) if location_doc else None,
            platforms_count=None,
            facilities=[],
            coords_verified=(lat is not None and lon is not None),
            is_historical_archival=True,
            dataset_version=dataset_version,
            last_verified_utc=now_iso,
            source_priority=PRIORITY_DATAMEET_STATIONS,
            provenance=DataProvenance(**prov),
        )
        doc = st_model.model_dump()
        if doc.get("location") is None:
            doc.pop("location", None)
        stations[code] = doc

    report.sources["datameet_stations"]["parsed_valid"] = len(stations)
    report.sources["datameet_stations"]["missing_coordinates"] = null_coords
    return stations


def _parse_ogd_2017_timetable(
    ogd_csv_path: Path,
    stations_map: Dict[str, Dict[str, Any]],
    dataset_version: str,
    now_iso: str,
    report: ValidationReport,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    rows_by_train: Dict[str, List[Tuple[int, Dict[str, str]]]] = defaultdict(list)
    total_rows = 0

    with ogd_csv_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        for line_no, row in enumerate(reader, start=2):
            total_rows += 1
            train_no = normalize_train_number(row.get("Train No"))
            seq_raw = str(row.get("SEQ") or "").strip()
            st_code = str(row.get("Station Code") or "").strip().upper()
            st_name = _clean_opt_str(row.get("Station Name")) or st_code
            dist_raw = str(row.get("Distance") or "").strip()

            if not train_no or not seq_raw.isdigit() or not st_code or not _STATION_CODE_RE.match(st_code):
                report.rejected_csv_rows += 1
                if len(report.validation_errors) < 50:
                    report.validation_errors.append(
                        f"CSV line {line_no}: malformed row (Train No={row.get('Train No')!r}, SEQ={seq_raw!r}, Station={st_code!r})"
                    )
                continue

            try:
                dist_val = float(dist_raw)
                if dist_val < 0:
                    raise ValueError("negative distance")
            except ValueError:
                report.rejected_csv_rows += 1
                if len(report.validation_errors) < 50:
                    report.validation_errors.append(
                        f"CSV line {line_no} (train {train_no}): invalid distance {dist_raw!r}"
                    )
                continue

            seq_val = int(seq_raw)
            if seq_val < 1:
                report.rejected_csv_rows += 1
                continue

            rows_by_train[train_no].append((seq_val, {**row, "_st_code": st_code, "_st_name": st_name, "_dist": dist_val}))

    report.sources["ogd_2017_timetable"] = {
        "name": "Government OGD Indian Railways Time Table (2017 Archival Snapshot)",
        "url": OGD_2017_TIMETABLE_URL,
        "license": "Government Open Data License - India (GODL-India)",
        "file_bytes": ogd_csv_path.stat().st_size,
        "sha256": _file_sha256(ogd_csv_path),
        "raw_rows": total_rows,
        "raw_unique_trains": len(rows_by_train),
    }

    prov = DataProvenance(
        provider_id="ogd_india_timetable_2017_archival",
        retrieval_timestamp_utc=now_iso,
        source_timestamp_utc="2017-12-22T00:00:00Z",
        freshness=DataFreshness.HISTORICAL,
        is_stale=True,
        quality_score=0.50,
        environment=EnvironmentClassification.PRODUCTION,
    ).model_dump()

    trains_out: Dict[str, Dict[str, Any]] = {}
    routes_out: Dict[str, Dict[str, Any]] = {}

    for train_no, seq_rows in rows_by_train.items():
        seq_rows.sort(key=lambda pair: pair[0])

        # Deduplicate duplicate SEQ entries inside the same train sequence
        deduped_rows: List[Tuple[int, Dict[str, Any]]] = []
        seen_seq = set()
        for seq_val, r in seq_rows:
            if seq_val in seen_seq:
                report.duplicate_route_halts_resolved += 1
                continue
            seen_seq.add(seq_val)
            deduped_rows.append((seq_val, r))

        if len(deduped_rows) < 2:
            report.rejected_trains += 1
            if len(report.validation_errors) < 50:
                report.validation_errors.append(f"OGD train {train_no}: rejected because route has <2 halts")
            continue

        # Validate monotonic distances
        prev_dist = -1.0
        dist_invalid = False
        for _, r in deduped_rows:
            if r["_dist"] < prev_dist:
                dist_invalid = True
                break
            prev_dist = r["_dist"]
        if dist_invalid:
            report.rejected_trains += 1
            if len(report.validation_errors) < 50:
                report.validation_errors.append(f"OGD train {train_no}: non-monotonic halt distance sequence")
            continue

        halts: List[StationHalt] = []
        day_count = 1
        prev_mins: Optional[int] = None
        last_idx = len(deduped_rows) - 1

        for idx, (_, r) in enumerate(deduped_rows):
            sc = r["_st_code"]
            s_name = r["_st_name"]

            # Ensure station referential integrity without inventing coordinates
            if sc not in stations_map:
                report.stations_ogd_stubs += 1
                stub = Station(
                    code=sc,
                    name=s_name,
                    city=None,
                    state=None,
                    latitude=None,
                    longitude=None,
                    platforms_count=None,
                    facilities=[],
                    coords_verified=False,
                    is_historical_archival=True,
                    dataset_version=dataset_version,
                    last_verified_utc=now_iso,
                    source_priority=PRIORITY_OGD_2017_ARCHIVAL,
                    provenance=DataProvenance(**prov),
                ).model_dump()
                stub.pop("location", None)
                stations_map[sc] = stub

            arr = _parse_hhmm(r.get("Arrival time"))
            dep = _parse_hhmm(r.get("Departure Time"))
            if idx == 0 and arr == "00:00" and dep and dep != "00:00":
                arr = None
            if idx == last_idx and dep == "00:00" and arr and arr != "00:00":
                dep = None

            check_mins = _hhmm_to_minutes(arr or dep)
            if check_mins is not None:
                if prev_mins is not None and check_mins < prev_mins:
                    day_count += 1
                prev_mins = check_mins

            halt_mins = 0
            arr_m = _hhmm_to_minutes(arr)
            dep_m = _hhmm_to_minutes(dep)
            if arr_m is not None and dep_m is not None:
                halt_mins = (dep_m - arr_m) if dep_m >= arr_m else (1440 - arr_m + dep_m)

            halts.append(
                StationHalt(
                    station_code=sc,
                    station_name=stations_map[sc]["name"] if sc in stations_map else s_name,
                    platform=None,
                    scheduled_arrival=arr,
                    scheduled_departure=dep,
                    halt_minutes=max(0, halt_mins),
                    distance_from_origin_km=round(r["_dist"], 1),
                    day_count=day_count,
                )
            )

        first_row = deduped_rows[0][1]
        train_name = _clean_opt_str(first_row.get("Train Name")) or f"Train {train_no}"
        origin_code = halts[0].station_code
        dest_code = halts[-1].station_code
        total_dist = halts[-1].distance_from_origin_km

        train_model = Train(
            train_number=train_no,
            train_name=train_name,
            train_type=_infer_train_type_from_name(train_name),
            origin_station_code=origin_code,
            destination_station_code=dest_code,
            operating_days=[],  # 2017 CSV does not include running days; never invent
            operating_days_verified=False,
            classes=[],  # 2017 CSV does not include classes; never invent
            total_distance_km=total_dist,
            is_historical_archival=True,
            dataset_version=dataset_version,
            last_verified_utc=now_iso,
            source_priority=PRIORITY_OGD_2017_ARCHIVAL,
            provenance=DataProvenance(**prov),
        )
        route_model = TrainRoute(
            train_number=train_no,
            train_name=train_name,
            origin_station_code=origin_code,
            destination_station_code=dest_code,
            halts=halts,
            total_halts=len(halts),
            is_historical_archival=True,
            dataset_version=dataset_version,
            last_verified_utc=now_iso,
            source_priority=PRIORITY_OGD_2017_ARCHIVAL,
            provenance=DataProvenance(**prov),
        )
        trains_out[train_no] = train_model.model_dump()
        routes_out[train_no] = route_model.model_dump()

    report.sources["ogd_2017_timetable"]["parsed_valid_trains"] = len(trains_out)
    report.sources["ogd_2017_timetable"]["parsed_valid_routes"] = len(routes_out)
    return trains_out, routes_out


def _overlay_curated_catalogue(
    stations_map: Dict[str, Dict[str, Any]],
    trains_map: Dict[str, Dict[str, Any]],
    routes_map: Dict[str, Dict[str, Any]],
    dataset_version: str,
    now_iso: str,
    report: ValidationReport,
) -> None:
    """Overlay RailGuard curated verified stations & trains with priority=100 (never downgraded)."""
    prov = DataProvenance(
        provider_id="railguard_curated_verified_schedule",
        retrieval_timestamp_utc=now_iso,
        source_timestamp_utc="2026-11-01T00:00:00Z",
        freshness=DataFreshness.VERIFIED_SCHEDULE,
        is_stale=False,
        quality_score=1.0,
        environment=EnvironmentClassification.PRODUCTION,
    ).model_dump()

    for code, name, city, state, lat, lon, platforms, facs in VERIFIED_STATIONS_DATA:
        c = code.strip().upper()
        if c in stations_map:
            report.duplicate_station_codes_merged += 1
        loc = GeoLocation(type="Point", coordinates=[lon, lat])
        st_doc = Station(
            code=c,
            name=name,
            city=city,
            state=state,
            latitude=lat,
            longitude=lon,
            location=loc,
            platforms_count=platforms,
            facilities=facs,
            coords_verified=True,
            is_historical_archival=False,
            dataset_version=dataset_version,
            last_verified_utc=now_iso,
            source_priority=PRIORITY_CURATED_VERIFIED,
            provenance=DataProvenance(**prov),
        ).model_dump()
        stations_map[c] = st_doc

    for item in VERIFIED_TRAINS_DATA:
        tn = normalize_train_number(item["train_number"])
        if not tn:
            continue
        if tn in trains_map:
            report.duplicate_train_numbers_merged += 1

        t_doc = Train(
            train_number=tn,
            train_name=item["train_name"],
            train_type=item["train_type"],
            origin_station_code=item["origin_station_code"],
            destination_station_code=item["destination_station_code"],
            operating_days=list(item["operating_days"]),
            operating_days_verified=True,
            classes=list(item["classes"]),
            total_distance_km=item["total_distance_km"],
            is_historical_archival=False,
            dataset_version=dataset_version,
            last_verified_utc=now_iso,
            source_priority=PRIORITY_CURATED_VERIFIED,
            provenance=DataProvenance(**prov),
        ).model_dump()

        halts = [StationHalt(**h) for h in item["halts"]]
        r_doc = TrainRoute(
            train_number=tn,
            train_name=item["train_name"],
            origin_station_code=item["origin_station_code"],
            destination_station_code=item["destination_station_code"],
            halts=halts,
            total_halts=len(halts),
            is_historical_archival=False,
            dataset_version=dataset_version,
            last_verified_utc=now_iso,
            source_priority=PRIORITY_CURATED_VERIFIED,
            provenance=DataProvenance(**prov),
        ).model_dump()

        trains_map[tn] = t_doc
        routes_map[tn] = r_doc

    report.sources["curated_verified_catalogue"] = {
        "name": "RailGuard VERIFIED_STATIONS_DATA + VERIFIED_TRAINS_DATA",
        "license": "Verified NTES/OGD Reference Baseline",
        "stations_curated": len(VERIFIED_STATIONS_DATA),
        "trains_curated": len(VERIFIED_TRAINS_DATA),
    }


def _estimate_bson_size(docs: Iterable[Dict[str, Any]]) -> int:
    total = 0
    for d in docs:
        total += len(BSON.encode(d))
    return total


def build_option_a_dataset(
    stations_json_path: Optional[Path] = None,
    ogd_csv_path: Optional[Path] = None,
    dataset_version: str = DEFAULT_DATASET_VERSION,
    dry_run: bool = True,
    curated_only: bool = False,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], ValidationReport]:
    """Build and validate the merged Option A dataset completely in memory prior to DB writes."""
    now_iso = datetime.now(timezone.utc).isoformat()
    run_id = f"ing_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    report = ValidationReport(dataset_version=dataset_version, run_id=run_id, dry_run=dry_run)

    stations_map: Dict[str, Dict[str, Any]] = {}
    trains_map: Dict[str, Dict[str, Any]] = {}
    routes_map: Dict[str, Dict[str, Any]] = {}

    if not curated_only:
        if stations_json_path and stations_json_path.exists():
            stations_map = _parse_datameet_stations(stations_json_path, dataset_version, now_iso, report)
        elif stations_json_path is not None:
            raise FileNotFoundError(f"Missing DataMeet stations.json at {stations_json_path}")

        if ogd_csv_path and ogd_csv_path.exists():
            trains_map, routes_map = _parse_ogd_2017_timetable(
                ogd_csv_path, stations_map, dataset_version, now_iso, report
            )
        elif ogd_csv_path is not None:
            raise FileNotFoundError(f"Missing OGD timetable CSV at {ogd_csv_path}")

    # Apply highest-priority curated records last so they never get downgraded
    _overlay_curated_catalogue(stations_map, trains_map, routes_map, dataset_version, now_iso, report)

    # Compute exact metrics, provenance distribution, and M0 storage estimate
    report.stations_total = len(stations_map)
    report.stations_with_coords = sum(1 for s in stations_map.values() if s.get("coords_verified"))
    report.stations_without_coords = report.stations_total - report.stations_with_coords
    report.trains_total = len(trains_map)
    report.routes_total = len(routes_map)
    report.halts_total = sum(r.get("total_halts", 0) for r in routes_map.values())
    report.leading_zero_trains_preserved = sum(1 for tn in trains_map if tn.startswith("0"))

    st_prov = Counter(s["provenance"]["provider_id"] for s in stations_map.values())
    tr_prov = Counter(
        f"{t['provenance']['provider_id']} ({t['provenance']['freshness']})" for t in trains_map.values()
    )
    report.provenance_distribution = {
        "stations": dict(st_prov),
        "trains": dict(tr_prov),
        "routes": dict(
            Counter(f"{r['provenance']['provider_id']} ({r['provenance']['freshness']})" for r in routes_map.values())
        ),
    }

    st_bytes = _estimate_bson_size(stations_map.values())
    tr_bytes = _estimate_bson_size(trains_map.values())
    rt_bytes = _estimate_bson_size(routes_map.values())

    # Conservative index size estimate for M0 planning (code, text, 2dsphere; train_number, train_name; route unique + halts.station_code multikey)
    est_st_idx = int(st_bytes * 0.45) + report.stations_total * 64
    est_tr_idx = int(tr_bytes * 0.35) + report.trains_total * 64
    est_rt_idx = (report.trains_total * 48) + (report.halts_total * 34)

    report.estimated_bson_bytes = {"stations": st_bytes, "trains": tr_bytes, "train_routes": rt_bytes}
    report.estimated_index_bytes = {"stations": est_st_idx, "trains": est_tr_idx, "train_routes": est_rt_idx}
    total_bytes = st_bytes + tr_bytes + rt_bytes + est_st_idx + est_tr_idx + est_rt_idx
    report.estimated_total_atlas_mb = round(total_bytes / (1024 * 1024), 2)
    report.atlas_m0_utilization_pct = round((report.estimated_total_atlas_mb / report.atlas_m0_limit_mb) * 100.0, 2)

    return stations_map, trains_map, routes_map, report


async def _fetch_existing_priorities(
    db: AsyncIOMotorDatabase, collection_name: str, key_field: str
) -> Dict[str, Tuple[int, Optional[str]]]:
    existing: Dict[str, Tuple[int, Optional[str]]] = {}
    cursor = db[collection_name].find({}, {key_field: 1, "source_priority": 1, "dataset_version": 1, "_id": 0})
    async for doc in cursor:
        k = doc.get(key_field)
        if k is not None:
            existing[str(k)] = (int(doc.get("source_priority") or 0), doc.get("dataset_version"))
    return existing


async def _batch_upsert(
    db: AsyncIOMotorDatabase,
    collection_name: str,
    key_field: str,
    docs_map: Dict[str, Dict[str, Any]],
    existing_priorities: Dict[str, Tuple[int, Optional[str]]],
    batch_size: int = 500,
) -> Tuple[int, int]:
    """Perform idempotent priority-safe batched MongoDB upserts."""
    ops: List[UpdateOne] = []
    skipped = 0
    written = 0

    for key_val, doc in docs_map.items():
        incoming_prio = int(doc.get("source_priority") or 0)
        if key_val in existing_priorities and existing_priorities[key_val][0] > incoming_prio:
            skipped += 1
            continue
        ops.append(UpdateOne({key_field: key_val}, {"$set": doc}, upsert=True))
        if len(ops) >= batch_size:
            await db[collection_name].bulk_write(ops, ordered=False)
            written += len(ops)
            ops.clear()

    if ops:
        await db[collection_name].bulk_write(ops, ordered=False)
        written += len(ops)

    return written, skipped


async def _write_rollback_backup(
    db: AsyncIOMotorDatabase,
    backup_path: Path,
    run_id: str,
    dataset_version: str,
    stations_keys: List[str],
    trains_keys: List[str],
    routes_keys: List[str],
) -> None:
    """Save pre-ingestion snapshots of any overwritten docs + list of newly inserted keys for clean rollback."""
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    existing_st = {doc["code"] async for doc in db.stations.find({"code": {"$in": stations_keys}}, {"code": 1})}
    existing_tr = {
        doc["train_number"] async for doc in db.trains.find({"train_number": {"$in": trains_keys}}, {"train_number": 1})
    }
    existing_rt = {
        doc["train_number"]
        async for doc in db.train_routes.find({"train_number": {"$in": routes_keys}}, {"train_number": 1})
    }

    with gzip.open(backup_path, "wt", encoding="utf-8") as gz:
        meta = {
            "_meta": True,
            "run_id": run_id,
            "dataset_version": dataset_version,
            "inserted_stations": [k for k in stations_keys if k not in existing_st],
            "inserted_trains": [k for k in trains_keys if k not in existing_tr],
            "inserted_routes": [k for k in routes_keys if k not in existing_rt],
        }
        gz.write(json.dumps(meta) + "\n")

        for col, key_field, keys in (
            ("stations", "code", list(existing_st)),
            ("trains", "train_number", list(existing_tr)),
            ("train_routes", "train_number", list(existing_rt)),
        ):
            if keys:
                async for doc in db[col].find({key_field: {"$in": keys}}):
                    doc.pop("_id", None)
                    gz.write(json.dumps({"_col": col, "_key": key_field, "doc": doc}) + "\n")


async def execute_ingestion(
    db: Optional[AsyncIOMotorDatabase],
    stations_map: Dict[str, Dict[str, Any]],
    trains_map: Dict[str, Dict[str, Any]],
    routes_map: Dict[str, Dict[str, Any]],
    report: ValidationReport,
    backup_dir: Path = DEFAULT_BACKUP_DIR,
    batch_size: int = 500,
) -> ValidationReport:
    """Inspect existing priorities for conflict counts; write to MongoDB ONLY when dry_run=False."""
    if db is not None:
        st_prios = await _fetch_existing_priorities(db, "stations", "code")
        tr_prios = await _fetch_existing_priorities(db, "trains", "train_number")
        rt_prios = await _fetch_existing_priorities(db, "train_routes", "train_number")
    else:
        st_prios, tr_prios, rt_prios = {}, {}, {}

    report.skipped_higher_priority_stations = sum(
        1 for k, d in stations_map.items() if k in st_prios and st_prios[k][0] > d["source_priority"]
    )
    report.skipped_higher_priority_trains = sum(
        1 for k, d in trains_map.items() if k in tr_prios and tr_prios[k][0] > d["source_priority"]
    )
    report.skipped_higher_priority_routes = sum(
        1 for k, d in routes_map.items() if k in rt_prios and rt_prios[k][0] > d["source_priority"]
    )

    if report.dry_run:
        report.applied_counts = {"stations": 0, "trains": 0, "train_routes": 0}
        return report

    if db is None:
        raise RuntimeError("Cannot execute non-dry-run ingestion without an active MongoDB connection.")

    # Respect M0 512 MB cap safely before writing
    if report.estimated_total_atlas_mb > (report.atlas_m0_limit_mb * 0.85):
        raise RuntimeError(
            f"Safety abort: estimated storage {report.estimated_total_atlas_mb} MB approaches Atlas M0 512 MB limit."
        )

    allowed_st = [k for k, d in stations_map.items() if not (k in st_prios and st_prios[k][0] > d["source_priority"])]
    allowed_tr = [k for k, d in trains_map.items() if not (k in tr_prios and tr_prios[k][0] > d["source_priority"])]
    allowed_rt = [k for k, d in routes_map.items() if not (k in rt_prios and rt_prios[k][0] > d["source_priority"])]

    backup_file = backup_dir / f"{report.run_id}.jsonl.gz"
    await _write_rollback_backup(db, backup_file, report.run_id, report.dataset_version, allowed_st, allowed_tr, allowed_rt)
    report.backup_path = str(backup_file)

    st_w, _ = await _batch_upsert(db, "stations", "code", stations_map, st_prios, batch_size=batch_size)
    tr_w, _ = await _batch_upsert(db, "trains", "train_number", trains_map, tr_prios, batch_size=batch_size)
    rt_w, _ = await _batch_upsert(db, "train_routes", "train_number", routes_map, rt_prios, batch_size=batch_size)

    report.applied_counts = {"stations": st_w, "trains": tr_w, "train_routes": rt_w}

    await db.ingestion_runs.update_one(
        {"run_id": report.run_id},
        {"$set": {**report.to_dict(), "completed_at_utc": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    return report


async def rollback_ingestion(db: AsyncIOMotorDatabase, backup_path: Path) -> Dict[str, int]:
    """Safely roll back a specific ingestion run without touching user, journey, or Family Connect records."""
    if not backup_path.exists():
        raise FileNotFoundError(f"Rollback backup file not found: {backup_path}")

    meta: Optional[Dict[str, Any]] = None
    restore_ops: Dict[str, List[UpdateOne]] = defaultdict(list)

    with gzip.open(backup_path, "rt", encoding="utf-8") as gz:
        for line in gz:
            obj = json.loads(line)
            if obj.get("_meta"):
                meta = obj
            else:
                col = obj["_col"]
                key_field = obj["_key"]
                doc = obj["doc"]
                restore_ops[col].append(UpdateOne({key_field: doc[key_field]}, {"$set": doc}, upsert=True))

    if not meta:
        raise ValueError("Corrupt rollback manifest: missing _meta header")

    run_version = meta["dataset_version"]
    deleted_counts = {"stations": 0, "trains": 0, "train_routes": 0}
    restored_counts = {"stations": 0, "trains": 0, "train_routes": 0}

    for col, key_field, ins_key in (
        ("stations", "code", "inserted_stations"),
        ("trains", "train_number", "inserted_trains"),
        ("train_routes", "train_number", "inserted_routes"),
    ):
        inserted_ids = meta.get(ins_key) or []
        if inserted_ids:
            for i in range(0, len(inserted_ids), 1000):
                chunk = inserted_ids[i : i + 1000]
                res = await db[col].delete_many({key_field: {"$in": chunk}, "dataset_version": run_version})
                deleted_counts[col] += res.deleted_count

        ops = restore_ops.get(col) or []
        if ops:
            for i in range(0, len(ops), 500):
                chunk_ops = ops[i : i + 500]
                await db[col].bulk_write(chunk_ops, ordered=False)
                restored_counts[col] += len(chunk_ops)

    await db.ingestion_runs.update_one(
        {"run_id": meta["run_id"]},
        {"$set": {"rolled_back_at_utc": datetime.now(timezone.utc).isoformat()}},
    )

    return {
        "deleted_stations": deleted_counts["stations"],
        "deleted_trains": deleted_counts["trains"],
        "deleted_routes": deleted_counts["train_routes"],
        "restored_stations": restored_counts["stations"],
        "restored_trains": restored_counts["trains"],
        "restored_routes": restored_counts["train_routes"],
    }
