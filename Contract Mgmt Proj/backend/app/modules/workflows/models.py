from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.modules.auth.models import User
from app.modules.contracts.models import Contract


class WorkflowType:
    NEW_CONTRACT = "NEW_CONTRACT"
    RENEWAL = "RENEWAL"
    TERMINATION = "TERMINATION"


class WorkflowStatus:
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class StageStatus:
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CHANGES_REQUESTED = "CHANGES_REQUESTED"
    SKIPPED = "SKIPPED"

    DONE = (COMPLETED, SKIPPED)


class StageType:
    TASK = "TASK"
    REVIEW = "REVIEW"
    GATE = "GATE"            # human decision gate (approvals module)
    SIGNATURE = "SIGNATURE"


class WorkflowInstance(Base):
    __tablename__ = "workflow_instances"
    __table_args__ = (
        # one live workflow of each type per contract
        Index(
            "uq_one_active_workflow", "contract_id", "workflow_type",
            unique=True, postgresql_where=text("status = 'ACTIVE'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    workflow_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default=WorkflowStatus.ACTIVE, index=True)
    initiated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    planned_start: Mapped[date] = mapped_column(Date)
    target_completion_date: Mapped[date | None] = mapped_column(Date)
    current_sequence: Mapped[int] = mapped_column(default=1)
    iteration: Mapped[int] = mapped_column(default=1)  # bumps every time reviewers send it back
    decision: Mapped[str | None] = mapped_column(String(20))
    new_term_months: Mapped[int | None]
    reason: Mapped[str | None] = mapped_column(Text)
    teams_channel_url: Mapped[str | None] = mapped_column(String(300))
    parent_workflow_id: Mapped[int | None] = mapped_column(ForeignKey("workflow_instances.id"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    contract: Mapped[Contract] = relationship(lazy="joined")
    initiator: Mapped[User] = relationship(foreign_keys=[initiated_by], lazy="joined")
    stages: Mapped[list["WorkflowStage"]] = relationship(
        back_populates="workflow", order_by=lambda: [WorkflowStage.sequence, WorkflowStage.id], cascade="all, delete-orphan"
    )


class WorkflowStage(Base):
    __tablename__ = "workflow_stages"

    id: Mapped[int] = mapped_column(primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflow_instances.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    sequence: Mapped[int]  # stages sharing a sequence run in parallel
    stage_type: Mapped[str] = mapped_column(String(20))
    assigned_role: Mapped[str] = mapped_column(String(40))
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # named owner once claimed
    status: Mapped[str] = mapped_column(String(20), default=StageStatus.PENDING, index=True)
    sla_days: Mapped[int]
    due_date: Mapped[date | None] = mapped_column(Date)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    outcome: Mapped[str | None] = mapped_column(String(30))
    comments: Mapped[str | None] = mapped_column(Text)

    workflow: Mapped[WorkflowInstance] = relationship(back_populates="stages")
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id], lazy="joined")
    completer: Mapped[User | None] = relationship(foreign_keys=[completed_by], lazy="joined")
