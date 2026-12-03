"""New contract requests: Business owner -> Procurement -> specialist reviews -> gate -> signature."""
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.auth.rbac import Role, require_roles
from app.modules.contracts.models import Contract
from app.modules.suppliers.models import Supplier
from app.modules.workflows import engine
from app.modules.workflows.models import WorkflowType
from app.modules.workflows.presenter import detail_view
from app.modules.workflows.schemas import WorkflowDetail

router = APIRouter(prefix="/new-contracts", tags=["New contracts"])


class NewContractRequest(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10)
    supplier_id: int
    contract_type: str = "Services"
    estimated_annual_value: Decimal | None = None
    currency: str = "GBP"
    requested_start_date: date | None = None
    term_months: int = Field(12, ge=1, le=120)
    notice_period_days: int = Field(60, ge=0, le=365)
    confidentiality: str = "INTERNAL"
    cost_centre: str | None = None


def _next_reference(db: Session) -> str:
    year = date.today().year
    count = db.scalar(select(func.count()).select_from(Contract).where(Contract.reference.like(f"CON-{year}-%"))) or 0
    return f"CON-{year}-{count + 1:04d}"


@router.post("/requests", response_model=WorkflowDetail, status_code=201)
def submit_request(body: NewContractRequest, user: User = Depends(require_roles(Role.BUSINESS_OWNER)),
                   db: Session = Depends(get_db)):
    if not db.get(Supplier, body.supplier_id):
        raise HTTPException(404, "Supplier not found")
    procurement = db.scalar(select(User).where(User.roles.any(Role.PROCUREMENT.value), User.is_active)
                            .order_by(User.id))
    contract = Contract(
        reference=_next_reference(db), title=body.title, description=body.description,
        contract_type=body.contract_type, supplier_id=body.supplier_id, business_owner_id=user.id,
        procurement_owner_id=procurement.id if procurement else None, start_date=body.requested_start_date,
        term_months=body.term_months, notice_period_days=body.notice_period_days,
        annual_value=body.estimated_annual_value, currency=body.currency,
        confidentiality=body.confidentiality, cost_centre=body.cost_centre,
    )
    db.add(contract)
    db.flush()
    db.refresh(contract)
    wf = engine.start_workflow(db, contract, WorkflowType.NEW_CONTRACT, user, reason="New contract request")
    db.commit()
    return detail_view(db, wf, user)
