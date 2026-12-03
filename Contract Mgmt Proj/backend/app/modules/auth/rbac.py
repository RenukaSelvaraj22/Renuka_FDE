"""Role-based access control: roles, current-user dependency and role guards."""
from enum import StrEnum

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import PyJWTError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token
from app.modules.auth.models import User


class Role(StrEnum):
    BUSINESS_OWNER = "BUSINESS_OWNER"
    PROCUREMENT = "PROCUREMENT"
    FINANCE = "FINANCE"          # commercial review
    LEGAL = "LEGAL"
    COMPLIANCE = "COMPLIANCE"
    CYBERSECURITY = "CYBERSECURITY"
    IT = "IT"
    APPROVER = "APPROVER"        # decision-gate authority (e.g. Director / CPO)
    AUDITOR = "AUDITOR"          # read-only, full audit visibility
    ADMIN = "ADMIN"              # platform admin; NOT a workflow super-user


# Roles that may see every contract (subject to confidentiality rules in contracts.access)
ORG_WIDE_VIEW_ROLES = {
    Role.PROCUREMENT, Role.FINANCE, Role.LEGAL, Role.COMPLIANCE,
    Role.CYBERSECURITY, Role.IT, Role.APPROVER, Role.AUDITOR, Role.ADMIN,
}
# Roles allowed to see RESTRICTED contracts
RESTRICTED_VIEW_ROLES = {Role.PROCUREMENT, Role.LEGAL, Role.APPROVER, Role.AUDITOR}

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_prefix}/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (PyJWTError, KeyError, ValueError):
        raise unauthorized
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise unauthorized
    return user


def require_roles(*roles: Role):
    """Dependency factory: caller must hold at least one of `roles`."""

    def _guard(user: User = Depends(get_current_user)) -> User:
        if not user.has_role(*roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(roles)}",
            )
        return user

    return _guard
