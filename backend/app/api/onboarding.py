from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.security import ROLE_DEPT_MANAGER, ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.database import get_db
from app.models import Candidate, Department, Employee, Onboarding, OnboardingTask, User
from app.schemas.schemas import (
    OnboardingCreate,
    OnboardingDetailOut,
    OnboardingOut,
    OnboardingTaskCreate,
    OnboardingTaskOut,
    OnboardingTaskUpdate,
    OnboardingUpdate,
)
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification
from app.services.onboarding_service import create_onboarding_with_tasks, recalculate_onboarding_progress

router = APIRouter(prefix="/onboarding", tags=["Employee Onboarding"])


def _serialize_onboarding(db: Session, ob: Onboarding, dept_map: dict, user_map: dict) -> OnboardingOut:
    today = date.today()
    tasks = ob.tasks or []
    completed = sum(1 for t in tasks if t.status in ("Completed", "Skipped"))
    overdue = sum(
        1 for t in tasks if t.due_date and t.due_date < today and t.status not in ("Completed", "Skipped")
    )
    pending = len(tasks) - completed

    person_name = ""
    person_email = ""
    dept_name = ""
    position_title = ""
    if ob.employee:
        person_name = ob.employee.full_name
        person_email = ob.employee.email
        dept_name = dept_map.get(ob.employee.department_id, "")
        position_title = ob.employee.designation_title or ""
    elif ob.candidate:
        person_name = ob.candidate.full_name
        person_email = ob.candidate.email
        dept_name = ob.candidate.department
        position_title = ob.candidate.applied_position

    return OnboardingOut(
        id=ob.id,
        candidate_id=ob.candidate_id,
        employee_id=ob.employee_id,
        person_name=person_name,
        person_email=person_email,
        department_name=dept_name,
        position_title=position_title,
        assigned_hr_id=ob.assigned_hr_id,
        assigned_hr_name=user_map.get(ob.assigned_hr_id),
        current_stage=ob.current_stage,
        status=ob.status,
        progress_percentage=ob.progress_percentage,
        start_date=ob.start_date,
        target_completion_date=ob.target_completion_date,
        completed_at=ob.completed_at,
        internal_notes=ob.internal_notes,
        total_tasks=len(tasks),
        completed_tasks=completed,
        pending_tasks=pending,
        overdue_tasks=overdue,
        created_at=ob.created_at,
        updated_at=ob.updated_at,
    )


@router.get("", response_model=List[OnboardingOut])
def list_onboardings(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DEPT_MANAGER])),
):
    q = db.query(Onboarding).options(
        joinedload(Onboarding.candidate),
        joinedload(Onboarding.employee),
        joinedload(Onboarding.tasks),
    )
    if status_filter:
        q = q.filter(Onboarding.status == status_filter)
    obs = q.order_by(Onboarding.updated_at.desc()).all()

    dept_map = {d.id: d.name for d in db.query(Department).all()}
    user_map = {u.id: u.full_name for u in db.query(User).all()}

    results = []
    for ob in obs:
        if current_user.role.name == ROLE_DEPT_MANAGER and current_user.department_id:
            dept_name = dept_map.get(current_user.department_id)
            if ob.employee and ob.employee.department_id != current_user.department_id:
                continue
            if not ob.employee and ob.candidate and ob.candidate.department != dept_name:
                continue
        results.append(_serialize_onboarding(db, ob, dept_map, user_map))
    return results


