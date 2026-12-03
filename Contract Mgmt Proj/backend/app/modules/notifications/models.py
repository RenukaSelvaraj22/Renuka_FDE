from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, utcnow


class Alert(Base):
    """Renewal alert raised at 90/60/30 days. The unique key makes the scan idempotent per
    contract term: a renewed contract (new expiry date) gets a fresh set of alerts."""

    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("contract_id", "threshold_days", "expiry_date", "recipient_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    threshold_days: Mapped[int]
    expiry_date: Mapped[date] = mapped_column(Date)
    channels: Mapped[str] = mapped_column(String(60), default="IN_APP,TEAMS,EMAIL")
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
