from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.models import Booking, Service, User

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary")
def summary(
    days: int = 30,
    user: User = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=min(max(days, 1), 365))
    base = (Booking.business_id == user.business_id, Booking.start_at >= since)

    by_status = dict(
        db.execute(
            select(Booking.status, func.count()).where(*base).group_by(Booking.status)
        ).all()
    )
    revenue = db.scalar(
        select(func.coalesce(func.sum(Service.price_cents), 0))
        .select_from(Booking)
        .join(Service, Booking.service_id == Service.id)
        .where(*base, Booking.status == "confirmed")
    )
    per_day = db.execute(
        select(func.date(Booking.start_at).label("day"), func.count())
        .where(*base, Booking.status == "confirmed")
        .group_by("day")
        .order_by("day")
    ).all()
    top_services = db.execute(
        select(Service.name, func.count().label("n"))
        .select_from(Booking)
        .join(Service, Booking.service_id == Service.id)
        .where(*base, Booking.status == "confirmed")
        .group_by(Service.name)
        .order_by(func.count().desc())
        .limit(5)
    ).all()
    return {
        "days": days,
        "bookings_by_status": by_status,
        "revenue_cents": int(revenue or 0),
        "confirmed_per_day": [{"day": str(d), "count": c} for d, c in per_day],
        "top_services": [{"name": n, "count": c} for n, c in top_services],
    }
