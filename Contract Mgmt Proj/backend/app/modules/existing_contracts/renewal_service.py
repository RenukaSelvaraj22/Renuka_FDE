from datetime import date

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.rbac import Role
from app.modules.contracts import service as contract_service
from app.modules.contracts.access import visible_contracts_query
from app.modules.contracts.models import Contract, ContractStatus
from app.modules.contracts.schemas import ContractListItem
from app.modules.workflows import engine
from app.modules.workflows.models import WorkflowInstance, WorkflowType


def due_for_renewal(db: Session, user: User, horizon_days: int = 90, today: date | None = None) -> list[ContractListItem]:
    today = today or date.today()
    stmt = visible_contracts_query(user).where(
        Contract.status.in_(ContractStatus.LIVE),
        Contract.expiry_date.is_not(None),
        Contract.expiry_date >= today,
    ).order_by(Contract.expiry_date)
    items = [contract_service.list_item(db, c, today) for c in db.scalars(stmt).unique().all()]
    return [i for i in items if i.days_to_expiry is not None and i.days_to_expiry <= horizon_days]


def initiate_renewal(db: Session, contract: Contract, user: User) -> WorkflowInstance:
    is_owner = user.id == contract.business_owner_id
    if not (user.has_role(Role.PROCUREMENT) or (is_owner and user.has_role(Role.BUSINESS_OWNER))):
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Only Procurement or the contract's business owner can initiate a renewal.")
    if contract.status != ContractStatus.ACTIVE:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Contract is {contract.status}; renewal cannot start.")
    days = contract.days_to_expiry()
    reason = f"Renewal initiated {days} days before expiry; notice deadline {contract.notice_deadline}"
    return engine.start_workflow(db, contract, WorkflowType.RENEWAL, user, reason=reason)
