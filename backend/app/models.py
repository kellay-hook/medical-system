from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def new_id() -> str:
    return str(uuid4())


def utcnow() -> datetime:
    return datetime.utcnow()


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    users: Mapped[list[User]] = relationship(back_populates="department")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    department: Mapped[Department | None] = relationship(back_populates="users")


class PatientInvitation(Base):
    __tablename__ = "patient_invitations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    doctor: Mapped[User] = relationship()
    department: Mapped[Department] = relationship()


class PatientIntake(Base):
    __tablename__ = "patient_intakes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    invitation_id: Mapped[str] = mapped_column(ForeignKey("patient_invitations.id"), unique=True, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    invitation: Mapped[PatientInvitation] = relationship()


class ClinicalCase(Base):
    __tablename__ = "clinical_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="intake_submitted", nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(32), default="patient_h5", nullable=False)
    chief_complaint: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    doctor: Mapped[User] = relationship()
    department: Mapped[Department] = relationship()
    runs: Mapped[list[AgentRun]] = relationship(back_populates="case", cascade="all, delete-orphan")
    drafts: Mapped[list[ClinicalDraft]] = relationship(back_populates="case", cascade="all, delete-orphan")
    feedback: Mapped[list[Feedback]] = relationship(back_populates="case", cascade="all, delete-orphan")


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("clinical_cases.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="fake", nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    trace_id: Mapped[str] = mapped_column(String(64), default=new_id, nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    case: Mapped[ClinicalCase] = relationship(back_populates="runs")
    steps: Mapped[list[AgentStep]] = relationship(back_populates="run", cascade="all, delete-orphan")


class AgentStep(Base):
    __tablename__ = "agent_steps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    input: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    run: Mapped[AgentRun] = relationship(back_populates="steps")


class ClinicalDraft(Base):
    __tablename__ = "clinical_drafts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("clinical_cases.id"), nullable=False, index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), nullable=False, index=True)
    draft: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    safety_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finalized_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    case: Mapped[ClinicalCase] = relationship(back_populates="drafts")


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    source: Mapped[str] = mapped_column(String(500), nullable=False)
    version: Mapped[str] = mapped_column(String(80), default="1.0", nullable=False)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    chunks: Mapped[list[KnowledgeChunk]] = relationship(back_populates="document", cascade="all, delete-orphan")


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (UniqueConstraint("document_id", "chunk_index", name="uq_document_chunk"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("knowledge_documents.id"), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    qdrant_point_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    document: Mapped[KnowledgeDocument] = relationship(back_populates="chunks")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    actor_role: Mapped[str] = mapped_column(String(32), default="system", nullable=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    department_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    trace_id: Mapped[str] = mapped_column(String(64), default=new_id, nullable=False, index=True)
    payload_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("clinical_cases.id"), nullable=False, index=True)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    accepted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    case: Mapped[ClinicalCase] = relationship(back_populates="feedback")

# ---------------------------------------------------------------------------
# Pre-visit services
# ---------------------------------------------------------------------------


class TriageSession(Base):
    __tablename__ = "triage_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    symptoms: Mapped[str] = mapped_column(Text, default="", nullable=False)
    duration: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    severity: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    recommended_department: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="routine", nullable=False)
    red_flags: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    suggested_doctor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    access_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    patient_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    doctor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="booked", nullable=False, index=True)
    queue_no: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="patient_h5", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class HealthQuestionnaire(Base):
    __tablename__ = "health_questionnaires"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    questionnaire_type: Mapped[str] = mapped_column(String(64), nullable=False)
    answers: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="low", nullable=False)
    recommendations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ReportInterpretation(Base):
    __tablename__ = "report_interpretations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    report_type: Mapped[str] = mapped_column(String(80), default="检验报告", nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="routine", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class DepartmentLocation(Base):
    __tablename__ = "department_locations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), unique=True, nullable=False)
    building: Mapped[str] = mapped_column(String(120), default="门诊楼", nullable=False)
    floor: Mapped[str] = mapped_column(String(40), default="2F", nullable=False)
    room: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)


