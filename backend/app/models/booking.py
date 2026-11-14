from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

ACTIVE_STATUSES = ("pending", "confirmed")


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        # A staff member can never have two active bookings with overlapping time ranges.
        ExcludeConstraint(
            ("staff_id", "="),
            (text("tstzrange(start_at, end_at)"), "&&"),
            using="gist",
            where=text("status IN ('pending', 'confirmed')"),
            name="no_overlapping_bookings",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), index=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    hold_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reminder_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    service: Mapped["Service"] = relationship()
    staff: Mapped["User"] = relationship(foreign_keys=[staff_id])
    customer: Mapped["User"] = relationship(foreign_keys=[customer_id])
