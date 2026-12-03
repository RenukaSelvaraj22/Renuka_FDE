from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dates import renewal_bucket
from app.integrations import erp
from app.modules.auth.schemas import UserRef
from app.modules.contracts.models import Contract
from app.modules.contracts.schemas import (
    AlertOut, ContractDetail, ContractListItem, DocumentVersionOut, ObligationOut, PurchaseOrderOut,
)
from app.modules.documents.models import DocumentVersion
from app.modules.notifications.models import Alert
from app.modules.suppliers.router import SupplierOut
from app.modules.workflows import engine
from app.modules.workflows.models import WorkflowInstance
from app.modules.workflows.presenter import summary_view


def list_item(db: Session, c: Contract, today: date | None = None) -> ContractListItem:
    wf = engine.active_workflow(db, c.id)
    days = c.days_to_expiry(today)
    return ContractListItem(
        id=c.id, reference=c.reference, title=c.title, contract_type=c.contract_type, status=c.status,
        confidentiality=c.confidentiality, supplier_id=c.supplier_id, supplier_name=c.supplier.name,
        business_owner=UserRef.model_validate(c.business_owner),
        procurement_owner=UserRef.model_validate(c.procurement_owner) if c.procurement_owner else None,
        start_date=c.start_date, expiry_date=c.expiry_date, notice_period_days=c.notice_period_days,
        notice_deadline=c.notice_deadline, days_to_expiry=days, days_to_notice_deadline=c.days_to_notice_deadline(today),
        renewal_bucket=renewal_bucket(days),
        annual_value=float(c.annual_value) if c.annual_value is not None else None, currency=c.currency,
        auto_renew=c.auto_renew, active_workflow_id=wf.id if wf else None,
        active_workflow_type=wf.workflow_type if wf else None,
    )


def document_view(d: DocumentVersion) -> DocumentVersionOut:
    return DocumentVersionOut(
        id=d.id, version_no=d.version_no, kind=d.kind, file_name=d.file_name, mime_type=d.mime_type,
        size_bytes=d.size_bytes, sha256=d.sha256, change_summary=d.change_summary, is_current=d.is_current,
        uploaded_by_name=d.uploader.full_name, uploaded_at=d.uploaded_at,
    )


def detail(db: Session, c: Contract) -> ContractDetail:
    docs = db.scalars(select(DocumentVersion).where(DocumentVersion.contract_id == c.id)
                      .order_by(DocumentVersion.version_no.desc())).all()
    wfs = db.scalars(select(WorkflowInstance).where(WorkflowInstance.contract_id == c.id)
                     .order_by(WorkflowInstance.started_at.desc())).unique().all()
    alerts = db.scalars(select(Alert).where(Alert.contract_id == c.id, Alert.recipient_id == c.business_owner_id)
                        .order_by(Alert.created_at.desc())).all()
    return ContractDetail(
        **list_item(db, c).model_dump(),
        description=c.description, term_months=c.term_months, cost_centre=c.cost_centre,
        supplier=SupplierOut.model_validate(c.supplier),
        obligations=[ObligationOut.model_validate(o) for o in c.obligations],
        purchase_orders=[PurchaseOrderOut.model_validate(p) for p in erp.get_purchase_orders(db, c.id)],
        spend=erp.spend_summary(db, c.id),
        documents=[document_view(d) for d in docs],
        workflows=[summary_view(w) for w in wfs],
        alerts=[AlertOut.model_validate(a) for a in alerts],
    )
