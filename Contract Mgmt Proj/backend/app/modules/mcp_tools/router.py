"""HTTP facade over the MCP tool registry (handy for testing and for non-MCP agents).
The native MCP server lives in mcp_tools/server.py and calls the same registry."""
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.audit.service import record_audit
from app.modules.auth.models import User
from app.modules.auth.rbac import get_current_user
from app.modules.mcp_tools.registry import TOOLS, invoke

router = APIRouter(prefix="/mcp", tags=["MCP tools"])


class ToolInfo(BaseModel):
    name: str
    description: str
    input_schema: dict
    read_only: bool


class InvokeRequest(BaseModel):
    arguments: dict[str, Any] = {}


@router.get("/tools", response_model=list[ToolInfo])
def list_tools(_: User = Depends(get_current_user)):
    return [ToolInfo(name=t.name, description=t.description, input_schema=t.input_schema, read_only=t.read_only)
            for t in TOOLS.values()]


@router.post("/tools/{name}")
def call_tool(name: str, body: InvokeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = invoke(db, user, name, body.arguments)
    record_audit(db, actor_id=user.id, action="mcp.tool_called", entity_type="mcp_tool", entity_id=None,
                 details={"tool": name, "arguments": body.arguments})
    db.commit()
    return {"tool": name, "result": result}
