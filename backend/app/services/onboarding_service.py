from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models import Candidate, Employee, Onboarding, OnboardingTask

# Standard 11-step enterprise onboarding workflow
DEFAULT_WORKFLOW_STEPS: List[Tuple[int, str, str, str, int]] = [
    (1, "Candidate Selected", "Confirm final selection and initiate onboarding record.", "Selection", 0),
    (2, "Offer Letter Generated", "Prepare and generate DOCX/PDF offer letter from approved template.", "Offer", 2),
    (3, "Offer Letter Sent", "Send generated offer letter to the candidate.", "Offer", 3),
    (4, "Offer Accepted", "Record formal offer acceptance from candidate.", "Offer", 7),
    (5, "Employee Details Collected", "Collect personal, emergency contact, and bank details.", "Details", 10),
    (6, "Documents Uploaded", "Ensure all required onboarding documents are uploaded.", "Documents", 14),
    (7, "Documents Verified", "Document officer / HR completes human verification of uploaded files.", "Verification", 17),
    (8, "HR Approval", "Final HR authorization before provisioning employee account.", "Approval", 19),
    (9, "Department Assignment", "Confirm department, designation, and reporting manager.", "Assignment", 20),
    (10, "Employee Account Created", "Create official employee profile and employee code.", "Provisioning", 21),
    (11, "Onboarding Completed", "Mark onboarding completed and transition employee to Active status.", "Completion", 22),
]


def recalculate_onboarding_progress(db: Session, onboarding: Onboarding) -> Onboarding:
    tasks = db.query(OnboardingTask).filter(OnboardingTask.onboarding_id == onboarding.id).order_by(OnboardingTask.stage_order).all()
    if not tasks:
        onboarding.progress_percentage = 0.0
        db.commit()
        db.refresh(onboarding)
        return onboarding

    done_count = sum(1 for t in tasks if t.status in ("Completed", "Skipped"))
    pct = round((done_count / len(tasks)) * 100.0, 1)
    onboarding.progress_percentage = pct

    # Determine current stage from first incomplete task
    first_open = next((t for t in tasks if t.status not in ("Completed", "Skipped")), None)
    if first_open:
        onboarding.current_stage = first_open.title
        if onboarding.status == "Completed":
            onboarding.status = "In Progress"
            onboarding.completed_at = None
        elif done_count > 0 and onboarding.status == "Pending":
            onboarding.status = "In Progress"
    else:
        onboarding.current_stage = "Onboarding Completed"
        onboarding.status = "Completed"
        if not onboarding.completed_at:
            onboarding.completed_at = datetime.now(timezone.utc)
        if onboarding.employee and onboarding.employee.employment_status == "Pre-Onboarding":
            onboarding.employee.employment_status = "Active"

    db.commit()
    db.refresh(onboarding)
    return onboarding


def create_onboarding_with_tasks(
    db: Session,
    *,
    candidate: Optional[Candidate] = None,
    employee: Optional[Employee] = None,
    assigned_hr_id: Optional[int] = None,
    start_date: Optional[date] = None,
    target_completion_date: Optional[date] = None,
    internal_notes: Optional[str] = None,
    mark_first_completed: bool = True,
) -> Onboarding:
    existing = None
    if candidate:
        existing = db.query(Onboarding).filter(Onboarding.candidate_id == candidate.id).first()
    if not existing and employee:
        existing = db.query(Onboarding).filter(Onboarding.employee_id == employee.id).first()
    if existing:
        return existing

    s_date = start_date or date.today()
    t_date = target_completion_date or (s_date + timedelta(days=22))

    onboarding = Onboarding(
        candidate_id=candidate.id if candidate else None,
        employee_id=employee.id if employee else None,
        assigned_hr_id=assigned_hr_id,
        current_stage="Offer Letter Generated" if mark_first_completed else "Candidate Selected",
        status="In Progress",
        progress_percentage=0.0,
        start_date=s_date,
        target_completion_date=t_date,
        internal_notes=internal_notes,
    )
    db.add(onboarding)
    db.flush()

    now = datetime.now(timezone.utc)
    for order, title, desc, category, offset_days in DEFAULT_WORKFLOW_STEPS:
        is_done = mark_first_completed and order == 1
        task = OnboardingTask(
            onboarding_id=onboarding.id,
            stage_order=order,
            title=title,
            description=desc,
            category=category,
            is_required=True,
            status="Completed" if is_done else "Pending",
            due_date=s_date + timedelta(days=offset_days),
            assigned_to_id=assigned_hr_id,
            completed_at=now if is_done else None,
            completed_by_email="system" if is_done else None,
        )
        db.add(task)

    db.commit()
    db.refresh(onboarding)
    return recalculate_onboarding_progress(db, onboarding)


def advance_stage_if_exists(db: Session, candidate_id: int, stage_title: str, actor_email: str = "system") -> None:
    onboarding = db.query(Onboarding).filter(Onboarding.candidate_id == candidate_id).first()
    if not onboarding:
        return
    task = (
        db.query(OnboardingTask)
        .filter(OnboardingTask.onboarding_id == onboarding.id, OnboardingTask.title == stage_title)
        .first()
    )
    if task and task.status != "Completed":
        task.status = "Completed"
        task.completed_at = datetime.now(timezone.utc)
        task.completed_by_email = actor_email
        db.commit()
        recalculate_onboarding_progress(db, onboarding)
