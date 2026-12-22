from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.security import ROLE_DOC_OFFICER, ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.database import get_db
from app.models import Candidate, DocumentVerification, Employee, EmployeeDocument, User
from app.schemas.schemas import DocumentDetailOut, DocumentOut, DocumentVerifyRequest
from app.services.audit_service import log_audit
from app.services.document_service import (
    DOCUMENT_CATEGORIES,
    DOCUMENT_STATUSES,
    REQUIRED_DOCUMENT_CATEGORIES,
    get_document_file_path,
    process_and_store_upload,
)
from app.services.notification_service import create_notification

router = APIRouter(prefix="/documents", tags=["Smart Document Management & Verification"])


def _enrich_doc(doc: EmployeeDocument, emp_map: dict, cand_map: dict) -> DocumentOut:
    out = DocumentOut.model_validate(doc)
    out.employee_name = emp_map.get(doc.employee_id)
    out.candidate_name = cand_map.get(doc.candidate_id)
    return out


@router.get("/meta")
def document_metadata(_: User = Depends(get_current_user)):
    return {
        "categories": DOCUMENT_CATEGORIES,
        "required_categories": REQUIRED_DOCUMENT_CATEGORIES,
        "statuses": DOCUMENT_STATUSES,
        "policy_notice": (
            "Text extraction and duplicate detection assist reviewers only. "
            "Important identity documents and certificates are NEVER auto-authenticated; "
            "human verification by an authorized officer or HR is mandatory."
        ),
    }


@router.get("", response_model=List[DocumentOut])
def list_documents(
    employee_id: Optional[int] = Query(None),
    candidate_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DOC_OFFICER])),
):
    q = db.query(EmployeeDocument)
    if employee_id is not None:
        q = q.filter(EmployeeDocument.employee_id == employee_id)
    if candidate_id is not None:
        q = q.filter(EmployeeDocument.candidate_id == candidate_id)
    if category:
        q = q.filter(EmployeeDocument.category == category)
    if status_filter:
        q = q.filter(EmployeeDocument.status == status_filter)

    docs = q.order_by(EmployeeDocument.created_at.desc()).all()
    emp_map = {e.id: e.full_name for e in db.query(Employee).all()}
    cand_map = {c.id: c.full_name for c in db.query(Candidate).all()}
    return [_enrich_doc(d, emp_map, cand_map) for d in docs]


@router.get("/checklist/{employee_id}")
def get_required_checklist(
    employee_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DOC_OFFICER])),
):
    docs = db.query(EmployeeDocument).filter(EmployeeDocument.employee_id == employee_id).all()
    checklist = []
    for cat in REQUIRED_DOCUMENT_CATEGORIES:
        cat_docs = [d for d in docs if d.category == cat]
        verified = any(d.status == "Verified by HR" for d in cat_docs)
        uploaded = len(cat_docs) > 0
        checklist.append(
            {
                "category": cat,
                "uploaded": uploaded,
                "verified": verified,
                "latest_status": cat_docs[0].status if cat_docs else "Missing",
                "count": len(cat_docs),
            }
        )
    return {
        "employee_id": employee_id,
        "checklist": checklist,
        "verified_count": sum(1 for c in checklist if c["verified"]),
        "required_count": len(REQUIRED_DOCUMENT_CATEGORIES),
    }


