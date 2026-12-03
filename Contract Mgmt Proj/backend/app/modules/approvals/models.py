from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.modules.auth.models import User


class ApprovalDecision(Base):
    """Immutable record of every human gate decision (including send-backs)."""

    __tablename__ = "approval_decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflow_instances.id", ondelete="CASCADE"), index=True)
    stage_id: Mapped[int] = mapped_column(ForeignKey("workflow_stages.id", ondelete="CASCADE"))
    approver_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(20))
    rationale: Mapped[str] = mapped_column(Text)
    new_term_months: Mapped[int | None]
    iteration: Mapped[int]
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    approver: Mapped[User] = relationship(lazy="joined")
