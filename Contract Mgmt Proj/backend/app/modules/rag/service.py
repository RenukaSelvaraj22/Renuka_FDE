"""Ingestion + retrieval over pgvector. Retrieval is always filtered to contracts the caller can see."""
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.contracts.access import visible_contracts_query
from app.modules.contracts.models import Contract
from app.modules.documents.models import DocumentVersion
from app.modules.rag.chunking import chunk_text, extract_text
from app.modules.rag.embeddings import get_embedder
from app.modules.rag.models import DocumentChunk


def ingest_version(db: Session, version: DocumentVersion) -> int:
    text = extract_text(Path(version.storage_path))
    chunks = chunk_text(text)
    db.execute(delete(DocumentChunk).where(DocumentChunk.document_version_id == version.id))
    if not chunks:
        return 0
    vectors = get_embedder().embed([c.content for c in chunks])
    for c, v in zip(chunks, vectors):
        db.add(DocumentChunk(
            document_version_id=version.id, contract_id=version.contract_id, chunk_index=c.index,
            heading=c.heading, content=c.content, embedding=v,
            meta={"version_no": version.version_no, "kind": version.kind, "file_name": version.file_name},
        ))
    return len(chunks)


class SearchHit(BaseModel):
    contract_id: int
    contract_reference: str
    document_version_id: int
    version_no: int
    is_current_version: bool
    heading: str | None
    content: str
    score: float


def search(db: Session, user: User, query: str, *, contract_id: int | None = None,
           current_only: bool = True, k: int = 5) -> list[SearchHit]:
    qvec = get_embedder().embed([query])[0]
    visible_ids = visible_contracts_query(user).with_only_columns(Contract.id).scalar_subquery()
    distance = DocumentChunk.embedding.cosine_distance(qvec)
    stmt = (
        select(DocumentChunk, DocumentVersion, Contract.reference, distance.label("distance"))
        .join(DocumentVersion, DocumentVersion.id == DocumentChunk.document_version_id)
        .join(Contract, Contract.id == DocumentChunk.contract_id)
        .where(DocumentChunk.contract_id.in_(visible_ids))
    )
    if contract_id:
        stmt = stmt.where(DocumentChunk.contract_id == contract_id)
    if current_only:
        stmt = stmt.where(DocumentVersion.is_current.is_(True))
    rows = db.execute(stmt.order_by(distance).limit(k)).all()
    return [
        SearchHit(contract_id=ch.contract_id, contract_reference=ref, document_version_id=v.id, version_no=v.version_no,
                  is_current_version=v.is_current, heading=ch.heading, content=ch.content, score=round(1 - float(d), 4))
        for ch, v, ref, d in rows
    ]
