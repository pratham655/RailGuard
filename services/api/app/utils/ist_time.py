"""Indian Standard Time (UTC+05:30) date/time helpers independent of host tzdata."""

from datetime import datetime, timedelta, timezone
from typing import Optional

IST_TIMEZONE = timezone(timedelta(hours=5, minutes=30))


def current_ist_datetime(now_utc: Optional[datetime] = None) -> datetime:
    """Return current datetime in Indian Standard Time (fixed UTC+05:30)."""
    base = now_utc if now_utc is not None else datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    return base.astimezone(IST_TIMEZONE)


def current_ist_date_str(now_utc: Optional[datetime] = None) -> str:
    """Return YYYY-MM-DD date string in IST without relying on external tzdata."""
    return current_ist_datetime(now_utc).strftime("%Y-%m-%d")