class HealthQaLog(Base):
    __tablename__ = "health_qa_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="routine", nullable=False)
    citations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# ---------------------------------------------------------------------------
# In-visit clinical tools
# ---------------------------------------------------------------------------


class QualityCheck(Base):
    __tablename__ = "quality_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("clinical_cases.id"), nullable=False, index=True)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    issues: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ClinicalDocument(Base):
    __tablename__ = "clinical_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("clinical_cases.id"), nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class CriticalValue(Base):
    __tablename__ = "critical_values"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("clinical_cases.id"), nullable=True, index=True)
    value_type: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="high", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ImagingStudy(Base):
    __tablename__ = "imaging_studies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    modality: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    body_part: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    study_date: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="routine", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    findings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    report_draft: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ai_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Post-visit and follow-up
# ---------------------------------------------------------------------------


class FollowUpPlan(Base):
    __tablename__ = "followup_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("clinical_cases.id"), nullable=True, index=True)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    doctor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    plan_type: Mapped[str] = mapped_column(String(64), default="chronic", nullable=False)
    start_date: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    end_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    tasks: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    access_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class FollowUpCheckin(Base):
    __tablename__ = "followup_checkins"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    plan_id: Mapped[str] = mapped_column(ForeignKey("followup_plans.id"), nullable=False, index=True)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    symptoms: Mapped[str] = mapped_column(Text, default="", nullable=False)
    abnormal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class MedicationReminder(Base):
    __tablename__ = "medication_reminders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("clinical_cases.id"), nullable=True)
    drug_name: Mapped[str] = mapped_column(String(200), nullable=False)
    dose_text: Mapped[str] = mapped_column(String(200), default="按医嘱", nullable=False)
    schedule: Mapped[str] = mapped_column(String(200), default="每日", nullable=False)
    start_date: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    end_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ClinicalAlert(Base):
    __tablename__ = "clinical_alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("clinical_cases.id"), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="medium", nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class PatientSurvey(Base):
    __tablename__ = "patient_surveys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("clinical_cases.id"), nullable=True)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    satisfaction: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    comments: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class HealthRecordEntry(Base):
    __tablename__ = "health_record_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    entry_type: Mapped[str] = mapped_column(String(64), nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="patient_h5", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class FamilyLink(Base):
    __tablename__ = "family_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    family_name: Mapped[str] = mapped_column(String(120), nullable=False)
    relationship: Mapped[str] = mapped_column(String(64), default="家属", nullable=False)
    permissions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Hospital operations
# ---------------------------------------------------------------------------


class DoctorSchedule(Base):
    __tablename__ = "doctor_schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    schedule_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    shift: Mapped[str] = mapped_column(String(32), default="am", nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    booked: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)


class Bed(Base):
    __tablename__ = "beds"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    bed_no: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="available", nullable=False, index=True)
    patient_ref: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Equipment(Base):
    __tablename__ = "equipment"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    modality: Mapped[str] = mapped_column(String(64), nullable=False)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="available", nullable=False)
    next_available: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    utilization: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class WaitPrediction(Base):
    __tablename__ = "wait_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    prediction_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    hour: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_wait_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class OpsMetric(Base):
    __tablename__ = "ops_metrics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    metric_date: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), default="", nullable=False)


# ---------------------------------------------------------------------------
# Data platform
# ---------------------------------------------------------------------------


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="connected", nullable=False, index=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    owner: Mapped[str] = mapped_column(String(120), default="", nullable=False)


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(ForeignKey("data_sources.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errors: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class KnowledgeGraphNode(Base):
    __tablename__ = "knowledge_graph_nodes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    properties: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class KnowledgeGraphEdge(Base):
    __tablename__ = "knowledge_graph_edges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_node_id: Mapped[str] = mapped_column(ForeignKey("knowledge_graph_nodes.id"), nullable=False, index=True)
    target_node_id: Mapped[str] = mapped_column(ForeignKey("knowledge_graph_nodes.id"), nullable=False, index=True)
    relation: Mapped[str] = mapped_column(String(80), nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(80), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), default="local", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    artifact_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.id"), nullable=False, index=True)
    dataset: Mapped[str] = mapped_column(String(200), nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
