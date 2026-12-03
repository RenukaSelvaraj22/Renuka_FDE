from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.modules.auth.schemas import UserRef
from app.modules.suppliers.router import SupplierOut
from app.modules.workflows.schemas import WorkflowSummary


class ContractListItem(BaseModel):
    id: int
    reference: str
    title: str
    contract_type: str
    status: str
    confidentiality: str
    supplier_id: int
    supplier_name: str
    business_owner: UserRef
    procurement_owner: UserRef | None
    start_date: date | None
    expiry_date: date | None
    notice_period_days: int
    notice_deadline: date | None
    days_to_expiry: int | None
    days_to_notice_deadline: int | None
    renewal_bucket: int | None
    annual_value: float | None
    currency: str
    auto_renew: bool
    active_workflow_id: int | None
    active_workflow_type: str | None


class ObligationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    obligation_type: str
    owner_party: str
    due_date: date | None
    recurrence: str | None
    status: str


class PurchaseOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    po_number: str
    amount: float
    currency: str
    status: str
    raised_on: date
    invoiced_to_date: float


class DocumentVersionOut(BaseModel):
    id: int
    version_no: int
    kind: str
    file_name: str
    mime_type: str
    size_bytes: int
    sha256: str
    change_summary: str | None
    is_current: bool
    uploaded_by_name: str
    uploaded_at: datetime


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    contract_id: int
    threshold_days: int
    expiry_date: date
    channels: str
    message: str
    created_at: datetime
    acknowledged_at: datetime | None


class ContractDetail(ContractListItem):
    description: str | None
    term_months: int | None
    cost_centre: str | None
    supplier: SupplierOut
    obligations: list[ObligationOut]
    purchase_orders: list[PurchaseOrderOut]
    spend: dict
    documents: list[DocumentVersionOut]
    workflows: list[WorkflowSummary]
    alerts: list[AlertOut]
