from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.audit.service import record_audit
from app.modules.auth.models import User
from app.modules.auth.rbac import Role, get_current_user
from app.modules.contracts.access import can_view_contract
from app.modules.contracts.models import Contract
from app.modules.contracts.router import load_visible_contract
from app.modules.contracts.schemas import DocumentVersionOut
from app.modules.contracts.service import document_view
from app.modules.documents import service
from app.modules.documents.models import DocumentVersion

router = APIRouter(tags=["Documents & versions"])

UPLOAD_ROLES = {
    "DRAFT": (Role.PROCUREMENT, Role.LEGAL),
    "REDLINE": (Role.PROCUREMENT, Role.LEGAL),
    "EXECUTED": (Role.PROCUREMENT,),
    "NOTICE": (Role.PROCUREMENT,),
}


@router.get("/contracts/{contract_id}/documents", response_model=list[DocumentVersionOut])
def list_versions(contract_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    contract = load_visible_contract(db, contract_id, user)
    docs = db.scalars(select(DocumentVersion).where(DocumentVersion.contract_id == contract.id)
                      .order_by(DocumentVersion.version_no.desc())).all()
    return [document_view(d) for d in docs]


@router.post("/contracts/{contract_id}/documents", response_model=DocumentVersionOut)
async def upload_version(
    contract_id: int,
    file: UploadFile = File(...),
    kind: str = Form("DRAFT"),
    change_summary: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contract = load_visible_contract(db, contract_id, user)
    if not user.has_role(*UPLOAD_ROLES.get(kind, ())):
        raise HTTPException(403, f"Your role cannot upload {kind} versions")
    data = await file.read()
    version = service.store_version(db, contract, user, file_name=file.filename or "document.docx", data=data,
                                    kind=kind, change_summary=change_summary)
    db.commit()
    return document_view(version)


@router.get("/documents/{version_id}/download")
def download(version_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    version = db.get(DocumentVersion, version_id)
    contract = db.get(Contract, version.contract_id) if version else None
    if not version or not contract or not can_view_contract(user, contract):
        raise HTTPException(404, "Document not found")
    record_audit(db, actor_id=user.id, action="document.downloaded", entity_type="document_version",
                 entity_id=version.id, contract_id=contract.id, details={"version_no": version.version_no})
    db.commit()
    return FileResponse(version.storage_path, media_type=version.mime_type, filename=version.file_name)
