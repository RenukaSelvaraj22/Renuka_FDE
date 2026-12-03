from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.auth.rbac import get_current_user
from app.modules.contracts.router import load_visible_contract
from app.modules.contracts.schemas import ContractListItem
from app.modules.existing_contracts import renewal_service, termination_service
from app.modules.workflows.presenter import detail_view
from app.modules.workflows.schemas import WorkflowDetail

router = APIRouter(prefix="/existing-contracts", tags=["Existing contracts: renewal & termination"])


@router.get("/renewals/due", response_model=list[ContractListItem])
def due_for_renewal(horizon_days: int = 90, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return renewal_service.due_for_renewal(db, user, horizon_days)


@router.post("/{contract_id}/renewal", response_model=WorkflowDetail, status_code=201)
def initiate_renewal(contract_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    contract = load_visible_contract(db, contract_id, user)
    wf = renewal_service.initiate_renewal(db, contract, user)
    db.commit()
    return detail_view(db, wf, user)


class TerminationRequest(BaseModel):
    reason: str


@router.post("/{contract_id}/termination", response_model=WorkflowDetail, status_code=201)
def initiate_termination(contract_id: int, body: TerminationRequest, user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    contract = load_visible_contract(db, contract_id, user)
    wf = termination_service.initiate_termination(db, contract, user, body.reason)
    db.commit()
    return detail_view(db, wf, user)
