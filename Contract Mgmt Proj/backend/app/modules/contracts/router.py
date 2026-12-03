from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.auth.rbac import get_current_user
from app.modules.contracts import service
from app.modules.contracts.access import can_view_contract, visible_contracts_query
from app.modules.contracts.models import Contract
from app.modules.contracts.schemas import ContractDetail, ContractListItem
from app.modules.suppliers.models import Supplier

router = APIRouter(prefix="/contracts", tags=["Contract registry"])


def load_visible_contract(db: Session, contract_id: int, user: User) -> Contract:
    contract = db.get(Contract, contract_id)
    if not contract or not can_view_contract(user, contract):
        # 404 (not 403) so that existence of restricted contracts is not leaked
        raise HTTPException(404, "Contract not found")
    return contract


@router.get("", response_model=list[ContractListItem])
def list_contracts(status: str | None = None, q: str | None = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = visible_contracts_query(user).join(Supplier)
    if status:
        stmt = stmt.where(Contract.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Contract.title.ilike(like), Contract.reference.ilike(like), Supplier.name.ilike(like)))
    contracts = db.scalars(stmt.order_by(Contract.expiry_date.asc().nulls_last())).unique().all()
    return [service.list_item(db, c) for c in contracts]


@router.get("/{contract_id}", response_model=ContractDetail)
def get_contract(contract_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.detail(db, load_visible_contract(db, contract_id, user))
