from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.audit.models import AuditLog
from app.modules.auth.models import User
from app.modules.auth.rbac import Role, get_current_user
from app.modules.contracts.access import can_view_contract
from app.modules.contracts.models import Contract

router = APIRouter(prefix="/audit", tags=["Audit"])

AUDIT_WIDE_ROLES = (Role.AUDITOR, Role.ADMIN, Role.COMPLIANCE)


class AuditOut(BaseModel):
    id: int
    occurred_at: datetime
    actor_id: int | None
    actor_name: str | None
    action: str
    entity_type: str
    entity_id: int | None
    contract_id: int | None
    details: dict


@router.get("", response_model=list[AuditOut])
def list_audit(
    contract_id: int | None = None,
    entity_type: str | None = None,
    limit: int = 200,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if contract_id is not None:
        contract = db.get(Contract, contract_id)
        if not contract or not can_view_contract(user, contract):
            raise HTTPException(404, "Contract not found")
    elif not user.has_role(*AUDIT_WIDE_ROLES):
        raise HTTPException(403, "Organisation-wide audit requires AUDITOR, COMPLIANCE or ADMIN")

    stmt = select(AuditLog, User.full_name).outerjoin(User, User.id == AuditLog.actor_id)
    if contract_id is not None:
        stmt = stmt.where(AuditLog.contract_id == contract_id)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    rows = db.execute(stmt.order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc()).limit(min(limit, 1000))).all()
    return [
        AuditOut(
            id=a.id, occurred_at=a.occurred_at, actor_id=a.actor_id, actor_name=name, action=a.action,
            entity_type=a.entity_type, entity_id=a.entity_id, contract_id=a.contract_id, details=a.details,
        )
        for a, name in rows
    ]
