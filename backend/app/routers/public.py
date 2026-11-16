from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.redis_client import cache_get_json, cache_set_json
from app.db.session import get_db
from app.models import Business, Service, User
from app.services.scheduling import free_slots

router = APIRouter(prefix="/public", tags=["public"])


def _business_or_404(db: Session, slug: str) -> Business:
    business = db.scalar(select(Business).where(Business.slug == slug))
    if business is None:
        raise HTTPException(404, "Business not found")
    return business


@router.get("/{slug}")
def business_page(slug: str, db: Session = Depends(get_db)):
    business = _business_or_404(db, slug)
    services = db.scalars(
        select(Service).where(Service.business_id == business.id, Service.is_active.is_(True))
    ).all()
    staff = db.scalars(
        select(User).where(
            User.business_id == business.id,
            User.role.in_(("owner", "staff")),
            User.is_active.is_(True),
        )
    ).all()
    return {
        "name": business.name,
        "slug": business.slug,
        "timezone": business.timezone,
        "services": [
            {
                "id": s.id,
                "name": s.name,
                "duration_minutes": s.duration_minutes,
                "price_cents": s.price_cents,
            }
            for s in services
        ],
        "staff": [{"id": u.id, "full_name": u.full_name} for u in staff],
    }


@router.get("/{slug}/availability")
def availability(
    slug: str,
    service_id: int,
    staff_id: int,
    day: date_type = Query(alias="date"),
    db: Session = Depends(get_db),
):
    business = _business_or_404(db, slug)
    service = db.get(Service, service_id)
    if service is None or service.business_id != business.id or not service.is_active:
        raise HTTPException(404, "Service not found")
    staff = db.get(User, staff_id)
    if staff is None or staff.business_id != business.id or staff.role not in ("owner", "staff"):
        raise HTTPException(404, "Staff member not found")

    key = f"avail:{business.id}:{staff_id}:{service_id}:{day}"
    cached = cache_get_json(key)
    if cached is not None:
        return cached
    slots = free_slots(db, business, service, staff_id, day)
    result = {
        "date": str(day),
        "timezone": business.timezone,
        "slots": [s.isoformat() for s in slots],
    }
    cache_set_json(key, result, ttl=30)
    return result
