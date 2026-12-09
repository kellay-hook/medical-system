export interface User {
  id: string
  username: string
  display_name: string
  role: 'patient' | 'doctor' | 'admin' | 'hospital_admin' | 'data_admin' | 'auditor' | 'nurse' | 'case_manager'
  department_id: string | null
  active: boolean
  created_at: string
}

export interface OpsDashboard {
  appointments_today: number
  in_queue: number
  bed_occupancy: number
  equipment_utilization: number
  open_alerts: number
  followup_completion: number
  patient_satisfaction: number
  quality_score: number
  department_load: Array<{ department: string; appointments: number }>
  wait_predictions: Array<{ department_id: string; hour: number; predicted_wait_minutes: number; confidence: number }>
}

export interface DoctorSchedule {
  id: string
  doctor_id: string
  department_id: string
  schedule_date: string
  shift: string
  capacity: number
  booked: number
  status: string
}

export interface Bed {
  id: string
  department_id: string
  bed_no: string
  status: string
  patient_ref: string
  updated_at: string
}

export interface Equipment {
  id: string
  name: string
  modality: string
  department_id?: string | null
  status: string
  next_available?: string | null
  utilization: number
}

export interface QualityCheck {
  id: string
  case_id: string
  score: number
  issues: { items: Array<{ code: string; message: string; severity: string }>; summary?: string }
  status: string
  created_at: string
}

export interface DataSource {
  id: string
  name: string
  source_type: string
  status: string
  last_sync_at?: string | null
  config: Record<string, unknown>
  owner: string
}

export interface IngestionJob {
  id: string
  source_id: string
  status: string
  started_at: string
  finished_at?: string | null
  records: number
  errors: Record<string, unknown>
}

export interface GraphNode {
  id: string
  node_type: string
  name: string
  properties: Record<string, unknown>
}

export interface GraphEdge {
  id: string
  source_node_id: string
  target_node_id: string
  relation: string
  weight: number
}

export interface KnowledgeGraph {
  nodes: GraphNode[]
  edges: GraphEdge[]
  node_count: number
  edge_count: number
}

export interface ModelVersion {
  id: string
  name: string
  version: string
  provider: string
  status: string
  metrics: Record<string, unknown>
  artifact_hash: string
  created_at: string
}

export interface ModelEvaluation {
  id: string
  model_version_id: string
  dataset: string
  metrics: Record<string, unknown>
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

export interface KnowledgeResult {
  doc_id: string
  chunk_id: string
  title: string
  source: string
  quote: string
  score: number
}