@router.post("/upload", response_model=DocumentDetailOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    category: str = Form(...),
    employee_id: Optional[int] = Form(None),
    candidate_id: Optional[int] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DOC_OFFICER])),
):
    if category not in DOCUMENT_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid document category. Allowed: {', '.join(DOCUMENT_CATEGORIES)}",
        )
    if employee_id is not None and not db.query(Employee).filter(Employee.id == employee_id).first():
        raise HTTPException(status_code=404, detail="Employee not found")
    if candidate_id is not None and not db.query(Candidate).filter(Candidate.id == candidate_id).first():
        raise HTTPException(status_code=404, detail="Candidate not found")

    info = await process_and_store_upload(file)

    # SHA-256 duplicate detection
    dup = (
        db.query(EmployeeDocument)
        .filter(EmployeeDocument.sha256_hash == info["sha256_hash"])
        .first()
    )
    warnings = list(info["extraction_warnings"])
    if dup:
        warnings.insert(0, f"Duplicate file detected: matches existing document #{dup.id} ({dup.original_filename}).")

    doc = EmployeeDocument(
        employee_id=employee_id,
        candidate_id=candidate_id,
        category=category,
        original_filename=info["original_filename"],
        stored_filename=info["stored_filename"],
        file_extension=info["file_extension"],
        mime_type=info["mime_type"],
        file_size_bytes=info["file_size_bytes"],
        sha256_hash=info["sha256_hash"],
        is_duplicate=dup is not None,
        duplicate_of_id=dup.id if dup else None,
        extracted_text=info["extracted_text"],
        extracted_metadata=info["extracted_metadata"],
        extraction_warnings=warnings,
        status="Pending Review",
        uploaded_by_id=current_user.id,
    )
    db.add(doc)
    db.flush()

    db.add(
        DocumentVerification(
            document_id=doc.id,
            reviewer_id=current_user.id,
            reviewer_email=current_user.email,
            previous_status="Uploaded",
            new_status="Pending Review",
            comments="File uploaded and queued for mandatory human verification.",
        )
    )
    db.commit()
    db.refresh(doc)

    create_notification(
        db,
        title="Document Pending Verification",
        message=f"'{doc.original_filename}' ({doc.category}) requires review.",
        category="document",
        target_role=ROLE_DOC_OFFICER,
        entity_type="document",
        entity_id=doc.id,
    )
    log_audit(
        db,
        user=current_user,
        action="DOCUMENT_UPLOADED",
        entity_type="document",
        entity_id=doc.id,
        details={
            "category": doc.category,
            "filename": doc.original_filename,
            "is_duplicate": doc.is_duplicate,
            "sha256": doc.sha256_hash[:16],
        },
        ip_address=request.client.host if request.client else None,
    )
    emp_map = {e.id: e.full_name for e in db.query(Employee).all()}
    cand_map = {c.id: c.full_name for c in db.query(Candidate).all()}
    base = _enrich_doc(doc, emp_map, cand_map)
    return DocumentDetailOut(**base.model_dump(), verifications=doc.verifications)


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DOC_OFFICER])),
):
    doc = db.query(EmployeeDocument).filter(EmployeeDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    emp_map = {e.id: e.full_name for e in db.query(Employee).all()}
    cand_map = {c.id: c.full_name for c in db.query(Candidate).all()}
    base = _enrich_doc(doc, emp_map, cand_map)
    return DocumentDetailOut(**base.model_dump(), verifications=doc.verifications)


@router.get("/{document_id}/download")
def download_document(
    document_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DOC_OFFICER])),
):
    doc = db.query(EmployeeDocument).filter(EmployeeDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    path = get_document_file_path(doc.stored_filename)
    return FileResponse(
        path=str(path),
        media_type=doc.mime_type,
        filename=doc.original_filename,
    )


@router.patch("/{document_id}/verify", response_model=DocumentDetailOut)
def verify_document(
    document_id: int,
    request: Request,
    payload: DocumentVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DOC_OFFICER])),
):
    if payload.status not in DOCUMENT_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid verification status. Allowed: {', '.join(DOCUMENT_STATUSES)}",
        )
    doc = db.query(EmployeeDocument).filter(EmployeeDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    prev = doc.status
    doc.status = payload.status
    doc.reviewer_comments = payload.comments
    doc.reviewed_by_id = current_user.id
    doc.reviewed_at = datetime.now(timezone.utc)

    db.add(
        DocumentVerification(
            document_id=doc.id,
            reviewer_id=current_user.id,
            reviewer_email=current_user.email,
            previous_status=prev,
            new_status=payload.status,
            comments=payload.comments,
        )
    )
    db.commit()
    db.refresh(doc)

    create_notification(
        db,
        title=f"Document {payload.status}",
        message=f"'{doc.original_filename}' ({doc.category}) updated from {prev} to {payload.status}.",
        category="document",
        target_role=ROLE_HR_ADMIN,
        entity_type="document",
        entity_id=doc.id,
    )
    log_audit(
        db,
        user=current_user,
        action="DOCUMENT_VERIFICATION_UPDATED",
        entity_type="document",
        entity_id=doc.id,
        details={"previous": prev, "new": payload.status, "comments": payload.comments},
        ip_address=request.client.host if request.client else None,
    )
    emp_map = {e.id: e.full_name for e in db.query(Employee).all()}
    cand_map = {c.id: c.full_name for c in db.query(Candidate).all()}
    base = _enrich_doc(doc, emp_map, cand_map)
    return DocumentDetailOut(**base.model_dump(), verifications=doc.verifications)
