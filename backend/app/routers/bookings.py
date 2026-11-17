from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import get_current_user, require_roles
from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.models import Booking, Business, Service, User
from app.models.booking import ACTIVE_STATUSES
from app.schemas.booking import BookingCreate, BookingOut, BookingPage
from app.services.booking import SlotUnavailable, book_slot
from app.services.events import notify_slot_change
from app.services.scheduling import is_bookable_start

router = APIRouter(prefix="/bookings", tags=["bookings"])

UTC = timezone.utc


def to_out(b: Booking) -> BookingOut:
    return BookingOut(
        id=b.id,
        service_id=b.service_id,
        service_name=b.service.name,
        staff_id=b.staff_id,
        staff_name=b.staff.full_name,
        customer_id=b.customer_id,
        customer_name=b.customer.full_name,
        start_at=b.start_at,
        end_at=b.end_at,
        status=b.status,
        hold_expires_at=b.hold_expires_at,
        price_cents=b.service.price_cents,
    )


@router.post(
    "",
    response_model=BookingOut,
    status_code=201,
    dependencies=[Depends(rate_limit(20, 60))],
)
def create_booking(
    body: BookingCreate,
    user: User = Depends(require_roles("customer")),
    db: Session = Depends(get_db),
):
    if body.start_at.tzinfo is None:
        raise HTTPException(422, "start_at must include a timezone offset")
    start_at = body.start_at.astimezone(UTC)

    service = db.get(Service, body.service_id)
    if service is None or service.business_id != user.business_id or not service.is_active:
        raise HTTPException(404, "Service not found")
    staff = db.get(User, body.staff_id)
    if (
        staff is None
        or staff.business_id != user.business_id
        or staff.role not in ("owner", "staff")
        or not staff.is_active
    ):
        raise HTTPException(404, "Staff member not found")

    business = db.get(Business, user.business_id)
    if not is_bookable_start(db, business, service, staff.id, start_at):
        raise HTTPException(422, "That time is outside working hours or in the past")

    try:
        booking = book_slot(
            db,
            business_id=user.business_id,
            customer_id=user.id,
            service=service,
            staff=staff,
            start_at=start_at,
        )
    except SlotUnavailable:
        raise HTTPException(409, "Sorry, that slot was just taken. Pick another time.")

    notify_slot_change(business.slug, business.id, staff.id, start_at)
    return to_out(booking)


@router.get("", response_model=BookingPage)
def list_bookings(
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Booking).where(Booking.business_id == user.business_id)
    if user.role == "customer":
        stmt = stmt.where(Booking.customer_id == user.id)
    elif user.role == "staff":
        stmt = stmt.where(Booking.staff_id == user.id)
    if status:
        stmt = stmt.where(Booking.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.options(
            selectinload(Booking.service),
            selectinload(Booking.staff),
            selectinload(Booking.customer),
        )
        .order_by(Booking.start_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return BookingPage(
        items=[to_out(b) for b in rows], total=total or 0, page=page, page_size=page_size
    )


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(
    booking_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    booking = db.get(Booking, booking_id)
    if booking is None or booking.business_id != user.business_id:
        raise HTTPException(404, "Booking not found")
    if user.role == "customer" and booking.customer_id != user.id:
        raise HTTPException(404, "Booking not found")
    if user.role == "staff" and booking.staff_id != user.id:
        raise HTTPException(404, "Booking not found")
    if booking.status not in ACTIVE_STATUSES:
        raise HTTPException(409, f"A {booking.status} booking cannot be cancelled")
    booking.status = "cancelled"
    booking.hold_expires_at = None
    db.commit()
    business = db.get(Business, booking.business_id)
    notify_slot_change(business.slug, business.id, booking.staff_id, booking.start_at)
    return to_out(booking)
