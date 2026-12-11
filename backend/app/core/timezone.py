"""UTC storage and Asia/Kolkata local display timezone utilities."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def get_kolkata_tz():
    """Return Asia/Kolkata timezone with fixed-offset fallback."""
    try:
        return ZoneInfo("Asia/Kolkata")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=5, minutes=30))


ASIA_KOLKATA = get_kolkata_tz()


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive or aware datetimes to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_ist(dt: datetime | None) -> str | None:
    """Format a UTC datetime in Asia/Kolkata (IST) for UI/report display."""
    utc_dt = ensure_utc(dt)
    if utc_dt is None:
        return None
    return utc_dt.astimezone(ASIA_KOLKATA).strftime("%Y-%m-%d %H:%M:%S IST")
