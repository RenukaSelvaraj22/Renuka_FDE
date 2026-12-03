from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.audit.service import record_audit
from app.modules.auth.models import User
from app.modules.auth.rbac import Role, get_current_user, require_roles
from app.modules.documents.models import DocumentVersion
from app.modules.rag import orchestrator, service

router = APIRouter(prefix="/rag", tags=["RAG (extension point)"])


class SearchRequest(BaseModel):
    query: str
    contract_id: int | None = None
    current_only: bool = True
    k: int = 5


@router.post("/search", response_model=list[service.SearchHit])
def search(body: SearchRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    hits = service.search(db, user, body.query, contract_id=body.contract_id,
                          current_only=body.current_only, k=min(body.k, 20))
    record_audit(db, actor_id=user.id, action="rag.search", entity_type="rag", entity_id=None,
                 contract_id=body.contract_id, details={"query": body.query, "hits": len(hits)})
    db.commit()
    return hits


@router.post("/ask", response_model=orchestrator.RagAnswer)
def ask(body: SearchRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return orchestrator.answer(db, user, body.query, contract_id=body.contract_id)


@router.post("/ingest/{version_id}")
def ingest(version_id: int, user: User = Depends(require_roles(Role.ADMIN, Role.PROCUREMENT)),
           db: Session = Depends(get_db)):
    version = db.get(DocumentVersion, version_id)
    if not version:
        raise HTTPException(404, "Document version not found")
    n = service.ingest_version(db, version)
    record_audit(db, actor_id=user.id, action="rag.ingested", entity_type="document_version", entity_id=version.id,
                 contract_id=version.contract_id, details={"chunks": n})
    db.commit()
    return {"document_version_id": version_id, "chunks": n}
