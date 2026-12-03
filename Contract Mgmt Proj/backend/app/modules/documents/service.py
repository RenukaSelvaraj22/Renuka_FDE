"""Versioned document store (MVP: local filesystem 'synthetic document store').

Production: swap `_write_blob` for SharePoint (Graph API) or Azure Blob with WORM retention;
the metadata/version rules below stay identical.
"""
import hashlib
import logging
import re
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.audit.service import record_audit
from app.modules.auth.models import User
from app.modules.contracts.models import Contract
from app.modules.documents.models import DocumentVersion
from app.modules.workflows import engine

log = logging.getLogger("clm.documents")

ALLOWED = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
}
KINDS = {"DRAFT", "REDLINE", "EXECUTED", "NOTICE"}
MAX_BYTES = 15 * 1024 * 1024


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).name)[:120]


def _write_blob(contract: Contract, version_no: int, file_name: str, data: bytes) -> Path:
    folder = Path(settings.document_store_path) / contract.reference
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"v{version_no:03d}__{_safe_name(file_name)}"
    path.write_bytes(data)
    return path


def store_version(
    db: Session,
    contract: Contract,
    user: User,
    *,
    file_name: str,
    data: bytes,
    kind: str,
    change_summary: str | None,
    uploaded_at: datetime | None = None,
    ingest: bool = True,
) -> DocumentVersion:
    suffix = Path(file_name).suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only .docx and .pdf are accepted")
    if kind not in KINDS:
        raise HTTPException(422, f"kind must be one of {sorted(KINDS)}")
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File exceeds 15 MB")

    # Serialise version numbering per contract
    db.execute(select(Contract.id).where(Contract.id == contract.id).with_for_update())
    next_no = (db.scalar(select(func.max(DocumentVersion.version_no))
                         .where(DocumentVersion.contract_id == contract.id)) or 0) + 1
    path = _write_blob(contract, next_no, file_name, data)
    sha = hashlib.sha256(data).hexdigest()

    db.execute(update(DocumentVersion).where(DocumentVersion.contract_id == contract.id,
                                             DocumentVersion.is_current.is_(True)).values(is_current=False))
    wf = engine.active_workflow(db, contract.id)
    version = DocumentVersion(
        contract_id=contract.id, version_no=next_no, kind=kind, file_name=_safe_name(file_name),
        storage_path=str(path), mime_type=ALLOWED[suffix], size_bytes=len(data), sha256=sha,
        change_summary=change_summary, is_current=True, workflow_id=wf.id if wf else None, uploaded_by=user.id,
    )
    if uploaded_at:
        version.uploaded_at = uploaded_at
    db.add(version)
    db.flush()
    record_audit(db, actor_id=user.id, action="document.version_added", entity_type="document_version",
                 entity_id=version.id, contract_id=contract.id,
                 details={"version_no": next_no, "kind": kind, "sha256": sha, "file": version.file_name,
                          "workflow_id": version.workflow_id})
    if ingest:
        try:
            from app.modules.rag.service import ingest_version

            with db.begin_nested():  # savepoint: an indexing failure can't poison the upload
                ingest_version(db, version)
        except Exception as exc:  # RAG indexing must never block the governed record
            log.warning("RAG ingestion failed for version %s: %s", version.id, exc)
    return version
