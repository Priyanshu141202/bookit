import logging
from datetime import datetime, timedelta, timezone

from celery import Celery
from sqlalchemy import select, update

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Booking, Business
from app.services.email import send_email

logger = logging.getLogger("bookit.worker")

celery_app = Celery("bookit", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    timezone="UTC",
    broker_connection_retry_on_startup=True,
    broker_transport_options={"max_retries": 1, "interval_start": 0, "interval_max": 0.2},
    beat_schedule={
        "expire-holds": {"task": "app.worker.expire_holds", "schedule": 60.0},
        "send-reminders": {"task": "app.worker.send_reminders", "schedule": 300.0},
    },
)


@celery_app.task(name="app.worker.expire_holds")
def expire_holds() -> int:
    with SessionLocal() as db:
        result = db.execute(
            update(Booking)
            .where(Booking.status == "pending", Booking.hold_expires_at < datetime.now(timezone.utc))
            .values(status="expired")
        )
        db.commit()
        logger.info("expired %s stale holds", result.rowcount)
        return result.rowcount


def _describe(db, booking: Booking) -> tuple[str, str]:
    business = db.get(Business, booking.business_id)
    from zoneinfo import ZoneInfo

    local = booking.start_at.astimezone(ZoneInfo(business.timezone))
    return business.name, local.strftime("%A %d %B %Y, %I:%M %p")


@celery_app.task(name="app.worker.send_booking_confirmation")
def send_booking_confirmation(booking_id: int) -> None:
    with SessionLocal() as db:
        booking = db.get(Booking, booking_id)
        if booking is None or booking.status != "confirmed":
            return
        business_name, when = _describe(db, booking)
        send_email(
            booking.customer.email,
            f"Booking confirmed at {business_name}",
            f"Hi {booking.customer.full_name},\n\nYour {booking.service.name} is confirmed for {when}.\n",
        )


@celery_app.task(name="app.worker.send_reminders")
def send_reminders() -> int:
    now = datetime.now(timezone.utc)
    sent = 0
    with SessionLocal() as db:
        due = db.scalars(
            select(Booking).where(
                Booking.status == "confirmed",
                Booking.reminder_sent.is_(False),
                Booking.start_at > now,
                Booking.start_at <= now + timedelta(hours=24),
            )
        ).all()
        for booking in due:
            business_name, when = _describe(db, booking)
            send_email(
                booking.customer.email,
                f"Reminder: {booking.service.name} at {business_name}",
                f"Hi {booking.customer.full_name},\n\nThis is a reminder of your appointment on {when}.\n",
            )
            booking.reminder_sent = True
            sent += 1
        db.commit()
    return sent
