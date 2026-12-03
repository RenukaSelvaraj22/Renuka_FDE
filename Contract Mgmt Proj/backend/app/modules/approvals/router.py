from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.approvals import service
from app.modules.auth.models import User
from app.modules.auth.rbac import Role, get_current_user, require_roles
from app.modules.contracts.access import can_view_contract
from app.modules.workflows import engine
from app.modules.workflows.models import StageStatus, StageType, WorkflowInstance, WorkflowStage, WorkflowStatus
from app.modules.workflows.presenter import detail_view, task_view
from app.modules.workflows.schemas import TaskItem, WorkflowDetail

router = APIRouter(prefix="/approvals", tags=["Approvals"])


class DecisionRequest(BaseModel):
    decision: str
    rationale: str
    new_term_months: int | None = None


@router.get("/pending", response_model=list[TaskItem])
def pending_gates(user: User = Depends(require_roles(Role.APPROVER)), db: Session = Depends(get_db)):
    rows = db.execute(
        select(WorkflowInstance, WorkflowStage).join(WorkflowStage)
        .where(WorkflowInstance.status == WorkflowStatus.ACTIVE, WorkflowStage.stage_type == StageType.GATE,
               WorkflowStage.status == StageStatus.IN_PROGRESS)
    ).unique().all()
    return [task_view(db, wf, s, user) for wf, s in rows if can_view_contract(user, wf.contract)]


@router.post("/workflows/{workflow_id}/decision", response_model=WorkflowDetail)
def decide(workflow_id: int, body: DecisionRequest, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    wf = engine.get_workflow(db, workflow_id)
    if not can_view_contract(user, wf.contract):
        raise HTTPException(404, "Workflow not found")
    service.decide(db, wf, user, body.decision, body.rationale, body.new_term_months)
    db.commit()
    return detail_view(db, wf, user)
