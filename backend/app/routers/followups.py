from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user
from ..models import (
    ClinicalAlert,
    FamilyLink,
    FollowUpCheckin,
    FollowUpPlan,
    HealthRecordEntry,
    MedicationReminder,
    PatientSurvey,
    User,
)
from ..schemas_ext import (
    ClinicalAlertOut,
    FamilyLinkCreate,
    FollowUpCheckinCreate,
    FollowUpCheckinOut,
    FollowUpPlanOut,
    HealthRecordEntryOut,
    MedicationReminderCreate,
    MedicationReminderOut,
    SurveyCreate,
)
from ..security import hash_invitation_token
from ..services.domain import evaluate_checkin

router = APIRouter(prefix="/followups", tags=["followups"])
patient_router = APIRouter(prefix="/patient/services", tags=["patient-followups"])


def _require_followup_role(user: User) -> None:
    if user.role not in {"doctor", "admin", "hospital_admin", "case_manager", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")


def _visible_plans(db: Session, user: User) -> list[FollowUpPlan]:
    stmt = select(FollowUpPlan).order_by(FollowUpPlan.created_at.desc()).limit(200)
    if user.role == "doctor":
        stmt = stmt.where(FollowUpPlan.doctor_id == user.id)
    return list(db.execute(stmt).scalars())


def _plan_by_token(db: Session, token: str) -> FollowUpPlan:
    plan = db.execute(
        select(FollowUpPlan).where(FollowUpPlan.access_token_hash == hash_invitation_token(token))
    ).scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="followup plan not found")
    return plan


