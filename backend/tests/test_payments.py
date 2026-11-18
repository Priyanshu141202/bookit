import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app.models import Booking
from app.routers.payments import sign
from tests.helpers import login, next_weekday_local, seed_business


def _pending_booking_with_payment(client, SessionTest):
    seed = seed_business(SessionTest)
    headers = login(client, "cust@glow.io")
    booking = client.post("/api/v1/bookings", headers=headers, json={
        "service_id": seed["service_id"], "staff_id": seed["owner_id"],
        "start_at": next_weekday_local(10).isoformat()}).json()
    checkout = client.post(f"/api/v1/payments/checkout/{booking['id']}", headers=headers).json()
    return headers, booking, checkout


def _send(client, event, signature=None):
    raw = json.dumps(event).encode()
    return client.post("/api/v1/payments/webhook", content=raw,
                       headers={"X-Signature": signature or sign(raw), "Content-Type": "application/json"})


def test_webhook_rejects_bad_signature(client, SessionTest):
    _, _, checkout = _pending_booking_with_payment(client, SessionTest)
    r = _send(client, {"id": "evt_1", "type": "payment.succeeded",
                       "provider_ref": checkout["provider_ref"]}, signature="bad")
    assert r.status_code == 401


def test_webhook_confirms_booking_and_is_idempotent(client, SessionTest):
    headers, booking, checkout = _pending_booking_with_payment(client, SessionTest)
    event = {"id": "evt_1", "type": "payment.succeeded", "provider_ref": checkout["provider_ref"]}
    assert _send(client, event).json()["status"] == "confirmed"
    assert _send(client, event).json()["status"] == "duplicate"  # same event delivered twice
    mine = client.get("/api/v1/bookings", headers=headers).json()["items"]
    assert mine[0]["status"] == "confirmed"


def test_payment_after_hold_expired_is_flagged_not_confirmed(client, SessionTest):
    headers, booking, checkout = _pending_booking_with_payment(client, SessionTest)
    with SessionTest() as db:
        db.execute(update(Booking).values(hold_expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
        db.commit()
    from app.services.booking import expire_stale_holds
    with SessionTest() as db:
        expire_stale_holds(db)
        db.commit()
    event = {"id": "evt_late", "type": "payment.succeeded", "provider_ref": checkout["provider_ref"]}
    assert _send(client, event).json()["status"] == "late_payment"
    assert client.get("/api/v1/bookings", headers=headers).json()["items"][0]["status"] == "expired"
