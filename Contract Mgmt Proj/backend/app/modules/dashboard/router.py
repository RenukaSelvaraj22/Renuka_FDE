from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.auth.rbac import get_current_user
from app.modules.dashboard import service
from app.modules.workflows.schemas import TaskItem

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=service.DashboardSummary)
def summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.summary(db, user)


@router.get("/awaiting-action", response_model=list[TaskItem])
def awaiting_action(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.awaiting_action(db, user)


@router.get("/at-risk", response_model=list[service.RiskItem])
def at_risk(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.at_risk(db, user)
