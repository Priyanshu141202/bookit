from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Booking, Business, Service, WorkingHours
from app.services.availability import compute_slots

UTC = timezone.utc


def free_slots(
    db: Session,
    business: Business,
    service: Service,
    staff_id: int,
    day: date,
    ignore_busy: bool = False,
) -> list[datetime]:
    tz = ZoneInfo(business.timezone)
    rows = db.execute(
        select(WorkingHours.start_time, WorkingHours.end_time).where(
            WorkingHours.staff_id == staff_id,
            WorkingHours.business_id == business.id,
            WorkingHours.weekday == day.weekday(),
        )
    ).all()
    windows: list[tuple[time, time]] = [(r[0], r[1]) for r in rows]

    day_start = datetime.combine(day, time.min, tzinfo=tz).astimezone(UTC)
    day_end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)
    now = datetime.now(UTC)

    busy: list[tuple[datetime, datetime]] = []
    if not ignore_busy:
        busy = [
            (r[0], r[1])
            for r in db.execute(
                select(Booking.start_at, Booking.end_at).where(
                    Booking.staff_id == staff_id,
                    Booking.start_at < day_end,
                    Booking.end_at > day_start,
                    or_(
                        Booking.status == "confirmed",
                        and_(Booking.status == "pending", Booking.hold_expires_at > now),
                    ),
                )
            ).all()
        ]

    return compute_slots(
        day=day,
        tz=tz,
        windows=windows,
        duration_minutes=service.duration_minutes,
        busy=busy,
        now=now,
        step_minutes=settings.slot_step_minutes,
    )


def is_bookable_start(
    db: Session, business: Business, service: Service, staff_id: int, start_at: datetime
) -> bool:
    tz = ZoneInfo(business.timezone)
    day = start_at.astimezone(tz).date()
    slots = free_slots(db, business, service, staff_id, day, ignore_busy=True)
    return start_at.astimezone(UTC) in slots
