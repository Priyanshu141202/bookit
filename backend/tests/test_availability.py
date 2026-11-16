from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.services.availability import compute_slots

IST = ZoneInfo("Asia/Kolkata")
FAR_PAST = datetime(2000, 1, 1, tzinfo=timezone.utc)


def slots(busy=(), now=FAR_PAST, duration=60):
    return compute_slots(
        day=date(2030, 1, 7), tz=IST, windows=[(time(9), time(12))],
        duration_minutes=duration, busy=list(busy), now=now, step_minutes=60,
    )


def test_all_slots_free():
    assert len(slots()) == 3  # 9, 10, 11


def test_busy_range_blocks_overlapping_slots():
    ten = datetime(2030, 1, 7, 10, 0, tzinfo=IST).astimezone(timezone.utc)
    result = slots(busy=[(ten, ten + timedelta(hours=1))])
    assert len(result) == 2
    assert ten not in result


def test_past_slots_removed():
    now = datetime(2030, 1, 7, 9, 30, tzinfo=IST).astimezone(timezone.utc)
    assert len(slots(now=now)) == 2  # 9:00 is gone


def test_service_longer_than_window_gives_none():
    assert slots(duration=240) == []
