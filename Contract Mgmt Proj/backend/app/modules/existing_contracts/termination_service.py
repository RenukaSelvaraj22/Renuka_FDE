from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.rbac import Role
from app.modules.contracts.models import Contract, ContractStatus
from app.modules.workflows import engine
from app.modules.workflows.models import WorkflowInstance, WorkflowType


def initiate_termination(db: Session, contract: Contract, user: User, reason: str) -> WorkflowInstance:
    if not user.has_role(Role.PROCUREMENT):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only Procurement can initiate an exit/termination.")
    if contract.status != ContractStatus.ACTIVE:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Contract is {contract.status}; exit cannot start.")
    if len((reason or "").strip()) < 10:
        raise HTTPException(422, "A reason (min 10 chars) is required.")
    return engine.start_workflow(db, contract, WorkflowType.TERMINATION, user, reason=reason)
