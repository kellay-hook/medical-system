import type {
  AuditEvent,
  Bed,
  DataSource,
  DoctorSchedule,
  Equipment,
  IngestionJob,
  KnowledgeGraph,
  KnowledgeResult,
  ModelEvaluation,
  ModelVersion,
  OpsDashboard,
  QualityCheck,
  User,
} from './types'

const API_BASE = import.meta.env.VITE_API_BASE_URL || ''
const TOKEN_KEY = 'medagent_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY)
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (response.status === 401) clearToken()
  if (!response.ok) throw new Error((await response.text()) || `Request failed: ${response.status}`)
  return response.json() as Promise<T>
}

export async function login(username: string, password: string): Promise<{ access_token: string }> {
  return request('/api/v1/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) })
}

export async function me(): Promise<User> {
  return request('/api/v1/auth/me')
}

export const getOpsDashboard = () => request<OpsDashboard>('/api/v1/ops/dashboard')
export const listSchedules = () => request<DoctorSchedule[]>('/api/v1/ops/schedules')
export const listBeds = () => request<Bed[]>('/api/v1/ops/beds')
export const listEquipment = () => request<Equipment[]>('/api/v1/ops/equipment')
export const getQualityMetrics = () => request<{ average_score: number; checks: QualityCheck[] }>('/api/v1/ops/quality-metrics')
export const listDataSources = () => request<DataSource[]>('/api/v1/data/sources')
export const syncDataSource = (id: string) => request<IngestionJob>(`/api/v1/data/sources/${id}/sync`, { method: 'POST' })
export const listIngestionJobs = () => request<IngestionJob[]>('/api/v1/data/ingestion-jobs')
export const getKnowledgeGraph = () => request<KnowledgeGraph>('/api/v1/data/knowledge-graph')
export const listModels = () => request<ModelVersion[]>('/api/v1/data/models')
export const listEvaluations = () => request<ModelEvaluation[]>('/api/v1/data/evaluations')
export const listAudit = () => request<AuditEvent[]>('/api/v1/admin/audit')
export const activateModel = (id: string) => request<ModelVersion>(`/api/v1/data/models/${id}/activate`, { method: 'POST' })

export async function searchKnowledge(query: string, topK = 6): Promise<KnowledgeResult[]> {
  const result = await request<{ results: KnowledgeResult[] }>('/api/v1/knowledge/search', {
    method: 'POST',
    body: JSON.stringify({ query, top_k: topK }),
  })
  return result.results
}
