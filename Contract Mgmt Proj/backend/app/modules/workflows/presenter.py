"""Turns workflow ORM objects into API views, evaluated for the *current user* (can_act etc.)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.approvals.models import ApprovalDecision
from app.modules.auth.models import User
from app.modules.workflows import engine
from app.modules.workflows.models import StageStatus, WorkflowInstance, WorkflowStage
from app.modules.workflows.schemas import DecisionOut, StageOut, TaskItem, WorkflowDetail, WorkflowSummary
from app.modules.workflows.templates import GATE_DECISIONS


def stage_view(db: Session, wf: WorkflowInstance, s: WorkflowStage, user: User) -> StageOut:
    ok, reason = engine.can_act(db, wf, s, user) if s.status == StageStatus.IN_PROGRESS else (False, None)
    return StageOut(
        id=s.id, code=s.code, name=s.name, description=s.description, sequence=s.sequence,
        stage_type=s.stage_type, assigned_role=s.assigned_role,
        assignee_name=s.assignee.full_name if s.assignee else None, status=s.status, sla_days=s.sla_days,
        due_date=s.due_date, started_at=s.started_at, completed_at=s.completed_at,
        completed_by_name=s.completer.full_name if s.completer else None, outcome=s.outcome, comments=s.comments,
        overdue_days=engine.overdue_days(s), can_act=ok, blocked_reason=reason,
    )


def summary_view(wf: WorkflowInstance) -> WorkflowSummary:
    c = wf.contract
    return WorkflowSummary(
        id=wf.id, contract_id=c.id, contract_reference=c.reference, contract_title=c.title,
        supplier_name=c.supplier.name, workflow_type=wf.workflow_type, status=wf.status, iteration=wf.iteration,
        decision=wf.decision, initiated_by_name=wf.initiator.full_name, started_at=wf.started_at,
        target_completion_date=wf.target_completion_date,
        current_stages=[s.name for s in engine.open_stages(wf)], risk_flags=engine.risk_flags(wf),
    )


def detail_view(db: Session, wf: WorkflowInstance, user: User) -> WorkflowDetail:
    decisions = db.scalars(select(ApprovalDecision).where(ApprovalDecision.workflow_id == wf.id)
                           .order_by(ApprovalDecision.decided_at)).all()
    return WorkflowDetail(
        **summary_view(wf).model_dump(),
        reason=wf.reason, teams_channel_url=wf.teams_channel_url,
        notice_deadline=wf.contract.notice_deadline, expiry_date=wf.contract.expiry_date,
        gate_options=sorted(GATE_DECISIONS[wf.workflow_type]),
        stages=[stage_view(db, wf, s, user) for s in wf.stages],
        decisions=[DecisionOut(id=d.id, approver_name=d.approver.full_name, decision=d.decision,
                               rationale=d.rationale, new_term_months=d.new_term_months,
                               iteration=d.iteration, decided_at=d.decided_at) for d in decisions],
    )


def task_view(db: Session, wf: WorkflowInstance, s: WorkflowStage, user: User) -> TaskItem:
    ok, reason = engine.can_act(db, wf, s, user)
    c = wf.contract
    return TaskItem(
        stage_id=s.id, stage_name=s.name, stage_type=s.stage_type, assigned_role=s.assigned_role,
        due_date=s.due_date, overdue_days=engine.overdue_days(s), workflow_id=wf.id,
        workflow_type=wf.workflow_type, contract_id=c.id, contract_reference=c.reference,
        contract_title=c.title, supplier_name=c.supplier.name, can_act=ok, blocked_reason=reason,
    )
