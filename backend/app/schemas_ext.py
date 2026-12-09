from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from .schemas import ORMModel


class TriageRequest(BaseModel):
    patient_ref: str = ""
    symptoms: str = Field(min_length=2, max_length=1000)
    duration: str = ""
    severity: str = "中等"
    associated_symptoms: list[str] = Field(default_factory=list)


class TriageResponse(BaseModel):
    triage_id: str
    recommended_department: str
    priority: str
    suggested_doctor_id: str | None = None
    suggested_doctor_name: str | None = None
    red_flags: list[dict[str, Any]] = Field(default_factory=list)
    rationale: str = ""
    disclaimer: str = "导诊建议仅供参考，最终以医院现场分诊和医生判断为准。"


class AppointmentCreate(BaseModel):
    patient_ref: str = Field(min_length=1, max_length=120)
    patient_name: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=40)
    department_id: str
    doctor_id: str | None = None
    scheduled_at: datetime
    source: str = "patient_h5"


class AppointmentOut(ORMModel):
    id: str
    access_code: str
    patient_ref: str
    patient_name: str
    department_id: str
    doctor_id: str | None = None
    scheduled_at: datetime
    status: str
    queue_no: str
    created_at: datetime


class AppointmentReschedule(BaseModel):
    scheduled_at: datetime


class QuestionnaireCreate(BaseModel):
    patient_ref: str = ""
    questionnaire_type: Literal["hypertension", "diabetes", "pregnancy", "chronic", "general"]
    answers: dict[str, Any] = Field(default_factory=dict)


class QuestionnaireOut(ORMModel):
    id: str
    patient_ref: str
    questionnaire_type: str
    answers: dict[str, Any]
    score: int
    risk_level: str
    recommendations: dict[str, Any]
    created_at: datetime


class NavigationOut(BaseModel):
    department_id: str
    department_name: str
    building: str
    floor: str
    room: str
    instructions: str


class ReportInterpretRequest(BaseModel):
    patient_ref: str = ""
    report_type: str = "检验报告"
    raw_text: str = Field(min_length=5, max_length=12000)


class ReportInterpretOut(BaseModel):
    interpretation_id: str
    summary: str
    abnormal_items: list[dict[str, Any]] = Field(default_factory=list)
    possible_meanings: list[str] = Field(default_factory=list)
    suggested_next_steps: list[str] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    risk_level: str = "routine"
    disclaimer: str = "报告解读仅供理解参考，不构成诊断，请以医生面诊和正式报告结论为准。"


class HealthQaRequest(BaseModel):
    patient_ref: str = ""
    question: str = Field(min_length=2, max_length=2000)


class HealthQaOut(BaseModel):
    qa_id: str
    answer: str
    risk_level: str = "routine"
    citations: list[dict[str, Any]] = Field(default_factory=list)
    emergency: bool = False
    disclaimer: str = "健康问答不提供诊断或处方，如出现紧急症状请立即就医或拨打120。"


class PatientKnowledgeSearchOut(BaseModel):
    results: list[dict[str, Any]] = Field(default_factory=list)
    disclaimer: str = "以下为知识库检索结果，仅供健康科普和就医参考，不构成诊断或处方；如出现紧急症状请立即就医或拨打120。"


class QualityCheckOut(ORMModel):
    id: str
    case_id: str
    score: int
    issues: dict[str, Any]
    status: str
    created_at: datetime


class DocumentGenerateRequest(BaseModel):
    doc_type: Literal["outpatient_note", "discharge_summary", "followup_plan"]


class ClinicalDocumentOut(ORMModel):
    id: str
    case_id: str
    doc_type: str
    content: str
    status: str
    created_at: datetime


class CriticalValueOut(ORMModel):
    id: str
    patient_ref: str
    case_id: str | None = None
    value_type: str
    value: str
    severity: str
    status: str
    acknowledged_by: str | None = None
    created_at: datetime


class ImagingStudyOut(ORMModel):
    id: str
    patient_ref: str
    modality: str
    body_part: str
    study_date: datetime
    priority: str
    status: str
    findings: dict[str, Any]
    report_draft: str
    ai_confidence: float | None = None
    created_at: datetime


class ImagingReportRequest(BaseModel):
    findings: dict[str, Any] = Field(default_factory=dict)


class FollowUpPlanCreate(BaseModel):
    case_id: str | None = None
    patient_ref: str
    plan_type: str = "chronic"
    tasks: list[dict[str, Any]] = Field(default_factory=list)
    duration_days: int = Field(default=30, ge=1, le=365)


