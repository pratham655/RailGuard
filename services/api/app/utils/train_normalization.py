"""Shared train-number normalization, lookup candidate expansion, alias expansion, and search ranking utilities."""

import re
from typing import Any, Dict, List, Optional, Tuple

# Authentic Indian Railways timetable abbreviations used in OGD archival CSV names (query-time expansion only).
OGD_SEARCH_ALIAS_REGEXES: Dict[str, List[str]] = {
    "EXPRESS": [r"\bEXP\b", r"\bEXPRES\b"],
    "EXP": [r"\bEXPRESS\b", r"\bEXPRES\b"],
    "EXPRES": [r"\bEXPRESS\b", r"\bEXP\b"],
    "RAJDHANI": [r"\bRAJ\b", r"\bRJDHNI\b"],
    "RAJ": [r"\bRAJDHANI\b", r"\bRJDHNI\b"],
    "RJDHNI": [r"\bRAJDHANI\b", r"\bRAJ\b"],
    "SHATABDI": [r"\bSHTBDI\b"],
    "SHTBDI": [r"\bSHATABDI\b"],
    "GARIB RATH": [r"\bGARIB\b", r"\bGR\b", r"\bGARIBRATH\b"],
    "DURONTO": [r"\bDRNT\b"],
    "PASSENGER": [r"\bPASS\b", r"\bPAS\b"],
    "PASS": [r"\bPASSENGER\b", r"\bPAS\b"],
    "SUPERFAST": [r"\bSF\b", r"\bSUP\b"],
    "SF": [r"\bSUPERFAST\b", r"\bSUP\b"],
    "SPECIAL": [r"\bSPL\b"],
    "SPL": [r"\bSPECIAL\b"],
}


def expand_name_search_patterns(query: str) -> List[str]:
    """Return escaped query pattern plus word-bounded OGD abbreviation regexes."""
    q = (query or "").strip()
    if not q:
        return []
    patterns = [re.escape(q)]
    alias_pats = OGD_SEARCH_ALIAS_REGEXES.get(q.upper(), [])
    for pat in alias_pats:
        if pat not in patterns:
            patterns.append(pat)
    return patterns


def matches_name_or_alias_text(text: str, query: str) -> bool:
    """Case-insensitive substring or OGD-abbreviation match against train name/type."""
    if not text or not query:
        return False
    for pat in expand_name_search_patterns(query):
        if re.search(pat, text, flags=re.IGNORECASE):
            return True
    return False


def normalize_train_number(raw: Any) -> Optional[str]:
    """Return canonical 5-digit train-number string preserving leading zeros.

    - Numeric strings up to 5 digits are left-padded with zeros (e.g. '2951' -> '02951').
    - Numeric strings > 5 digits that only carry redundant leading zeros (e.g. '012951')
      collapse to 5 digits ('12951').
    - Malformed/non-numeric tokens (e.g. 'K', '123456') return None.
    """
    if raw is None:
        return None
    s = str(raw).strip()
    if not s or not s.isdigit():
        return None
    if len(s) <= 5:
        return s.zfill(5)
    stripped = s.lstrip("0")
    if stripped and len(stripped) <= 5:
        return stripped.zfill(5)
    return None


def train_number_lookup_candidates(raw: Any) -> List[str]:
    """Generate ordered exact lookup candidates supporting leading-zero variants."""
    if raw is None:
        return []
    s = str(raw).strip()
    if not s:
        return []

    candidates: List[str] = []

    def _add(val: Optional[str]) -> None:
        if val and val not in candidates:
            candidates.append(val)

    _add(normalize_train_number(s))
    _add(s)
    if s.isdigit():
        stripped = s.lstrip("0")
        _add(stripped)
        if stripped and len(stripped) <= 5:
            _add(stripped.zfill(5))

    return candidates


def rank_train_match(train: Any, query: str) -> Tuple[int, int, str]:
    """Sort key placing exact train-number matches above partial numbers, stations, and names.

    Lower tuple ranks first:
    (match_tier, -source_priority, train_number)
    """
    q_raw = (query or "").strip()
    q_upper = q_raw.upper()
    candidates = train_number_lookup_candidates(q_raw)

    tn = str(getattr(train, "train_number", "") or "").strip()
    aliases = [str(a).strip() for a in (getattr(train, "aliases", None) or [])]
    name_upper = str(getattr(train, "train_name", "") or "").upper()
    origin_upper = str(getattr(train, "origin_station_code", "") or "").upper()
    dest_upper = str(getattr(train, "destination_station_code", "") or "").upper()
    priority = int(getattr(train, "source_priority", 0) or 0)

    if tn in candidates or any(a in candidates for a in aliases):
        tier = 0
    elif q_raw.isdigit() and (tn.startswith(q_raw) or any(tn.startswith(c) for c in candidates)):
        tier = 1
    elif q_raw.isdigit() and q_raw in tn:
        tier = 2
    elif origin_upper == q_upper or dest_upper == q_upper:
        tier = 3
    elif name_upper.startswith(q_upper) or f" {q_upper}" in name_upper:
        tier = 4
    else:
        tier = 5

    return (tier, -priority, tn)
