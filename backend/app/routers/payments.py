import hashlib
import hmac
import json
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import require_roles
from app.db.session import get_db
from app.models import Booking, Business, Payment, Service, User, WebhookEvent
from app.schemas.booking import CheckoutOut
from app.services.booking import confirm_paid_booking
from app.services.events import notify_slot_change, queue_confirmation_email

router = APIRouter(prefix="/payments", tags=["payments"])


def sign(raw_body: bytes) -> str:
    return hmac.new(settings.webhook_secret.encode(), raw_body, hashlib.sha256).hexdigest()


@router.post("/checkout/{booking_id}", response_model=CheckoutOut)
def create_checkout(
    booking_id: int,
    user: User = Depends(require_roles("customer")),
    db: Session = Depends(get_db),
):
    """Starts a payment for a held booking. Swap the body of this function for
    Stripe Checkout / Razorpay Orders in a real deployment."""
    booking = db.get(Booking, booking_id)
    if booking is None or booking.customer_id != user.id:
        raise HTTPException(404, "Booking not found")
    if booking.status != "pending":
        raise HTTPException(409, f"This booking is {booking.status}")
    existing = db.scalar(
        select(Payment).where(Payment.booking_id == booking.id, Payment.status == "pending")
    )
    if existing:
        payment = existing
    else:
        service = db.get(Service, booking.service_id)
        amount = max(1, service.price_cents * settings.deposit_percent // 100)
        payment = Payment(
            business_id=booking.business_id,
            booking_id=booking.id,
            provider="mock",
            provider_ref=f"pay_{uuid.uuid4().hex[:20]}",
            amount_cents=amount,
        )
        db.add(payment)
        db.commit()
    return CheckoutOut(
        payment_id=payment.id,
        provider=payment.provider,
        provider_ref=payment.provider_ref,
        amount_cents=payment.amount_cents,
        status=payment.status,
    )


def process_payment_event(db: Session, event: dict) -> dict:
    """Idempotent: the same event id is only ever processed once."""
    db.add(WebhookEvent(id=event["id"]))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate"}

    if event.get("type") != "payment.succeeded":
        db.commit()
        return {"status": "ignored"}

    payment = db.scalar(
        select(Payment).where(Payment.provider_ref == event.get("provider_ref")).with_for_update()
    )
    if payment is None:
        db.commit()
        return {"status": "unknown_payment"}

    outcome = confirm_paid_booking(db, payment.booking_id)
    payment.status = "late_needs_refund" if outcome == "late_payment" else "succeeded"
    booking = db.get(Booking, payment.booking_id)
    business = db.get(Business, payment.business_id)
    db.commit()

    if outcome == "confirmed":
        notify_slot_change(business.slug, business.id, booking.staff_id, booking.start_at)
        queue_confirmation_email(booking.id)
    return {"status": outcome}


@router.post("/webhook")
async def webhook(
    request: Request,
    x_signature: str = Header(default=""),
    db: Session = Depends(get_db),
):
    raw = await request.body()
    if not hmac.compare_digest(sign(raw), x_signature):
        raise HTTPException(401, "Invalid signature")
    try:
        event = json.loads(raw)
        event["id"]
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Malformed event")
    return await run_in_threadpool(process_payment_event, db, event)


@router.post("/dev/simulate/{provider_ref}")
def simulate_payment(
    provider_ref: str,
    user: User = Depends(require_roles("customer")),
    db: Session = Depends(get_db),
):
    """Development only: behaves like the provider calling our webhook after a successful payment."""
    if settings.env != "dev":
        raise HTTPException(404, "Not found")
    event = {"id": f"evt_{uuid.uuid4().hex}", "type": "payment.succeeded", "provider_ref": provider_ref}
    return process_payment_event(db, event)
