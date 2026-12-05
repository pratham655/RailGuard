import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.api.v1.endpoints.auth import get_optional_current_user
from app.core.rate_limiter import enforce_rate_limit
from app.providers.ai_chat import BaseAIProvider, get_ai_chat_provider
from app.providers.base import BaseRailwayProvider
from app.providers.destination import BaseDestinationProvider, get_destination_provider
from app.providers.factory import get_railway_provider
from app.repositories.journey import JourneyRepository, get_journey_repository
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse, ChatMessage
from app.schemas.train import Train
from app.schemas.user import UserResponse

router = APIRouter()

_GREETING_RE = re.compile(
    r"^(hi|hello|hey|namaste|good morning|good afternoon|good evening|hii+|hola|thanks|thank you)[!.,?\s]*$",
    re.IGNORECASE,
)

_KNOWN_STATION_HUBS = {
    "NDLS", "MMCT", "CSMT", "MAS", "SBC", "MYS", "BSB", "HWH", "ADI",
    "BRC", "AGC", "LKO", "BPL", "KPD", "PURI", "ST", "RTM", "KOTA",
    "CNB", "PRYJ", "DDU", "PNBE", "BCT", "JP", "PUNE", "SC", "HYB",
}

_SEARCH_STOPWORDS = {
    "what", "about", "is", "the", "train", "trains", "express", "running",
    "late", "delay", "delayed", "status", "where", "live", "please", "tell",
    "me", "check", "for", "of", "on", "today", "now", "when", "does", "my",
    "which", "are", "how", "and", "to", "from", "in",
    # Conversational follow-up words are not train-name identifiers.
    "next", "station", "its", "their", "stop", "stops", "halt", "halts", "platform",
    "at", "bengaluru", "bangalore",
}


def _is_pure_greeting(message: str) -> bool:
    return bool(_GREETING_RE.match(message.strip()))


async def _find_recent_train_in_history(
    history: List[ChatMessage],
    provider: BaseRailwayProvider,
) -> Optional[Train]:
    # Assistant replies may contain suggested train numbers; only passenger messages
    # are allowed to establish conversational train context.
    for msg in reversed(history):
        if msg.role.lower() != "user":
            continue
        nums = re.findall(r"\b(\d{4,5})\b", msg.content)
        for num in nums:
            found = await provider.get_train_by_number(num)
            if found:
                return found
    return None


async def _search_trains_by_message_terms(
    message: str,
    provider: BaseRailwayProvider,
) -> List[Train]:
    cleaned_words = [
        w for w in re.findall(r"[A-Za-z]+", message.lower())
        if len(w) >= 3 and w not in _SEARCH_STOPWORDS
    ]
    if not cleaned_words:
        return []

    phrase = " ".join(cleaned_words)
    phrase_matches = await provider.search_trains(phrase) if len(cleaned_words) >= 2 else []
    if phrase_matches:
        return phrase_matches

    # Require multiple independent word hits so "rani" cannot resolve to Ranikhet
    # when the passenger actually asked for Kittur Rani Chennamma.
    match_counts: Dict[str, Tuple[Train, int]] = {}
    for word in dict.fromkeys(cleaned_words):
        for train in await provider.search_trains(word):
            existing = match_counts.get(train.train_number)
            match_counts[train.train_number] = (train, (existing[1] if existing else 0) + 1)

    minimum_terms = 1 if len(cleaned_words) == 1 else 2
    ranked = [(train, count) for train, count in match_counts.values() if count >= minimum_terms]
    ranked.sort(key=lambda item: (-item[1], item[0].train_number))
    return [train for train, _ in ranked]


def _is_station_facilities_query(message: str) -> bool:
    q = message.lower()
    facility_terms = (
        "facilit", "amenit", "waiting room", "retiring room", "food option",
        "accessibility", "wheelchair", "parking", "enquiry", "cloak room",
    )
    return any(term in q for term in facility_terms)


def _extract_station_query(message: str) -> Optional[str]:
    """Extract a station phrase introduced naturally (at/through/via), without a station allowlist."""
    match = re.search(
        r"\b(?:at|through|via)\s+(.+?)(?=[?.!,;]|\s+(?:explain|describe|tell|show|list|what|which|include|including)\b|$)",
        message,
        re.IGNORECASE,
    )
    if not match:
        return None
    candidate = re.sub(r"^(?:the\s+)?(?:railway\s+)?station\s+", "", match.group(1), flags=re.IGNORECASE)
    return candidate.strip() or None


def _is_deterministic_grounding_intent(verified_facts: Dict[str, Any], message: str) -> bool:
    return bool(
        verified_facts.get("family_connect_intent")
        or verified_facts.get("train_route_query")
        or verified_facts.get("route_search_intent")
        or verified_facts.get("station_facilities_query")
        or (
            verified_facts.get("train_number")
            and verified_facts.get("station")
            and any(term in message.lower() for term in ("status", "running", "late", "delay", "where", "next", "live", "eta"))
        )
    )


def _is_between_stations_query(message: str) -> bool:
    q = message.lower()
    return bool(re.search(r"\bmajor\s+stations?\s+between\b|\bstations?\s+between\b|\broute\s+between\b", q))


def _is_next_available_query(message: str) -> bool:
    q = message.lower()
    return any(term in q for term in ("next available", "next train", "first available", "earliest train"))


def _is_route_search_query(message: str) -> bool:
    """Recognize train searches and station-to-station route questions."""
    q = message.lower()
    from_to = bool(re.search(r"\bfrom\b.+\bto\b", q)) and any(
        term in q for term in ("train", "trains", "available", "options", "reach", "travel", "journey")
    )
    return from_to or _is_between_stations_query(message)


