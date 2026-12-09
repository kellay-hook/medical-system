from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user
from ..license_service import get_license_status
from ..models import AuditEvent, Department, User
from ..schemas import AuditEventOut, DepartmentOut, LicenseStatusOut, UserCreate, UserOut, UserUpdate
from ..security import hash_password

router = APIRouter(prefix="/admin", tags=["admin"])


def _admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin required")
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(_admin_user: User = Depends(_admin), db: Session = Depends(get_db)) -> list[User]:
    return list(db.execute(select(User).order_by(User.created_at.desc())).scalars())


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, admin_user: User = Depends(_admin), db: Session = Depends(get_db)) -> User:
    if db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="username already exists")
    if payload.department_id and db.get(Department, payload.department_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="department not found")
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        role=payload.role,
        department_id=payload.department_id,
    )
    db.add(user)
    db.flush()
    record_audit(
        db,
        action="admin.user_created",
        resource_type="user",
        resource_id=user.id,
        actor_id=admin_user.id,
        actor_role=admin_user.role,
        department_id=user.department_id,
        payload={"username": user.username, "role": user.role},
    )
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdate,
    admin_user: User = Depends(_admin),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")
    if user.id == admin_user.id and payload.active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="cannot deactivate yourself")
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.role is not None:
        user.role = payload.role
    if payload.department_id is not None:
        if payload.department_id and db.get(Department, payload.department_id) is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="department not found")
        user.department_id = payload.department_id or None
    if payload.active is not None:
        user.active = payload.active
    if payload.password:
        user.password_hash = hash_password(payload.password)
    record_audit(
        db,
        action="admin.user_updated",
        resource_type="user",
        resource_id=user.id,
        actor_id=admin_user.id,
        actor_role=admin_user.role,
        department_id=user.department_id,
        payload=payload.model_dump(exclude_none=True, exclude={"password"}),
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Department]:
    return list(db.execute(select(Department).order_by(Department.name)).scalars())


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: dict,
    admin_user: User = Depends(_admin),
    db: Session = Depends(get_db),
) -> Department:
    name = str(payload.get("name", "")).strip()
    code = str(payload.get("code", "")).strip()
    if not name or not code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="name and code are required")
    if db.execute(select(Department).where((Department.name == name) | (Department.code == code))).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="department name or code exists")
    department = Department(name=name[:120], code=code[:64])
    db.add(department)
    db.flush()
    record_audit(
        db,
        action="admin.department_created",
        resource_type="department",
        resource_id=department.id,
        actor_id=admin_user.id,
        actor_role=admin_user.role,
        department_id=department.id,
        payload={"name": name, "code": code},
    )
    db.commit()
    db.refresh(department)
    return department


@router.get("/audit", response_model=list[AuditEventOut])
def audit_log(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AuditEvent]:
    if user.role not in {"admin", "hospital_admin", "data_admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin or auditor required")
    stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(500)
    return list(db.execute(stmt).scalars())


@router.get("/license", response_model=LicenseStatusOut)
def license_status(admin_user: User = Depends(_admin)) -> LicenseStatusOut:
    return LicenseStatusOut(**get_license_status())