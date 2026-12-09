from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..config import get_settings
from ..database import get_db
from ..deps import ensure_department_access, get_current_user
from ..models import ClinicalCase, ClinicalDocument, CriticalValue, ImagingStudy, QualityCheck, User
from ..schemas_ext import (
    ClinicalDocumentOut,
    CriticalValueOut,
    DocumentGenerateRequest,
    FollowUpPlanCreate,
    FollowUpPlanOut,
    ImagingReportRequest,
    ImagingStudyOut,
    QualityCheckOut,
)
from ..services.domain import create_followup_plan, generate_document, run_quality_check

router = APIRouter(prefix="/doctor", tags=["doctor-tools"])


def _case(db: Session, case_id: str) -> ClinicalCase:
    case = db.get(ClinicalCase, case_id)
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="case not found")
    return case


def _require_clinician(user: User) -> None:
    if user.role not in {"doctor", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="doctor or admin required")


@router.post("/cases/{case_id}/quality-check", response_model=QualityCheckOut)
def quality_check(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> QualityCheck:
    _require_clinician(user)
    case = _case(db, case_id)
    ensure_department_access(user, case.department_id)
    check = run_quality_check(db, case, created_by=user.id)
    record_audit(
        db,
        action="doctor.quality_check",
        resource_type="clinical_case",
        resource_id=case.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=case.department_id,
        payload={"score": check.score},
    )
    db.commit()
    db.refresh(check)
    return check


@router.get("/cases/{case_id}/quality-checks", response_model=list[QualityCheckOut])
def quality_checks(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[QualityCheck]:
    _require_clinician(user)
    case = _case(db, case_id)
    ensure_department_access(user, case.department_id)
    return list(
        db.execute(select(QualityCheck).where(QualityCheck.case_id == case_id).order_by(QualityCheck.created_at.desc())).scalars()
    )


@router.post("/cases/{case_id}/documents", response_model=ClinicalDocumentOut, status_code=status.HTTP_201_CREATED)
def create_document(
    case_id: str,
    payload: DocumentGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClinicalDocument:
    _require_clinician(user)
    case = _case(db, case_id)
    ensure_department_access(user, case.department_id)
    content = generate_document(case, payload.doc_type)
    document = ClinicalDocument(case_id=case.id, doc_type=payload.doc_type, content=content, created_by=user.id)
    db.add(document)
    db.flush()
    record_audit(
        db,
        action="doctor.document_generated",
        resource_type="clinical_case",
        resource_id=case.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=case.department_id,
        metadata={"doc_type": payload.doc_type, "document_id": document.id},
    )
    db.commit()
    db.refresh(document)
    return document


@router.get("/cases/{case_id}/documents", response_model=list[ClinicalDocumentOut])
def list_documents(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ClinicalDocument]:
    _require_clinician(user)
    case = _case(db, case_id)
    ensure_department_access(user, case.department_id)
    return list(
        db.execute(select(ClinicalDocument).where(ClinicalDocument.case_id == case_id).order_by(ClinicalDocument.created_at.desc())).scalars()
    )


@router.get("/critical-values", response_model=list[CriticalValueOut])
def critical_values(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[CriticalValue]:
    if user.role not in {"doctor", "admin", "hospital_admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")
    return list(
        db.execute(
            select(CriticalValue).where(CriticalValue.status == "open").order_by(CriticalValue.created_at.desc()).limit(100)
        ).scalars()
    )


@router.post("/critical-values/{value_id}/acknowledge", response_model=CriticalValueOut)
def acknowledge_critical_value(
    value_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CriticalValue:
    _require_clinician(user)
    value = db.get(CriticalValue, value_id)
    if value is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="critical value not found")
    value.status = "acknowledged"
    value.acknowledged_by = user.id
    record_audit(
        db,
        action="doctor.critical_value_acknowledged",
        resource_type="critical_value",
        resource_id=value.id,
        actor_id=user.id,
        actor_role=user.role,
        payload={"value": value.value, "type": value.value_type},
    )
    db.commit()
    db.refresh(value)
    return value


@router.get("/imaging/studies", response_model=list[ImagingStudyOut])
def imaging_studies(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ImagingStudy]:
    if user.role not in {"doctor", "admin", "hospital_admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")
    priority_order = {"critical": 0, "urgent": 1, "routine": 2}
    rows = list(db.execute(select(ImagingStudy).order_by(ImagingStudy.study_date.desc()).limit(100)).scalars())
    return sorted(rows, key=lambda item: (priority_order.get(item.priority, 9), -item.study_date.timestamp()))


@router.post("/imaging/studies/{study_id}/report-draft", response_model=ImagingStudyOut)
def generate_imaging_report(
    study_id: str,
    payload: ImagingReportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImagingStudy:
    _require_clinician(user)
    study = db.get(ImagingStudy, study_id)
    if study is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="study not found")
    findings = payload.findings or study.findings or {}
    finding_text = "；".join(f"{key}：{value}" for key, value in findings.items()) or "未见明确异常描述"
    study.report_draft = (
        f"{study.modality} {study.body_part} 影像报告草稿\n\n"
        f"检查所见：{finding_text}\n\n"
        f"印象：请结合临床，必要时进一步检查或随访。\n\n"
        f"本报告为AI辅助草稿，必须由影像科医生审核确认。"
    )
    study.status = "draft"
    study.ai_confidence = 0.78
    db.flush()
    record_audit(
        db,
        action="doctor.imaging_report_draft",
        resource_type="imaging_study",
        resource_id=study.id,
        actor_id=user.id,
        actor_role=user.role,
        metadata={"modality": study.modality, "priority": study.priority},
    )
    db.commit()
    db.refresh(study)
    return study


@router.post("/cases/{case_id}/followup-plan", response_model=FollowUpPlanOut, status_code=status.HTTP_201_CREATED)
def create_case_followup_plan(
    case_id: str,
    payload: FollowUpPlanCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FollowUpPlanOut:
    _require_clinician(user)
    case = _case(db, case_id)
    ensure_department_access(user, case.department_id)
    plan, token = create_followup_plan(
        db,
        patient_ref=payload.patient_ref or case.patient_ref,
        case_id=case.id,
        doctor_id=user.id,
        plan_type=payload.plan_type,
        tasks=payload.tasks,
        duration_days=payload.duration_days,
    )
    record_audit(
        db,
        action="doctor.followup_plan_created",
        resource_type="followup_plan",
        resource_id=plan.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=case.department_id,
        metadata={"plan_type": payload.plan_type, "duration_days": payload.duration_days},
    )
    db.commit()
    db.refresh(plan)
    settings = get_settings()
    out = FollowUpPlanOut.model_validate(plan)
    out.patient_url = f"{settings.patient_app_base_url.rstrip('/')}?followup={token}"
    return out