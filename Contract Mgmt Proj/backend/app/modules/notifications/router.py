from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db, utcnow
from app.modules.auth.models import User
from app.modules.auth.rbac import Role, get_current_user, require_roles
from app.modules.contracts.schemas import AlertOut
from app.modules.notifications.models import Alert
from app.modules.notifications.service import scan_renewal_alerts

router = APIRouter(prefix="/notifications", tags=["Notifications & alerts"])


@router.get("/alerts", response_model=list[AlertOut])
def my_alerts(unacknowledged_only: bool = False, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    stmt = select(Alert).where(Alert.recipient_id == user.id)
    if unacknowledged_only:
        stmt = stmt.where(Alert.acknowledged_at.is_(None))
    return db.scalars(stmt.order_by(Alert.created_at.desc()).limit(100)).all()


@router.post("/alerts/{alert_id}/ack", response_model=AlertOut)
def acknowledge(alert_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if not alert or alert.recipient_id != user.id:
        raise HTTPException(404, "Alert not found")
    alert.acknowledged_at = alert.acknowledged_at or utcnow()
    db.commit()
    return alert


@router.post("/scan")
def run_scan(_: User = Depends(require_roles(Role.ADMIN, Role.PROCUREMENT)), db: Session = Depends(get_db)):
    return {"alerts_created": scan_renewal_alerts(db)}
