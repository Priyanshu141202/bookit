from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.models import Business, Service, User, WorkingHours
from app.core.security import hash_password

IST = ZoneInfo("Asia/Kolkata")


def next_weekday_local(hour: int, minute: int = 0) -> datetime:
    """A future time at hour:minute in the business timezone, 3 days from now."""
    day = (datetime.now(IST) + timedelta(days=3)).date()
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)


def seed_business(SessionTest, duration=30, price=50000):
    with SessionTest() as db:
        biz = Business(name="Glow Salon", slug="glow-salon", timezone="Asia/Kolkata")
        db.add(biz)
        db.flush()
        owner = User(business_id=biz.id, email="owner@glow.io",
                     hashed_password=hash_password("password123"), full_name="Owner", role="owner")
        customer = User(business_id=biz.id, email="cust@glow.io",
                        hashed_password=hash_password("password123"), full_name="Cust", role="customer")
        service = Service(business_id=biz.id, name="Haircut", duration_minutes=duration, price_cents=price)
        db.add_all([owner, customer, service])
        db.flush()
        for weekday in range(7):
            db.add(WorkingHours(business_id=biz.id, staff_id=owner.id, weekday=weekday,
                                start_time=time(9, 0), end_time=time(17, 0)))
        db.commit()
        return {"business_id": biz.id, "owner_id": owner.id, "customer_id": customer.id,
                "service_id": service.id}


def login(client, email, password="password123") -> dict:
    r = client.post("/api/v1/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
