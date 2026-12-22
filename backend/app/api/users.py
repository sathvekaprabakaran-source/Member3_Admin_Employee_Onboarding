from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.security import ROLE_SUPER_ADMIN, hash_password
from app.database import get_db
from app.models import Role, User
from app.schemas.schemas import RoleOut, UserCreate, UserOut, UserUpdate
from app.services.audit_service import log_audit

router = APIRouter(prefix="/users", tags=["User & Role Management"])


@router.get("/roles", response_model=List[RoleOut])
def list_roles(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    return db.query(Role).order_by(Role.id).all()


@router.get("", response_model=List[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    return db.query(User).options(joinedload(User.role)).order_by(User.id).all()


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    request: Request,
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail=f"Invalid role: {payload.role_name}")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role_id=role.id,
        department_id=payload.department_id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user.id).first()

    log_audit(
        db,
        user=current_user,
        action="USER_CREATED",
        entity_type="user",
        entity_id=user.id,
        details={"email": user.email, "role": role.name},
        ip_address=request.client.host if request.client else None,
    )
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    request: Request,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.role_name is not None:
        role = db.query(Role).filter(Role.name == payload.role_name).first()
        if not role:
            raise HTTPException(status_code=400, detail=f"Invalid role: {payload.role_name}")
        user.role_id = role.id
    if payload.department_id is not None:
        user.department_id = payload.department_id
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password:
        user.hashed_password = hash_password(payload.password)

    db.commit()
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user.id).first()

    log_audit(
        db,
        user=current_user,
        action="USER_UPDATED",
        entity_type="user",
        entity_id=user.id,
        details={"email": user.email, "is_active": user.is_active},
        ip_address=request.client.host if request.client else None,
    )
    return user
