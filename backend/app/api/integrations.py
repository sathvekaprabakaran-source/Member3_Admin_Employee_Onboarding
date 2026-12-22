from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.core.security import ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.database import get_db
from app.integrations.member1_client import Member1Client
from app.integrations.member2_client import Member2Client
from app.models import Candidate, CandidateHistory, User
from app.schemas.schemas import (
    Member1CandidateIngestPayload,
    Member2AssessmentIngestPayload,
)
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification

router = APIRouter(prefix="/integrations", tags=["Member 1 & Member 2 Integrations"])


@router.get("/status")
def integration_status(_: User = Depends(get_current_user)):
    """Report current integration mode (mock vs live) and configured endpoints without leaking keys."""
    return {
        "mode": "mock" if settings.USE_MOCK_INTEGRATIONS else "live",
        "member1_base_url": settings.MEMBER1_API_BASE_URL,
        "member1_api_key_configured": bool(settings.MEMBER1_API_KEY),
        "member2_base_url": settings.MEMBER2_API_BASE_URL,
        "member2_api_key_configured": bool(settings.MEMBER2_API_KEY),
        "auto_create_onboarding_on_select": settings.AUTO_CREATE_ONBOARDING_ON_SELECT,
        "note": "Mock integrations are active when USE_MOCK_INTEGRATIONS=true. Real module connections are not yet live.",
    }