@router.get("/plans", response_model=list[FollowUpPlanOut])
def list_plans(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[FollowUpPlan]:
    _require_followup_role(user)
    return _visible_plans(db, user)


@router.get("/plans/{plan_id}", response_model=FollowUpPlanOut)
def get_plan(plan_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> FollowUpPlan:
    _require_followup_role(user)
    plan = db.get(FollowUpPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="followup plan not found")
    if user.role == "doctor" and plan.doctor_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="followup plan access denied")
    return plan


@router.get("/plans/{plan_id}/checkins", response_model=list[FollowUpCheckinOut])
def list_checkins(plan_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[FollowUpCheckin]:
    _require_followup_role(user)
    return list(
        db.execute(select(FollowUpCheckin).where(FollowUpCheckin.plan_id == plan_id).order_by(FollowUpCheckin.created_at.desc())).scalars()
    )


@router.post("/plans/{plan_id}/reminders", response_model=MedicationReminderOut, status_code=status.HTTP_201_CREATED)
def create_reminder(
    plan_id: str,
    payload: MedicationReminderCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MedicationReminder:
    _require_followup_role(user)
    plan = db.get(FollowUpPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="followup plan not found")
    reminder = MedicationReminder(
        patient_ref=payload.patient_ref,
        case_id=payload.case_id,
        drug_name=payload.drug_name,
        dose_text=payload.dose_text,
        schedule=payload.schedule,
        start_date=datetime.utcnow(),
        end_date=datetime.utcnow() + timedelta(days=payload.duration_days),
    )
    db.add(reminder)
    db.flush()
    record_audit(
        db,
        action="followup.reminder_created",
        resource_type="medication_reminder",
        resource_id=reminder.id,
        actor_id=user.id,
        actor_role=user.role,
        metadata={"plan_id": plan.id, "drug_name": reminder.drug_name},
    )
    db.commit()
    db.refresh(reminder)
    return reminder


@router.get("/alerts", response_model=list[ClinicalAlertOut])
def list_alerts(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ClinicalAlert]:
    _require_followup_role(user)
    return list(
        db.execute(
            select(ClinicalAlert).where(ClinicalAlert.status == "open").order_by(ClinicalAlert.created_at.desc()).limit(200)
        ).scalars()
    )


@router.post("/alerts/{alert_id}/acknowledge", response_model=ClinicalAlertOut)
def acknowledge_alert(alert_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ClinicalAlert:
    _require_followup_role(user)
    alert = db.get(ClinicalAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="alert not found")
    alert.status = "acknowledged"
    alert.acknowledged_by = user.id
    record_audit(
        db,
        action="followup.alert_acknowledged",
        resource_type="clinical_alert",
        resource_id=alert.id,
        actor_id=user.id,
        actor_role=user.role,
    )
    db.commit()
    db.refresh(alert)
    return alert


@router.post("/surveys", status_code=status.HTTP_201_CREATED)
def create_survey(payload: SurveyCreate, db: Session = Depends(get_db)) -> dict:
    survey = PatientSurvey(
        patient_ref=payload.patient_ref,
        case_id=payload.case_id,
        satisfaction=payload.satisfaction,
        comments=payload.comments,
    )
    db.add(survey)
    db.flush()
    record_audit(
        db,
        action="patient.survey_submitted",
        resource_type="patient_survey",
        resource_id=survey.id,
        actor_role="patient",
        metadata={"satisfaction": payload.satisfaction},
    )
    db.commit()
    return {"id": survey.id, "status": "ok"}


@router.get("/health-records/{patient_ref}", response_model=list[HealthRecordEntryOut])
def health_records(
    patient_ref: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[HealthRecordEntry]:
    if user.role not in {"doctor", "admin", "hospital_admin", "case_manager", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")
    return list(
        db.execute(
            select(HealthRecordEntry).where(HealthRecordEntry.patient_ref == patient_ref).order_by(HealthRecordEntry.created_at.desc())
        ).scalars()
    )


@router.post("/family-links", status_code=status.HTTP_201_CREATED)
def create_family_link(payload: FamilyLinkCreate, db: Session = Depends(get_db)) -> dict:
    link = FamilyLink(
        patient_ref=payload.patient_ref,
        family_name=payload.family_name,
        relationship=payload.relationship,
        permissions=payload.permissions,
    )
    db.add(link)
    db.flush()
    record_audit(
        db,
        action="patient.family_link_created",
        resource_type="family_link",
        resource_id=link.id,
        actor_role="patient",
        metadata={"relationship": payload.relationship},
    )
    db.commit()
    return {"id": link.id, "status": "ok"}


@patient_router.get("/followups/{token}")
def patient_followup(token: str, db: Session = Depends(get_db)) -> dict:
    plan = _plan_by_token(db, token)
    checkins = list(
        db.execute(select(FollowUpCheckin).where(FollowUpCheckin.plan_id == plan.id).order_by(FollowUpCheckin.created_at.desc()).limit(20)).scalars()
    )
    reminders = list(
        db.execute(select(MedicationReminder).where(MedicationReminder.patient_ref == plan.patient_ref, MedicationReminder.active.is_(True))).scalars()
    )
    alerts = list(
        db.execute(select(ClinicalAlert).where(ClinicalAlert.patient_ref == plan.patient_ref, ClinicalAlert.status == "open").order_by(ClinicalAlert.created_at.desc()).limit(20)).scalars()
    )
    return {
        "plan": FollowUpPlanOut.model_validate(plan).model_dump(mode="json"),
        "tasks": plan.tasks,
        "checkins": [FollowUpCheckinOut.model_validate(item).model_dump(mode="json") for item in checkins],
        "reminders": [MedicationReminderOut.model_validate(item).model_dump(mode="json") for item in reminders],
        "alerts": [ClinicalAlertOut.model_validate(item).model_dump(mode="json") for item in alerts],
    }


@patient_router.post("/followups/{token}/checkins", response_model=FollowUpCheckinOut)
def patient_checkin(token: str, payload: FollowUpCheckinCreate, db: Session = Depends(get_db)) -> FollowUpCheckin:
    plan = _plan_by_token(db, token)
    abnormal, alert_messages = evaluate_checkin(payload.metrics)
    checkin = FollowUpCheckin(
        plan_id=plan.id,
        patient_ref=plan.patient_ref,
        metrics=payload.metrics,
        symptoms=payload.symptoms,
        abnormal=abnormal,
    )
    db.add(checkin)
    db.flush()
    for message in alert_messages:
        db.add(
            ClinicalAlert(
                patient_ref=plan.patient_ref,
                case_id=plan.case_id,
                alert_type="followup_checkin",
                severity="high",
                message=message,
            )
        )
    db.add(
        HealthRecordEntry(
            patient_ref=plan.patient_ref,
            entry_type="followup_checkin",
            data={"metrics": payload.metrics, "symptoms": payload.symptoms, "abnormal": abnormal},
            source="patient_h5",
        )
    )
    record_audit(
        db,
        action="patient.followup_checkin",
        resource_type="followup_plan",
        resource_id=plan.id,
        actor_role="patient",
        metadata={"abnormal": abnormal, "alerts": alert_messages},
    )
    db.commit()
    db.refresh(checkin)
    return checkin