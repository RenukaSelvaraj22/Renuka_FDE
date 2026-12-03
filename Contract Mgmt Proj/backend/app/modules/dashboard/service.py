"""Home-screen aggregates: Due soon / Awaiting action / At risk — always scoped to what the user can see."""
from datetime import date

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.auth.models import User
from app.modules.contracts.access import can_view_contract, visible_contracts_query
from app.modules.contracts.models import Contract, ContractStatus
from app.modules.existing_contracts.renewal_service import due_for_renewal
from app.modules.workflows import engine
from app.modules.workflows.models import StageStatus, WorkflowInstance, WorkflowStage, WorkflowStatus
from app.modules.workflows.presenter import task_view
from app.modules.workflows.schemas import TaskItem


class DueSoonSummary(BaseModel):
    total: int
    within_30: int
    within_60: int
    within_90: int
    not_started: int


class RiskItem(BaseModel):
    contract_id: int
    contract_reference: str
    contract_title: str
    supplier_name: str
    business_owner_name: str
    expiry_date: date | None
    days_to_expiry: int | None
    notice_deadline: date | None
    workflow_id: int | None
    severity: str  # HIGH | MEDIUM
    reasons: list[str]


class DashboardSummary(BaseModel):
    due_soon: DueSoonSummary
    awaiting_action: int
    at_risk: int
    high_risk: int


def awaiting_action(db: Session, user: User, *, actionable_only: bool = False) -> list[TaskItem]:
    rows = db.execute(
        select(WorkflowInstance, WorkflowStage).join(WorkflowStage)
        .where(WorkflowInstance.status == WorkflowStatus.ACTIVE,
               WorkflowStage.status == StageStatus.IN_PROGRESS,
               WorkflowStage.assigned_role.in_(user.roles))
        .order_by(WorkflowStage.due_date)
    ).unique().all()
    items = [task_view(db, wf, s, user) for wf, s in rows if can_view_contract(user, wf.contract)]
    # Business-owner stages belong only to that contract's owner
    items = [i for i in items if not (i.assigned_role == "BUSINESS_OWNER" and not i.can_act)]
    return [i for i in items if i.can_act] if actionable_only else items


def at_risk(db: Session, user: User, today: date | None = None) -> list[RiskItem]:
    today = today or date.today()
    contracts = db.scalars(visible_contracts_query(user).where(Contract.status.in_(ContractStatus.LIVE))).unique().all()
    out: list[RiskItem] = []
    for c in contracts:
        reasons: list[str] = []
        high = False
        wf = engine.active_workflow(db, c.id)
        days = c.days_to_expiry(today)
        dnd = c.days_to_notice_deadline(today)
        if days is not None and days < 0:
            reasons.append(f"Expired {-days} day(s) ago but still marked live")
            high = True
        elif wf is None and days is not None:
            if dnd is not None and dnd < 0 and days <= 90:
                reasons.append(f"Notice deadline passed {-dnd} day(s) ago with no renewal/exit decision")
                high = True
            elif dnd is not None and dnd <= settings.notice_risk_window_days:
                reasons.append(f"Notice deadline in {dnd} day(s) and no workflow started")
                high = dnd <= 7
            if days <= 30:
                reasons.append(f"Expires in {days} day(s); renewal not started")
                high = True
        if wf is not None:
            flags = engine.risk_flags(wf, today)
            reasons += flags
            high = high or any("notice deadline" in f for f in flags)
        if reasons:
            out.append(RiskItem(
                contract_id=c.id, contract_reference=c.reference, contract_title=c.title,
                supplier_name=c.supplier.name, business_owner_name=c.business_owner.full_name,
                expiry_date=c.expiry_date, days_to_expiry=days, notice_deadline=c.notice_deadline,
                workflow_id=wf.id if wf else None, severity="HIGH" if high else "MEDIUM", reasons=reasons,
            ))
    return sorted(out, key=lambda r: (r.severity != "HIGH", r.days_to_expiry if r.days_to_expiry is not None else 9999))


def summary(db: Session, user: User) -> DashboardSummary:
    due = due_for_renewal(db, user, 90)
    risks = at_risk(db, user)
    return DashboardSummary(
        due_soon=DueSoonSummary(
            total=len(due),
            within_30=sum(1 for d in due if d.renewal_bucket == 30),
            within_60=sum(1 for d in due if d.renewal_bucket == 60),
            within_90=sum(1 for d in due if d.renewal_bucket == 90),
            not_started=sum(1 for d in due if d.active_workflow_id is None),
        ),
        awaiting_action=len(awaiting_action(db, user, actionable_only=True)),
        at_risk=len(risks),
        high_risk=sum(1 for r in risks if r.severity == "HIGH"),
    )
