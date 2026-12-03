"""MCP tool registry: read-only, permission-aware tools that AI agents (Copilot/Claude/Teams bots)
can call. Every tool runs *as a user* so RBAC and record-level access are enforced exactly as in
the UI, and every invocation is audited by the router/server that calls `invoke`.

Write actions (initiate renewal, approve) are deliberately NOT exposed: humans stay in the loop.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations import erp
from app.modules.auth.models import User
from app.modules.contracts import service as contract_service
from app.modules.contracts.access import can_view_contract
from app.modules.contracts.models import Contract
from app.modules.existing_contracts.renewal_service import due_for_renewal
from app.modules.rag.service import search
from app.modules.workflows import engine
from app.modules.workflows.presenter import summary_view


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    handler: Callable[..., Any]
    read_only: bool = True
    tags: list[str] = field(default_factory=list)


def _contract_by_ref(db: Session, user: User, reference: str) -> Contract:
    c = db.scalar(select(Contract).where(Contract.reference == reference))
    if not c or not can_view_contract(user, c):
        raise HTTPException(404, f"Contract {reference} not found")
    return c


def _list_due_renewals(db: Session, user: User, horizon_days: int = 90):
    return [i.model_dump(mode="json") for i in due_for_renewal(db, user, horizon_days)]


def _get_contract(db: Session, user: User, reference: str):
    c = _contract_by_ref(db, user, reference)
    d = contract_service.detail(db, c).model_dump(mode="json")
    d.pop("alerts", None)
    return d


def _get_obligations(db: Session, user: User, reference: str):
    c = _contract_by_ref(db, user, reference)
    return [{"title": o.title, "type": o.obligation_type, "owner": o.owner_party,
             "due_date": o.due_date.isoformat() if o.due_date else None, "status": o.status} for o in c.obligations]


def _get_workflow_status(db: Session, user: User, reference: str):
    c = _contract_by_ref(db, user, reference)
    wf = engine.active_workflow(db, c.id)
    return summary_view(wf).model_dump(mode="json") if wf else {"status": "NO_ACTIVE_WORKFLOW"}


def _get_po_references(db: Session, user: User, reference: str):
    c = _contract_by_ref(db, user, reference)
    return {"purchase_orders": [{"po_number": p.po_number, "amount": float(p.amount), "status": p.status}
                                for p in erp.get_purchase_orders(db, c.id)],
            "spend": erp.spend_summary(db, c.id)}


def _search_clauses(db: Session, user: User, query: str, reference: str | None = None, k: int = 5):
    cid = _contract_by_ref(db, user, reference).id if reference else None
    return [h.model_dump() for h in search(db, user, query, contract_id=cid, k=min(k, 10))]


_REF = {"type": "object", "properties": {"reference": {"type": "string", "description": "e.g. CON-2024-0012"}},
        "required": ["reference"]}

TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("list_due_renewals", "Contracts expiring within N days (default 90) with 30/60/90 bucket and workflow state.",
         {"type": "object", "properties": {"horizon_days": {"type": "integer", "default": 90}}}, _list_due_renewals,
         tags=["renewal"]),
    Tool("get_contract", "Full contract metadata: owner, supplier, dates, notice deadline, versions, workflows.",
         _REF, _get_contract),
    Tool("get_contract_obligations", "Obligations and their due dates for a contract.", _REF, _get_obligations),
    Tool("get_workflow_status", "Current workflow stage(s), owners, due dates and risk flags.", _REF,
         _get_workflow_status),
    Tool("get_po_references", "ERP purchase orders and spend linked to a contract.", _REF, _get_po_references),
    Tool("search_contract_clauses", "Semantic search over contract documents (current versions only).",
         {"type": "object", "properties": {"query": {"type": "string"}, "reference": {"type": "string"},
                                           "k": {"type": "integer", "default": 5}}, "required": ["query"]},
         _search_clauses, tags=["rag"]),
]}


def invoke(db: Session, user: User, name: str, arguments: dict) -> Any:
    tool = TOOLS.get(name)
    if not tool:
        raise HTTPException(404, f"Unknown tool {name}")
    allowed = set(tool.input_schema.get("properties", {}))
    unknown = set(arguments) - allowed
    if unknown:
        raise HTTPException(422, f"Unknown arguments: {sorted(unknown)}")
    return tool.handler(db, user, **arguments)
