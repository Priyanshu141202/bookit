import logging
from datetime import datetime

from app.core.config import settings
from app.core.redis_client import cache_delete_pattern, publish_event

logger = logging.getLogger("bookit.events")


def notify_slot_change(business_slug: str, business_id: int, staff_id: int, start_at: datetime) -> None:
    cache_delete_pattern(f"avail:{business_id}:{staff_id}:*")
    publish_event(
        f"slots:{business_slug}",
        {"type": "slots_changed", "staff_id": staff_id, "start_at": start_at.isoformat()},
    )


def queue_confirmation_email(booking_id: int) -> None:
    if not settings.queue_tasks:
        return
    try:
        from app.worker import send_booking_confirmation

        send_booking_confirmation.delay(booking_id)
    except Exception:  # broker down must never break a payment
        logger.exception("could not queue confirmation email for booking %s", booking_id)