class FollowUpPlanOut(ORMModel):
    id: str
    case_id: str | None = None
    patient_ref: str
    doctor_id: str | None = None
    plan_type: str
    start_date: datetime
    end_date: datetime | None = None
    tasks: dict[str, Any]
    status: str
    created_at: datetime
    patient_url: str | None = None


class FollowUpCheckinCreate(BaseModel):
    metrics: dict[str, Any] = Field(default_factory=dict)
    symptoms: str = ""


class FollowUpCheckinOut(ORMModel):
    id: str
    plan_id: str
    patient_ref: str
    metrics: dict[str, Any]
    symptoms: str
    abnormal: bool
    created_at: datetime


class MedicationReminderCreate(BaseModel):
    patient_ref: str
    case_id: str | None = None
    drug_name: str
    dose_text: str = "按医嘱"
    schedule: str = "每日"
    duration_days: int = Field(default=30, ge=1, le=365)


class MedicationReminderOut(ORMModel):
    id: str
    patient_ref: str
    case_id: str | None = None
    drug_name: str
    dose_text: str
    schedule: str
    start_date: datetime
    end_date: datetime | None = None
    active: bool
    created_at: datetime


class ClinicalAlertOut(ORMModel):
    id: str
    patient_ref: str
    case_id: str | None = None
    alert_type: str
    severity: str
    message: str
    status: str
    acknowledged_by: str | None = None
    created_at: datetime


class SurveyCreate(BaseModel):
    patient_ref: str
    case_id: str | None = None
    satisfaction: int = Field(default=5, ge=1, le=5)
    comments: str = ""


class HealthRecordEntryOut(ORMModel):
    id: str
    patient_ref: str
    entry_type: str
    data: dict[str, Any]
    source: str
    created_at: datetime


class FamilyLinkCreate(BaseModel):
    patient_ref: str
    family_name: str
    relationship: str = "家属"
    permissions: dict[str, Any] = Field(default_factory=lambda: {"view_records": True, "receive_alerts": True})


class OpsDashboardOut(BaseModel):
    appointments_today: int
    in_queue: int
    bed_occupancy: float
    equipment_utilization: float
    open_alerts: int
    followup_completion: float
    patient_satisfaction: float
    quality_score: float
    department_load: list[dict[str, Any]] = Field(default_factory=list)
    wait_predictions: list[dict[str, Any]] = Field(default_factory=list)


class DoctorScheduleOut(ORMModel):
    id: str
    doctor_id: str
    department_id: str
    schedule_date: datetime
    shift: str
    capacity: int
    booked: int
    status: str


class BedOut(ORMModel):
    id: str
    department_id: str
    bed_no: str
    status: str
    patient_ref: str
    updated_at: datetime


class EquipmentOut(ORMModel):
    id: str
    name: str
    modality: str
    department_id: str | None = None
    status: str
    next_available: datetime | None = None
    utilization: float


class WaitPredictionOut(ORMModel):
    id: str
    department_id: str
    prediction_date: datetime
    hour: int
    predicted_wait_minutes: int
    confidence: float


class OpsMetricOut(ORMModel):
    id: str
    metric_date: datetime
    department_id: str | None = None
    metric_name: str
    value: float
    unit: str


class DataSourceOut(ORMModel):
    id: str
    name: str
    source_type: str
    status: str
    last_sync_at: datetime | None = None
    config: dict[str, Any]
    owner: str


class IngestionJobOut(ORMModel):
    id: str
    source_id: str
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    records: int
    errors: dict[str, Any]


class KnowledgeGraphNodeOut(ORMModel):
    id: str
    node_type: str
    name: str
    properties: dict[str, Any]


class KnowledgeGraphEdgeOut(ORMModel):
    id: str
    source_node_id: str
    target_node_id: str
    relation: str
    weight: float


class KnowledgeGraphOut(BaseModel):
    nodes: list[KnowledgeGraphNodeOut]
    edges: list[KnowledgeGraphEdgeOut]
    node_count: int
    edge_count: int


class ModelVersionOut(ORMModel):
    id: str
    name: str
    version: str
    provider: str
    status: str
    metrics: dict[str, Any]
    artifact_hash: str
    created_at: datetime


class ModelEvaluationOut(ORMModel):
    id: str
    model_version_id: str
    dataset: str
    metrics: dict[str, Any]
    created_at: datetime