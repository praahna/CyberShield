"""Centralized Indian Standard Time (Asia/Kolkata, UTC+05:30) formatting helpers.

All database timestamps remain stored in UTC. Convert to IST strictly for
display, exports (PDF/CSV), chart grouping, and IST day-boundary filtering.
Uses fixed UTC+05:30 offset because India does not observe Daylight Saving Time
and Windows Python installs may lack system `tzdata`.
"""

from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_ist(dt: datetime) -> datetime:
    """Convert a UTC (or naive-as-UTC) datetime to IST (UTC+05:30)."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)


def format_ist_date(dt: datetime) -> str:
    """Format as DD/MM/YYYY in IST (e.g., 19/12/2026)."""
    return to_ist(dt).strftime("%d/%m/%Y")


def format_ist_datetime(dt: datetime) -> str:
    """Format as DD/MM/YYYY, hh:mm AM/PM IST (e.g., 19/12/2026, 10:32 PM IST)."""
    local = to_ist(dt)
    hour_12 = local.strftime("%I").lstrip("0") or "12"
    return f"{local.strftime('%d/%m/%Y')}, {hour_12}:{local.strftime('%M')} {local.strftime('%p')} IST"


def ist_day_sort_key(dt: datetime) -> str:
    """Return YYYY-MM-DD in IST strictly for chronological sorting/grouping."""
    return to_ist(dt).strftime("%Y-%m-%d")


def ist_range_cutoff_utc(range_key: str, now_utc: datetime | None = None) -> datetime | None:
    """Compute UTC cutoff corresponding to exact IST (UTC+05:30) day boundaries.

    - 'today': 00:00:00 IST today -> UTC
    - '7d':    00:00:00 IST 6 days ago (7 inclusive IST calendar days) -> UTC
    - '30d':   00:00:00 IST 29 days ago (30 inclusive IST calendar days) -> UTC
    - 'all':   None
    """
    ref_ist = to_ist(now_utc or utc_now())
    ist_start_today = ref_ist.replace(hour=0, minute=0, second=0, microsecond=0)
    if range_key == "today":
        return ist_start_today.astimezone(timezone.utc)
    if range_key == "7d":
        return (ist_start_today - timedelta(days=6)).astimezone(timezone.utc)
    if range_key == "30d":
        return (ist_start_today - timedelta(days=29)).astimezone(timezone.utc)
    return None
