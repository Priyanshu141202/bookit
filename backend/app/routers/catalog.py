from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models import Service, User, WorkingHours
from app.schemas.catalog import (
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
    StaffCreate,
    StaffOut,
    WorkingHoursItem,
)

router = APIRouter(tags=["catalog"])


# ---------- services ----------
@router.get("/services", response_model=list[ServiceOut])
def list_services(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Service).where(Service.business_id == user.business_id).order_by(Service.id)
    return db.scalars(stmt).all()


@router.post("/services", response_model=ServiceOut, status_code=201)
def create_service(
    body: ServiceCreate,
    user: User = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    service = Service(business_id=user.business_id, **body.model_dump())
    db.add(service)
    db.commit()
    return service


@router.patch("/services/{service_id}", response_model=ServiceOut)
def update_service(
    service_id: int,
    body: ServiceUpdate,
    user: User = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    service = db.get(Service, service_id)
    if service is None or service.business_id != user.business_id:
        raise HTTPException(404, "Service not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(service, field, value)
    db.commit()
    return service


@router.delete("/services/{service_id}", status_code=204)
def deactivate_service(
    service_id: int,
    user: User = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    service = db.get(Service, service_id)
    if service is None or service.business_id != user.business_id:
        raise HTTPException(404, "Service not found")
    service.is_active = False
    db.commit()


# ---------- staff ----------
@router.get("/staff", response_model=list[StaffOut])
def list_staff(user: User = Depends(require_roles("owner")), db: Session = Depends(get_db)):
    stmt = (
        select(User)
        .where(User.business_id == user.business_id, User.role.in_(("owner", "staff")))
        .order_by(User.id)
    )
    return db.scalars(stmt).all()


@router.post("/staff", response_model=StaffOut, status_code=201)
def create_staff(
    body: StaffCreate,
    user: User = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    staff = User(
        business_id=user.business_id,
        email=email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role="staff",
    )
    db.add(staff)
    db.commit()
    return staff


def _own_provider(db: Session, owner: User, staff_id: int) -> User:
    staff = db.get(User, staff_id)
    if staff is None or staff.business_id != owner.business_id or staff.role not in ("owner", "staff"):
        raise HTTPException(404, "Staff member not found")
    return staff


@router.get("/staff/{staff_id}/working-hours", response_model=list[WorkingHoursItem])
def get_working_hours(
    staff_id: int, user: User = Depends(require_roles("owner")), db: Session = Depends(get_db)
):
    _own_provider(db, user, staff_id)
    stmt = (
        select(WorkingHours)
        .where(WorkingHours.staff_id == staff_id)
        .order_by(WorkingHours.weekday, WorkingHours.start_time)
    )
    return [
        WorkingHoursItem(weekday=w.weekday, start_time=w.start_time, end_time=w.end_time)
        for w in db.scalars(stmt)
    ]


@router.put("/staff/{staff_id}/working-hours", response_model=list[WorkingHoursItem])
def replace_working_hours(
    staff_id: int,
    items: list[WorkingHoursItem],
    user: User = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    _own_provider(db, user, staff_id)
    db.query(WorkingHours).filter(WorkingHours.staff_id == staff_id).delete()
    for item in items:
        db.add(
            WorkingHours(
                business_id=user.business_id,
                staff_id=staff_id,
                weekday=item.weekday,
                start_time=item.start_time,
                end_time=item.end_time,
            )
        )
    db.commit()
    return items
