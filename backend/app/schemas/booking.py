from datetime import datetime

from pydantic import BaseModel, Field


class BookingCreate(BaseModel):
    service_id: int
    staff_id: int
    start_at: datetime  # must include a timezone offset, e.g. 2026-11-20T10:00:00+05:30


class BookingOut(BaseModel):
    id: int
    service_id: int
    service_name: str
    staff_id: int
    staff_name: str
    customer_id: int
    customer_name: str
    start_at: datetime
    end_at: datetime
    status: str
    hold_expires_at: datetime | None
    price_cents: int


class BookingPage(BaseModel):
    items: list[BookingOut]
    total: int
    page: int
    page_size: int


class CheckoutOut(BaseModel):
    payment_id: int
    provider: str
    provider_ref: str
    amount_cents: int
    status: str
