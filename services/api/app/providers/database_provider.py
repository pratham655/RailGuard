import logging
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.database import db_manager, sanitize_error_text
from app.data.verified_indian_railways_catalogue import (
    VERIFIED_STATIONS_DATA,
    VERIFIED_TRAINS_DATA,
)
from app.providers.base import BaseRailwayProvider
from app.repositories.station import StationRepository
from app.repositories.train import TrainRepository
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import GeoLocation, Station
from app.schemas.train import CatalogueStatus, StationHalt, Train, TrainRoute
from app.utils.train_normalization import (
    matches_name_or_alias_text,
    normalize_train_number,
    rank_train_match,
    train_number_lookup_candidates,
)

logger = logging.getLogger(__name__)

PRIORITY_CURATED_VERIFIED = 100


class CatalogueUnavailableError(RuntimeError):
    """Raised when the production railway catalogue database is unreachable."""


class DatabaseRailwayProvider(BaseRailwayProvider):
    """Production railway provider backed by Indian Railways schedule records in MongoDB Atlas.

    In non-production environments (or when DB is connected with 0 ingested rows), merges/serves the
    17 curated verified schedules explicitly flagged as STARTER_FALLBACK_ONLY.
    When ENVIRONMENT == 'production' and MongoDB is unreachable, fails fast with CatalogueUnavailableError.
    Never fabricates live running status, coordinates, operating days, or classes.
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
            source_timestamp_utc="2026-11-01T00:00:00Z",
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
                location=GeoLocation(type="Point", coordinates=[lon, lat]),
                platforms_count=platforms,
                facilities=facs,
                coords_verified=True,
                is_historical_archival=False,
                dataset_version="railguard-curated-v1",
                last_verified_utc="2026-11-01T00:00:00Z",
                source_priority=PRIORITY_CURATED_VERIFIED,
                provenance=prov,
            )

        for item in VERIFIED_TRAINS_DATA:
            tn = normalize_train_number(item["train_number"]) or item["train_number"]
            self._memory_trains[tn] = Train(
                train_number=tn,
                train_name=item["train_name"],
                train_type=item["train_type"],
                origin_station_code=item["origin_station_code"],
                destination_station_code=item["destination_station_code"],
                operating_days=item["operating_days"],
                operating_days_verified=True,
                classes=item["classes"],
                total_distance_km=item["total_distance_km"],
                is_historical_archival=False,
                dataset_version="railguard-curated-v1",
                last_verified_utc="2026-11-01T00:00:00Z",
                source_priority=PRIORITY_CURATED_VERIFIED,
                provenance=prov,
            )
            halts = [StationHalt(**h) for h in item["halts"]]
            self._memory_routes[tn] = TrainRoute(
                train_number=tn,
                train_name=item["train_name"],
                origin_station_code=item["origin_station_code"],
                destination_station_code=item["destination_station_code"],
                halts=halts,
                total_halts=len(halts),
                is_historical_archival=False,
                dataset_version="railguard-curated-v1",
                last_verified_utc="2026-11-01T00:00:00Z",
                source_priority=PRIORITY_CURATED_VERIFIED,
                provenance=prov,
            )

    @staticmethod
    def _is_production() -> bool:
        return (settings.ENVIRONMENT or "development").strip().lower() == "production"

    async def get_catalogue_status(self) -> Dict[str, Any]:
        """Return exact catalogue availability state, distinguishing empty DB from unreachable DB."""
        is_prod = self._is_production()
        db_connected = bool(db_manager.is_connected and db_manager.db is not None)

        if not db_connected:
            if is_prod:
                return {
                    "catalogue_status": CatalogueStatus.UNAVAILABLE,
                    "database_connected": False,
                    "database_trains_count": 0,
                    "catalogue_trains_count": 0,
                    "status_detail": "Railway database is unreachable in production. Fallback catalogue disabled.",
                }
            return {
                "catalogue_status": CatalogueStatus.STARTER_FALLBACK_ONLY,
                "database_connected": False,
                "database_trains_count": 0,
                "catalogue_trains_count": len(self._memory_trains),
                "status_detail": (
                    f"Database offline in {settings.ENVIRONMENT} mode. "
                    f"Serving {len(self._memory_trains)} curated verified starter schedules."
                ),
            }

        try:
            db_count = await TrainRepository(db_manager.db).count_trains()
        except Exception as exc:
            safe_err = sanitize_error_text(exc)
            logger.warning("Failed counting trains in MongoDB: %s", safe_err)
            if is_prod:
                return {
                    "catalogue_status": CatalogueStatus.UNAVAILABLE,
                    "database_connected": False,
                    "database_trains_count": 0,
                    "catalogue_trains_count": 0,
                    "status_detail": f"Railway database query failed ({safe_err}).",
                }
            return {
                "catalogue_status": CatalogueStatus.STARTER_FALLBACK_ONLY,
                "database_connected": False,
                "database_trains_count": 0,
                "catalogue_trains_count": len(self._memory_trains),
                "status_detail": f"Database query error in dev mode; serving {len(self._memory_trains)} starter schedules.",
            }

        if db_count > 0:
            return {
                "catalogue_status": CatalogueStatus.DATABASE_BACKED,
                "database_connected": True,
                "database_trains_count": db_count,
                "catalogue_trains_count": db_count,
                "status_detail": f"MongoDB railway catalogue operational ({db_count} persisted trains).",
            }

        # Database IS connected, but `trains` collection currently has 0 ingested documents
        return {
            "catalogue_status": CatalogueStatus.STARTER_FALLBACK_ONLY,
            "database_connected": True,
            "database_trains_count": 0,
            "catalogue_trains_count": len(self._memory_trains),
            "status_detail": (
                f"MongoDB connected with 0 ingested trains; serving {len(self._memory_trains)} "
                "curated verified starter schedules only."
            ),
        }

    @staticmethod
    def _parse_hhmm(time_str: Optional[str]) -> Optional[int]:
        if not time_str or ":" not in time_str:
            return None
        try:
            parts = time_str.strip().split(":")
            return int(parts[0]) * 60 + int(parts[1])
        except (ValueError, IndexError):
            return None

    @classmethod
    def _matches_route_halt_filters(
        cls,
        rt: Optional[TrainRoute],
        from_code: Optional[str],
        to_code: Optional[str],
        win_filter: Optional[str],
        max_duration_minutes: Optional[int],
    ) -> bool:
        if not rt or not rt.halts:
            return False
        halts = rt.halts
        codes = [h.station_code.upper() for h in halts]
        b_idx = 0
        d_idx = len(codes) - 1
        if from_code:
            b_idx = next((i for i, c in enumerate(codes) if c == from_code), -1)
            if b_idx == -1:
                return False
        if to_code:
            d_idx = next((i for i, c in enumerate(codes) if c == to_code), -1)
            if d_idx == -1:
                return False
        if from_code and to_code and b_idx >= d_idx:
            return False

        board_halt = halts[b_idx]
        dest_halt = halts[d_idx]
        dep_mins = cls._parse_hhmm(board_halt.scheduled_departure or board_halt.scheduled_arrival)
        arr_mins = cls._parse_hhmm(dest_halt.scheduled_arrival or dest_halt.scheduled_departure)

        if win_filter:
            if dep_mins is None:
                return False
            hr = dep_mins // 60
            if win_filter == "morning" and not (5 <= hr < 12):
                return False
            if win_filter == "afternoon" and not (12 <= hr < 17):
                return False
            if win_filter == "evening" and not (17 <= hr < 21):
                return False
            if win_filter == "night" and not (hr >= 21 or hr < 5):
                return False

        if max_duration_minutes is not None:
            if dep_mins is None or arr_mins is None:
                return False
            day_diff = max(0, (dest_halt.day_count or 1) - (board_halt.day_count or 1))
            dur = (day_diff * 1440) + arr_mins - dep_mins
            if dur < 0:
                dur += 1440
            if dur > max_duration_minutes:
                return False

        return True

    def _curated_matches_query(self, query: str) -> List[Train]:
        q = query.strip()
        if not q:
            return []
        q_upper = q.upper()
        candidates = train_number_lookup_candidates(q)
        matches: List[Train] = []
        for t in self._memory_trains.values():
            rt = self._memory_routes.get(t.train_number)
            halt_codes = {h.station_code.upper() for h in rt.halts} if rt else set()
            if (
                t.train_number in candidates
                or any(a in candidates for a in t.aliases)
                or (q.isdigit() and (q_upper in t.train_number.upper() or any(c in t.train_number for c in candidates if c)))
                or matches_name_or_alias_text(t.train_name, q)
                or matches_name_or_alias_text(t.train_type, q)
                or q_upper == t.origin_station_code.upper()
                or q_upper == t.destination_station_code.upper()
                or (q_upper.isalpha() and 2 <= len(q_upper) <= 6 and q_upper in halt_codes)
            ):
                matches.append(t)
        return matches

    async def get_stations_by_codes(self, codes: List[str]) -> List[Station]:
        """Batch-fetch stations by code list with DB backing and starter fallback."""
        status_info = await self.get_catalogue_status()
        if status_info["catalogue_status"] == CatalogueStatus.UNAVAILABLE:
            raise CatalogueUnavailableError(status_info["status_detail"])

        norm_codes = [c.strip().upper() for c in codes if c and c.strip()]
        if not norm_codes:
            return []

        if status_info["database_connected"] and db_manager.db is not None:
            repo = StationRepository(db_manager.db)
            if await repo.count_stations() > 0:
                found = await repo.get_stations_by_codes(norm_codes)
                by_code = {s.code.upper(): s for s in found}
                # Include any curated station absent from DB if starter fallback is blended
                for code in norm_codes:
                    if code not in by_code and status_info["database_trains_count"] == 0 and code in self._memory_stations:
                        by_code[code] = self._memory_stations[code]
                return [by_code[c] for c in norm_codes if c in by_code]

        return [self._memory_stations[c] for c in norm_codes if c in self._memory_stations]

    async def search_stations(self, query: str) -> List[Station]:
        status_info = await self.get_catalogue_status()
        if status_info["catalogue_status"] == CatalogueStatus.UNAVAILABLE:
            raise CatalogueUnavailableError(status_info["status_detail"])

        if status_info["database_connected"] and db_manager.db is not None:
            repo = StationRepository(db_manager.db)
            if await repo.count_stations() > 0:
                return await repo.search_stations(query)

        q = query.strip().upper()
        return [
            s
            for s in self._memory_stations.values()
            if q in s.code.upper()
            or q in s.name.upper()
            or (s.city and q in s.city.upper())
            or (s.state and q in s.state.upper())
        ]

    async def get_station_by_code(self, station_code: str) -> Optional[Station]:
        code = station_code.strip().upper()
        status_info = await self.get_catalogue_status()
        if status_info["catalogue_status"] == CatalogueStatus.UNAVAILABLE:
            raise CatalogueUnavailableError(status_info["status_detail"])

        if status_info["database_connected"] and db_manager.db is not None:
            repo = StationRepository(db_manager.db)
            db_res = await repo.get_station_by_code(code)
            if db_res:
                return db_res
            if status_info["database_trains_count"] > 0 and code not in self._memory_stations:
                return None

        return self._memory_stations.get(code)

    async def search_trains_paginated(
        self, query: str, page: int = 1, limit: int = 24
    ) -> Tuple[List[Train], int, Dict[str, Any]]:
        status_info = await self.get_catalogue_status()
        if status_info["catalogue_status"] == CatalogueStatus.UNAVAILABLE:
            raise CatalogueUnavailableError(status_info["status_detail"])

        curated_matches = self._curated_matches_query(query)
        if status_info["catalogue_status"] == CatalogueStatus.DATABASE_BACKED and db_manager.db is not None:
            repo = TrainRepository(db_manager.db)
            results, total_matching = await repo.search_trains_paginated(
                query=query,
                page=page,
                limit=limit,
                extra_trains=curated_matches,
            )
            return results, total_matching, status_info

        ranked = sorted(curated_matches, key=lambda t: rank_train_match(t, query))
        total_matching = len(ranked)
        start = max(0, (page - 1) * limit)
        return ranked[start : start + limit], total_matching, status_info

    async def search_trains(self, query: str) -> List[Train]:
        results, _, _ = await self.search_trains_paginated(query=query, page=1, limit=50)
        return results

    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        status_info = await self.get_catalogue_status()
        if status_info["catalogue_status"] == CatalogueStatus.UNAVAILABLE:
            raise CatalogueUnavailableError(status_info["status_detail"])

        candidates = train_number_lookup_candidates(train_number)
        if status_info["catalogue_status"] == CatalogueStatus.DATABASE_BACKED and db_manager.db is not None:
            repo = TrainRepository(db_manager.db)
            db_train = await repo.get_train_by_number(train_number)
            # Protect curated higher-priority train if present
            for cand in candidates:
                curated = self._memory_trains.get(cand)
                if curated and (db_train is None or curated.source_priority > db_train.source_priority):
                    return curated
            return db_train

        for cand in candidates:
            if cand in self._memory_trains:
                return self._memory_trains[cand]
        return None

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        status_info = await self.get_catalogue_status()
        if status_info["catalogue_status"] == CatalogueStatus.UNAVAILABLE:
            raise CatalogueUnavailableError(status_info["status_detail"])

        candidates = train_number_lookup_candidates(train_number)
        if status_info["catalogue_status"] == CatalogueStatus.DATABASE_BACKED and db_manager.db is not None:
            repo = TrainRepository(db_manager.db)
            db_route = await repo.get_train_route(train_number)
            for cand in candidates:
                curated = self._memory_routes.get(cand)
                if curated and (db_route is None or curated.source_priority > db_route.source_priority):
                    return curated
            return db_route

        for cand in candidates:
            if cand in self._memory_routes:
                return self._memory_routes[cand]
        return None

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
    ) -> Tuple[List[Train], int, List[str], Dict[str, TrainRoute], Dict[str, Any]]:
        """Discover trains using scalable MongoDB-side filtering and pagination without candidate caps."""
        status_info = await self.get_catalogue_status()
        if status_info["catalogue_status"] == CatalogueStatus.UNAVAILABLE:
            raise CatalogueUnavailableError(status_info["status_detail"])

        cat_filter = (
            category.strip().lower()
            if category and category.strip() and category.strip().lower() != "all"
            else None
        )
        from_code = from_station.strip().upper() if from_station and from_station.strip() else None
        to_code = to_station.strip().upper() if to_station and to_station.strip() else None
        win_filter = (
            departure_window.strip().lower()
            if departure_window and departure_window.strip() and departure_window.strip().lower() != "all"
            else None
        )
        q_clean = q.strip() if q and q.strip() else None

        if status_info["catalogue_status"] == CatalogueStatus.DATABASE_BACKED and db_manager.db is not None:
            repo = TrainRepository(db_manager.db)
            curated_pool = self._curated_matches_query(q_clean) if q_clean else list(self._memory_trains.values())
            effective_extras, overridden_in_db = await repo._split_effective_curated_extras(curated_pool)

            filtered_extras: List[Train] = []
            for t in effective_extras:
                if cat_filter and cat_filter not in t.train_type.lower():
                    continue
                if not include_historical and t.is_historical_archival:
                    continue
                rt = self._memory_routes.get(t.train_number)
                if not self._matches_route_halt_filters(rt, from_code, to_code, win_filter, max_duration_minutes):
                    continue
                filtered_extras.append(t)

            if not filtered_extras:
                page_trains, total_matching, categories, routes_map = await repo.discover_trains_filtered_paginated(
                    q=q_clean,
                    from_station=from_code,
                    to_station=to_code,
                    category=cat_filter,
                    departure_window=win_filter,
                    max_duration_minutes=max_duration_minutes,
                    include_historical=include_historical,
                    page=page,
                    limit=limit,
                    overridden_train_numbers=overridden_in_db or None,
                )
            else:
                skip = max(0, (page - 1) * limit)
                db_trains, db_total, categories, routes_map = await repo.discover_trains_filtered_paginated(
                    q=q_clean,
                    from_station=from_code,
                    to_station=to_code,
                    category=cat_filter,
                    departure_window=win_filter,
                    max_duration_minutes=max_duration_minutes,
                    include_historical=include_historical,
                    page=1,
                    limit=skip + limit,
                    overridden_train_numbers=overridden_in_db or None,
                )
                for et in filtered_extras:
                    if et.train_number in self._memory_routes:
                        routes_map[et.train_number] = self._memory_routes[et.train_number]
                total_matching = db_total + len(filtered_extras)
                if q_clean:
                    combined = sorted(db_trains + filtered_extras, key=lambda t: rank_train_match(t, q_clean))
                else:
                    combined = sorted(
                        db_trains + filtered_extras,
                        key=lambda t: (-int(t.source_priority or 0), t.train_number),
                    )
                page_trains = combined[skip : skip + limit]

            # Protect higher-priority curated routes on returned page items
            for t in page_trains:
                curated_rt = self._memory_routes.get(t.train_number)
                db_rt = routes_map.get(t.train_number)
                if curated_rt and (db_rt is None or curated_rt.source_priority > db_rt.source_priority):
                    routes_map[t.train_number] = curated_rt
            return page_trains, total_matching, categories, routes_map, status_info

        # STARTER_FALLBACK_ONLY mode (17 curated verified starter schedules)
        pool: List[Train] = (
            sorted(self._curated_matches_query(q_clean), key=lambda t: rank_train_match(t, q_clean))
            if q_clean
            else sorted(self._memory_trains.values(), key=lambda t: t.train_number)
        )
        categories = sorted({t.train_type for t in self._memory_trains.values()})

        filtered: List[Train] = []
        for t in pool:
            if cat_filter and cat_filter not in t.train_type.lower():
                continue
            if not include_historical and t.is_historical_archival:
                continue
            rt = self._memory_routes.get(t.train_number)
            if not self._matches_route_halt_filters(rt, from_code, to_code, win_filter, max_duration_minutes):
                continue
            filtered.append(t)

        total_matching = len(filtered)
        start = max(0, (page - 1) * limit)
        page_trains = filtered[start : start + limit]
        routes_map = {t.train_number: self._memory_routes[t.train_number] for t in page_trains if t.train_number in self._memory_routes}
        return page_trains, total_matching, categories, routes_map, status_info

    async def get_live_train_status(self, train_number: str, journey_date: str) -> Optional[Dict[str, Any]]:
        """Live telemetry is NOT fabricated by the static database provider."""
        return None

    async def check_health(self) -> bool:
        status_info = await self.get_catalogue_status()
        return status_info["catalogue_status"] != CatalogueStatus.UNAVAILABLE
