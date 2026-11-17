from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Booking, Service, User

UTC = timezone.utc


class SlotUnavailable(Exception):
    pass


def expire_stale_holds(db: Session, staff_id: int | None = None) -> int:
    stmt = (
        update(Booking)
        .where(Booking.status == "pending", Booking.hold_expires_at < datetime.now(UTC))
        .values(status="expired")
    )
    if staff_id is not None:
        stmt = stmt.where(Booking.staff_id == staff_id)
    return db.execute(stmt).rowcount


def book_slot(
    db: Session,
    *,
    business_id: int,
    customer_id: int,
    service: Service,
    staff: User,
    start_at: datetime,
) -> Booking:
    """Create a pending booking. The database exclusion constraint is the final judge:
    if two requests race for the same slot, exactly one insert succeeds."""
    now = datetime.now(UTC)
    expire_stale_holds(db, staff_id=staff.id)
    booking = Booking(
        business_id=business_id,
        service_id=service.id,
        staff_id=staff.id,
        customer_id=customer_id,
        start_at=start_at,
        end_at=start_at + timedelta(minutes=service.duration_minutes),
        status="pending",
        hold_expires_at=now + timedelta(minutes=settings.booking_hold_minutes),
    )
    db.add(booking)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise SlotUnavailable()
    return booking


def confirm_paid_booking(db: Session, booking_id: int) -> str:
    """Called after a verified payment. Returns confirmed | already_confirmed | late_payment."""
    booking = db.execute(
        select(Booking).where(Booking.id == booking_id).with_for_update()
    ).scalar_one_or_none()
    if booking is None:
        return "late_payment"
    if booking.status == "confirmed":
        return "already_confirmed"
    if booking.status == "pending":
        booking.status = "confirmed"
        booking.hold_expires_at = None
        return "confirmed"
    return "late_payment"  # expired or cancelled before the payment arrived
