from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..database import get_db
from ..models import (
    Appointment,
    Department,
    DepartmentLocation,
    HealthQaLog,
    HealthQuestionnaire,
    ReportInterpretation,
    TriageSession,
)
from ..runtime import get_runtime
from ..schemas import DepartmentOut, KnowledgeSearchRequest
from ..schemas_ext import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentReschedule,
    HealthQaOut,
    HealthQaRequest,
    NavigationOut,
    PatientKnowledgeSearchOut,
    QuestionnaireCreate,
    QuestionnaireOut,
    ReportInterpretOut,
    ReportInterpretRequest,
    TriageRequest,
    TriageResponse,
)
from ..services.domain import (
    answer_health_question,
    calculate_questionnaire_risk,
    interpret_report,
    smart_triage,
)
from ..services.rag import retrieve

router = APIRouter(prefix="/patient/services", tags=["patient-services"])


@router.get("/departments", response_model=list[DepartmentOut])
def public_departments(db: Session = Depends(get_db)) -> list[Department]:
    return list(db.execute(select(Department).where(Department.active.is_(True)).order_by(Department.name)).scalars())


@router.post("/triage", response_model=TriageResponse)
def triage(payload: TriageRequest, db: Session = Depends(get_db)) -> TriageResponse:
    result = smart_triage(
        db,
        symptoms=payload.symptoms,
        duration=payload.duration,
        severity=payload.severity,
        associated_symptoms=payload.associated_symptoms,
    )
    session = TriageSession(
        patient_ref=payload.patient_ref,
        symptoms=payload.symptoms,
        duration=payload.duration,
        severity=payload.severity,
        recommended_department=result["recommended_department"],
        priority=result["priority"],
        red_flags={"items": result["red_flags"]},
        suggested_doctor_id=result["suggested_doctor_id"],
    )
    db.add(session)
    db.flush()
    record_audit(
        db,
        action="patient.triage",
        resource_type="triage_session",
        resource_id=session.id,
        actor_role="patient",
        metadata={"priority": result["priority"], "department": result["recommended_department"]},
    )
    db.commit()
    return TriageResponse(
        triage_id=session.id,
        recommended_department=result["recommended_department"],
        priority=result["priority"],
        suggested_doctor_id=result["suggested_doctor_id"],
        suggested_doctor_name=result["suggested_doctor_name"],
        red_flags=result["red_flags"],
        rationale=result["rationale"],
    )


@router.post("/appointments", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create_appointment(payload: AppointmentCreate, db: Session = Depends(get_db)) -> Appointment:
    department = db.get(Department, payload.department_id)
    if department is None or not department.active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="department not found")
    access_code = "APT-" + secrets.token_hex(4).upper()
    while db.execute(select(Appointment).where(Appointment.access_code == access_code)).scalar_one_or_none():
        access_code = "APT-" + secrets.token_hex(4).upper()
    count = db.execute(select(func.count(Appointment.id))).scalar_one()
    appointment = Appointment(
        access_code=access_code,
        patient_ref=payload.patient_ref,
        patient_name=payload.patient_name,
        phone=payload.phone,
        department_id=payload.department_id,
        doctor_id=payload.doctor_id,
        scheduled_at=payload.scheduled_at,
        queue_no=f"Q{count % 100 + 1:02d}",
        source=payload.source,
    )
    db.add(appointment)
    db.flush()
    record_audit(
        db,
        action="patient.appointment_created",
        resource_type="appointment",
        resource_id=appointment.id,
        actor_role="patient",
        department_id=appointment.department_id,
        payload={"access_code": access_code, "scheduled_at": payload.scheduled_at.isoformat()},
    )
    db.commit()
    db.refresh(appointment)
    return appointment


@router.get("/appointments/{access_code}", response_model=AppointmentOut)
def get_appointment(access_code: str, db: Session = Depends(get_db)) -> Appointment:
    appointment = db.execute(select(Appointment).where(Appointment.access_code == access_code)).scalar_one_or_none()
    if appointment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="appointment not found")
    return appointment


@router.post("/appointments/{access_code}/cancel", response_model=AppointmentOut)
def cancel_appointment(access_code: str, db: Session = Depends(get_db)) -> Appointment:
    appointment = db.execute(select(Appointment).where(Appointment.access_code == access_code)).scalar_one_or_none()
    if appointment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="appointment not found")
    if appointment.status in {"completed", "cancelled"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="appointment cannot be cancelled")
    appointment.status = "cancelled"
    record_audit(
        db,
        action="patient.appointment_cancelled",
        resource_type="appointment",
        resource_id=appointment.id,
        actor_role="patient",
        department_id=appointment.department_id,
    )
    db.commit()
    db.refresh(appointment)
    return appointment


