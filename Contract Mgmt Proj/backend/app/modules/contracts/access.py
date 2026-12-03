"""Record-level access policy for contracts (who can SEE a contract).

What a user can DO on a contract is governed by workflow stage roles + segregation-of-duties
rules in workflows.engine / approvals.service.
"""
from sqlalchemy import Select, exists, or_, select

from app.modules.auth.models import User
from app.modules.auth.rbac import ORG_WIDE_VIEW_ROLES, RESTRICTED_VIEW_ROLES
from app.modules.contracts.models import Contract, ContractAccess


def can_view_contract(user: User, contract: Contract) -> bool:
    if user.id in (contract.business_owner_id, contract.procurement_owner_id):
        return True
    if any(g.user_id == user.id for g in contract.access_grants):
        return True
    if contract.confidentiality == "RESTRICTED":
        return user.has_role(*RESTRICTED_VIEW_ROLES)
    return user.has_role(*ORG_WIDE_VIEW_ROLES)


def visible_contracts_query(user: User) -> Select[tuple[Contract]]:
    """SQL equivalent of can_view_contract, used for list endpoints."""
    stmt = select(Contract)
    granted = exists().where(ContractAccess.contract_id == Contract.id, ContractAccess.user_id == user.id)
    own = or_(Contract.business_owner_id == user.id, Contract.procurement_owner_id == user.id, granted)
    if user.has_role(*RESTRICTED_VIEW_ROLES):
        return stmt
    if user.has_role(*ORG_WIDE_VIEW_ROLES):
        return stmt.where(or_(own, Contract.confidentiality != "RESTRICTED"))
    return stmt.where(own)
