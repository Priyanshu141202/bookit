from concurrent.futures import ThreadPoolExecutor

from app.models import Service, User
from app.services.booking import SlotUnavailable, book_slot
from tests.helpers import login, next_weekday_local, seed_business


def _book(SessionTest, seed, start):
    with SessionTest() as db:
        return book_slot(
            db, business_id=seed["business_id"], customer_id=seed["customer_id"],
            service=db.get(Service, seed["service_id"]), staff=db.get(User, seed["owner_id"]),
            start_at=start,
        )


def test_overlapping_booking_is_rejected(SessionTest):
    seed = seed_business(SessionTest, duration=60)
    start = next_weekday_local(10)
    _book(SessionTest, seed, start)
    try:
        _book(SessionTest, seed, next_weekday_local(10, 30))  # overlaps 10:00-11:00
        assert False, "second booking should have failed"
    except SlotUnavailable:
        pass
    _book(SessionTest, seed, next_weekday_local(11))  # back-to-back is fine


def test_fifty_simultaneous_requests_only_one_wins(SessionTest):
    seed = seed_business(SessionTest)
    start = next_weekday_local(14)

    def attempt(_):
        try:
            _book(SessionTest, seed, start)
            return True
        except SlotUnavailable:
            return False

    with ThreadPoolExecutor(max_workers=25) as pool:
        results = list(pool.map(attempt, range(50)))
    assert results.count(True) == 1


def test_booking_api_flow_and_conflict(client, SessionTest):
    seed = seed_business(SessionTest)
    headers = login(client, "cust@glow.io")
    start = next_weekday_local(10).isoformat()
    body = {"service_id": seed["service_id"], "staff_id": seed["owner_id"], "start_at": start}
    first = client.post("/api/v1/bookings", headers=headers, json=body)
    assert first.status_code == 201 and first.json()["status"] == "pending"
    second = client.post("/api/v1/bookings", headers=headers, json=body)
    assert second.status_code == 409


def test_booking_outside_working_hours_rejected(client, SessionTest):
    seed = seed_business(SessionTest)
    headers = login(client, "cust@glow.io")
    body = {"service_id": seed["service_id"], "staff_id": seed["owner_id"],
            "start_at": next_weekday_local(22).isoformat()}
    assert client.post("/api/v1/bookings", headers=headers, json=body).status_code == 422


def test_cancel_frees_the_slot(client, SessionTest):
    seed = seed_business(SessionTest)
    headers = login(client, "cust@glow.io")
    body = {"service_id": seed["service_id"], "staff_id": seed["owner_id"],
            "start_at": next_weekday_local(10).isoformat()}
    booking = client.post("/api/v1/bookings", headers=headers, json=body).json()
    assert client.post(f"/api/v1/bookings/{booking['id']}/cancel", headers=headers).status_code == 200
    assert client.post("/api/v1/bookings", headers=headers, json=body).status_code == 201
