"""Renewal alerting: raises 90/60/30-day alerts to the business owner and procurement owner.

Idempotent: safe to run as often as you like (unique key per contract/threshold/expiry/recipient).
A contract that skipped past a threshold (e.g. loaded with 25 days left) receives only the most
urgent applicable alert, not three at once.
"""
import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.integrations import teams
from app.modules.audit.service import record_audit
from app.modules.contracts.models import Contract, ContractStatus
from app.modules.notifications.models import Alert

log = logging.getLogger("clm.alerts")


def scan_renewal_alerts(db: Session, today: date | None = None) -> int:
    today = today or date.today()
    thresholds = sorted(settings.renewal_alert_thresholds)  # [30, 60, 90]
    horizon = max(thresholds)
    contracts = db.scalars(select(Contract).where(
        Contract.status.in_([ContractStatus.ACTIVE, ContractStatus.RENEWAL_IN_PROGRESS]),
        Contract.expiry_date.is_not(None),
    )).unique().all()

    created = 0
    for c in contracts:
        days = (c.expiry_date - today).days
        if days < 0 or days > horizon:
            continue
        threshold = next(t for t in thresholds if days <= t)  # most urgent band reached
        recipients = {c.business_owner_id, c.procurement_owner_id} - {None}
        before = created
        for rid in recipients:
            exists = db.scalar(select(Alert.id).where(
                Alert.contract_id == c.id, Alert.threshold_days == threshold,
                Alert.expiry_date == c.expiry_date, Alert.recipient_id == rid,
            ))
            if exists:
                continue
            msg = (f"{c.reference} '{c.title}' with {c.supplier.name} expires on {c.expiry_date:%d %b %Y} "
                   f"({days} days). Notice deadline: {c.notice_deadline:%d %b %Y}. "
                   + ("Renewal workflow in progress." if c.status == ContractStatus.RENEWAL_IN_PROGRESS
                      else "Action: initiate renewal or exit decision."))
            db.add(Alert(contract_id=c.id, recipient_id=rid, threshold_days=threshold,
                         expiry_date=c.expiry_date, message=msg))
            created += 1
        if created > before:
            record_audit(db, actor_id=None, action="alert.raised", entity_type="contract", entity_id=c.id,
                         contract_id=c.id, details={"threshold_days": threshold, "days_to_expiry": days})
            teams.notify(f"Renewal alert ({threshold} days): {c.reference}", f"{c.title} expires {c.expiry_date}")
    db.commit()
    log.info("Renewal alert scan complete: %s new alerts", created)
    return created