@router.post("/member1/candidates")
def ingest_member1_candidate(
    request: Request,
    payload: Member1CandidateIngestPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    """Push/webhook endpoint for Member 1 to send candidate profile & AI resume screening results."""
    cand = db.query(Candidate).filter(Candidate.external_candidate_id == payload.candidate_id).first()
    created = False
    if not cand:
        cand = Candidate(
            external_candidate_id=payload.candidate_id,
            source_system="member1_api",
            full_name=payload.full_name,
            email=str(payload.email),
            phone=payload.phone,
            applied_position=payload.applied_position,
            department=payload.department,
            final_selection_status="Shortlisted" if payload.screening_result == "Shortlisted" else "Under Review",
        )
        db.add(cand)
        created = True

    cand.full_name = payload.full_name
    cand.email = str(payload.email)
    cand.phone = payload.phone
    cand.applied_position = payload.applied_position
    cand.department = payload.department
    cand.resume_filename = payload.resume_filename
    cand.resume_url = payload.resume_url
    cand.resume_summary = payload.resume_summary
    cand.experience_years = payload.experience_years
    cand.skills_json = payload.skills
    cand.m1_screening_score = payload.screening_score
    cand.m1_screening_result = payload.screening_result
    cand.m1_screened_at = payload.screened_at or datetime.now(timezone.utc)
    cand.m1_raw_payload = payload.model_dump(mode="json")
    db.flush()

    db.add(
        CandidateHistory(
            candidate_id=cand.id,
            source_module="member1",
            action="Screening Data Ingested",
            new_value=f"{payload.screening_result} ({payload.screening_score}%)",
            actor_email=current_user.email,
        )
    )
    db.commit()
    db.refresh(cand)

    log_audit(
        db,
        user=current_user,
        action="MEMBER1_CANDIDATE_INGESTED",
        entity_type="candidate",
        entity_id=cand.external_candidate_id,
        details={"created": created, "score": payload.screening_score},
        ip_address=request.client.host if request.client else None,
    )
    return {"message": "Member 1 candidate data synced", "created": created, "candidate_id": cand.external_candidate_id}


@router.post("/member2/assessments")
def ingest_member2_assessment(
    request: Request,
    payload: Member2AssessmentIngestPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    """Push/webhook endpoint for Member 2 to send practical assessment & AI code evaluation results."""
    cand = db.query(Candidate).filter(Candidate.external_candidate_id == payload.candidate_id).first()
    if not cand:
        cand = Candidate(
            external_candidate_id=payload.candidate_id,
            source_system="member2_api",
            full_name=f"Candidate {payload.candidate_id}",
            email=f"{payload.candidate_id.lower()}@pending.local",
            applied_position="Pending Sync from Member 1",
            department="Unassigned",
            final_selection_status="Under Review",
        )
        db.add(cand)
        db.flush()

    cand.m2_assessment_status = payload.assessment_status
    cand.m2_code_eval_score = payload.code_evaluation_score
    cand.m2_assessment_result = payload.assessment_result
    cand.m2_assessed_at = payload.assessed_at or datetime.now(timezone.utc)
    cand.m2_raw_payload = payload.model_dump(mode="json")

    if payload.assessment_status == "Completed" and cand.final_selection_status in ("Under Review", "Shortlisted"):
        cand.final_selection_status = "Assessment Completed"

    db.add(
        CandidateHistory(
            candidate_id=cand.id,
            source_module="member2",
            action="Assessment Data Ingested",
            new_value=f"{payload.assessment_result} ({payload.code_evaluation_score})",
            remarks=payload.feedback_summary,
            actor_email=current_user.email,
        )
    )
    db.commit()
    db.refresh(cand)

    log_audit(
        db,
        user=current_user,
        action="MEMBER2_ASSESSMENT_INGESTED",
        entity_type="candidate",
        entity_id=cand.external_candidate_id,
        details={"result": payload.assessment_result, "score": payload.code_evaluation_score},
        ip_address=request.client.host if request.client else None,
    )
    return {"message": "Member 2 assessment data synced", "candidate_id": cand.external_candidate_id}


@router.post("/sync")
async def sync_from_external_modules(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    """Pull candidates from Member 1 and assessments from Member 2 (uses mock clients if configured)."""
    m1_res = await Member1Client().fetch_screened_candidates()
    m2_res = await Member2Client().fetch_assessment_results()

    m1_synced = 0
    for item in m1_res.get("items", []):
        cid = item.get("candidate_id")
        if not cid:
            continue
        cand = db.query(Candidate).filter(Candidate.external_candidate_id == cid).first()
        if not cand:
            cand = Candidate(
                external_candidate_id=cid,
                source_system=m1_res.get("source", "member1"),
                full_name=item.get("full_name", cid),
                email=item.get("email", f"{cid.lower()}@example.com"),
                phone=item.get("phone"),
                applied_position=item.get("applied_position", "General"),
                department=item.get("department", "Engineering"),
                resume_filename=item.get("resume_filename"),
                resume_summary=item.get("resume_summary"),
                experience_years=item.get("experience_years"),
                skills_json=item.get("skills"),
                m1_screening_score=item.get("screening_score"),
                m1_screening_result=item.get("screening_result"),
                final_selection_status="Shortlisted" if item.get("screening_result") == "Shortlisted" else "Under Review",
            )
            db.add(cand)
            m1_synced += 1
        else:
            cand.m1_screening_score = item.get("screening_score", cand.m1_screening_score)
            cand.m1_screening_result = item.get("screening_result", cand.m1_screening_result)
    db.commit()

    m2_synced = 0
    for item in m2_res.get("items", []):
        cid = item.get("candidate_id")
        if not cid:
            continue
        cand = db.query(Candidate).filter(Candidate.external_candidate_id == cid).first()
        if cand:
            cand.m2_assessment_status = item.get("assessment_status", cand.m2_assessment_status)
            cand.m2_code_eval_score = item.get("code_evaluation_score", cand.m2_code_eval_score)
            cand.m2_assessment_result = item.get("assessment_result", cand.m2_assessment_result)
            m2_synced += 1
    db.commit()

    create_notification(
        db,
        title="Integration Sync Complete",
        message=f"Synced {m1_synced} new Member 1 candidate(s) and updated {m2_synced} Member 2 assessment(s) ({m1_res['mode']} mode).",
        category="integration",
        target_role=ROLE_HR_ADMIN,
    )
    log_audit(
        db,
        user=current_user,
        action="INTEGRATION_SYNC_EXECUTED",
        entity_type="integration",
        entity_id=m1_res["mode"],
        details={"m1_new": m1_synced, "m2_updated": m2_synced, "m1_error": m1_res.get("error"), "m2_error": m2_res.get("error")},
        ip_address=request.client.host if request.client else None,
    )
    return {
        "mode": m1_res["mode"],
        "member1_new_candidates": m1_synced,
        "member1_error": m1_res.get("error"),
        "member2_updated_assessments": m2_synced,
        "member2_error": m2_res.get("error"),
    }
