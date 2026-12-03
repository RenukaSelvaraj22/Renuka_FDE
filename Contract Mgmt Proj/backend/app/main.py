"""NorthSar Contract Lifecycle Management API — composition root.

Every business capability lives in its own module under app/modules/<name>/ (models, service,
router). This file only wires them together.
"""
import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.db.models  # noqa: F401  (register all ORM models)
from app.core.config import settings
from app.modules.approvals.router import router as approvals_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.contracts.router import router as contracts_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.documents.router import router as documents_router
from app.modules.existing_contracts.router import router as existing_contracts_router
from app.modules.mcp_tools.router import router as mcp_router
from app.modules.new_contracts.router import router as new_contracts_router
from app.modules.notifications.router import router as notifications_router
from app.modules.notifications.scheduler import alert_loop
from app.modules.rag.router import router as rag_router
from app.modules.suppliers.router import router as suppliers_router
from app.modules.workflows.router import router as workflows_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(alert_loop())  # 90/60/30-day renewal alert scanner
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(title=settings.app_name, version="0.1.0-mvp", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

api = APIRouter(prefix=settings.api_prefix)
for r in (
    auth_router,                 # Auth & role-based access
    audit_router,                # Auditing
    suppliers_router,
    contracts_router,            # Contract registry (read model)
    new_contracts_router,        # New contracts
    existing_contracts_router,   # Existing contracts: renewal & termination
    workflows_router,            # Workflow engine (stages, SLAs, iterations)
    approvals_router,            # Human decision gates
    documents_router,            # Versioned document store
    notifications_router,        # 90/60/30 alerts
    dashboard_router,            # Home screen: due soon / awaiting action / at risk
    mcp_router,                  # MCP tools
    rag_router,                  # RAG orchestration (extension point)
):
    api.include_router(r)
app.include_router(api)


@app.get("/health", tags=["Ops"])
def health():
    return {"status": "ok"}
