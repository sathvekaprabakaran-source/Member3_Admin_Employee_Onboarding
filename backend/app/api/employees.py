import math
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.security import ROLE_DEPT_MANAGER, ROLE_DOC_OFFICER, ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.database import get_db
from app.models import (
    Candidate,
    Department,
    Designation,
    Employee,
    EmployeeDocument,
    EmployeeHistory,
    OfferLetter,
    Onboarding,
    User,
)
from app.schemas.schemas import (
    EmployeeCreate,
    EmployeeDetailOut,
    EmployeeOut,
    EmployeeUpdate,
    PaginatedResponse,
)
from app.services.audit_service import log_audit
from app.services.onboarding_service import advance_stage_if_exists

router = APIRouter(prefix="/employees", tags=["Employee Management"])


def _generate_employee_code(db: Session) -> str:
    year = date.today().year
    count = db.query(Employee).count() + 1
    while True:
        code = f"EMP-{year}-{count:04d}"
        if not db.query(Employee).filter(Employee.employee_code == code).first():
            return code
        count += 1


def _to_employee_out(emp: Employee, dept_map: dict) -> EmployeeOut:
    out = EmployeeOut.model_validate(emp)
    out.department_name = dept_map.get(emp.department_id)
    return out


@router.get("", response_model=PaginatedResponse)
def list_employees(
    search: Optional[str] = Query(None),
    department_id: Optional[int] = Query(None),
    employment_status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DOC_OFFICER, ROLE_DEPT_MANAGER])),
):
    q = db.query(Employee)
    # Department Manager sees only their assigned department employees
    if current_user.role.name == ROLE_DEPT_MANAGER and current_user.department_id:
        q = q.filter(Employee.department_id == current_user.department_id)
    elif department_id is not None:
        q = q.filter(Employee.department_id == department_id)

    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Employee.full_name.ilike(like),
                Employee.email.ilike(like),
                Employee.employee_code.ilike(like),
                Employee.designation_title.ilike(like),
            )
        )
    if employment_status:
        q = q.filter(Employee.employment_status == employment_status)

    total = q.count()
    items = (
        q.order_by(Employee.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    dept_map = {d.id: d.name for d in db.query(Department).all()}
    return PaginatedResponse(
        items=[_to_employee_out(i, dept_map).model_dump() for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/{employee_id}", response_model=EmployeeDetailOut)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DOC_OFFICER, ROLE_DEPT_MANAGER])),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if (
        current_user.role.name == ROLE_DEPT_MANAGER
        and current_user.department_id
        and emp.department_id != current_user.department_id
    ):
        raise HTTPException(status_code=403, detail="Access denied: employee belongs to another department")

    dept = db.query(Department).filter(Department.id == emp.department_id).first() if emp.department_id else None
    docs = db.query(EmployeeDocument).filter(EmployeeDocument.employee_id == emp.id).all()
    ob = db.query(Onboarding).filter(Onboarding.employee_id == emp.id).first()
    offer_count = db.query(OfferLetter).filter(OfferLetter.employee_id == emp.id).count()

    detail = EmployeeDetailOut.model_validate(emp)
    detail.department_name = dept.name if dept else None
    detail.document_count = len(docs)
    detail.verified_document_count = sum(1 for d in docs if d.status == "Verified by HR")
    detail.onboarding_id = ob.id if ob else None
    detail.onboarding_progress = ob.progress_percentage if ob else None
    detail.offer_count = offer_count
    return detail


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    request: Request,
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    email = str(payload.email).lower().strip()
    if db.query(Employee).filter(Employee.email == email).first():
        raise HTTPException(status_code=400, detail="An employee with this email already exists")

    desig_title = payload.designation_title
    if payload.designation_id and not desig_title:
        desig = db.query(Designation).filter(Designation.id == payload.designation_id).first()
        if desig:
            desig_title = desig.title

    emp = Employee(
        employee_code=_generate_employee_code(db),
        candidate_id=payload.candidate_id,
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone,
        date_of_birth=payload.date_of_birth,
        address=payload.address,
        emergency_contact=payload.emergency_contact,
        department_id=payload.department_id,
        designation_id=payload.designation_id,
        designation_title=desig_title,
        reporting_manager_id=payload.reporting_manager_id,
        reporting_manager_name=payload.reporting_manager_name,
        joining_date=payload.joining_date or date.today(),
        employment_type=payload.employment_type,
        employment_status=payload.employment_status,
        work_location=payload.work_location,
        salary_annual=payload.salary_annual,
        salary_currency=payload.salary_currency,
        hr_remarks=payload.hr_remarks,
    )
    db.add(emp)
    db.flush()

    db.add(
        EmployeeHistory(
            employee_id=emp.id,
            action="Employee Created",
            details=f"Employee code {emp.employee_code} assigned.",
            actor_email=current_user.email,
        )
    )

    if payload.candidate_id:
        cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
        if cand:
            cand.final_selection_status = "Converted to Employee"
            ob = db.query(Onboarding).filter(Onboarding.candidate_id == cand.id).first()
            if ob and not ob.employee_id:
                ob.employee_id = emp.id
            advance_stage_if_exists(db, cand.id, "Employee Account Created", current_user.email)

    db.commit()
    db.refresh(emp)

    log_audit(
        db,
        user=current_user,
        action="EMPLOYEE_CREATED",
        entity_type="employee",
        entity_id=emp.employee_code,
        details={"email": emp.email, "status": emp.employment_status},
        ip_address=request.client.host if request.client else None,
    )
    dept_map = {d.id: d.name for d in db.query(Department).all()}
    return _to_employee_out(emp, dept_map)


@router.patch("/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: int,
    request: Request,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    changes = payload.model_dump(exclude_unset=True)
    for field, val in changes.items():
        setattr(emp, field, val)

    db.add(
        EmployeeHistory(
            employee_id=emp.id,
            action="Employee Updated",
            details=f"Updated fields: {', '.join(changes.keys())}",
            actor_email=current_user.email,
        )
    )
    db.commit()
    db.refresh(emp)

    log_audit(
        db,
        user=current_user,
        action="EMPLOYEE_UPDATED",
        entity_type="employee",
        entity_id=emp.employee_code,
        details=list(changes.keys()) and {"fields": list(changes.keys())} or {},
        ip_address=request.client.host if request.client else None,
    )
    dept_map = {d.id: d.name for d in db.query(Department).all()}
    return _to_employee_out(emp, dept_map)
