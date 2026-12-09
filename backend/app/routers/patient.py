from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..database import get_db
from ..license_service import effective_track_b
from ..models import ClinicalCase, PatientIntake, PatientInvitation
from ..schemas import PatientIntakeResult, PatientIntakeSubmit, PatientInvitationView
from ..security import hash_invitation_token
from ..services.pii import redact_payload
from ..services.red_flags import evaluate_red_flags, patient_safe_message, triage_from_flags

router = APIRouter(prefix="/patient", tags=["patient"])


def _get_invitation(db: Session, token: str) -> PatientInvitation:
    invitation = db.execute(
        select(PatientInvitation).where(PatientInvitation.token_hash == hash_invitation_token(token))
    ).scalar_one_or_none()
    if invitation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="invitation not found")
    if invitation.expires_at < datetime.utcnow():
        invitation.status = "expired"
        db.commit()
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="invitation expired")
    return invitation


@router.get("/intake/{token}", response_model=PatientInvitationView)
def view_invitation(token: str, db: Session = Depends(get_db)) -> PatientInvitationView:
    invitation = _get_invitation(db, token)
    already_submitted = invitation.status == "used"
    return PatientInvitationView(
        invitation_id=invitation.id,
        department_name=invitation.department.name,
        doctor_name=invitation.doctor.display_name,
        expires_at=invitation.expires_at,
        status=invitation.status,
        already_submitted=already_submitted,
    )


@router.post("/intake/{token}", response_model=PatientIntakeResult)
def submit_intake(token: str, payload: PatientIntakeSubmit, db: Session = Depends(get_db)) -> PatientIntakeResult:
    invitation = _get_invitation(db, token)
    if invitation.status != "open":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="invitation already used or closed")
    if not payload.consent:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="patient consent is required")

    intake = payload.payload.model_dump()
    redacted = redact_payload(intake)
    flags = evaluate_red_flags(intake)
    track_b_enabled = effective_track_b()
    triage = triage_from_flags(flags, default_department=invitation.department.name)
    if not track_b_enabled:
        triage = {**triage, "suggested_department": "请由医生评估"}
    message = patient_safe_message(triage, flags)

    intake_row = PatientIntake(invitation_id=invitation.id, payload=redacted)
    db.add(intake_row)
    case = ClinicalCase(
        patient_ref=f"INV-{invitation.id[:8]}",
        department_id=invitation.department_id,
        doctor_id=invitation.doctor_id,
        status="intake_submitted",
        source="patient_h5",
        chief_complaint=str(redacted.get("chief_complaint", ""))[:500],
        data={
            "intake": redacted,
            "red_flags": flags,
            "triage": triage,
            "patient_message": message,
            "track_b_enabled": track_b_enabled,
        },
    )
    db.add(case)
    invitation.status = "used"
    invitation.used_at = datetime.utcnow()
    db.flush()
    record_audit(
        db,
        action="patient.intake_submitted",
        resource_type="clinical_case",
        resource_id=case.id,
        actor_id=None,
        actor_role="patient",
        department_id=invitation.department_id,
        payload=redacted,
        metadata={"invitation_id": invitation.id, "triage_level": triage["level"]},
    )
    db.commit()
    db.refresh(case)
    return PatientIntakeResult(
        case_id=case.id,
        emergency=triage["level"] == "emergency",
        triage_level=triage["level"],
        suggested_department=triage["suggested_department"],
        patient_message=message,
        red_flags=flags,
        track_b_enabled=track_b_enabled,
    )