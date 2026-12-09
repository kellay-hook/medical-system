import type {
  AgentEventName,
  AuditEvent,
  CaseDetail,
  CaseSummary,
  ClinicalDraft,
  Department,
  Invitation,
  ClinicalAlert,
  ClinicalDocument,
  CriticalValue,
  FollowUpPlan,
  ImagingStudy,
  KnowledgeDocument,
  KnowledgeResult,
  LicenseStatus,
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
  if (response.status === 401) {
    clearToken()
  }
  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || `Request failed: ${response.status}`)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export async function login(username: string, password: string): Promise<{ access_token: string; expires_in: number }> {
  return request('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export async function me(): Promise<User> {
  return request('/api/v1/auth/me')
}

export async function listDepartments(): Promise<Department[]> {
  return request('/api/v1/auth/departments')
}

export async function listCases(): Promise<CaseSummary[]> {
  return request('/api/v1/cases')
}

export async function getCase(id: string): Promise<CaseDetail> {
  return request(`/api/v1/cases/${id}`)
}

export async function createInvitation(input: { department_id?: string; expires_hours?: number }): Promise<Invitation> {
  return request('/api/v1/invitations', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function createCase(input: Record<string, unknown>): Promise<CaseSummary> {
  return request('/api/v1/cases', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function finalizeCase(
  id: string,
  draft: ClinicalDraft,
  accepted = true,
  comment = '',
): Promise<unknown> {
  return request(`/api/v1/cases/${id}/finalize`, {
    method: 'POST',
    body: JSON.stringify({ draft, accepted, comment }),
  })
}

export async function listKnowledge(): Promise<KnowledgeDocument[]> {
  return request('/api/v1/knowledge/documents')
}

export async function createKnowledge(input: {
  title: string
  source: string
  version: string
  content: string
  publish: boolean
}): Promise<KnowledgeDocument> {
  return request('/api/v1/knowledge/documents', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function listUsers(): Promise<User[]> {
  return request('/api/v1/admin/users')
}

export async function createUser(input: {
  username: string
  password: string
  display_name: string
  role: 'patient' | 'doctor' | 'admin' | 'auditor'
  department_id?: string | null
}): Promise<User> {
  return request('/api/v1/admin/users', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function listAudit(): Promise<AuditEvent[]> {
  return request('/api/v1/admin/audit')
}

export async function getLicense(): Promise<LicenseStatus> {
  return request('/api/v1/admin/license')
}

export async function getCaseAudit(id: string): Promise<AuditEvent[]> {
  return request(`/api/v1/cases/${id}/audit`)
}

export async function analyzeCase(
  id: string,
  onEvent: (event: AgentEventName, data: Record<string, unknown>) => void,
): Promise<void> {
  const token = getToken()
  const response = await fetch(`${API_BASE}/api/v1/cases/${id}/analyze`, {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!response.ok || !response.body) {
    throw new Error(await response.text())
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''
    for (const block of blocks) {
      let eventName = 'message'
      const dataLines: string[] = []
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) eventName = line.slice(6).trim()
        if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
      }
      if (!dataLines.length) continue
      try {
        const data = JSON.parse(dataLines.join('\n')) as Record<string, unknown>
        onEvent(eventName as AgentEventName, data)
      } catch {
        // Ignore malformed heartbeat fragments.
      }
    }
  }
}

export async function runQualityCheck(caseId: string): Promise<QualityCheck> {
  return request(`/api/v1/doctor/cases/${caseId}/quality-check`, { method: 'POST' })
}

export async function generateDocument(caseId: string, docType: string): Promise<ClinicalDocument> {
  return request(`/api/v1/doctor/cases/${caseId}/documents`, {
    method: 'POST',
    body: JSON.stringify({ doc_type: docType }),
  })
}

export async function listDocuments(caseId: string): Promise<ClinicalDocument[]> {
  return request(`/api/v1/doctor/cases/${caseId}/documents`)
}

export async function listCriticalValues(): Promise<CriticalValue[]> {
  return request('/api/v1/doctor/critical-values')
}

export async function acknowledgeCriticalValue(id: string): Promise<CriticalValue> {
  return request(`/api/v1/doctor/critical-values/${id}/acknowledge`, { method: 'POST' })
}

export async function listImagingStudies(): Promise<ImagingStudy[]> {
  return request('/api/v1/doctor/imaging/studies')
}

export async function generateImagingReport(id: string, findings: Record<string, unknown>): Promise<ImagingStudy> {
  return request(`/api/v1/doctor/imaging/studies/${id}/report-draft`, {
    method: 'POST',
    body: JSON.stringify({ findings }),
  })
}

export async function createFollowupPlan(caseId: string, patientRef: string, planType = 'chronic'): Promise<FollowUpPlan> {
  return request(`/api/v1/doctor/cases/${caseId}/followup-plan`, {
    method: 'POST',
    body: JSON.stringify({ patient_ref: patientRef, plan_type: planType, duration_days: 30 }),
  })
}

export async function listFollowupPlans(): Promise<FollowUpPlan[]> {
  return request('/api/v1/followups/plans')
}

export async function listFollowupAlerts(): Promise<ClinicalAlert[]> {
  return request('/api/v1/followups/alerts')
}

export async function acknowledgeFollowupAlert(id: string): Promise<ClinicalAlert> {
  return request(`/api/v1/followups/alerts/${id}/acknowledge`, { method: 'POST' })
}


export async function searchKnowledge(query: string, topK = 6): Promise<KnowledgeResult[]> {
  const result = await request<{ results: KnowledgeResult[] }>('/api/v1/knowledge/search', {
    method: 'POST',
    body: JSON.stringify({ query, top_k: topK }),
  })
  return result.results
}
