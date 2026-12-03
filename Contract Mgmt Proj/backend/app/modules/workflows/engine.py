"""Workflow engine: one accountable, governed journey per contract event.

Controls implemented here:
  * Ownership + next action  - every open stage has an accountable role, optional named
                               assignee (claim) and an SLA-driven due date.
  * Iteration               - any reviewer can request changes; the workflow returns to the
                               drafting stage, iteration++ and downstream stages are re-planned.
  * Segregation of duties   - self-approval is disabled at every review/gate (see
                               `segregation_block`).
  * Audit                   - every transition writes an audit event in the same transaction.
"""
from datetime import date, timedelta
from itertools import groupby

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.dates import add_months
from app.integrations import teams
from app.modules.audit.service import record_audit
from app.modules.auth.models import User
from app.modules.contracts.models import Contract, ContractStatus
from app.modules.documents.models import DocumentVersion
from app.modules.workflows.models import (
    StageStatus, StageType, WorkflowInstance, WorkflowStage, WorkflowStatus, WorkflowType,
)
from app.modules.workflows.templates import DRAFT_STAGE, TEMPLATES

CONTRACT_STATUS_ON_START = {
    WorkflowType.NEW_CONTRACT: ContractStatus.IN_REVIEW,
    WorkflowType.RENEWAL: ContractStatus.RENEWAL_IN_PROGRESS,
    WorkflowType.TERMINATION: ContractStatus.EXIT_IN_PROGRESS,
}
SIGNATURE_DOC_KIND = {
    WorkflowType.NEW_CONTRACT: "EXECUTED",
    WorkflowType.RENEWAL: "EXECUTED",
    WorkflowType.TERMINATION: "NOTICE",
}


# --------------------------------------------------------------------------- queries
def get_workflow(db: Session, workflow_id: int) -> WorkflowInstance:
    wf = db.get(WorkflowInstance, workflow_id)
    if not wf:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workflow not found")
    return wf


def active_workflow(db: Session, contract_id: int, wf_type: str | None = None) -> WorkflowInstance | None:
    stmt = select(WorkflowInstance).where(
        WorkflowInstance.contract_id == contract_id, WorkflowInstance.status == WorkflowStatus.ACTIVE
    )
    if wf_type:
        stmt = stmt.where(WorkflowInstance.workflow_type == wf_type)
    return db.scalars(stmt.order_by(WorkflowInstance.started_at.desc())).first()


def open_stages(wf: WorkflowInstance) -> list[WorkflowStage]:
    return [s for s in wf.stages if s.status == StageStatus.IN_PROGRESS]


def gate_stage(wf: WorkflowInstance) -> WorkflowStage | None:
    return next((s for s in wf.stages if s.stage_type == StageType.GATE), None)


def overdue_days(stage: WorkflowStage, today: date | None = None) -> int:
    if stage.status != StageStatus.IN_PROGRESS or not stage.due_date:
        return 0
    return max(0, ((today or date.today()) - stage.due_date).days)


def risk_flags(wf: WorkflowInstance, today: date | None = None) -> list[str]:
    today = today or date.today()
    flags: list[str] = []
    if wf.status != WorkflowStatus.ACTIVE:
        return flags
    for s in open_stages(wf):
        late = overdue_days(s, today)
        if late:
            flags.append(f"'{s.name}' overdue by {late} day(s)")
    gate = gate_stage(wf)
    nd = wf.contract.notice_deadline
    if (wf.workflow_type == WorkflowType.RENEWAL and gate and nd and gate.due_date
            and gate.status not in StageStatus.DONE and gate.due_date > nd):
        flags.append(f"Decision gate planned {gate.due_date.isoformat()} is after notice deadline {nd.isoformat()}")
    return flags


# --------------------------------------------------------------------------- segregation of duties
def segregation_block(db: Session, wf: WorkflowInstance, stage: WorkflowStage, user: User) -> str | None:
    """Return a reason string if `user` may not act on `stage` (self-approval disabled)."""
    if stage.stage_type == StageType.REVIEW:
        if user.id == wf.initiated_by:
            return "Self-approval disabled: you initiated this workflow."
        author = db.scalar(
            select(DocumentVersion.uploaded_by).where(
                DocumentVersion.contract_id == wf.contract_id,
                DocumentVersion.is_current.is_(True),
                DocumentVersion.uploaded_at >= wf.started_at,
            )
        )
        if author == user.id:
            return "Self-approval disabled: you authored the document version under review."
    if stage.stage_type == StageType.GATE:
        if user.id == wf.initiated_by:
            return "Self-approval disabled: you initiated this workflow."
        if user.id == wf.contract.business_owner_id:
            return "Self-approval disabled: you are the requesting business owner."
        if any(s.completed_by == user.id and s.stage_type == StageType.REVIEW for s in wf.stages):
            return "Segregation of duties: you completed a review stage in this workflow."
    return None


