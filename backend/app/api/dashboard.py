from collections import defaultdict
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models import (
    AuditLog,
    Candidate,
    Department,
    Employee,
    EmployeeDocument,
    OfferLetter,
    Onboarding,
    OnboardingTask,
    User,
)

router = APIRouter(prefix="/dashboard", tags=["Admin Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    department: Optional[str] = Query(None, description="Filter by department name"),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cand_q = db.query(Candidate)
    emp_q = db.query(Employee)
    ob_q = db.query(Onboarding)
    doc_q = db.query(EmployeeDocument)
    offer_q = db.query(OfferLetter)

    if department:
        dept_obj = db.query(Department).filter(Department.name == department).first()
        cand_q = cand_q.filter(Candidate.department == department)
        offer_q = offer_q.filter(OfferLetter.department == department)
        if dept_obj:
            emp_q = emp_q.filter(Employee.department_id == dept_obj.id)
        else:
            emp_q = emp_q.filter(Employee.id == -1)

    if date_from:
        dt_from = datetime.combine(date_from, datetime.min.time())
        cand_q = cand_q.filter(Candidate.created_at >= dt_from)
        offer_q = offer_q.filter(OfferLetter.created_at >= dt_from)
    if date_to:
        dt_to = datetime.combine(date_to, datetime.max.time())
        cand_q = cand_q.filter(Candidate.created_at <= dt_to)
        offer_q = offer_q.filter(OfferLetter.created_at <= dt_to)

    candidates = cand_q.all()
    employees = emp_q.all()
    onboardings = ob_q.all()
    documents = doc_q.all()
    offers = offer_q.all()

    total_candidates = len(candidates)
    shortlisted = sum(
        1 for c in candidates if c.m1_screening_result == "Shortlisted" or c.final_selection_status == "Shortlisted"
    )
    assessment_completed = sum(1 for c in candidates if c.m2_assessment_status == "Completed")
    selected = sum(
        1 for c in candidates if c.final_selection_status in ("Selected", "Converted to Employee")
    )

    total_employees = len(employees)
    active_employees = sum(1 for e in employees if e.employment_status == "Active")

    pending_onboarding = sum(1 for o in onboardings if o.status in ("Pending", "In Progress"))
    completed_onboarding = sum(1 for o in onboardings if o.status == "Completed")

    pending_doc_verification = sum(
        1 for d in documents if d.status in ("Uploaded", "Processing", "Pending Review", "Re-upload Required")
    )

    offers_generated = len(offers)
    offers_accepted = sum(1 for o in offers if o.status == "Accepted")
    offers_rejected = sum(1 for o in offers if o.status == "Rejected")

    # Charts
    recruitment_pipeline = [
        {"stage": "Total Candidates", "count": total_candidates},
        {"stage": "Shortlisted", "count": shortlisted},
        {"stage": "Assessment Done", "count": assessment_completed},
        {"stage": "Selected", "count": selected},
        {"stage": "Offers Accepted", "count": offers_accepted},
        {"stage": "Active Employees", "count": active_employees},
    ]

    # Department-wise employee distribution
    dept_counts = defaultdict(int)
    dept_name_map = {d.id: d.name for d in db.query(Department).all()}
    for e in employees:
        dname = dept_name_map.get(e.department_id, "Unassigned")
        dept_counts[dname] += 1
    department_distribution = [{"department": k, "employees": v} for k, v in sorted(dept_counts.items())]

    # Monthly hiring stats / growth from employee joining_date
    monthly_hires = defaultdict(int)
    for e in employees:
        ref_date = e.joining_date or (e.created_at.date() if e.created_at else date.today())
        key = ref_date.strftime("%Y-%m")
        monthly_hires[key] += 1
    running = 0
    monthly_hiring = []
    for m in sorted(monthly_hires.keys()):
        running += monthly_hires[m]
        monthly_hiring.append({"month": m, "hires": monthly_hires[m], "total_employees": running})

    # Onboarding progress breakdown
    ob_status_counts = defaultdict(int)
    for o in onboardings:
        ob_status_counts[o.status] += 1
    onboarding_stats = [{"status": k, "count": v} for k, v in ob_status_counts.items()]

    # Document verification stats
    doc_status_counts = defaultdict(int)
    for d in documents:
        doc_status_counts[d.status] += 1
    document_stats = [{"status": k, "count": v} for k, v in doc_status_counts.items()]

    # Offer acceptance stats
    offer_status_counts = defaultdict(int)
    for o in offers:
        offer_status_counts[o.status] += 1
    offer_stats = [{"status": k, "count": v} for k, v in offer_status_counts.items()]

    # Pending tasks (upcoming or overdue)
    today = date.today()
    pending_tasks_q = (
        db.query(OnboardingTask)
        .filter(OnboardingTask.status.in_(["Pending", "In Progress", "Blocked"]))
        .order_by(OnboardingTask.due_date.asc())
        .limit(8)
        .all()
    )
    pending_tasks = [
        {
            "id": t.id,
            "onboarding_id": t.onboarding_id,
            "title": t.title,
            "category": t.category,
            "status": t.status,
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "is_overdue": bool(t.due_date and t.due_date < today),
        }
        for t in pending_tasks_q
    ]

    # Recent activity from audit log
    recent_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(10).all()
    recent_activities = [
        {
            "id": a.id,
            "action": a.action,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "user_email": a.user_email,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in recent_logs
    ]

    return {
        "kpis": {
            "total_candidates": total_candidates,
            "shortlisted_candidates": shortlisted,
            "assessment_completed": assessment_completed,
            "selected_candidates": selected,
            "total_employees": total_employees,
            "active_employees": active_employees,
            "pending_onboarding": pending_onboarding,
            "completed_onboarding": completed_onboarding,
            "pending_document_verification": pending_doc_verification,
            "offers_generated": offers_generated,
            "offers_accepted": offers_accepted,
            "offers_rejected": offers_rejected,
        },
        "charts": {
            "recruitment_pipeline": recruitment_pipeline,
            "monthly_hiring": monthly_hiring,
            "department_distribution": department_distribution,
            "onboarding_stats": onboarding_stats,
            "document_stats": document_stats,
            "offer_stats": offer_stats,
        },
        "pending_tasks": pending_tasks,
        "recent_activities": recent_activities,
        "data_source_note": "Computed live from database records.",
    }
