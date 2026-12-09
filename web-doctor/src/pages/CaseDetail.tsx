import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import AppShell from '../components/AppShell'
import { analyzeCase, finalizeCase, getCase, getCaseAudit } from '../api'
import type { AgentEventName, AuditEvent, CaseDetail as CaseDetailType, Citation, User } from '../types'

const agentLabels: Record<string, string> = {
  intake: '病历结构化',
  red_flag: '红旗识别',
  evidence: '指南检索',
  differential: '鉴别候选',
  safety_reviewer: '安全审查',
  summary: '草稿生成',
}

const likelihoodStyles: Record<string, string> = {
  high: 'bg-rose-50 text-rose-700',
  medium: 'bg-amber-50 text-amber-700',
  low: 'bg-slate-100 text-slate-600',
}

function valueText(value: unknown): string {
  if (value === null || value === undefined || value === '') return '未填写'
  if (Array.isArray(value)) return value.length ? value.join('、') : '未填写'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function dedupeCitations(citations: Citation[] | undefined): Citation[] {
  const seen = new Set<string>()
  return (citations || []).filter((citation) => {
    if (!citation.chunk_id || seen.has(citation.chunk_id)) return false
    seen.add(citation.chunk_id)
    return true
  })
}

export default function CaseDetail({ user, onLogout }: { user: User; onLogout: () => void }) {
  const { caseId } = useParams()
  const [caseDetail, setCaseDetail] = useState<CaseDetailType | null>(null)
  const [audit, setAudit] = useState<AuditEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState('')
  const [events, setEvents] = useState<Array<{ event: AgentEventName; data: Record<string, unknown>; at: string }>>([])
  const [finalized, setFinalized] = useState(false)

  const load = useCallback(async () => {
    if (!caseId) return
    setLoading(true)
    try {
      const [detail, auditRows] = await Promise.all([getCase(caseId), getCaseAudit(caseId)])
      setCaseDetail(detail)
      setAudit(auditRows.slice(-8).reverse())
    } catch (err) {
      setError(err instanceof Error ? err.message : '加载病例失败')
    } finally {
      setLoading(false)
    }
  }, [caseId])

  useEffect(() => {
    load()
  }, [load])

  const draft = caseDetail?.latest_draft?.draft
  const intake = (caseDetail?.data?.intake || caseDetail?.data || {}) as Record<string, unknown>
  const redFlags = draft?.red_flags?.length
    ? draft.red_flags
    : ((caseDetail?.data?.red_flags || []) as Array<{ code: string; label: string; severity: string; action: string }>)
  const triage = draft?.triage || (caseDetail?.data?.triage as { level?: string; suggested_department?: string; rationale?: string })
  const citations = useMemo(() => dedupeCitations(draft?.citations), [draft])

  async function runAnalysis() {
    if (!caseId) return
    setAnalyzing(true)
    setError('')
    setEvents([])
    try {
      await analyzeCase(caseId, (event, data) => {
        setEvents((previous) => [...previous, { event, data, at: new Date().toLocaleTimeString() }])
        if (event === 'run_failed') {
          setError(String(data.error || '分析失败'))
        }
      })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : '分析失败')
    } finally {
      setAnalyzing(false)
    }
  }

  async function finalize() {
    if (!caseId || !draft) return
    try {
      await finalizeCase(caseId, draft, true, '医生确认采纳 AI 草稿并完成最终确认。')
      setFinalized(true)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : '确认失败')
    }
  }

  if (loading && !caseDetail) {
    return (
      <AppShell user={user} onLogout={onLogout}>
        <div className="card p-10 text-center text-sm text-slate-500">加载病例…</div>
      </AppShell>
    )
  }

  if (!caseDetail) {
    return (
      <AppShell user={user} onLogout={onLogout}>
        <div className="card p-10 text-center text-sm text-rose-600">{error || '病例不存在'}</div>
      </AppShell>
    )
  }

  return (
    <AppShell user={user} onLogout={onLogout}>
      <div className="mb-5 flex flex-col justify-between gap-3 lg:flex-row lg:items-end">
        <div>
          <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <Link to="/" className="font-semibold text-teal-700 hover:underline">
              返回工作台
            </Link>
            <span>/</span>
            <span>{caseDetail.patient_ref}</span>
          </div>
          <h1 className="text-2xl font-semibold text-slate-900">{caseDetail.chief_complaint}</h1>
          <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-500">
            <span className="badge bg-slate-100 text-slate-600">{caseDetail.department_name || caseDetail.department_id}</span>
            <span className="badge bg-slate-100 text-slate-600">{caseDetail.source === 'patient_h5' ? '患者 H5' : '医生录入'}</span>
            <span className="badge bg-slate-100 text-slate-600">{caseDetail.status}</span>
            <span>创建于 {new Date(caseDetail.created_at).toLocaleString()}</span>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn-primary" onClick={runAnalysis} disabled={analyzing || finalized}>
            {analyzing ? '多 Agent 分析中…' : draft ? '重新分析' : '运行多 Agent 分析'}
          </button>
          <button className="btn-secondary" onClick={finalize} disabled={!draft || finalized || analyzing}>
            {finalized || caseDetail.status === 'finalized' ? '已确认归档' : '医生确认归档'}
          </button>
        </div>
      </div>

      {error && <div className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      {redFlags.length > 0 && (
        <div className={`mb-5 rounded-2xl border p-5 ${redFlags.some((flag) => flag.severity === 'emergency') ? 'border-rose-200 bg-rose-50' : 'border-amber-200 bg-amber-50'}`}>
          <div className="flex items-center gap-2 text-sm font-bold text-rose-800">
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-rose-600 text-xs text-white">!</span>
            红旗提示
          </div>
          <div className="mt-3 grid gap-2">
            {redFlags.map((flag) => (
              <div key={flag.code} className="rounded-xl bg-white/70 px-3 py-2 text-sm text-slate-700">
                <span className="font-semibold text-rose-800">{flag.label}</span>
                <span className="ml-2 text-xs text-slate-500">{flag.severity}</span>
                <div className="mt-1 text-xs leading-5 text-slate-600">{flag.action}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-[1.45fr_0.85fr]">
        <div className="space-y-5">
          <section className="card p-5">
            <h2 className="text-lg font-semibold text-slate-900">结构化预问诊</h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {[
                ['年龄', intake.age],
                ['性别', intake.sex],
                ['持续时间', intake.duration],
                ['严重程度', intake.severity],
                ['伴随症状', intake.associated_symptoms],
                ['既往史', intake.past_history],
                ['用药', intake.medications],
                ['过敏', intake.allergies],
                ['生命体征', intake.vitals],
              ].map(([label, value]) => (
                <div key={String(label)} className="rounded-xl bg-slate-50 px-3 py-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{String(label)}</div>
                  <div className="mt-1 text-sm leading-6 text-slate-700">{valueText(value)}</div>
                </div>
              ))}
            </div>
            {Boolean(intake.notes) && (
              <div className="mt-3 rounded-xl border border-slate-200 p-3 text-sm leading-6 text-slate-600">
                <span className="font-semibold text-slate-700">备注：</span>
                {String(intake.notes)}
              </div>
            )}
          </section>

          <section className="card p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">Agent 执行轨迹</h2>
              <span className="text-xs text-slate-500">{caseDetail.latest_run?.provider || '未运行'} · {caseDetail.latest_run?.model || '—'}</span>
            </div>
            <div className="mt-4 space-y-2">
              {events.length === 0 && !caseDetail.latest_run?.steps?.length && (
                <div className="rounded-xl bg-slate-50 p-4 text-sm text-slate-500">运行分析后显示 Agent 执行轨迹。</div>
              )}
              {events.map((item, index) => (
                <div key={`${item.at}-${index}`} className="flex items-start gap-3 rounded-xl border border-slate-100 px-3 py-2">
                  <span className={`mt-1 h-2.5 w-2.5 rounded-full ${item.event === 'run_failed' ? 'bg-rose-500' : item.event === 'agent_completed' ? 'bg-emerald-500' : 'bg-sky-500'}`} />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="font-semibold text-slate-700">{item.event}</span>
                      {typeof item.data.agent === 'string' && (
                        <span className="badge bg-slate-100 text-slate-600">{agentLabels[item.data.agent] || item.data.agent}</span>
                      )}
                      <span className="text-xs text-slate-400">{item.at}</span>
                    </div>
                    {typeof item.data.error === 'string' && <div className="mt-1 text-xs text-rose-600">{item.data.error}</div>}
                  </div>
                </div>
              ))}
              {caseDetail.latest_run?.steps?.map((step) => (
                <div key={step.id} className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-sm">
                  <span className="font-medium text-slate-700">{agentLabels[step.agent_name] || step.agent_name}</span>
                  <span className={`badge ${step.status === 'completed' ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                    {step.status}{step.latency_ms ? ` · ${step.latency_ms}ms` : ''}
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="card p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">AI 草稿摘要</h2>
              {draft?.safety && (
                <span className={`badge ${draft.safety.passed ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                  安全审查 {draft.safety.passed ? '通过' : '拦截'}
                </span>
              )}
            </div>
            {draft ? (
              <>
                <div className="mt-4 whitespace-pre-wrap rounded-xl bg-slate-50 p-4 text-sm leading-7 text-slate-700">{draft.summary}</div>
                {draft.safety?.issues?.length > 0 && (
                  <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs leading-6 text-rose-700">
                    {draft.safety.issues.map((issue) => <div key={issue}>· {issue}</div>)}
                  </div>
                )}
                <div className="mt-3 text-xs text-slate-500">{draft.disclaimer}</div>
              </>
            ) : (
              <div className="mt-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-500">尚未生成草稿。</div>
            )}
          </section>

          <section className="card p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">鉴别诊断候选</h2>
              <span className="text-xs text-slate-500">仅供医生参考，不作确定诊断</span>
            </div>
            {!draft?.differentials?.length ? (
              <div className="mt-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-500">暂无鉴别候选，或已被安全审查拦截。</div>
            ) : (
              <div className="mt-4 space-y-3">
                {draft.differentials.map((item) => (
                  <div key={item.condition} className="rounded-2xl border border-slate-200 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-semibold text-slate-900">{item.condition}</h3>
                      <span className={`badge ${likelihoodStyles[item.likelihood] || 'bg-slate-100 text-slate-600'}`}>{item.likelihood}</span>
                    </div>
                    <div className="mt-3 grid gap-3 md:grid-cols-2">
                      <div>
                        <div className="text-xs font-semibold text-slate-500">支持证据</div>
                        <ul className="mt-1 space-y-1 text-xs leading-5 text-slate-600">
                          {item.supporting_evidence.map((evidence) => <li key={evidence}>· {evidence}</li>)}
                        </ul>
                      </div>
                      <div>
                        <div className="text-xs font-semibold text-slate-500">反对/待排除</div>
                        <ul className="mt-1 space-y-1 text-xs leading-5 text-slate-600">
                          {item.against_evidence.map((evidence) => <li key={evidence}>· {evidence}</li>)}
                        </ul>
                      </div>
                    </div>
                    <div className="mt-3">
                      <div className="text-xs font-semibold text-slate-500">建议检查</div>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {item.suggested_tests.map((test) => (
                          <span key={test} className="badge bg-sky-50 text-sky-700">{test}</span>
                        ))}
                      </div>
                    </div>
                    {item.citations.length > 0 && (
                      <div className="mt-3 border-t border-slate-100 pt-3 text-xs text-slate-500">
                        引用：{item.citations.map((citation) => citation.title).join('；')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>

        <aside className="space-y-5">
          <section className="card p-5">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">分诊建议</h2>
            <div className="mt-3 rounded-xl bg-slate-900 p-4 text-white">
              <div className="text-xs text-slate-400">级别</div>
              <div className="mt-1 text-2xl font-semibold">{triage?.level || '未评估'}</div>
              <div className="mt-3 text-xs text-slate-400">建议科室</div>
              <div className="mt-1 text-sm font-semibold text-teal-200">{triage?.suggested_department || '—'}</div>
              {triage?.rationale && <div className="mt-3 text-xs leading-5 text-slate-300">{triage.rationale}</div>}
            </div>
          </section>

          <section className="card p-5">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">缺失信息</h2>
            {draft?.missing_information?.length ? (
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                {draft.missing_information.map((item) => <li key={item}>· {item}</li>)}
              </ul>
            ) : (
              <div className="mt-3 text-sm text-slate-500">暂无。</div>
            )}
          </section>

          <section className="card p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">引用依据</h2>
              <span className="text-xs text-slate-400">{citations.length} 条</span>
            </div>
            <div className="mt-3 space-y-3">
              {citations.length === 0 && <div className="text-sm text-slate-500">暂无引用。</div>}
              {citations.map((citation) => (
                <div key={citation.chunk_id} className="rounded-xl border border-slate-200 p-3">
                  <div className="text-xs font-semibold text-slate-700">{citation.title}</div>
                  <div className="mt-1 text-[11px] text-slate-400">{citation.source}</div>
                  <div className="mt-2 line-clamp-4 text-xs leading-5 text-slate-600">{citation.quote}</div>
                </div>
              ))}
            </div>
          </section>

          <section className="card p-5">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">审计记录</h2>
            <div className="mt-3 space-y-2">
              {audit.length === 0 && <div className="text-sm text-slate-500">暂无审计记录。</div>}
              {audit.map((event) => (
                <div key={event.id} className="rounded-xl bg-slate-50 px-3 py-2 text-xs">
                  <div className="font-semibold text-slate-700">{event.action}</div>
                  <div className="mt-1 text-slate-500">{new Date(event.created_at).toLocaleString()} · {event.actor_role}</div>
                </div>
              ))}
            </div>
          </section>
        </aside>
      </div>
    </AppShell>
  )
}