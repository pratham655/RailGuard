import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase
from fastapi import Depends

from app.core.database import get_database
from app.schemas.train import Train, TrainRoute
from app.utils.train_normalization import (
    expand_name_search_patterns,
    rank_train_match,
    train_number_lookup_candidates,
)

logger = logging.getLogger(__name__)


def _hhmm_to_minutes_expr(field_expr: str) -> Dict[str, Any]:
    """MongoDB aggregation expression parsing 'HH:MM' into minutes since midnight (or None)."""
    return {
        "$let": {
            "vars": {
                "val": {"$ifNull": [field_expr, ""]},
            },
            "in": {
                "$let": {
                    "vars": {
                        "valid": {"$regexMatch": {"input": "$$val", "regex": "^[0-9]{1,2}:[0-9]{2}$"}},
                        "parts": {"$split": ["$$val", ":"]},
                    },
                    "in": {
                        "$cond": [
                            "$$valid",
                            {
                                "$add": [
                                    {"$multiply": [{"$toInt": {"$arrayElemAt": ["$$parts", 0]}}, 60]},
                                    {"$toInt": {"$arrayElemAt": ["$$parts", 1]}},
                                ]
                            },
                            None,
                        ]
                    },
                }
            },
        }
    }


class TrainRepository:
    """MongoDB Repository for Indian Railways trains and timetables."""

    def __init__(self, db: Optional[AsyncIOMotorDatabase]):
        self.db = db

    @staticmethod
    def _clean_train_doc(doc: dict) -> Train:
        doc.pop("_id", None)
        return Train(**doc)

    @staticmethod
    def _clean_route_doc(doc: dict) -> TrainRoute:
        doc.pop("_id", None)
        return TrainRoute(**doc)

    async def get_train_by_number(self, train_number: str) -> Optional[Train]:
        if self.db is None:
            return None
        candidates = train_number_lookup_candidates(train_number)
        if not candidates:
            return None
        doc = await self.db.trains.find_one(
            {"$or": [{"train_number": {"$in": candidates}}, {"aliases": {"$in": candidates}}]},
            sort=[("source_priority", -1)],
        )
        if not doc:
            return None
        return self._clean_train_doc(doc)

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        if self.db is None:
            return None
        candidates = train_number_lookup_candidates(train_number)
        if not candidates:
            return None
        doc = await self.db.train_routes.find_one(
            {"train_number": {"$in": candidates}},
            sort=[("source_priority", -1)],
        )
        if not doc:
            return None
        return self._clean_route_doc(doc)

    async def find_train_numbers_matching_halt(self, station_code: str) -> List[str]:
        """Return train numbers whose route halts include the specified station code."""
        if self.db is None:
            return []
        code = station_code.strip().upper()
        if not code:
            return []
        cursor = self.db.train_routes.find({"halts.station_code": code}, {"train_number": 1, "_id": 0})
        return [doc["train_number"] async for doc in cursor if doc.get("train_number")]

    async def find_route_train_numbers_for_pair(
        self,
        from_station: Optional[str] = None,
        to_station: Optional[str] = None,
    ) -> Optional[List[str]]:
        """Query train_routes by indexed halts.station_code, preserving halt ordering (from < to)."""
        if self.db is None:
            return None
        from_code = from_station.strip().upper() if from_station and from_station.strip() else None
        to_code = to_station.strip().upper() if to_station and to_station.strip() else None
        if not from_code and not to_code:
            return None

        if from_code and to_code:
            query = {"halts.station_code": {"$all": [from_code, to_code]}}
        else:
            query = {"halts.station_code": from_code or to_code}

        cursor = self.db.train_routes.find(query, {"train_number": 1, "halts.station_code": 1, "_id": 0})
        matched: List[str] = []
        async for doc in cursor:
            codes = [h.get("station_code", "").upper() for h in (doc.get("halts") or [])]
            if from_code and to_code:
                b_idx = next((i for i, c in enumerate(codes) if c == from_code), -1)
                d_idx = next((i for i, c in enumerate(codes) if c == to_code), -1)
                if b_idx != -1 and d_idx != -1 and b_idx < d_idx:
                    matched.append(doc["train_number"])
            elif from_code and from_code in codes:
                matched.append(doc["train_number"])
            elif to_code and to_code in codes:
                matched.append(doc["train_number"])
        return matched

    async def _build_search_query_spec(self, query: str) -> Tuple[dict, str, List[str], List[str], List[str]]:
        """Build MongoDB match filter and tier-ranking parameters for a search query."""
        q = query.strip()
        q_upper = q.upper()
        escaped_q = re.escape(q)
        candidates = train_number_lookup_candidates(q)
        name_patterns = expand_name_search_patterns(q)
        prefix_patterns = [f"^{re.escape(c)}" for c in candidates]
        if f"^{escaped_q}" not in prefix_patterns:
            prefix_patterns.insert(0, f"^{escaped_q}")

        or_clauses: List[dict] = [
            {"train_number": {"$regex": f"^{escaped_q}", "$options": "i"}},
            {"origin_station_code": {"$regex": f"^{escaped_q}$", "$options": "i"}},
            {"destination_station_code": {"$regex": f"^{escaped_q}$", "$options": "i"}},
        ]
        if q.isdigit():
            or_clauses.append({"train_number": {"$regex": escaped_q}})

        for pat in name_patterns:
            or_clauses.append({"train_name": {"$regex": pat, "$options": "i"}})
            or_clauses.append({"train_type": {"$regex": pat, "$options": "i"}})

        if candidates:
            or_clauses.append({"train_number": {"$in": candidates}})
            or_clauses.append({"aliases": {"$in": candidates}})
            for cand in candidates:
                or_clauses.append({"train_number": {"$regex": f"^{re.escape(cand)}"}})

        if q.isalpha() and 2 <= len(q) <= 6:
            halt_nums = await self.find_train_numbers_matching_halt(q_upper)
            if halt_nums:
                or_clauses.append({"train_number": {"$in": halt_nums}})

        return {"$or": or_clauses}, q, candidates, prefix_patterns, name_patterns

    @staticmethod
    def _match_tier_expr(q: str, candidates: List[str], prefix_patterns: List[str]) -> Dict[str, Any]:
        """MongoDB aggregation expression mirroring rank_train_match tier precedence (0..5)."""
        q_upper = q.upper()
        escaped_q = re.escape(q)
        branches: List[Dict[str, Any]] = []

        if candidates:
            branches.append(
                {
                    "case": {
                        "$or": [
                            {"$in": ["$train_number", candidates]},
                            {
                                "$gt": [
                                    {
                                        "$size": {
                                            "$setIntersection": [
                                                {"$ifNull": ["$aliases", []]},
                                                candidates,
                                            ]
                                        }
                                    },
                                    0,
                                ]
                            },
                        ]
                    },
                    "then": 0,
                }
            )

        if q.isdigit():
            prefix_union = "|".join(p.lstrip("^") for p in prefix_patterns if p)
            if prefix_union:
                branches.append(
                    {
                        "case": {
                            "$regexMatch": {
                                "input": {"$ifNull": ["$train_number", ""]},
                                "regex": f"^({prefix_union})",
                            }
                        },
                        "then": 1,
                    }
                )
            branches.append(
                {
                    "case": {
                        "$regexMatch": {
                            "input": {"$ifNull": ["$train_number", ""]},
                            "regex": escaped_q,
                        }
                    },
                    "then": 2,
                }
            )

        branches.append(
            {
                "case": {
                    "$or": [
                        {"$eq": [{"$toUpper": {"$ifNull": ["$origin_station_code", ""]}}, q_upper]},
                        {"$eq": [{"$toUpper": {"$ifNull": ["$destination_station_code", ""]}}, q_upper]},
                    ]
                },
                "then": 3,
            }
        )
        branches.append(
            {
                "case": {
                    "$regexMatch": {
                        "input": {"$ifNull": ["$train_name", ""]},
                        "regex": f"(^{escaped_q}| {escaped_q})",
                        "options": "i",
                    }
                },
                "then": 4,
            }
        )
        return {"$switch": {"branches": branches, "default": 5}}

    async def _split_effective_curated_extras(
        self, extra_trains: Optional[List[Train]]
    ) -> Tuple[List[Train], Set[str]]:
        """Identify curated starter records absent from or higher-priority than DB rows."""
        if self.db is None or not extra_trains:
            return [], set()
        extra_tns = [t.train_number for t in extra_trains]
        existing_priorities: Dict[str, int] = {}
        cursor = self.db.trains.find(
            {"train_number": {"$in": extra_tns}},
            {"train_number": 1, "source_priority": 1, "_id": 0},
        )
        async for doc in cursor:
            existing_priorities[doc["train_number"]] = int(doc.get("source_priority", 0) or 0)

        effective: List[Train] = []
        overridden_in_db: Set[str] = set()
        for t in extra_trains:
            db_prio = existing_priorities.get(t.train_number)
            if db_prio is None:
                effective.append(t)
            elif int(t.source_priority or 0) > db_prio:
                effective.append(t)
                overridden_in_db.add(t.train_number)
        return effective, overridden_in_db

    async def search_trains_paginated(
        self,
        query: str,
        page: int = 1,
        limit: int = 24,
        extra_trains: Optional[List[Train]] = None,
    ) -> Tuple[List[Train], int]:
        """Scalable MongoDB-side ranked search across all matching trains without arbitrary candidate caps."""
        if self.db is None:
            return [], 0

        q = query.strip()
        if not q:
            return [], 0

        match_filter, q_norm, candidates, prefix_patterns, _ = await self._build_search_query_spec(q)
        effective_extras, overridden_in_db = await self._split_effective_curated_extras(extra_trains)
        if overridden_in_db:
            match_filter = {"$and": [match_filter, {"train_number": {"$nin": list(overridden_in_db)}}]}

        skip = max(0, (page - 1) * limit)
        # When extras need merging ahead/among results, fetch up to skip + limit sorted DB items to splice accurately.
        db_slice_limit = (skip + limit) if effective_extras else limit
        db_slice_skip = 0 if effective_extras else skip

        pipeline: List[Dict[str, Any]] = [
            {"$match": match_filter},
            {
                "$addFields": {
                    "_match_tier": self._match_tier_expr(q_norm, candidates, prefix_patterns),
                    "_neg_priority": {"$multiply": [-1, {"$ifNull": ["$source_priority", 0]}]},
                }
            },
            {"$sort": {"_match_tier": 1, "_neg_priority": 1, "train_number": 1}},
            {
                "$facet": {
                    "metadata": [{"$count": "total_matching"}],
                    "items": [
                        {"$skip": db_slice_skip},
                        {"$limit": db_slice_limit},
                        {"$project": {"_match_tier": 0, "_neg_priority": 0}},
                    ],
                }
            },
        ]

        agg_res = await self.db.trains.aggregate(pipeline).to_list(1)
        bucket = agg_res[0] if agg_res else {}
        meta = bucket.get("metadata") or []
        db_total = int(meta[0]["total_matching"]) if meta else 0
        db_items = [self._clean_train_doc(doc) for doc in (bucket.get("items") or [])]

        if not effective_extras:
            return db_items, db_total

        total_matching = db_total + len(effective_extras)
        combined = sorted(db_items + effective_extras, key=lambda t: rank_train_match(t, q_norm))
        return combined[skip : skip + limit], total_matching

    async def search_trains(self, query: str, limit: int = 50) -> List[Train]:
        results, _ = await self.search_trains_paginated(query, page=1, limit=limit)
        return results

    async def list_trains_paginated(
        self,
        page: int = 1,
        limit: int = 24,
        category: Optional[str] = None,
        train_numbers: Optional[List[str]] = None,
        include_historical: bool = True,
    ) -> Tuple[List[Train], int, List[str]]:
        """Query MongoDB trains with filter criteria and database-backed skip/limit pagination."""
        if self.db is None:
            return [], 0, []

        mongo_filter: Dict[str, object] = {}
        if category and category.strip() and category.strip().lower() != "all":
            cat_re = re.escape(category.strip())
            mongo_filter["train_type"] = {"$regex": f"^{cat_re}$", "$options": "i"}
        if train_numbers is not None:
            mongo_filter["train_number"] = {"$in": train_numbers}
        if not include_historical:
            mongo_filter["is_historical_archival"] = {"$ne": True}

        total_matching = await self.db.trains.count_documents(mongo_filter)
        categories_raw = await self.db.trains.distinct("train_type")
        categories = sorted(str(c) for c in categories_raw if c)

        if total_matching == 0:
            return [], 0, categories

        skip = max(0, (page - 1) * limit)
        cursor = (
            self.db.trains.find(mongo_filter)
            .sort([("source_priority", -1), ("train_number", 1)])
            .skip(skip)
            .limit(limit)
        )
        items = [self._clean_train_doc(doc) async for doc in cursor]
        return items, total_matching, categories

    async def discover_trains_filtered_paginated(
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
        overridden_train_numbers: Optional[Set[str]] = None,
    ) -> Tuple[List[Train], int, List[str], Dict[str, TrainRoute]]:
        """Scalable MongoDB aggregation filtering over route halts, windows, durations, search, and categories."""
        if self.db is None:
            return [], 0, [], {}

        q_clean = q.strip() if q and q.strip() else None
        from_code = from_station.strip().upper() if from_station and from_station.strip() else None
        to_code = to_station.strip().upper() if to_station and to_station.strip() else None
        cat_filter = (
            category.strip()
            if category and category.strip() and category.strip().lower() != "all"
            else None
        )
        win_filter = (
            departure_window.strip().lower()
            if departure_window and departure_window.strip() and departure_window.strip().lower() != "all"
            else None
        )

        # Fast path when no route-halt, time-window, duration, or text-rank filter is active
        if not q_clean and not from_code and not to_code and not win_filter and max_duration_minutes is None:
            mongo_filter: Dict[str, Any] = {}
            if cat_filter:
                mongo_filter["train_type"] = {"$regex": re.escape(cat_filter), "$options": "i"}
            if not include_historical:
                mongo_filter["is_historical_archival"] = {"$ne": True}
            if overridden_train_numbers:
                mongo_filter["train_number"] = {"$nin": list(overridden_train_numbers)}

            total_matching = await self.db.trains.count_documents(mongo_filter)
            categories_raw = await self.db.trains.distinct("train_type")
            categories = sorted(str(c) for c in categories_raw if c)
            if total_matching == 0:
                return [], 0, categories, {}

            skip = max(0, (page - 1) * limit)
            cursor = (
                self.db.trains.find(mongo_filter)
                .sort([("source_priority", -1), ("train_number", 1)])
                .skip(skip)
                .limit(limit)
            )
            page_trains = [self._clean_train_doc(doc) async for doc in cursor]
            routes_map = await self.get_routes_map([t.train_number for t in page_trains])
            return page_trains, total_matching, categories, routes_map

        categories_raw = await self.db.trains.distinct("train_type")
        categories = sorted(str(c) for c in categories_raw if c)

        # Resolve train-level filters (q / category) first so train_routes scans minimal documents
        tier_buckets: Dict[int, List[str]] = {0: [], 1: [], 2: [], 3: [], 4: []}
        matched_tn_list: Optional[List[str]] = None

        if q_clean or cat_filter:
            train_clauses: List[Dict[str, Any]] = []
            if q_clean:
                q_filter, q_norm, candidates, prefix_patterns, _ = await self._build_search_query_spec(q_clean)
                train_clauses.append(q_filter)
            else:
                q_norm, candidates, prefix_patterns = "", [], []

            if cat_filter:
                train_clauses.append({"train_type": {"$regex": re.escape(cat_filter), "$options": "i"}})
            if not include_historical:
                train_clauses.append({"is_historical_archival": {"$ne": True}})
            if overridden_train_numbers:
                train_clauses.append({"train_number": {"$nin": list(overridden_train_numbers)}})

            pre_match = train_clauses[0] if len(train_clauses) == 1 else {"$and": train_clauses}
            if q_clean:
                pre_pipeline: List[Dict[str, Any]] = [
                    {"$match": pre_match},
                    {
                        "$project": {
                            "_id": 0,
                            "train_number": 1,
                            "_match_tier": self._match_tier_expr(q_norm, candidates, prefix_patterns),
                        }
                    },
                ]
                matched_tn_list = []
                async for doc in self.db.trains.aggregate(pre_pipeline):
                    tn = doc["train_number"]
                    matched_tn_list.append(tn)
                    tier = int(doc.get("_match_tier", 5))
                    if tier in tier_buckets:
                        tier_buckets[tier].append(tn)
            else:
                cursor = self.db.trains.find(pre_match, {"_id": 0, "train_number": 1})
                matched_tn_list = [doc["train_number"] async for doc in cursor if doc.get("train_number")]

            if not matched_tn_list:
                return [], 0, categories, {}

        # Route-level MongoDB aggregation: filters halts, order, departure window, and duration BEFORE skip/limit
        route_match: Dict[str, Any] = {"halts.0": {"$exists": True}}
        if matched_tn_list is not None:
            route_match["train_number"] = {"$in": matched_tn_list}
        elif overridden_train_numbers:
            route_match["train_number"] = {"$nin": list(overridden_train_numbers)}
        if not include_historical:
            route_match["is_historical_archival"] = {"$ne": True}
        if from_code and to_code:
            route_match["halts.station_code"] = {"$all": [from_code, to_code]}
        elif from_code or to_code:
            route_match["halts.station_code"] = from_code or to_code

        pipeline: List[Dict[str, Any]] = [{"$match": route_match}]

        if from_code or to_code:
            idx_fields: Dict[str, Any] = {
                "_halt_codes": {"$map": {"input": "$halts", "as": "h", "in": {"$toUpper": "$$h.station_code"}}},
            }
            pipeline.append({"$addFields": idx_fields})
            pipeline.append(
                {
                    "$addFields": {
                        "_b_idx": {"$indexOfArray": ["$_halt_codes", from_code]} if from_code else 0,
                        "_d_idx": (
                            {"$indexOfArray": ["$_halt_codes", to_code]}
                            if to_code
                            else {"$subtract": [{"$size": "$_halt_codes"}, 1]}
                        ),
                    }
                }
            )
            expr_checks: List[Dict[str, Any]] = []
            if from_code:
                expr_checks.append({"$gte": ["$_b_idx", 0]})
            if to_code:
                expr_checks.append({"$gte": ["$_d_idx", 0]})
            if from_code and to_code:
                expr_checks.append({"$lt": ["$_b_idx", "$_d_idx"]})
            pipeline.append({"$match": {"$expr": expr_checks[0] if len(expr_checks) == 1 else {"$and": expr_checks}}})
            pipeline.append(
                {
                    "$addFields": {
                        "_board": {"$arrayElemAt": ["$halts", "$_b_idx"]},
                        "_dest": {"$arrayElemAt": ["$halts", "$_d_idx"]},
                        "_neg_priority": {"$multiply": [-1, {"$ifNull": ["$source_priority", 0]}]},
                    }
                }
            )
        else:
            pipeline.append(
                {
                    "$addFields": {
                        "_board": {"$arrayElemAt": ["$halts", 0]},
                        "_dest": {"$arrayElemAt": ["$halts", -1]},
                        "_neg_priority": {"$multiply": [-1, {"$ifNull": ["$source_priority", 0]}]},
                    }
                }
            )

        # Project away large halts arrays immediately before time parsing, sorting, and faceting
        pipeline.append(
            {
                "$project": {
                    "_id": 0,
                    "train_number": 1,
                    "_neg_priority": 1,
                    "_board": 1,
                    "_dest": 1,
                }
            }
        )

        if win_filter or max_duration_minutes is not None:
            pipeline.append(
                {
                    "$addFields": {
                        "_dep_mins": _hhmm_to_minutes_expr(
                            {"$ifNull": ["$_board.scheduled_departure", "$_board.scheduled_arrival"]}
                        ),
                        "_arr_mins": _hhmm_to_minutes_expr(
                            {"$ifNull": ["$_dest.scheduled_arrival", "$_dest.scheduled_departure"]}
                        ),
                    }
                }
            )
            if max_duration_minutes is not None:
                pipeline.append(
                    {
                        "$addFields": {
                            "_day_diff": {
                                "$max": [
                                    0,
                                    {
                                        "$subtract": [
                                            {"$ifNull": ["$_dest.day_count", 1]},
                                            {"$ifNull": ["$_board.day_count", 1]},
                                        ]
                                    },
                                ]
                            }
                        }
                    }
                )
                pipeline.append(
                    {
                        "$addFields": {
                            "_raw_diff": {
                                "$add": [
                                    {"$multiply": ["$_day_diff", 1440]},
                                    {"$subtract": ["$_arr_mins", "$_dep_mins"]},
                                ]
                            }
                        }
                    }
                )
                pipeline.append(
                    {
                        "$addFields": {
                            "_duration_mins": {
                                "$cond": [
                                    {"$and": [{"$ne": ["$_dep_mins", None]}, {"$ne": ["$_arr_mins", None]}]},
                                    {
                                        "$cond": [
                                            {"$lt": ["$_raw_diff", 0]},
                                            {"$add": ["$_raw_diff", 1440]},
                                            "$_raw_diff",
                                        ]
                                    },
                                    None,
                                ]
                            }
                        }
                    }
                )

            post_matches: List[Dict[str, Any]] = []
            if win_filter == "morning":
                post_matches.append({"_dep_mins": {"$gte": 300, "$lt": 720}})
            elif win_filter == "afternoon":
                post_matches.append({"_dep_mins": {"$gte": 720, "$lt": 1020}})
            elif win_filter == "evening":
                post_matches.append({"_dep_mins": {"$gte": 1020, "$lt": 1260}})
            elif win_filter == "night":
                post_matches.append(
                    {
                        "$or": [
                            {"_dep_mins": {"$gte": 1260}},
                            {"_dep_mins": {"$gte": 0, "$lt": 300}},
                        ]
                    }
                )

            if max_duration_minutes is not None:
                post_matches.append({"_duration_mins": {"$ne": None, "$lte": max_duration_minutes}})

            if post_matches:
                pipeline.append({"$match": post_matches[0] if len(post_matches) == 1 else {"$and": post_matches}})

        sort_spec: Dict[str, int] = {"_neg_priority": 1, "train_number": 1}
        if q_clean:
            tier_branches = [
                {"case": {"$in": ["$train_number", tns]}, "then": tier}
                for tier, tns in sorted(tier_buckets.items())
                if tns
            ]
            pipeline.append(
                {
                    "$addFields": {
                        "_match_tier": {"$switch": {"branches": tier_branches, "default": 5}}
                        if tier_branches
                        else 5
                    }
                }
            )
            sort_spec = {"_match_tier": 1, "_neg_priority": 1, "train_number": 1}

        skip = max(0, (page - 1) * limit)
        pipeline.extend(
            [
                {"$sort": sort_spec},
                {
                    "$facet": {
                        "metadata": [{"$count": "total_matching"}],
                        "items": [
                            {"$skip": skip},
                            {"$limit": limit},
                            {"$project": {"_id": 0, "train_number": 1}},
                        ],
                    }
                },
            ]
        )

        agg_res = await self.db.train_routes.aggregate(pipeline).to_list(1)
        bucket = agg_res[0] if agg_res else {}
        meta = bucket.get("metadata") or []
        total_matching = int(meta[0]["total_matching"]) if meta else 0
        page_tns = [doc["train_number"] for doc in (bucket.get("items") or []) if doc.get("train_number")]

        if not page_tns:
            return [], total_matching, categories, {}

        # Fetch only the paginated slice (<= limit) of Train & TrainRoute documents
        trains_cursor = self.db.trains.find({"train_number": {"$in": page_tns}})
        trains_by_num: Dict[str, Train] = {}
        async for doc in trains_cursor:
            t = self._clean_train_doc(doc)
            trains_by_num[t.train_number] = t
        ordered_trains = [trains_by_num[tn] for tn in page_tns if tn in trains_by_num]
        routes_map = await self.get_routes_map(page_tns)
        return ordered_trains, total_matching, categories, routes_map

    async def get_routes_map(self, train_numbers: List[str]) -> Dict[str, TrainRoute]:
        if self.db is None or not train_numbers:
            return {}
        cursor = self.db.train_routes.find({"train_number": {"$in": train_numbers}})
        routes: Dict[str, TrainRoute] = {}
        async for doc in cursor:
            rt = self._clean_route_doc(doc)
            routes[rt.train_number] = rt
        return routes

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