def can_act(db: Session, wf: WorkflowInstance, stage: WorkflowStage, user: User) -> tuple[bool, str | None]:
    if wf.status != WorkflowStatus.ACTIVE or stage.status != StageStatus.IN_PROGRESS:
        return False, "Stage is not open."
    if stage.assigned_role not in user.roles:
        return False, f"Requires role {stage.assigned_role}."
    if stage.assignee_id and stage.assignee_id != user.id:
        return False, f"Claimed by {stage.assignee.full_name if stage.assignee else 'another user'}."
    if stage.assigned_role == "BUSINESS_OWNER" and user.id != wf.contract.business_owner_id:
        return False, "Only the contract's business owner can complete this stage."
    reason = segregation_block(db, wf, stage, user)
    return (reason is None), reason


# --------------------------------------------------------------------------- lifecycle
def _plan(wf: WorkflowInstance, stages: list[WorkflowStage], start: date) -> date:
    """Assign due dates sequence-by-sequence from `start`; returns the planned finish date."""
    cursor = start
    for _, group in groupby(sorted(stages, key=lambda s: s.sequence), key=lambda s: s.sequence):
        group = list(group)
        for s in group:
            s.due_date = cursor + timedelta(days=s.sla_days)
        cursor = cursor + timedelta(days=max(s.sla_days for s in group))
    return cursor


def _activate_sequence(db: Session, wf: WorkflowInstance, seq: int, actor_id: int | None) -> None:
    wf.current_sequence = seq
    for s in wf.stages:
        if s.sequence == seq and s.status == StageStatus.PENDING:
            s.status = StageStatus.IN_PROGRESS
            s.started_at = utcnow()
            teams.notify(
                f"[{wf.contract.reference}] Action required: {s.name}",
                f"Role {s.assigned_role} - due {s.due_date}. Channel: {wf.teams_channel_url}",
            )
    record_audit(db, actor_id=actor_id, action="workflow.sequence_opened", entity_type="workflow",
                 entity_id=wf.id, contract_id=wf.contract_id,
                 details={"sequence": seq, "stages": [s.code for s in wf.stages if s.sequence == seq]})


def start_workflow(
    db: Session,
    contract: Contract,
    wf_type: str,
    initiator: User,
    *,
    reason: str | None = None,
    planned_start: date | None = None,
    parent_workflow_id: int | None = None,
) -> WorkflowInstance:
    if active_workflow(db, contract.id):
        raise HTTPException(status.HTTP_409_CONFLICT, f"{contract.reference} already has an active workflow.")

    start = planned_start or date.today()
    wf = WorkflowInstance(
        contract_id=contract.id, workflow_type=wf_type, initiated_by=initiator.id, planned_start=start,
        reason=reason, teams_channel_url=teams.channel_url_for(contract.reference),
        parent_workflow_id=parent_workflow_id,
    )
    wf.contract = contract
    for t in TEMPLATES[wf_type]:
        wf.stages.append(WorkflowStage(
            code=t.code, name=t.name, description=t.description, sequence=t.sequence, stage_type=t.stage_type,
            assigned_role=str(t.role), sla_days=t.sla_days, status=StageStatus.PENDING,
        ))
    wf.target_completion_date = _plan(wf, wf.stages, start)
    db.add(wf)
    db.flush()

    contract.status = CONTRACT_STATUS_ON_START[wf_type]
    record_audit(db, actor_id=initiator.id, action="workflow.started", entity_type="workflow", entity_id=wf.id,
                 contract_id=contract.id,
                 details={"type": wf_type, "reason": reason, "target_completion": wf.target_completion_date.isoformat()})

    _activate_sequence(db, wf, 1, initiator.id)
    # e.g. NEW_CONTRACT 'REQUEST' stage is satisfied by the act of submitting the request
    auto = {t.code for t in TEMPLATES[wf_type] if t.auto_complete_by_initiator}
    for s in open_stages(wf):
        if s.code in auto:
            s.status, s.completed_at, s.completed_by, s.outcome = StageStatus.COMPLETED, utcnow(), initiator.id, "SUBMITTED"
    advance(db, wf, initiator.id)
    return wf


def claim_stage(db: Session, stage: WorkflowStage, user: User) -> WorkflowStage:
    wf = stage.workflow
    if stage.status != StageStatus.IN_PROGRESS:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only open stages can be claimed.")
    if stage.assigned_role not in user.roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Requires role {stage.assigned_role}.")
    block = segregation_block(db, wf, stage, user)
    if block:
        raise HTTPException(status.HTTP_403_FORBIDDEN, block)
    stage.assignee_id = user.id
    record_audit(db, actor_id=user.id, action="stage.claimed", entity_type="workflow_stage", entity_id=stage.id,
                 contract_id=wf.contract_id, details={"stage": stage.code})
    return stage


