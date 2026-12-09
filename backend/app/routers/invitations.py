from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Department, PatientInvitation, User
from ..schemas import InvitationCreate, InvitationOut
from ..security import generate_invitation_token, hash_invitation_token

router = APIRouter(prefix="/invitations", tags=["invitations"])


@router.post("", response_model=InvitationOut, status_code=status.HTTP_201_CREATED)
def create_invitation(
    payload: InvitationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvitationOut:
    settings = get_settings()
    if user.role not in {"doctor", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="doctor or admin required")
    department_id = payload.department_id or user.department_id
    if not department_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="department is required")
    if user.role == "doctor" and department_id != user.department_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="cannot invite outside your department")
    department = db.get(Department, department_id)
    if department is None or not department.active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="department not found")

    token = generate_invitation_token()
    expires_at = datetime.utcnow() + timedelta(hours=payload.expires_hours)
    invitation = PatientInvitation(
        token_hash=hash_invitation_token(token),
        doctor_id=user.id,
        department_id=department_id,
        expires_at=expires_at,
    )
    db.add(invitation)
    db.flush()
    record_audit(
        db,
        action="invitation.created",
        resource_type="patient_invitation",
        resource_id=invitation.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=department_id,
        payload={"patient_ref": payload.patient_ref, "expires_hours": payload.expires_hours},
    )
    db.commit()
    db.refresh(invitation)
    out = InvitationOut.model_validate(invitation)
    out.token = token
    out.patient_url = f"{settings.patient_app_base_url.rstrip('/')}/{token}"
    return out


@router.get("", response_model=list[InvitationOut])
def list_invitations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PatientInvitation]:
    stmt = select(PatientInvitation).order_by(PatientInvitation.created_at.desc()).limit(200)
    if user.role == "doctor":
        stmt = stmt.where(PatientInvitation.department_id == user.department_id)
    elif user.role not in {"admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")
    return list(db.execute(stmt).scalars())