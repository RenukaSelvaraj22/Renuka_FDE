from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.auth.rbac import get_current_user
from app.modules.contracts.access import can_view_contract
from app.modules.workflows import engine
from app.modules.workflows.models import WorkflowInstance, WorkflowStage
from app.modules.workflows.presenter import detail_view, summary_view
from app.modules.workflows.schemas import CompleteStageRequest, WorkflowDetail, WorkflowSummary

router = APIRouter(prefix="/workflows", tags=["Workflows"])


def _load_visible(db: Session, workflow_id: int, user: User) -> WorkflowInstance:
    wf = engine.get_workflow(db, workflow_id)
    if not can_view_contract(user, wf.contract):
        raise HTTPException(404, "Workflow not found")
    return wf


@router.get("", response_model=list[WorkflowSummary])
def list_workflows(status: str | None = "ACTIVE", workflow_type: str | None = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(WorkflowInstance)
    if status:
        stmt = stmt.where(WorkflowInstance.status == status)
    if workflow_type:
        stmt = stmt.where(WorkflowInstance.workflow_type == workflow_type)
    wfs = db.scalars(stmt.order_by(WorkflowInstance.started_at.desc())).unique().all()
    return [summary_view(wf) for wf in wfs if can_view_contract(user, wf.contract)]


@router.get("/{workflow_id}", response_model=WorkflowDetail)
def get_workflow(workflow_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return detail_view(db, _load_visible(db, workflow_id, user), user)


def _load_stage(db: Session, stage_id: int, user: User) -> WorkflowStage:
    stage = db.get(WorkflowStage, stage_id)
    if not stage or not can_view_contract(user, stage.workflow.contract):
        raise HTTPException(404, "Stage not found")
    return stage


@router.post("/stages/{stage_id}/claim", response_model=WorkflowDetail)
def claim(stage_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stage = _load_stage(db, stage_id, user)
    engine.claim_stage(db, stage, user)
    db.commit()
    return detail_view(db, stage.workflow, user)


@router.post("/stages/{stage_id}/complete", response_model=WorkflowDetail)
def complete(stage_id: int, body: CompleteStageRequest, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    stage = _load_stage(db, stage_id, user)
    wf = engine.complete_stage(db, stage, user, body.outcome, body.comments)
    db.commit()
    return detail_view(db, wf, user)