@router.post("/appointments/{access_code}/reschedule", response_model=AppointmentOut)
def reschedule_appointment(access_code: str, payload: AppointmentReschedule, db: Session = Depends(get_db)) -> Appointment:
    appointment = db.execute(select(Appointment).where(Appointment.access_code == access_code)).scalar_one_or_none()
    if appointment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="appointment not found")
    if appointment.status in {"completed", "cancelled"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="appointment cannot be rescheduled")
    appointment.scheduled_at = payload.scheduled_at
    appointment.status = "rescheduled"
    record_audit(
        db,
        action="patient.appointment_rescheduled",
        resource_type="appointment",
        resource_id=appointment.id,
        actor_role="patient",
        department_id=appointment.department_id,
        payload={"scheduled_at": payload.scheduled_at.isoformat()},
    )
    db.commit()
    db.refresh(appointment)
    return appointment


@router.get("/navigation/{department_id}", response_model=NavigationOut)
def navigation(department_id: str, db: Session = Depends(get_db)) -> NavigationOut:
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="department not found")
    location = db.execute(select(DepartmentLocation).where(DepartmentLocation.department_id == department_id)).scalar_one_or_none()
    return NavigationOut(
        department_id=department.id,
        department_name=department.name,
        building=location.building if location else "门诊楼",
        floor=location.floor if location else "2F",
        room=location.room if location else f"{department.name}诊区",
        instructions=location.instructions if location else "请先到门诊大厅取号，按叫号屏提示前往对应诊区。",
    )


@router.post("/questionnaires", response_model=QuestionnaireOut, status_code=status.HTTP_201_CREATED)
def questionnaire(payload: QuestionnaireCreate, db: Session = Depends(get_db)) -> HealthQuestionnaire:
    score, risk, recommendations = calculate_questionnaire_risk(payload.questionnaire_type, payload.answers)
    row = HealthQuestionnaire(
        patient_ref=payload.patient_ref,
        questionnaire_type=payload.questionnaire_type,
        answers=payload.answers,
        score=score,
        risk_level=risk,
        recommendations=recommendations,
    )
    db.add(row)
    db.flush()
    record_audit(
        db,
        action="patient.questionnaire_submitted",
        resource_type="health_questionnaire",
        resource_id=row.id,
        actor_role="patient",
        metadata={"type": payload.questionnaire_type, "risk": risk, "score": score},
    )
    db.commit()
    db.refresh(row)
    return row


@router.post("/reports/interpret", response_model=ReportInterpretOut)
def report_interpret(payload: ReportInterpretRequest, db: Session = Depends(get_db)) -> ReportInterpretOut:
    result = interpret_report(db, raw_text=payload.raw_text, report_type=payload.report_type)
    row = ReportInterpretation(
        patient_ref=payload.patient_ref,
        report_type=payload.report_type,
        raw_text=payload.raw_text,
        result=result,
        risk_level=result["risk_level"],
    )
    db.add(row)
    db.flush()
    record_audit(
        db,
        action="patient.report_interpreted",
        resource_type="report_interpretation",
        resource_id=row.id,
        actor_role="patient",
        metadata={"report_type": payload.report_type, "risk_level": result["risk_level"]},
    )
    db.commit()
    return ReportInterpretOut(interpretation_id=row.id, **result)


@router.post("/knowledge/search", response_model=PatientKnowledgeSearchOut)
def knowledge_search(payload: KnowledgeSearchRequest, db: Session = Depends(get_db)) -> PatientKnowledgeSearchOut:
    runtime = get_runtime()
    results = retrieve(
        db,
        query=payload.query,
        store=runtime.store,
        embedder=runtime.embedder,
        top_k=payload.top_k,
        published_only=True,
    )
    record_audit(
        db,
        action="patient.knowledge_search",
        resource_type="knowledge_search",
        resource_id="patient-search",
        actor_role="patient",
        metadata={"query": payload.query[:200], "result_count": len(results)},
    )
    db.commit()
    return PatientKnowledgeSearchOut(results=results)


@router.post("/qa", response_model=HealthQaOut)
def health_qa(payload: HealthQaRequest, db: Session = Depends(get_db)) -> HealthQaOut:
    result = answer_health_question(db, question=payload.question)
    row = HealthQaLog(
        patient_ref=payload.patient_ref,
        question=payload.question,
        answer=result["answer"],
        risk_level=result["risk_level"],
        citations={"items": result["citations"]},
    )
    db.add(row)
    db.flush()
    record_audit(
        db,
        action="patient.health_qa",
        resource_type="health_qa",
        resource_id=row.id,
        actor_role="patient",
        metadata={"risk_level": result["risk_level"], "emergency": result["emergency"]},
    )
    db.commit()
    return HealthQaOut(qa_id=row.id, **result)