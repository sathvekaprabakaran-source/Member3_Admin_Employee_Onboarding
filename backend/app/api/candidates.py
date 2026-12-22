import math
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.core.security import ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.database import get_db
from app.models import Candidate, CandidateHistory, Employee, OfferLetter, Onboarding, User
from app.schemas.schemas import (
    CandidateAdminUpdate,
    CandidateDetailOut,
    CandidateOut,
    PaginatedResponse,
)
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification
from app.services.onboarding_service import create_onboarding_with_tasks

router = APIRouter(prefix="/candidates", tags=["Candidate Management"])


@router.get("", response_model=PaginatedResponse)
def list_candidates(
    search: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    position: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Candidate)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Candidate.full_name.ilike(like),
                Candidate.email.ilike(like),
                Candidate.external_candidate_id.ilike(like),
                Candidate.applied_position.ilike(like),
            )
        )
    if department:
        q = q.filter(Candidate.department == department)
    if position:
        q = q.filter(Candidate.applied_position.ilike(f"%{position.strip()}%"))
    if status:
        q = q.filter(Candidate.final_selection_status == status)

    total = q.count()
    items = (
        q.order_by(Candidate.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[CandidateOut.model_validate(i).model_dump() for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/{candidate_id}", response_model=CandidateDetailOut)
def get_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")

    ob = db.query(Onboarding).filter(Onboarding.candidate_id == cand.id).first()
    emp = db.query(Employee).filter(Employee.candidate_id == cand.id).first()
    offer_count = db.query(OfferLetter).filter(OfferLetter.candidate_id == cand.id).count()

    detail = CandidateDetailOut.model_validate(cand)
    detail.has_onboarding = ob is not None
    detail.onboarding_id = ob.id if ob else None
    detail.has_employee = emp is not None
    detail.employee_id = emp.id if emp else None
    detail.offer_count = offer_count
    return detail


@router.patch("/{candidate_id}/admin-status", response_model=CandidateOut)
def update_candidate_admin_status(
    candidate_id: int,
    request: Request,
    payload: CandidateAdminUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    """
    Updates ONLY Member 3 administratively managed fields (selection status, remarks, HR owner).
    Never overwrites Member 1 AI resume screening or Member 2 AI code evaluation results.
    """
    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")

    prev_status = cand.final_selection_status
    if payload.final_selection_status is not None:
        cand.final_selection_status = payload.final_selection_status
        if payload.final_selection_status == "Selected" and not cand.selected_at:
            cand.selected_at = datetime.now(timezone.utc)
        db.add(
            CandidateHistory(
                candidate_id=cand.id,
                source_module="member3",
                action="Administrative Status Updated",
                previous_value=prev_status,
                new_value=payload.final_selection_status,
                remarks=payload.hr_remarks,
                actor_email=current_user.email,
            )
        )
    if payload.hr_remarks is not None:
        cand.hr_remarks = payload.hr_remarks
    if payload.assigned_hr_id is not None:
        cand.assigned_hr_id = payload.assigned_hr_id

    db.commit()
    db.refresh(cand)

    # Auto-create onboarding when configured and candidate transitions to Selected
    if (
        settings.AUTO_CREATE_ONBOARDING_ON_SELECT
        and payload.final_selection_status == "Selected"
        and prev_status != "Selected"
    ):
        ob = create_onboarding_with_tasks(
            db,
            candidate=cand,
            assigned_hr_id=cand.assigned_hr_id or current_user.id,
            internal_notes="Automatically created when candidate was marked Selected.",
        )
        create_notification(
            db,
            title="Onboarding Initiated",
            message=f"Onboarding workflow #{ob.id} created for {cand.full_name}.",
            category="onboarding",
            target_role=ROLE_HR_ADMIN,
            entity_type="onboarding",
            entity_id=ob.id,
        )

    log_audit(
        db,
        user=current_user,
        action="CANDIDATE_ADMIN_STATUS_UPDATED",
        entity_type="candidate",
        entity_id=cand.external_candidate_id,
        details=payload.model_dump(exclude_unset=True),
        ip_address=request.client.host if request.client else None,
    )
    return cand
