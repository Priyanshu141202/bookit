from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc


def compute_slots(
    *,
    day: date,
    tz: ZoneInfo,
    windows: list[tuple[time, time]],
    duration_minutes: int,
    busy: list[tuple[datetime, datetime]],
    now: datetime,
    step_minutes: int = 15,
) -> list[datetime]:
    """Return free slot start times (UTC) for one staff member on one local day."""
    duration = timedelta(minutes=duration_minutes)
    step = timedelta(minutes=step_minutes)
    slots: list[datetime] = []
    for start_t, end_t in windows:
        cursor = datetime.combine(day, start_t, tzinfo=tz)
        window_end = datetime.combine(day, end_t, tzinfo=tz)
        while cursor + duration <= window_end:
            start_utc = cursor.astimezone(UTC)
            end_utc = start_utc + duration
            overlaps = any(start_utc < b_end and end_utc > b_start for b_start, b_end in busy)
            if start_utc > now and not overlaps:
                slots.append(start_utc)
            cursor += step
    return sorted(set(slots))