@router.get("/{onboarding_id}", response_model=OnboardingDetailOut)
def get_onboarding(
    onboarding_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    ob = (
        db.query(Onboarding)
        .options(
            joinedload(Onboarding.candidate),
            joinedload(Onboarding.employee),
            joinedload(Onboarding.tasks),
        )
        .filter(Onboarding.id == onboarding_id)
        .first()
    )
    if not ob:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    dept_map = {d.id: d.name for d in db.query(Department).all()}
    user_map = {u.id: u.full_name for u in db.query(User).all()}
    base = _serialize_onboarding(db, ob, dept_map, user_map)
    today = date.today()
    tasks_out = [
        OnboardingTaskOut(
            id=t.id,
            onboarding_id=t.onboarding_id,
            stage_order=t.stage_order,
            title=t.title,
            description=t.description,
            category=t.category,
            is_required=t.is_required,
            status=t.status,
            due_date=t.due_date,
            is_overdue=bool(t.due_date and t.due_date < today and t.status not in ("Completed", "Skipped")),
            assigned_to_id=t.assigned_to_id,
            assigned_to_name=user_map.get(t.assigned_to_id),
            completed_at=t.completed_at,
            completed_by_email=t.completed_by_email,
            remarks=t.remarks,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in sorted(ob.tasks, key=lambda x: x.stage_order)
    ]
    return OnboardingDetailOut(**base.model_dump(), tasks=tasks_out)


@router.post("", response_model=OnboardingDetailOut, status_code=status.HTTP_201_CREATED)
def create_onboarding(
    request: Request,
    payload: OnboardingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    if not payload.candidate_id and not payload.employee_id:
        raise HTTPException(status_code=400, detail="Either candidate_id or employee_id is required")

    cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first() if payload.candidate_id else None
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first() if payload.employee_id else None
    if payload.candidate_id and not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
    if payload.employee_id and not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    ob = create_onboarding_with_tasks(
        db,
        candidate=cand,
        employee=emp,
        assigned_hr_id=payload.assigned_hr_id or current_user.id,
        start_date=payload.start_date,
        target_completion_date=payload.target_completion_date,
        internal_notes=payload.internal_notes,
    )
    log_audit(
        db,
        user=current_user,
        action="ONBOARDING_CREATED",
        entity_type="onboarding",
        entity_id=ob.id,
        ip_address=request.client.host if request.client else None,
    )
    return get_onboarding(ob.id, db, current_user)


@router.patch("/{onboarding_id}", response_model=OnboardingDetailOut)
def update_onboarding(
    onboarding_id: int,
    request: Request,
    payload: OnboardingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    ob = db.query(Onboarding).filter(Onboarding.id == onboarding_id).first()
    if not ob:
        raise HTTPException(status_code=404, detail="Onboarding record not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(ob, field, val)
    if payload.status == "Completed" and not ob.completed_at:
        ob.completed_at = datetime.now(timezone.utc)
        ob.progress_percentage = 100.0
    db.commit()
    log_audit(
        db,
        user=current_user,
        action="ONBOARDING_UPDATED",
        entity_type="onboarding",
        entity_id=ob.id,
        ip_address=request.client.host if request.client else None,
    )
    return get_onboarding(ob.id, db, current_user)


@router.post("/{onboarding_id}/tasks", response_model=OnboardingTaskOut, status_code=status.HTTP_201_CREATED)
def add_onboarding_task(
    onboarding_id: int,
    payload: OnboardingTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    ob = db.query(Onboarding).filter(Onboarding.id == onboarding_id).first()
    if not ob:
        raise HTTPException(status_code=404, detail="Onboarding record not found")
    task = OnboardingTask(
        onboarding_id=ob.id,
        stage_order=payload.stage_order,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        is_required=payload.is_required,
        due_date=payload.due_date,
        assigned_to_id=payload.assigned_to_id or current_user.id,
        status="Pending",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    recalculate_onboarding_progress(db, ob)
    return OnboardingTaskOut.model_validate(task)


@router.patch("/{onboarding_id}/tasks/{task_id}", response_model=OnboardingDetailOut)
def update_onboarding_task(
    onboarding_id: int,
    task_id: int,
    request: Request,
    payload: OnboardingTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    task = (
        db.query(OnboardingTask)
        .filter(OnboardingTask.id == task_id, OnboardingTask.onboarding_id == onboarding_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Onboarding task not found")

    prev_status = task.status
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, val)

    if payload.status == "Completed" and prev_status != "Completed":
        task.completed_at = datetime.now(timezone.utc)
        task.completed_by_email = current_user.email
    elif payload.status and payload.status != "Completed":
        task.completed_at = None
        task.completed_by_email = None

    db.commit()
    ob = db.query(Onboarding).filter(Onboarding.id == onboarding_id).first()
    ob = recalculate_onboarding_progress(db, ob)

    if ob.status == "Completed":
        create_notification(
            db,
            title="Onboarding Completed",
            message=f"Onboarding workflow #{ob.id} reached 100% completion.",
            category="onboarding",
            target_role=ROLE_SUPER_ADMIN,
            entity_type="onboarding",
            entity_id=ob.id,
        )

    log_audit(
        db,
        user=current_user,
        action="ONBOARDING_TASK_UPDATED",
        entity_type="onboarding_task",
        entity_id=task.id,
        details={"title": task.title, "status": task.status, "progress": ob.progress_percentage},
        ip_address=request.client.host if request.client else None,
    )
    return get_onboarding(onboarding_id, db, current_user)