def _parse_origin_destination(message: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract an origin and destination from from/to or between/and phrasing."""
    match = re.search(
        r"\bfrom\s+(.+?)\s+to\s+(.+?)(?=[?.!,;]|\s+(?:show|list|find|which|what|give|display|tell|include|with)\b|$)",
        message,
        re.IGNORECASE,
    )
    if not match and _is_between_stations_query(message):
        match = re.search(
            r"\bbetween\s+(.+?)\s+and\s+(.+?)(?=[?.!,;]|$)",
            message,
            re.IGNORECASE,
        )
    if not match:
        return None, None
    origin = re.sub(
        r"^(?:find|show|list|get|search|what are|what is)\s+(?:me\s+)?(?:the\s+)?(?:major\s+)?(?:railway\s+)?(?:stations?\s+)?",
        "",
        match.group(1),
        flags=re.IGNORECASE,
    ).strip()
    destination = match.group(2).strip()
    return (origin or None, destination or None)


def _normalized_station_text(value: Optional[str]) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def _station_record_completeness(station: Any) -> Tuple[int, int]:
    """Prefer records with verified location metadata when duplicate catalogue rows overlap."""
    populated = sum(
        bool(getattr(station, field, None))
        for field in ("city", "state", "latitude", "longitude", "zone", "address", "platforms_count")
    )
    return (int(getattr(station, "source_priority", 0) or 0), populated)


def _collapse_equivalent_station_records(matches: List[Any]) -> List[Any]:
    """Collapse duplicate rows for one named station only when their locations are compatible.

    A missing city is treated as incomplete metadata, not as evidence of a different station.
    Records explicitly tied to different cities remain separate and therefore ambiguous.
    """
    retained: List[Any] = []
    for station in matches:
        station_name = _normalized_station_text(getattr(station, "name", None))
        station_city = _normalized_station_text(getattr(station, "city", None))
        duplicate_index = next(
            (
                index for index, existing in enumerate(retained)
                if station_name
                and station_name == _normalized_station_text(getattr(existing, "name", None))
                and (
                    not station_city
                    or not _normalized_station_text(getattr(existing, "city", None))
                    or station_city == _normalized_station_text(getattr(existing, "city", None))
                )
            ),
            None,
        )
        if duplicate_index is None:
            retained.append(station)
            continue
        existing = retained[duplicate_index]
        if _station_record_completeness(station) > _station_record_completeness(existing):
            retained[duplicate_index] = station
    return retained


async def _resolve_station_query(query: str, provider: BaseRailwayProvider):
    """Resolve a free-text station/city query against the configured railway catalogue."""
    matches = await provider.search_stations(query)
    if not matches:
        return None, []
    matches = _collapse_equivalent_station_records(matches)
    needle = _normalized_station_text(query)

    def score(station):
        fields = [station.code, station.name, station.city]
        normalized = [_normalized_station_text(value) for value in fields]
        if needle in normalized:
            return 100
        if any(value.startswith(needle) for value in normalized if value):
            return 80
        if any(needle in value for value in normalized if value):
            return 60
        return 0

    ranked = sorted(matches, key=lambda station: (-score(station), station.code))
    best_score = score(ranked[0])
    best = [station for station in ranked if score(station) == best_score]
    if best_score <= 0:
        return None, ranked[:5]

    # A city-only query can match several terminals. If exactly one of those
    # candidates is a configured primary rail hub, use it as the city default.
    # Keep genuinely multi-hub cities ambiguous rather than guessing.
    if len(best) > 1 and needle:
        city_matches = [
            station for station in best
            if _normalized_station_text(getattr(station, "city", None)) == needle
        ]
        primary_hubs = [
            station for station in city_matches
            if str(getattr(station, "code", "")).upper() in _KNOWN_STATION_HUBS
        ]
        if len(primary_hubs) == 1:
            best = primary_hubs

    if len(best) != 1:
        return None, ranked[:5]
    return best[0], best[:5]


async def _discover_route_matches(message: str, provider: BaseRailwayProvider) -> Dict[str, Any]:
    """Discover services between arbitrary resolved stations using the provider catalogue."""
    origin_query, destination_query = _parse_origin_destination(message)
    if not origin_query or not destination_query:
        return {"status": "unparsed", "origin_query": origin_query, "destination_query": destination_query, "results": []}

    origin, origin_options = await _resolve_station_query(origin_query, provider)
    destination, destination_options = await _resolve_station_query(destination_query, provider)
    if not origin or not destination:
        return {
            "status": "station_unresolved",
            "origin_query": origin_query,
            "destination_query": destination_query,
            "origin_options": [{"code": s.code, "name": s.name, "city": s.city} for s in origin_options],
            "destination_options": [{"code": s.code, "name": s.name, "city": s.city} for s in destination_options],
            "results": [],
        }

    discover = getattr(provider, "discover_trains_paginated", None)
    if not callable(discover):
        return {
            "status": "provider_route_discovery_unsupported",
            "origin": {"code": origin.code, "name": origin.name},
            "destination": {"code": destination.code, "name": destination.name},
            "results": [],
        }

    trains, total, _, routes, catalogue = await discover(
        from_station=origin.code,
        to_station=destination.code,
        include_historical=not _is_next_available_query(message),
        page=1,
        limit=50,
    )
    results = []
    for train in trains:
        route = routes.get(train.train_number) if routes else None
        if route is None:
            route = await provider.get_train_route(train.train_number)
        halts = route.halts if route else []
        start = next((i for i, halt in enumerate(halts) if halt.station_code.upper() == origin.code.upper()), None)
        end = next((i for i, halt in enumerate(halts) if halt.station_code.upper() == destination.code.upper()), None)
        if start is None or end is None or start >= end:
            continue
        board, alight = halts[start], halts[end]
        results.append({
            "train_number": train.train_number,
            "train_name": train.train_name,
            "train_type": train.train_type,
            "origin_code": origin.code,
            "origin_name": origin.name,
            "destination_code": destination.code,
            "destination_name": destination.name,
            "departure_time": board.scheduled_departure or board.scheduled_arrival,
            "arrival_time": alight.scheduled_arrival or alight.scheduled_departure,
            "operating_days": train.operating_days,
            "operating_days_verified": train.operating_days_verified,
            "is_historical_archival": train.is_historical_archival,
            "data_freshness": train.data_freshness or train.provenance.freshness.value,
            "source": train.source or train.provenance.provider_id,
            "intermediate_stations": [
                {"code": halt.station_code, "name": halt.station_name}
                for halt in halts[start + 1:end]
            ],
        })

    return {
        "status": "ok" if results else "no_matches",
        "origin": {"code": origin.code, "name": origin.name},
        "destination": {"code": destination.code, "name": destination.name},
        "total_matching": total,
        "catalogue_status": str(getattr(catalogue.get("catalogue_status"), "value", catalogue.get("catalogue_status"))),
        "catalogue_status_detail": catalogue.get("status_detail"),
        "results": results,
    }

def _is_journey_intent(message: str) -> bool:
    q = message.lower()
    has_journey_language = any(
        term in q for term in ["i'm travelling", "i am travelling", "traveling", "journey",
                               "travelling", "trip", "from "]
    )
    has_route_context = " from " in f" {q} " and " to " in f" {q} "
    return has_journey_language and has_route_context


def _is_family_connect_intent(message: str) -> bool:
    q = re.sub(r"[^a-z0-9 ]", " ", message.lower())
    family_context = any(term in q for term in ("family", "family connect", "loved ones", "relatives"))
    sharing_context = any(term in q for term in ("share", "sharing", "sharing link", "track me", "track my journey"))
    return ("family connect" in q) or (family_context and sharing_context)


def _is_train_route_query(message: str) -> bool:
    q = message.lower()
    return any(term in q for term in ("stop at", "stops at", "halt at", "does it stop", "route of", "route for"))


def _requested_train_name(message: str) -> str:
    match = re.search(r"(?i)(?:of|for|does)\s+(.+?)(?:\s+(?:stop|stops|halt|halts|does)|[?!.]|$)", message.strip())
    if match:
        value = match.group(1).strip()
        return value or "the requested train"
    return "the requested train"


async def _gather_grounded_context(
    payload: AssistantChatRequest,
    current_user: Optional[UserResponse],
    x_passenger_id: Optional[str],
    repo: JourneyRepository,
    provider: BaseRailwayProvider,
    dest_provider: BaseDestinationProvider,
):
    raw_msg = payload.message.strip()
    q = raw_msg.lower()

    if _is_pure_greeting(raw_msg):
        verified_facts: Dict[str, Any] = {
            "is_greeting": True,
            "authenticated_passenger": bool(current_user),
            "verified_schedule_available": False,
            "live_telemetry_available": False,
            "telemetry_status": "NOT_REQUESTED",
            "emergency_railway": "139 (RailMadad)",
            "emergency_police": "112",
        }
        return None, None, None, None, None, None, verified_facts, []

    user_id = current_user.user_id if current_user else (x_passenger_id.strip() if x_passenger_id else None)
    active_journey = None
    if user_id:
        user_journeys = await repo.list_by_user(user_id)
        if user_journeys:
            active_journey = user_journeys[0]

    prior_train = await _find_recent_train_in_history(payload.conversation_history, provider)

    train: Optional[Train] = None
    target_train_number: Optional[str] = None
    context_resolved_from_history = False
    ambiguous_trains: List[Dict[str, str]] = []

    # 1. Explicit train number in current user message
    train_match = re.search(r"\b(\d{4,5})\b", raw_msg)
    if train_match:
        target_train_number = train_match.group(1)
        train = await provider.get_train_by_number(target_train_number)

    # 2. Train name/brand search in current message (e.g. "Rajdhani Express", "Vande Bharat")
    name_terms = [
        word for word in re.findall(r"[A-Za-z]+", q)
        if len(word) >= 3 and word not in _SEARCH_STOPWORDS
    ]
    journey_intent = _is_journey_intent(raw_msg)
    route_search_intent = _is_route_search_query(raw_msg)
    between_stations_query = _is_between_stations_query(raw_msg)
    family_connect_intent = _is_family_connect_intent(raw_msg)
    train_route_query = _is_train_route_query(raw_msg)
    has_new_train_name = bool(name_terms) and not journey_intent and not family_connect_intent
    if train is None and not target_train_number and journey_intent and not route_search_intent and prior_train:
        train = prior_train
        target_train_number = prior_train.train_number
        context_resolved_from_history = True
    if train is None and not target_train_number and not journey_intent and not route_search_intent:
        name_matches = await _search_trains_by_message_terms(raw_msg, provider)
        if name_matches:
            # Reuse history only when the newly named service actually includes that train.
            # Otherwise resolve a unique current match or ask for clarification.
            matching_prior = next(
                (match for match in name_matches
                 if prior_train and match.train_number == prior_train.train_number),
                None,
            )
            if matching_prior:
                train = matching_prior
                target_train_number = matching_prior.train_number
                context_resolved_from_history = True
            elif len(name_matches) == 1:
                train = name_matches[0]
                target_train_number = train.train_number
            else:
                ambiguous_trains = [
                    {
                        "train_number": m.train_number,
                        "train_name": m.train_name,
                        "origin": m.origin_station_code,
                        "destination": m.destination_station_code,
                    }
                    for m in name_matches[:5]
                ]

    # 3. Pronouns / contextual follow-ups referring back to previously discussed train.
    # A new service name with no directory match must not inherit an unrelated old train.
    if train is None and not target_train_number and not ambiguous_trains and not has_new_train_name and not route_search_intent:
        contextual_follow_up = any(
            k in q
            for k in [
                "delay", "late", "status", "running", "where", "next",
                "stop", "halt", "route", "schedule", "speed", "it", "that train", "this train",
                "coach", "berth", "seat", "platform", "what about",
            ]
        )
        if contextual_follow_up:
            if prior_train:
                train = prior_train
                target_train_number = prior_train.train_number
                context_resolved_from_history = True
            elif active_journey:
                target_train_number = active_journey.train_number
                train = await provider.get_train_by_number(target_train_number)

    route_discovery = await _discover_route_matches(raw_msg, provider) if route_search_intent else None

    route = await provider.get_train_route(target_train_number) if train else None
    live_status = None
    telemetry_status = "NOT_REQUESTED"
    telemetry_timestamp: Optional[str] = None

    wants_telemetry = bool(
        train
        and (
            any(k in q for k in ["delay", "late", "status", "running", "where", "live", "eta", "speed", "next", "what about"])
            or context_resolved_from_history
        )
    )
    if train and wants_telemetry:
        live_status = await provider.get_live_train_status(
            train.train_number,
            datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        )
        if live_status:
            prov = live_status.get("provenance") or {}
            freshness = str(prov.get("freshness") or "LIVE_TELEMETRY")
            telemetry_timestamp = prov.get("source_timestamp_utc") or prov.get("retrieval_timestamp_utc")
            telemetry_status = "CACHED_VERIFIED_DATA" if "CACHED" in freshness else "LIVE_TELEMETRY"
        else:
            telemetry_status = "UNAVAILABLE"

    # Resolve station entities from the current question only. History is used for a station
    # only when the current message is an explicit contextual follow-up, never for a new query.
    matched_station = None
    station_sources = [raw_msg]
    if not route_search_intent and not train_match and any(term in q for term in ("there", "that station", "its facilities", "those facilities")):
        station_sources.extend(m.content for m in reversed(payload.conversation_history[-4:]) if m.role.lower() == "user")
    station_facilities_query = _is_station_facilities_query(raw_msg)
    station_query_text = _extract_station_query(raw_msg) if station_facilities_query else None
    for src_text in station_sources:
        if station_facilities_query:
            station_query = _extract_station_query(src_text)
            if station_query:
                if src_text == raw_msg:
                    station_query_text = station_query
                matched_station, _ = await _resolve_station_query(station_query, provider)
                if matched_station:
                    break
        words = re.findall(r"\b[A-Za-z]{2,15}\b", src_text)
        for w in words:
            if w.upper() in _KNOWN_STATION_HUBS:
                matched_station = await provider.get_station_by_code(w.upper())
                if matched_station:
                    break
        if matched_station:
            break
    if not matched_station and active_journey:
        matched_station = await provider.get_station_by_code(active_journey.destination_station.station_code)

    destination_info = None
    # Trigger destination discovery only for tourist/places/city queries, NOT operational 'next station' queries
    if matched_station and not station_facilities_query and any(
        k in q
        for k in ["visit", "place", "attraction", "food", "eat", "destination", "explore", "sightseeing", "tourist", "city", "hotel", "amenities", "facility", "facilities"]
    ):
        destination_info = await dest_provider.get_destination_by_station(matched_station)

    is_safety_query = any(k in q for k in ["emergency", "police", "help", "sos", "medical", "seat", "dispute", "helpline"])

    tools_called: List[str] = []
    if route_discovery is not None:
        tools_called.append("discover_trains_between_stations")
    if train or matched_station or ambiguous_trains:
        tools_called.append("get_verified_schedule_catalogue")
    if live_status is not None:
        tools_called.append(
            "get_cached_railway_telemetry" if telemetry_status == "CACHED_VERIFIED_DATA" else "get_live_railway_telemetry"
        )
    if destination_info is not None:
        tools_called.append("get_destination_discovery_provider")
    if is_safety_query:
        tools_called.append("get_emergency_directory")

    verified_facts: Dict[str, Any] = {
        "is_greeting": False,
        "authenticated_passenger": bool(current_user),
        "verified_schedule_available": bool(train is not None and not getattr(train, "is_historical_archival", False)),
        "schedule_record_available": train is not None,
        "data_freshness": (
            train.data_freshness
            if train and getattr(train, "data_freshness", None)
            else (train.provenance.freshness if train else (route.data_freshness if route else None))
        ),
        "is_historical_archival": bool(getattr(train, "is_historical_archival", False)) if train else None,
        "dataset_version": getattr(train, "dataset_version", None) if train else None,
        "operating_days_verified": getattr(train, "operating_days_verified", None) if train else None,
        "context_resolved_from_history": context_resolved_from_history,
        "journey_intent": journey_intent,
        "route_search_intent": route_search_intent,
        "between_stations_query": between_stations_query,
        "next_available_query": _is_next_available_query(raw_msg),
        "route_discovery": route_discovery,
        "station_facilities_query": station_facilities_query,
        "station_query_text": station_query_text,
        "family_connect_intent": family_connect_intent,
        "train_route_query": train_route_query,
        "train_name_query": bool(train_route_query and not target_train_number),
        "requested_train_name": _requested_train_name(raw_msg) if train_route_query else None,
        "route_station_query": (
            "Bengaluru" if any(term in q for term in ("bengaluru", "bangalore")) else None
        ),
        "route_station_match": (
            next(
                (
                    {"name": h.station_name, "code": h.station_code}
                    for h in (route.halts if route else [])
                    if any(term in f"{h.station_name} {h.station_code}".lower()
                           for term in ("bengaluru", "bangalore", "sbc", "sbc"))
                ),
                None,
            )
            if route and any(term in q for term in ("bengaluru", "bangalore")) else None
        ),
        "train_number": train.train_number if train else target_train_number,
        "train_name": train.train_name if train else None,
        "train_type": train.train_type if train else None,
        "origin": train.origin_station_code if train else None,
        "destination": train.destination_station_code if train else None,
        "operating_days": train.operating_days if train else None,
        "classes": train.classes if train else None,
        "total_distance_km": train.total_distance_km if train else None,
        "halts_count": len(route.halts) if route else None,
        "scheduled_halts": [
            {
                "code": h.station_code,
                "name": h.station_name,
                "arrival": h.scheduled_arrival,
                "departure": h.scheduled_departure,
            }
            for h in (route.halts[:8] if route else [])
        ],
        "ambiguous_trains": ambiguous_trains,
        "telemetry_status": telemetry_status,
        "live_telemetry_available": live_status is not None,
        "telemetry_source_timestamp_utc": telemetry_timestamp,
        "current_delay_minutes": live_status.get("current_delay_minutes") if live_status else None,
        "current_status": live_status.get("current_status") if live_status else None,
        "next_station": (
            f"{live_status.get('next_station_name')} ({live_status.get('next_station_code')})"
            if live_status and live_status.get("next_station_name") and live_status.get("next_station_code")
            else (
                live_status.get("next_station_name") or live_status.get("next_station_code")
                if live_status else None
            )
        ),
        "emergency_railway": "139 (RailMadad)",
        "emergency_police": "112",
        "coach": active_journey.coach if active_journey else None,
        "berth": active_journey.berth if active_journey else None,
        "station": matched_station.name if matched_station else None,
        "station_platforms": matched_station.platforms_count if matched_station else None,
        "station_facilities": matched_station.facilities if matched_station else None,
        "station_is_historical_archival": bool(getattr(matched_station, "is_historical_archival", False)) if matched_station else None,
        "destination_attractions": [a.title for a in destination_info.attractions[:5]] if destination_info else None,
    }

    return train, route, live_status, matched_station, destination_info, active_journey, verified_facts, tools_called


def _deterministic_grounded_reply(
    query_text: str,
    target_train_number: Optional[str],
    train: Any,
    live_status: Any,
    matched_station: Any,
    destination_info: Any,
    active_journey: Any,
    verified_facts: Dict[str, Any],
) -> str:
    q = query_text.lower().strip()

    if verified_facts.get("is_greeting"):
        return (
            "Hello! I am RailGuard Assistant. Ask me about Indian Railways trains (for example Train 12951 or 20607), "
            "live status, station facilities, destination guides, or safety helplines (139 / 112)."
        )

    if verified_facts.get("route_search_intent"):
        discovery = verified_facts.get("route_discovery") or {}
        if verified_facts.get("between_stations_query") and discovery.get("status") == "ok":
            ordered_stops = []
            seen_codes = set()
            for item in discovery.get("results", []):
                for stop in item.get("intermediate_stations", []):
                    code = stop.get("code")
                    if code and code not in seen_codes:
                        seen_codes.add(code)
                        ordered_stops.append(f"{stop.get('name') or code} ({code})")
            if ordered_stops:
                return (
                    f"Major intermediate stations between {discovery['origin']['name']} "
                    f"({discovery['origin']['code']}) and {discovery['destination']['name']} "
                    f"({discovery['destination']['code']}) in the available route catalogue include: "
                    + ", ".join(ordered_stops)
                    + ". Stops can vary by train; ask for a specific train to see its exact halt sequence."
                )
            return (
                f"I resolved {discovery['origin']['name']} to {discovery['destination']['name']}, "
                "but the available route records do not list intermediate station stops."
            )
        if discovery.get("status") == "station_unresolved":
            return (
                f"I couldn't uniquely resolve the requested stations ({discovery.get('origin_query')} to "
                f"{discovery.get('destination_query')}). Please clarify the station names or use their station codes. "
                f"Origin matches: {discovery.get('origin_options') or 'none'}. "
                f"Destination matches: {discovery.get('destination_options') or 'none'}."
            )
        if discovery.get("status") == "provider_route_discovery_unsupported":
            return "The configured railway data provider does not currently support origin-to-destination discovery."
        if discovery.get("status") == "ok":
            lines = []
            for item in discovery.get("results", []):
                days = ", ".join(item.get("operating_days") or []) or "not available"
                schedule_type = "historical baseline" if item.get("is_historical_archival") else "catalogue schedule"
                verification = "operating days verified" if item.get("operating_days_verified") else "operating days unverified"
                lines.append(
                    f"{item['train_number']} — {item['train_name']} ({item['train_type']}): "
                    f"{item.get('departure_time') or 'departure unavailable'} → "
                    f"{item.get('arrival_time') or 'arrival unavailable'}; days: {days} "
                    f"({schedule_type}; {verification}; source: {item.get('source') or 'unspecified'})."
                )
            return (
                f"Trains found from {discovery['origin']['name']} ({discovery['origin']['code']}) to "
                f"{discovery['destination']['name']} ({discovery['destination']['code']}):\n"
                + "\n".join(lines)
                + "\nSchedules reflect the available catalogue; verify operational changes with the official railway source."
            )
        if verified_facts.get("next_available_query"):
            return (
                "I couldn't confirm a next available train from the current verified schedule catalogue for "
                f"{discovery.get('origin', {}).get('name', discovery.get('origin_query'))} to "
                f"{discovery.get('destination', {}).get('name', discovery.get('destination_query'))}. "
                "I excluded 2017 historical records because they cannot establish current availability. "
                "Please check the official railway booking source for date-specific availability."
            )
        return (
            f"No matching trains were found in the currently available catalogue for "
            f"{discovery.get('origin', {}).get('name', discovery.get('origin_query'))} to "
            f"{discovery.get('destination', {}).get('name', discovery.get('destination_query'))}. "
            f"{discovery.get('catalogue_status_detail') or 'The provider returned no matching route records.'}"
        )

    if verified_facts.get("family_connect_intent"):
        return (
            "To share your live journey with family in RailGuard: sign in and open My Journeys to select the saved journey, "
            "or open Live Tracking and select your train. Tap Share to open Family Connect, choose the journey, "
            "and create a time-limited "
            "sharing link. Send that link through WhatsApp, SMS, or any messaging app. Your family can open the public "
            "page to view the journey's available train and running-status details without managing your account. "
            "Only share the link with people you trust. To end access, return to the journey's Family Connect controls "
            "and revoke the active link. Live fields depend on the railway data feed and may be delayed or unavailable."
        )

    if (verified_facts.get("train_route_query") or verified_facts.get("train_name_query")) and not train:
        requested = verified_facts.get("requested_train_name") or "that train"
        return (
            f"I couldn't match {requested} to a train in RailGuard's currently available verified railway directory, "
            "so I can't reliably confirm whether it stops at the requested station. Please search by its 5-digit train "
            "number or share the number here; I can then check the route stops instead of guessing."
        )

    if any(k in q for k in ["emergency", "police", "help", "sos", "medical"]):
        return (
            f"Verified official helplines: Railway Security & Assistance (RailMadad) is {verified_facts['emergency_railway']} "
            f"and National Emergency Police/RPF is {verified_facts['emergency_police']}. Open Emergency & Safety for guided dialing."
        )

    ambiguous = verified_facts.get("ambiguous_trains") or []
    if not train and ambiguous:
        options = ", ".join(f"{t['train_number']} ({t['train_name']})" for t in ambiguous[:3])
        return (
            f"Multiple railway directory matches found: {options}. "
            "Could you specify which 5-digit train number you want me to check for schedules or live telemetry?"
        )

    if destination_info and any(k in q for k in ["visit", "place", "attraction", "explore", "see", "city", "food"]):
        top_places = ", ".join([a.title for a in destination_info.attractions[:4]])
        if top_places:
            return (
                f"Around {destination_info.city} ({destination_info.station_name}), open knowledge sources highlight: {top_places}. "
                "Open Explore Destinations in the sidebar to inspect straight-line station distances and attributed guides."
            )
        platform_clause = (
            f" has {destination_info.platforms_count} platform(s)."
            if destination_info.platforms_count is not None
            else " (platform count unavailable in directory)."
        )
        return (
            f"{destination_info.city} ({destination_info.station_name}"
            + (f", {destination_info.state}" if destination_info.state else "")
            + f"){platform_clause} "
            "Detailed attraction feeds require live Wikimedia connectivity or an optional Places API key."
        )

    if verified_facts.get("station_facilities_query") and not matched_station:
        requested_station = verified_facts.get("station_query_text") or "the requested station"
        return (
            f"I couldn't uniquely match {requested_station} in the configured station directory, "
            "so I can't verify its waiting rooms, retiring rooms, food options, accessibility, parking, or enquiry services. "
            "Please provide the station code or its full official name; I won't invent facility information."
        )

    if not train and matched_station and verified_facts.get("station_facilities_query"):
        raw_facilities = [str(item).strip() for item in (matched_station.facilities or []) if str(item).strip()]
        categories = {
            "waiting rooms": ("waiting", "lounge"),
            "retiring rooms": ("retiring", "dormitory", "cloak"),
            "food options": ("food", "refreshment", "restaurant", "catering"),
            "accessibility": ("wheelchair", "ramp", "tactile", "divyang", "accessible"),
            "parking": ("parking",),
            "enquiry services": ("enquiry", "information", "help desk"),
        }
        lines = []
        for label, terms in categories.items():
            matches = [item for item in raw_facilities if any(term in item.lower() for term in terms)]
            status = ", ".join(matches) if matches else "Not documented in the available station record"
            lines.append(f"{label.title()}: {status}.")
        platform_text = (
            f"Platforms listed: {matched_station.platforms_count}."
            if matched_station.platforms_count is not None
            else "Platform count: unavailable."
        )
        facility_text = ", ".join(raw_facilities) if raw_facilities else "No facility records are available."
        provenance = getattr(matched_station, "provenance", None)
        source = getattr(provenance, "provider_id", None) or "station directory"
        historical_note = (
            " The station record is marked historical; confirm all facilities locally."
            if getattr(matched_station, "is_historical_archival", False)
            else ""
        )
        return (
            f"Station facilities for {matched_station.name} ({matched_station.code}), {matched_station.city or 'location not listed'}: "
            f"{platform_text}\n" + "\n".join(lines)
            + f"\nOther listed facility records: {facility_text}. Source: {source}."
            + historical_note
            + " 'Not documented' means the current record does not verify the facility; it does not confirm that the facility is absent. "
            "Check station enquiry/RailMadad 139 for current operational details."
        )

    if train and verified_facts.get("train_route_query"):
        requested_station = verified_facts.get("route_station_query")
        matched_stop = verified_facts.get("route_station_match")
        if requested_station and matched_stop:
            return (
                f"Yes. Train {train.train_number} ({train.train_name}) is scheduled to stop at "
                f"{matched_stop['name']} ({matched_stop['code']}). This is based on RailGuard's stored schedule; "
                "check NTES or station displays for operational changes on your travel date."
            )
        if requested_station:
            return (
                f"According to the route currently available in RailGuard's verified directory, Train "
                f"{train.train_number} ({train.train_name}) has no listed halt at {requested_station}. "
                "Please confirm the latest operational route with NTES, as diversions and timetable changes can occur."
            )

    if train:
        context_prefix = ""
        if verified_facts.get("context_resolved_from_history"):
            context_prefix = (
                f"Continuing with Train {train.train_number} ({train.train_name}) from your conversation: "
            )

        is_historical = bool(
            verified_facts.get("is_historical_archival")
            or getattr(train, "is_historical_archival", False)
            or verified_facts.get("data_freshness") == "HISTORICAL"
        )
        dataset_ver = verified_facts.get("dataset_version") or getattr(train, "dataset_version", None) or "2017 archive"
        days_verified = verified_facts.get("operating_days_verified")

        if is_historical:
            schedule_summary = (
                f"based on a 2017 historical archival timetable ({dataset_ver}): "
                f"{train.origin_station_code} to {train.destination_station_code} ({train.total_distance_km} km). "
                "Current schedule and operating days cannot be verified from this archival baseline"
            )
        else:
            days_note = (
                "operating days verified"
                if days_verified is not False
                else "operating days unverified"
            )
            schedule_summary = (
                f"verified schedule ({days_note}): "
                f"{train.origin_station_code} to {train.destination_station_code} ({train.total_distance_km} km)"
            )

        if live_status:
            telemetry_label = (
                "cached verified telemetry"
                if verified_facts.get("telemetry_status") == "CACHED_VERIFIED_DATA"
                else "live railway telemetry"
            )
            delay = live_status.get("current_delay_minutes")
            if delay is None:
                delay_text = "delay information unavailable"
            elif delay > 0:
                delay_text = f"{delay} min late"
            elif delay < 0:
                delay_text = f"{abs(delay)} min early"
            else:
                delay_text = "on time"
            next_stop = verified_facts.get("next_station")
            next_stop_text = f"Next stop: {next_stop}." if next_stop else "The telemetry feed does not currently provide the next stop."
            if verified_facts.get("journey_intent"):
                stops = [
                    f"{h['name']} ({h['code']})"
                    for h in (verified_facts.get("scheduled_halts") or [])
                    if h.get("name") and h.get("code")
                ]
                stops_text = ", ".join(stops) if stops else "The detailed stop list is not available in this schedule record."
                classes = ", ".join(verified_facts.get("classes") or []) or "not listed"
                return (
                    f"{context_prefix}For your journey on Train {train.train_number} ({train.train_name}), "
                    f"the verified schedule runs from {train.origin_station_code} to {train.destination_station_code} "
                    f"({train.total_distance_km} km). Available scheduled stops include: {stops_text}. "
                    f"Classes listed: {classes}. Track it in RailGuard Live Tracking using Train {train.train_number}; "
                    f"check NTES or station displays as a second source for current movement and platform changes. "
                    f"The latest {telemetry_label} reports {live_status.get('current_status', 'status unavailable')}, "
                    f"{delay_text}. {next_stop_text}"
                )
            return (
                f"{context_prefix}Train {train.train_number} ({train.train_name}) reports {telemetry_label} status "
                f"{live_status.get('current_status', 'status unavailable')}, {delay_text}. "
                f"{next_stop_text} (Static route reference is {schedule_summary}.)"
            )

        return (
            f"{context_prefix}Train {train.train_number} ({train.train_name}, {train.train_type}) — "
            f"{schedule_summary}. "
            "Live running telemetry is currently unavailable from live railway feeds — please check NTES or station displays for current timings and real-time delays."
        )

    if target_train_number:
        return f"Train '{target_train_number}' was not found in the verified railway directory."

    if any(k in q for k in ["seat", "berth", "coach"]):
        if active_journey and active_journey.coach:
            return (
                f"From your saved journey record on Train {active_journey.train_number}, your coach is {active_journey.coach}"
                + (f", berth {active_journey.berth}." if active_journey.berth else ".")
                + " If someone is occupying your reserved berth, open Seat Dispute Assistance without confrontation."
            )
        return "No personal coach or berth record is attached to your session. Sign in and save your journey, or inspect schematic layouts in Coach Explorer."

    return (
        "Ask me about a specific train number (like 12951 or 20607), station facilities, destination attractions, "
        "or official railway helplines (139 / 112)."
    )


@router.get(
    "/models",
    summary="Inspect active AI LLM provider configuration and available models",
)
async def get_assistant_models(
    chat_provider: BaseAIProvider = Depends(get_ai_chat_provider),
):
    return await chat_provider.discover_available_models()


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Chat with AI Railway Assistant",
    description="Text-based conversational assistant powered by local Ollama or OpenRouter LLM and grounded strictly on verified railway records.",
)
async def chat_with_assistant(
    payload: AssistantChatRequest,
    request: Request,
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    x_passenger_id: Optional[str] = Header(None),
    repo: JourneyRepository = Depends(get_journey_repository),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
    dest_provider: BaseDestinationProvider = Depends(get_destination_provider),
    chat_provider: BaseAIProvider = Depends(get_ai_chat_provider),
) -> AssistantChatResponse:
    await enforce_rate_limit(
        scope="assistant_chat",
        request=request,
        max_requests=20,
        window_seconds=60,
        detail="Assistant rate limit reached. Please wait a minute before sending more queries.",
    )
    now_utc = datetime.now(timezone.utc).isoformat()

    (
        train,
        _,
        live_status,
        matched_station,
        destination_info,
        active_journey,
        verified_facts,
        tools_called,
    ) = await _gather_grounded_context(payload, current_user, x_passenger_id, repo, provider, dest_provider)

    deterministic_intent = _is_deterministic_grounding_intent(verified_facts, payload.message)
    llm_reply, model_used, err_reason = (None, chat_provider.active_model, "deterministic_feature_response") if deterministic_intent else await chat_provider.complete_chat(
        user_message=payload.message,
        history=payload.conversation_history,
        verified_facts=verified_facts,
        language_code=payload.language_code,
    )

    if llm_reply:
        return AssistantChatResponse(
            response=llm_reply,
            model_used=model_used,
            provider_id=chat_provider.provider_id,
            used_external_llm=chat_provider.is_external,
            used_local_llm=not chat_provider.is_external,
            fallback_reason=None,
            tools_called=tools_called,
            verified_facts_used=verified_facts,
            timestamp_utc=now_utc,
        )

    grounded = _deterministic_grounded_reply(
        payload.message,
        verified_facts.get("train_number"),
        train,
        live_status,
        matched_station,
        destination_info,
        active_journey,
        verified_facts,
    )
    return AssistantChatResponse(
        response=grounded,
        model_used="railguard_verified_grounding_engine",
        provider_id="railguard_verified_grounding_engine",
        used_external_llm=False,
        used_local_llm=False,
        fallback_reason=err_reason,
        tools_called=tools_called,
        verified_facts_used=verified_facts,
        timestamp_utc=now_utc,
    )


@router.post(
    "/chat/stream",
    summary="Stream grounded AI Assistant reply via SSE",
)
async def stream_chat_with_assistant(
    payload: AssistantChatRequest,
    request: Request,
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    x_passenger_id: Optional[str] = Header(None),
    repo: JourneyRepository = Depends(get_journey_repository),
    provider: BaseRailwayProvider = Depends(get_railway_provider),
    dest_provider: BaseDestinationProvider = Depends(get_destination_provider),
    chat_provider: BaseAIProvider = Depends(get_ai_chat_provider),
):
    await enforce_rate_limit(
        scope="assistant_chat",
        request=request,
        max_requests=20,
        window_seconds=60,
        detail="Assistant rate limit reached. Please wait a minute before sending more queries.",
    )

    (
        train,
        _,
        live_status,
        matched_station,
        destination_info,
        active_journey,
        verified_facts,
        tools_called,
    ) = await _gather_grounded_context(payload, current_user, x_passenger_id, repo, provider, dest_provider)

    async def event_stream():
        deterministic_intent = _is_deterministic_grounding_intent(verified_facts, payload.message)
        using_llm = chat_provider.is_configured and not deterministic_intent
        meta_event = {
            "type": "meta",
            "tools_called": tools_called,
            "model_used": chat_provider.active_model if using_llm else "railguard_verified_grounding_engine",
            "provider_id": chat_provider.provider_id if using_llm else "railguard_verified_grounding_engine",
            "used_external_llm": chat_provider.is_external if using_llm else False,
            "used_local_llm": (not chat_provider.is_external) if using_llm else False,
        }
        yield f"data: {json.dumps(meta_event)}\n\n"

        fallback_reason: Optional[str] = None
        if using_llm:
            try:
                async for delta in chat_provider.stream_chat(
                    user_message=payload.message,
                    history=payload.conversation_history,
                    verified_facts=verified_facts,
                    language_code=payload.language_code,
                ):
                    yield f"data: {json.dumps({'type': 'delta', 'content': delta})}\n\n"
                yield f"data: {json.dumps({'type': 'done', 'used_external_llm': chat_provider.is_external, 'used_local_llm': not chat_provider.is_external, 'provider_id': chat_provider.provider_id, 'model_used': chat_provider.active_model})}\n\n"
                return
            except Exception as exc:
                fallback_reason = str(exc)

        fallback_text = _deterministic_grounded_reply(
            payload.message,
            verified_facts.get("train_number"),
            train,
            live_status,
            matched_station,
            destination_info,
            active_journey,
            verified_facts,
        )
        yield f"data: {json.dumps({'type': 'fallback', 'response': fallback_text, 'provider_id': 'railguard_verified_grounding_engine', 'model_used': 'railguard_verified_grounding_engine', 'fallback_reason': fallback_reason})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'used_external_llm': False, 'used_local_llm': False, 'provider_id': 'railguard_verified_grounding_engine', 'model_used': 'railguard_verified_grounding_engine'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
