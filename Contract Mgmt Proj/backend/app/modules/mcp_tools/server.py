"""Native MCP server (stdio) exposing the same read-only tools.

Run:   pip install "mcp>=1.2"  &&  python -m app.modules.mcp_tools.server
Env:   MCP_SERVICE_USER_EMAIL - the identity the agent acts as (default: the read-only auditor).
       Tools only ever return what that user is allowed to see.
"""
import json
import os

from sqlalchemy import select

from app.core.database import SessionLocal
from app.modules.audit.service import record_audit
from app.modules.auth.models import User
from app.modules.mcp_tools.registry import TOOLS, invoke


def build_server():
    from mcp.server.fastmcp import FastMCP  # optional dependency

    mcp = FastMCP("northsar-clm")
    service_email = os.getenv("MCP_SERVICE_USER_EMAIL", "audit.reader@northsar.example")

    def make(tool_name: str):
        def _call(**kwargs) -> str:
            with SessionLocal() as db:
                user = db.scalar(select(User).where(User.email == service_email))
                if not user:
                    raise RuntimeError(f"MCP service user {service_email} not found")
                result = invoke(db, user, tool_name, {k: v for k, v in kwargs.items() if v is not None})
                record_audit(db, actor_id=user.id, action="mcp.tool_called", entity_type="mcp_tool",
                             entity_id=None, details={"tool": tool_name, "arguments": kwargs, "via": "stdio"})
                db.commit()
                return json.dumps(result, default=str)
        return _call

    # Explicit typed wrappers so FastMCP can derive JSON schemas from the signatures
    @mcp.tool(description=TOOLS["list_due_renewals"].description)
    def list_due_renewals(horizon_days: int = 90) -> str:
        return make("list_due_renewals")(horizon_days=horizon_days)

    @mcp.tool(description=TOOLS["get_contract"].description)
    def get_contract(reference: str) -> str:
        return make("get_contract")(reference=reference)

    @mcp.tool(description=TOOLS["get_contract_obligations"].description)
    def get_contract_obligations(reference: str) -> str:
        return make("get_contract_obligations")(reference=reference)

    @mcp.tool(description=TOOLS["get_workflow_status"].description)
    def get_workflow_status(reference: str) -> str:
        return make("get_workflow_status")(reference=reference)

    @mcp.tool(description=TOOLS["get_po_references"].description)
    def get_po_references(reference: str) -> str:
        return make("get_po_references")(reference=reference)

    @mcp.tool(description=TOOLS["search_contract_clauses"].description)
    def search_contract_clauses(query: str, reference: str | None = None, k: int = 5) -> str:
        return make("search_contract_clauses")(query=query, reference=reference, k=k)

    return mcp


if __name__ == "__main__":
    build_server().run()
