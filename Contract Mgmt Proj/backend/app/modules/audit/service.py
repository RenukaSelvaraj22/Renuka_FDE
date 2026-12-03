from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog


def record_audit(
    db: Session,
    *,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None,
    contract_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Add an audit event to the current unit of work. The caller commits, so the event is
    persisted atomically with the business change it describes (or not at all)."""
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        contract_id=contract_id,
        details=details or {},
    )
    db.add(entry)
    return entry
