"""Human decision gates. No contract proceeds to signature (or exit) without an explicit,
rationale-backed decision by an APPROVER who is independent of the request and the reviews."""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.modules.approvals.models import ApprovalDecision
from app.modules.audit.service import record_audit
from app.modules.auth.models import User
from app.modules.workflows import engine
from app.modules.workflows.models import StageStatus, StageType, WorkflowInstance, WorkflowStatus, WorkflowType
from app.modules.workflows.templates import GATE_DECISIONS


def decide(
    db: Session,
    wf: WorkflowInstance,
    user: User,
    decision: str,
    rationale: str,
    new_term_months: int | None = None,
) -> WorkflowInstance:
    gate = next((s for s in engine.open_stages(wf) if s.stage_type == StageType.GATE), None)
    if not gate:
        raise HTTPException(status.HTTP_409_CONFLICT, "This workflow is not waiting at a decision gate.")
    ok, reason = engine.can_act(db, wf, gate, user)
    if not ok:
        raise HTTPException(status.HTTP_403_FORBIDDEN, reason)

    effects = GATE_DECISIONS[wf.workflow_type]
    if decision not in effects:
        raise HTTPException(422, f"Decision must be one of {sorted(effects)}")
    if len((rationale or "").strip()) < 10:
        raise HTTPException(422, "A decision rationale (min 10 chars) is required.")
    if decision == "RENEW" and new_term_months is not None and not (1 <= new_term_months <= 120):
        raise HTTPException(422, "new_term_months must be 1-120.")

    db.add(ApprovalDecision(
        workflow_id=wf.id, stage_id=gate.id, approver_id=user.id, decision=decision, rationale=rationale,
        new_term_months=new_term_months, iteration=wf.iteration,
    ))
    record_audit(db, actor_id=user.id, action="gate.decided", entity_type="workflow", entity_id=wf.id,
                 contract_id=wf.contract_id,
                 details={"gate": gate.code, "decision": decision, "rationale": rationale,
                          "new_term_months": new_term_months, "iteration": wf.iteration})

    gate.outcome, gate.comments = decision, rationale
    effect = effects[decision]

    if effect == "SEND_BACK":
        gate.status = StageStatus.CHANGES_REQUESTED
        engine.send_back_to_draft(db, wf, user.id, f"Gate decision {decision}: {rationale}")
        return wf

    gate.status, gate.completed_at, gate.completed_by = StageStatus.COMPLETED, utcnow(), user.id
    wf.decision = decision
    if decision == "RENEW":
        wf.new_term_months = new_term_months

    if effect == "ADVANCE":
        engine.advance(db, wf, user.id)
    elif effect == "REJECT":
        engine.skip_remaining(db, wf, user.id)
        engine.complete_workflow(db, wf, user.id, final_status=WorkflowStatus.REJECTED)
    elif effect == "CLOSE":  # e.g. RETAIN on a termination
        engine.skip_remaining(db, wf, user.id)
        engine.complete_workflow(db, wf, user.id)
    elif effect == "EXIT":
        engine.skip_remaining(db, wf, user.id)
        engine.complete_workflow(db, wf, user.id)
        db.flush()
        # Exit is executed by the original (procurement) initiator so the termination gate
        # can still be decided independently.
        engine.start_workflow(db, wf.contract, WorkflowType.TERMINATION, wf.initiator,
                              reason=f"Renewal gate decided EXIT: {rationale}", parent_workflow_id=wf.id)
    return wf
