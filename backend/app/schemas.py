from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class DepartmentOut(ORMModel):
    id: str
    name: str
    code: str
    active: bool


class UserOut(ORMModel):
    id: str
    username: str
    display_name: str
    role: str
    department_id: str | None = None
    active: bool
    created_at: datetime


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)
    role: Literal["patient", "doctor", "admin", "hospital_admin", "data_admin", "auditor", "nurse", "case_manager"]
    department_id: str | None = None


class UserUpdate(BaseModel):
    display_name: str | None = None
    role: Literal["patient", "doctor", "admin", "hospital_admin", "data_admin", "auditor", "nurse", "case_manager"] | None = None
    department_id: str | None = None
    active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class InvitationCreate(BaseModel):
    department_id: str | None = None
    patient_ref: str | None = Field(default=None, max_length=80)
    expires_hours: int = Field(default=24, ge=1, le=168)


class InvitationOut(ORMModel):
    id: str
    doctor_id: str
    department_id: str
    status: str
    expires_at: datetime
    created_at: datetime
    used_at: datetime | None = None
    patient_url: str | None = None
    token: str | None = None


class PatientInvitationView(BaseModel):
    invitation_id: str
    department_name: str
    doctor_name: str
    expires_at: datetime
    status: str
    already_submitted: bool = False


class PatientIntakePayload(BaseModel):
    age: int | None = Field(default=None, ge=0, le=130)
    sex: str | None = Field(default=None, max_length=20)
    chief_complaint: str = Field(min_length=2, max_length=500)
    duration: str = Field(default="", max_length=120)
    severity: str | None = Field(default=None, max_length=40)
    associated_symptoms: list[str] = Field(default_factory=list)
    past_history: str = Field(default="", max_length=2000)
    medications: str = Field(default="", max_length=2000)
    allergies: str = Field(default="", max_length=1000)
    vitals: dict[str, str] = Field(default_factory=dict)
    notes: str = Field(default="", max_length=3000)
    red_flag_answers: dict[str, bool] = Field(default_factory=dict)

    @field_validator("associated_symptoms")
    @classmethod
    def limit_symptoms(cls, value: list[str]) -> list[str]:
        return [item.strip()[:120] for item in value if item.strip()][:30]


class PatientIntakeSubmit(BaseModel):
    consent: bool
    payload: PatientIntakePayload


class PatientIntakeResult(BaseModel):
    case_id: str
    emergency: bool
    triage_level: str
    suggested_department: str
    patient_message: str
    red_flags: list[dict[str, Any]] = Field(default_factory=list)
    track_b_enabled: bool = True


class CaseCreate(BaseModel):
    patient_ref: str = Field(min_length=1, max_length=80)
    department_id: str | None = None
    chief_complaint: str = Field(min_length=2, max_length=500)
    age: int | None = Field(default=None, ge=0, le=130)
    sex: str | None = None
    duration: str = ""
    severity: str | None = None
    associated_symptoms: list[str] = Field(default_factory=list)
    past_history: str = ""
    medications: str = ""
    allergies: str = ""
    vitals: dict[str, str] = Field(default_factory=dict)
    notes: str = ""
    red_flag_answers: dict[str, bool] = Field(default_factory=dict)


class CitationModel(BaseModel):
    doc_id: str
    chunk_id: str
    title: str
    source: str
    quote: str
    score: float = 0.0


class RedFlagModel(BaseModel):
    code: str
    label: str
    severity: str
    action: str


class TriageModel(BaseModel):
    level: str = "routine"
    suggested_department: str = ""
    rationale: str = ""


class DifferentialModel(BaseModel):
    condition: str
    likelihood: str
    supporting_evidence: list[str] = Field(default_factory=list)
    against_evidence: list[str] = Field(default_factory=list)
    suggested_tests: list[str] = Field(default_factory=list)
    citations: list[CitationModel] = Field(default_factory=list)


class SafetyModel(BaseModel):
    passed: bool = False
    issues: list[str] = Field(default_factory=list)


class ClinicalDraftModel(BaseModel):
    summary: str = ""
    hpi: str = ""
    pertinent_negatives: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    red_flags: list[RedFlagModel] = Field(default_factory=list)
    triage: TriageModel = Field(default_factory=TriageModel)
    differentials: list[DifferentialModel] = Field(default_factory=list)
    citations: list[CitationModel] = Field(default_factory=list)
    safety: SafetyModel = Field(default_factory=SafetyModel)
    disclaimer: str = "本内容为AI辅助草稿，仅供医生参考，不构成诊断或治疗建议，最终由医生确认。"


class AgentStepOut(ORMModel):
    id: str
    agent_name: str
    status: str
    output: dict[str, Any]
    started_at: datetime
    finished_at: datetime | None = None
    latency_ms: int | None = None


class AgentRunOut(ORMModel):
    id: str
    status: str
    provider: str
    model: str
    trace_id: str
    started_at: datetime
    finished_at: datetime | None = None
    latency_ms: int | None = None
    error: str | None = None
    steps: list[AgentStepOut] = Field(default_factory=list)


class ClinicalDraftOut(ORMModel):
    id: str
    case_id: str
    run_id: str
    draft: dict[str, Any]
    safety_passed: bool
    created_at: datetime
    finalized_at: datetime | None = None
    finalized_by: str | None = None


class CaseOut(ORMModel):
    id: str
    patient_ref: str
    department_id: str
    doctor_id: str
    status: str
    source: str
    chief_complaint: str
    data: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class CaseDetailOut(CaseOut):
    latest_draft: ClinicalDraftOut | None = None
    latest_run: AgentRunOut | None = None
    department_name: str | None = None
    doctor_name: str | None = None


class FinalizeRequest(BaseModel):
    draft: ClinicalDraftModel
    accepted: bool = True
    comment: str = ""


class FeedbackCreate(BaseModel):
    accepted: bool = False
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str = ""


class KnowledgeDocumentCreate(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    source: str = Field(default="公开指南/机构文档", max_length=500)
    version: str = Field(default="1.0", max_length=80)
    department_id: str | None = None
    content: str = Field(min_length=20)
    publish: bool = False


class KnowledgeDocumentOut(ORMModel):
    id: str
    title: str
    source: str
    version: str
    department_id: str | None = None
    published: bool
    created_at: datetime


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=6, ge=1, le=20)


class AuditEventOut(ORMModel):
    id: str
    actor_id: str | None = None
    actor_role: str
    action: str
    resource_type: str
    resource_id: str
    department_id: str | None = None
    trace_id: str
    payload_hash: str
    metadata_json: dict[str, Any]
    created_at: datetime


class LicenseStatusOut(BaseModel):
    present: bool
    valid: bool
    tenant_id: str | None = None
    edition: str | None = None
    expires_at: str | None = None
    features: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class HealthOut(BaseModel):
    status: str
    version: str
    database: str
    qdrant: str
    llm_provider: str
    track_b_enabled: bool