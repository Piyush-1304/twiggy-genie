from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def _parse_hhmm(value: str) -> time:
    parts = value.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid HH:MM time value: {value!r}")
    hour = int(parts[0])
    minute = int(parts[1])
    if hour == 24 and minute == 0:
        return time(23, 59, 59)
    return time(hour, minute)


def is_within_open_hours(
    open_hours: str,
    *,
    now: datetime | None = None,
    tz_name: str | None = None,
) -> bool:
    """Evaluate whether `now` falls within an `HH:MM-HH:MM` window (supports overnight spans)."""
    if not open_hours or "-" not in open_hours:
        return True
    try:
        start_str, end_str = open_hours.strip().split("-", 1)
        start_t = _parse_hhmm(start_str)
        end_t = _parse_hhmm(end_str)
    except ValueError:
        return False

    settings = get_settings()
    tz = ZoneInfo(tz_name or settings.business_timezone)
    current = (now or datetime.now(timezone.utc)).astimezone(tz).time()

    if start_t == end_t:
        return True
    if start_t < end_t:
        return start_t <= current <= end_t
    # Overnight span, e.g. 18:00-02:00
    return current >= start_t or current <= end_t


def evaluate_restaurant_availability(
    *,
    is_open: bool,
    open_hours: str,
    now: datetime | None = None,
    enforce_open_hours: bool | None = None,
) -> tuple[bool, bool, str | None]:
    """Return (accepting_orders, within_open_hours, reason_if_closed)."""
    within_hours = is_within_open_hours(open_hours, now=now)
    if not is_open:
        return False, within_hours, "Restaurant is currently marked closed and cannot accept orders."

    settings = get_settings()
    should_enforce = settings.enforce_open_hours if enforce_open_hours is None else enforce_open_hours
    if should_enforce and not within_hours:
        return (
            False,
            False,
            f"Restaurant is outside its operating hours ({open_hours} {settings.business_timezone}).",
        )
    return True, within_hours, None
