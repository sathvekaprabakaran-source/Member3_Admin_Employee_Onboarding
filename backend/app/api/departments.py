from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.security import ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.database import get_db
from app.models import Department, Designation, Employee, User
from app.schemas.schemas import (
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    DesignationCreate,
    DesignationOut,
    DesignationUpdate,
)
from app.services.audit_service import log_audit

router = APIRouter(tags=["Departments & Designations"])


# ---------------------------------------------------------------------------
# Departments
# ---------------------------------------------------------------------------
@router.get("/departments", response_model=List[DepartmentOut])
def list_departments(
    include_inactive: bool = Query(True),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Department)
    if not include_inactive:
        q = q.filter(Department.is_active.is_(True))
    depts = q.order_by(Department.name).all()
    out = []
    for d in depts:
        emp_count = db.query(Employee).filter(Employee.department_id == d.id).count()
        item = DepartmentOut.model_validate(d)
        item.employee_count = emp_count
        out.append(item)
    return out


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    request: Request,
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    if db.query(Department).filter((Department.code == payload.code.upper()) | (Department.name == payload.name)).first():
        raise HTTPException(status_code=400, detail="Department code or name already exists")
    dept = Department(
        code=payload.code.upper().strip(),
        name=payload.name.strip(),
        description=payload.description,
        manager_name=payload.manager_name,
        manager_user_id=payload.manager_user_id,
        is_active=payload.is_active,
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    log_audit(
        db,
        user=current_user,
        action="DEPARTMENT_CREATED",
        entity_type="department",
        entity_id=dept.id,
        details={"code": dept.code, "name": dept.name},
        ip_address=request.client.host if request.client else None,
    )
    return DepartmentOut.model_validate(dept)


@router.patch("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(
    dept_id: int,
    request: Request,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        if field == "code" and val:
            val = val.upper().strip()
        setattr(dept, field, val)
    db.commit()
    db.refresh(dept)
    log_audit(
        db,
        user=current_user,
        action="DEPARTMENT_UPDATED",
        entity_type="department",
        entity_id=dept.id,
        details=payload.model_dump(exclude_unset=True),
        ip_address=request.client.host if request.client else None,
    )
    item = DepartmentOut.model_validate(dept)
    item.employee_count = db.query(Employee).filter(Employee.department_id == dept.id).count()
    return item


# ---------------------------------------------------------------------------
# Designations
# ---------------------------------------------------------------------------
@router.get("/designations", response_model=List[DesignationOut])
def list_designations(
    department_id: Optional[int] = Query(None),
    include_inactive: bool = Query(True),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Designation)
    if department_id is not None:
        q = q.filter(Designation.department_id == department_id)
    if not include_inactive:
        q = q.filter(Designation.is_active.is_(True))
    dept_names = {d.id: d.name for d in db.query(Department).all()}
    out = []
    for ds in q.order_by(Designation.title).all():
        item = DesignationOut.model_validate(ds)
        item.department_name = dept_names.get(ds.department_id)
        out.append(item)
    return out


@router.post("/designations", response_model=DesignationOut, status_code=status.HTTP_201_CREATED)
def create_designation(
    request: Request,
    payload: DesignationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    existing = (
        db.query(Designation)
        .filter(Designation.title == payload.title.strip(), Designation.department_id == payload.department_id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Designation already exists in this department")
    ds = Designation(
        title=payload.title.strip(),
        level=payload.level,
        department_id=payload.department_id,
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    log_audit(
        db,
        user=current_user,
        action="DESIGNATION_CREATED",
        entity_type="designation",
        entity_id=ds.id,
        details={"title": ds.title, "department": dept.name},
        ip_address=request.client.host if request.client else None,
    )
    item = DesignationOut.model_validate(ds)
    item.department_name = dept.name
    return item


@router.patch("/designations/{desig_id}", response_model=DesignationOut)
def update_designation(
    desig_id: int,
    request: Request,
    payload: DesignationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN])),
):
    ds = db.query(Designation).filter(Designation.id == desig_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Designation not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(ds, field, val)
    db.commit()
    db.refresh(ds)
    dept = db.query(Department).filter(Department.id == ds.department_id).first()
    log_audit(
        db,
        user=current_user,
        action="DESIGNATION_UPDATED",
        entity_type="designation",
        entity_id=ds.id,
        details=payload.model_dump(exclude_unset=True),
        ip_address=request.client.host if request.client else None,
    )
    item = DesignationOut.model_validate(ds)
    item.department_name = dept.name if dept else None
    return item
