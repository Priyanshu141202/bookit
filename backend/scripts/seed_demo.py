"""Creates a demo business: python -m scripts.seed_demo  (run from the backend folder)."""
from datetime import time

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Business, Service, User, WorkingHours


def main() -> None:
    with SessionLocal() as db:
        if db.scalar(select(Business).where(Business.slug == "demo-salon")):
            print("demo-salon already exists")
            return
        biz = Business(name="Demo Salon", slug="demo-salon", timezone="Asia/Kolkata")
        db.add(biz)
        db.flush()
        owner = User(business_id=biz.id, email="owner@demo.io", hashed_password=hash_password("password123"),
                     full_name="Demo Owner", role="owner")
        staff = User(business_id=biz.id, email="staff@demo.io", hashed_password=hash_password("password123"),
                     full_name="Demo Stylist", role="staff")
        db.add_all([owner, staff])
        db.add_all([
            Service(business_id=biz.id, name="Haircut", duration_minutes=30, price_cents=50000),
            Service(business_id=biz.id, name="Colour", duration_minutes=90, price_cents=250000),
            Service(business_id=biz.id, name="Beard trim", duration_minutes=15, price_cents=20000),
        ])
        db.flush()
        for person in (owner, staff):
            for weekday in range(0, 6):
                db.add(WorkingHours(business_id=biz.id, staff_id=person.id, weekday=weekday,
                                    start_time=time(10, 0), end_time=time(19, 0)))
        db.commit()
        print("Created demo-salon. Owner login: owner@demo.io / password123")


if __name__ == "__main__":
    main()