def complete_stage(db: Session, stage: WorkflowStage, user: User, outcome: str, comments: str | None) -> WorkflowInstance:
    wf = stage.workflow
    if stage.stage_type == StageType.GATE:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Gate stages are decided via the approvals endpoint.")
    ok, reason = can_act(db, wf, stage, user)
    if not ok:
        raise HTTPException(status.HTTP_403_FORBIDDEN, reason)

    allowed = {"APPROVED", "CHANGES_REQUESTED"} if stage.stage_type == StageType.REVIEW else {"COMPLETED"}
    if outcome not in allowed:
        raise HTTPException(422, f"Outcome must be one of {sorted(allowed)}")
    if outcome == "CHANGES_REQUESTED" and not (comments and comments.strip()):
        raise HTTPException(422, "Comments are required when requesting changes.")

    if stage.stage_type == StageType.SIGNATURE:
        kind = SIGNATURE_DOC_KIND[wf.workflow_type]
        signed = db.scalar(select(DocumentVersion.id).where(
            DocumentVersion.contract_id == wf.contract_id, DocumentVersion.kind == kind,
            DocumentVersion.uploaded_at >= wf.started_at,
        ))
        if not signed:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                f"Upload the signed {kind} document version before completing this stage.")

    stage.outcome, stage.comments = outcome, comments
    stage.completed_at, stage.completed_by = utcnow(), user.id
    record_audit(db, actor_id=user.id, action="stage.completed", entity_type="workflow_stage", entity_id=stage.id,
                 contract_id=wf.contract_id,
                 details={"stage": stage.code, "outcome": outcome, "comments": comments, "iteration": wf.iteration})

    if outcome == "CHANGES_REQUESTED":
        stage.status = StageStatus.CHANGES_REQUESTED
        send_back_to_draft(db, wf, user.id, f"{stage.name}: {comments}")
    else:
        stage.status = StageStatus.COMPLETED
        advance(db, wf, user.id)
    return wf


def send_back_to_draft(db: Session, wf: WorkflowInstance, actor_id: int, reason: str) -> None:
    draft = next(s for s in wf.stages if s.code == DRAFT_STAGE[wf.workflow_type])
    wf.iteration += 1
    downstream = [s for s in wf.stages if s.sequence >= draft.sequence]
    for s in downstream:
        s.status, s.started_at, s.assignee_id = StageStatus.PENDING, None, (s.assignee_id if s is draft else None)
        s.completed_at = s.completed_by = None
        if s is not draft:
            s.outcome = None
    wf.target_completion_date = _plan(wf, downstream, date.today())
    record_audit(db, actor_id=actor_id, action="workflow.sent_back", entity_type="workflow", entity_id=wf.id,
                 contract_id=wf.contract_id, details={"reason": reason, "iteration": wf.iteration})
    _activate_sequence(db, wf, draft.sequence, actor_id)


def advance(db: Session, wf: WorkflowInstance, actor_id: int | None) -> None:
    while wf.status == WorkflowStatus.ACTIVE:
        current = [s for s in wf.stages if s.sequence == wf.current_sequence]
        if not all(s.status in StageStatus.DONE for s in current):
            return
        later = sorted({s.sequence for s in wf.stages if s.sequence > wf.current_sequence})
        if not later:
            complete_workflow(db, wf, actor_id)
            return
        _activate_sequence(db, wf, later[0], actor_id)


def skip_remaining(db: Session, wf: WorkflowInstance, actor_id: int | None) -> None:
    for s in wf.stages:
        if s.status in (StageStatus.PENDING, StageStatus.IN_PROGRESS):
            s.status = StageStatus.SKIPPED
    record_audit(db, actor_id=actor_id, action="workflow.stages_skipped", entity_type="workflow",
                 entity_id=wf.id, contract_id=wf.contract_id)


def complete_workflow(db: Session, wf: WorkflowInstance, actor_id: int | None, *, final_status: str = WorkflowStatus.COMPLETED) -> None:
    contract = wf.contract
    wf.status, wf.completed_at = final_status, utcnow()
    details: dict = {"type": wf.workflow_type, "decision": wf.decision, "final_status": final_status}

    if final_status == WorkflowStatus.REJECTED:
        contract.status = ContractStatus.REJECTED
    elif wf.workflow_type == WorkflowType.NEW_CONTRACT:
        contract.start_date = contract.start_date or date.today()
        if contract.term_months and not contract.expiry_date:
            contract.expiry_date = add_months(contract.start_date, contract.term_months) - timedelta(days=1)
        contract.status = ContractStatus.ACTIVE
    elif wf.workflow_type == WorkflowType.RENEWAL and wf.decision == "RENEW":
        months = wf.new_term_months or contract.term_months or 12
        old_start, old_expiry = contract.start_date, contract.expiry_date
        contract.start_date = (old_expiry or date.today()) + timedelta(days=1)
        contract.expiry_date = add_months(contract.start_date, months) - timedelta(days=1)
        contract.term_months = months
        contract.status = ContractStatus.ACTIVE
        details.update(previous_term=[str(old_start), str(old_expiry)],
                       new_term=[str(contract.start_date), str(contract.expiry_date)])
    elif wf.workflow_type == WorkflowType.TERMINATION:
        contract.status = ContractStatus.TERMINATED if wf.decision == "APPROVE_EXIT" else ContractStatus.ACTIVE

    record_audit(db, actor_id=actor_id, action="workflow.closed", entity_type="workflow", entity_id=wf.id,
                 contract_id=contract.id, details=details)
