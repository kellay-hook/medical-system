export interface User {
  id: string
  username: string
  display_name: string
  role: 'patient' | 'doctor' | 'admin' | 'hospital_admin' | 'data_admin' | 'auditor' | 'nurse' | 'case_manager'
  department_id: string | null
  active: boolean
  created_at: string
}

export interface Department {
  id: string
  name: string
  code: string
  active: boolean
}

export interface Invitation {
  id: string
  doctor_id: string
  department_id: string
  status: string
  expires_at: string
  created_at: string
  used_at?: string | null
  patient_url?: string | null
  token?: string | null
}

export interface Citation {
  doc_id: string
  chunk_id: string
  title: string
  source: string
  quote: string
  score: number
}

export interface RedFlag {
  code: string
  label: string
  severity: string
  action: string
}

export interface Triage {
  level: string
  suggested_department: string
  rationale: string
}

export interface Differential {
  condition: string
  likelihood: string
  supporting_evidence: string[]
  against_evidence: string[]
  suggested_tests: string[]
  citations: Citation[]
}

export interface ClinicalDraft {
  summary: string
  hpi: string
  pertinent_negatives: string[]
  missing_information: string[]
  red_flags: RedFlag[]
  triage: Triage
  differentials: Differential[]
  citations: Citation[]
  safety: { passed: boolean; issues: string[] }
  disclaimer: string
}

export interface AgentStep {
  id: string
  agent_name: string
  status: string
  output: Record<string, unknown>
  started_at: string
  finished_at?: string | null
  latency_ms?: number | null
}

export interface AgentRun {
  id: string
  status: string
  provider: string
  model: string
  trace_id: string
  started_at: string
  finished_at?: string | null
  latency_ms?: number | null
  error?: string | null
  steps: AgentStep[]
}

export interface CaseSummary {
  id: string
  patient_ref: string
  department_id: string
  doctor_id: string
  status: string
  source: string
  chief_complaint: string
  data: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface CaseDetail extends CaseSummary {
  latest_draft?: {
    id: string
    case_id: string
    run_id: string
    draft: ClinicalDraft
    safety_passed: boolean
    created_at: string
    finalized_at?: string | null
    finalized_by?: string | null
  } | null
  latest_run?: AgentRun | null
  department_name?: string | null
  doctor_name?: string | null
}

export interface KnowledgeDocument {
  id: string
  title: string
  source: string
  version: string
  department_id: string | null
  published: boolean
  created_at: string
}

export interface AuditEvent {
  id: string
  actor_id: string | null
  actor_role: string
  action: string
  resource_type: string
  resource_id: string
  department_id: string | null
  trace_id: string
  payload_hash: string
  metadata_json: Record<string, unknown>
  created_at: string
}

export interface LicenseStatus {
  present: boolean
  valid: boolean
  tenant_id: string | null
  edition: string | null
  expires_at: string | null
  features: Record<string, unknown>
  error: string | null
}

export type AgentEventName =
  | 'run_started'
  | 'agent_started'
  | 'agent_completed'
  | 'run_completed'
  | 'run_failed'
  | 'heartbeat'

export interface QualityCheck {
  id: string
  case_id: string
  score: number
  issues: { items: Array<{ code: string; message: string; severity: string }>; summary?: string }
  status: string
  created_at: string
}

export interface ClinicalDocument {
  id: string
  case_id: string
  doc_type: string
  content: string
  status: string
  created_at: string
}

export interface CriticalValue {
  id: string
  patient_ref: string
  case_id?: string | null
  value_type: string
  value: string
  severity: string
  status: string
  acknowledged_by?: string | null
  created_at: string
}

export interface ImagingStudy {
  id: string
  patient_ref: string
  modality: string
  body_part: string
  study_date: string
  priority: string
  status: string
  findings: Record<string, unknown>
  report_draft: string
  ai_confidence?: number | null
  created_at: string
}

export interface FollowUpPlan {
  id: string
  case_id?: string | null
  patient_ref: string
  doctor_id?: string | null
  plan_type: string
  start_date: string
  end_date?: string | null
  tasks: Record<string, unknown>
  status: string
  created_at: string
  patient_url?: string | null
}

export interface ClinicalAlert {
  id: string
  patient_ref: string
  case_id?: string | null
  alert_type: string
  severity: string
  message: string
  status: string
  acknowledged_by?: string | null
  created_at: string
}


export interface KnowledgeResult {
  doc_id: string
  chunk_id: string
  title: string
  source: string
  quote: string
  score: number
}
