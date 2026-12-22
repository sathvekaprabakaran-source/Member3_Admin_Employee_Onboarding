from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.core.security import ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.database import get_db
from app.models import Candidate, OfferLetter, User
from app.schemas.schemas import OfferLetterCreate, OfferLetterOut, OfferLetterStatusUpdate
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification
from app.services.offer_service import (
    DEFAULT_TERMS_PLACEHOLDER,
    build_offer_mapping,
    generate_offer_docx,
    generate_offer_pdf,
    get_offer_file_path,
)
from app.services.onboarding_service import advance_stage_if_exists, create_onboarding_with_tasks

router = APIRouter(prefix="/offers", tags=["Automated Offer Letters"])

VALID_OFFER_STATUSES = ["Draft", "Generated", "Sent", "Accepted", "Rejected", "Expired"]


def _next_offer_number(db: Session) -> str:
    year = date.today().year
    count = db.query(OfferLetter).count() + 1
    while True:
        num = f"OFR-{year}-{count:04d}"
        if not db.query(OfferLetter).filter(OfferLetter.offer_number == num).first():
            return num
        count += 1


@router.get("", response_model=List[OfferLetterOut])
def list_offers(
    status_filter: Optional[str] = Query(None, alias="status"),
    candidate_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    q = db.query(OfferLetter)
    if status_filter:
        q = q.filter(OfferLetter.status == status_filter)
    if candidate_id is not None:
        q = q.filter(OfferLetter.candidate_id == candidate_id)
    return q.order_by(OfferLetter.created_at.desc()).all()


@router.get("/{offer_id}", response_model=OfferLetterOut)
def get_offer(
    offer_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    offer = db.query(OfferLetter).filter(OfferLetter.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer letter not found")
    return offer


@router.get("/{offer_id}/preview")
def preview_offer(
    offer_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    offer = db.query(OfferLetter).filter(OfferLetter.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer letter not found")
    return {"offer": OfferLetterOut.model_validate(offer), "fields": build_offer_mapping(offer)}


@router.post("", response_model=OfferLetterOut, status_code=status.HTTP_201_CREATED)
def create_offer(
    request: Request,
    payload: OfferLetterCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")

    existing_versions = db.query(OfferLetter).filter(OfferLetter.candidate_id == cand.id).count()
    offer = OfferLetter(
        offer_number=_next_offer_number(db),
        version=existing_versions + 1,
        candidate_id=cand.id,
        employee_id=payload.employee_id,
        candidate_name=cand.full_name,
        candidate_email=cand.email,
        designation=payload.designation,
        department=payload.department,
        joining_date=payload.joining_date,
        salary_annual=payload.salary_annual,
        salary_currency=payload.salary_currency,
        salary_breakdown=payload.salary_breakdown,
        reporting_manager_name=payload.reporting_manager_name,
        work_location=payload.work_location or "Head Office / Hybrid",
        terms_and_conditions=payload.terms_and_conditions or DEFAULT_TERMS_PLACEHOLDER,
        company_details={
            "name": settings.COMPANY_NAME,
            "address": settings.COMPANY_ADDRESS,
            "email": settings.COMPANY_EMAIL,
            "phone": settings.COMPANY_PHONE,
        },
        status="Draft",
        created_by_id=current_user.id,
        expires_at=payload.expires_at,
    )
    db.add(offer)
    db.flush()

    if payload.generate_files:
        offer.docx_filename = generate_offer_docx(offer)
        offer.pdf_filename = generate_offer_pdf(offer)
        offer.status = "Generated"
        advance_stage_if_exists(db, cand.id, "Offer Letter Generated", current_user.email)

    db.commit()
    db.refresh(offer)

    log_audit(
        db,
        user=current_user,
        action="OFFER_LETTER_CREATED",
        entity_type="offer_letter",
        entity_id=offer.offer_number,
        details={"candidate": cand.external_candidate_id, "version": offer.version, "status": offer.status},
        ip_address=request.client.host if request.client else None,
    )
    return offer


@router.post("/{offer_id}/generate", response_model=OfferLetterOut)
def regenerate_offer_files(
    offer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    offer = db.query(OfferLetter).filter(OfferLetter.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer letter not found")
    offer.docx_filename = generate_offer_docx(offer)
    offer.pdf_filename = generate_offer_pdf(offer)
    if offer.status == "Draft":
        offer.status = "Generated"
    db.commit()
    db.refresh(offer)
    advance_stage_if_exists(db, offer.candidate_id, "Offer Letter Generated", current_user.email)
    return offer


@router.patch("/{offer_id}/status", response_model=OfferLetterOut)
def update_offer_status(
    offer_id: int,
    request: Request,
    payload: OfferLetterStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    if payload.status not in VALID_OFFER_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid offer status. Allowed: {', '.join(VALID_OFFER_STATUSES)}")
    offer = db.query(OfferLetter).filter(OfferLetter.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer letter not found")

    prev = offer.status
    offer.status = payload.status
    offer.response_notes = payload.response_notes
    now = datetime.now(timezone.utc)
    if payload.status == "Sent":
        offer.sent_at = now
        advance_stage_if_exists(db, offer.candidate_id, "Offer Letter Sent", current_user.email)
    elif payload.status in ("Accepted", "Rejected"):
        offer.responded_at = now
        if payload.status == "Accepted":
            cand = db.query(Candidate).filter(Candidate.id == offer.candidate_id).first()
            if cand:
                create_onboarding_with_tasks(db, candidate=cand, assigned_hr_id=current_user.id)
                advance_stage_if_exists(db, cand.id, "Offer Accepted", current_user.email)

    db.commit()
    db.refresh(offer)

    create_notification(
        db,
        title=f"Offer {payload.status}",
        message=f"Offer {offer.offer_number} for {offer.candidate_name} moved from {prev} to {payload.status}.",
        category="offer",
        target_role=ROLE_HR_ADMIN,
        entity_type="offer",
        entity_id=offer.id,
    )
    log_audit(
        db,
        user=current_user,
        action="OFFER_STATUS_UPDATED",
        entity_type="offer_letter",
        entity_id=offer.offer_number,
        details={"previous": prev, "new": payload.status},
        ip_address=request.client.host if request.client else None,
    )
    return offer


@router.get("/{offer_id}/download/{fmt}")
def download_offer_file(
    offer_id: int,
    fmt: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    offer = db.query(OfferLetter).filter(OfferLetter.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer letter not found")
    fmt_lower = fmt.lower()
    if fmt_lower == "pdf":
        fname = offer.pdf_filename or generate_offer_pdf(offer)
        offer.pdf_filename = fname
        db.commit()
        media_type = "application/pdf"
    elif fmt_lower == "docx":
        fname = offer.docx_filename or generate_offer_docx(offer)
        offer.docx_filename = fname
        db.commit()
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        raise HTTPException(status_code=400, detail="Format must be 'pdf' or 'docx'")

    path = get_offer_file_path(fname)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Generated offer file not found on disk")
    return FileResponse(path=str(path), media_type=media_type, filename=f"{offer.offer_number}_v{offer.version}.{fmt_lower}")
