import { FormEvent, useEffect, useState } from 'react'
import {
  activateModel,
  clearToken,
  getKnowledgeGraph,
  getOpsDashboard,
  getQualityMetrics,
  getToken,
  listAudit,
  listBeds,
  listDataSources,
  listEquipment,
  listEvaluations,
  listIngestionJobs,
  listModels,
  listSchedules,
  login,
  searchKnowledge,
  me,
  setToken,
  syncDataSource,
} from './api'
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

type Tab = 'ops' | 'quality' | 'data' | 'audit'

const tabLabels: Record<Tab, string> = {
  ops: '运营总览',
  quality: '医疗质控',
  data: '数据平台',
  audit: '审计日志',
}

const roleLabels: Record<string, string> = {
  admin: '超级管理员',
  hospital_admin: '医院管理员',
  data_admin: '数据平台管理员',
  auditor: '审计员',
}

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState<Tab>('ops')
  const [error, setError] = useState('')

  const [username, setUsername] = useState('hospital')
  const [password, setPassword] = useState('Hospital@12345')
  const [loggingIn, setLoggingIn] = useState(false)

  const [dashboard, setDashboard] = useState<OpsDashboard | null>(null)
  const [schedules, setSchedules] = useState<DoctorSchedule[]>([])
  const [beds, setBeds] = useState<Bed[]>([])
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [quality, setQuality] = useState<{ average_score: number; checks: QualityCheck[] } | null>(null)
  const [sources, setSources] = useState<DataSource[]>([])
  const [jobs, setJobs] = useState<IngestionJob[]>([])
  const [graph, setGraph] = useState<KnowledgeGraph | null>(null)
  const [models, setModels] = useState<ModelVersion[]>([])
  const [evaluations, setEvaluations] = useState<ModelEvaluation[]>([])
  const [audit, setAudit] = useState<AuditEvent[]>([])
  const [knowledgeQuery, setKnowledgeQuery] = useState('')
  const [knowledgeResults, setKnowledgeResults] = useState<KnowledgeResult[]>([])
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!getToken()) {
      setLoading(false)
      return
    }
    me().then((value) => {
      setUser(value)
      setTab(value.role === 'data_admin' ? 'data' : 'ops')
    }).catch(() => clearToken()).finally(() => setLoading(false))
  }, [])

  async function loadTab(nextTab: Tab) {
    setTab(nextTab)
    setError('')
    try {
      if (nextTab === 'ops') {
        const [d, s, b, e] = await Promise.all([getOpsDashboard(), listSchedules(), listBeds(), listEquipment()])
        setDashboard(d); setSchedules(s); setBeds(b); setEquipment(e)
      }
      if (nextTab === 'quality') setQuality(await getQualityMetrics())
      if (nextTab === 'data') {
        const [src, j, g, m, ev] = await Promise.all([listDataSources(), listIngestionJobs(), getKnowledgeGraph(), listModels(), listEvaluations()])
        setSources(src); setJobs(j); setGraph(g); setModels(m); setEvaluations(ev)
      }
      if (nextTab === 'audit') setAudit(await listAudit())
    } catch (err) {
      setError(err instanceof Error ? err.message : '加载失败')
    }
  }

  useEffect(() => {
    if (user) loadTab(tab)
  }, [user])

  async function submitLogin(event: FormEvent) {
    event.preventDefault()
    setLoggingIn(true)
    setError('')
    try {
      const token = await login(username, password)
      setToken(token.access_token)
      const value = await me()
      setUser(value)
      setTab(value.role === 'data_admin' ? 'data' : 'ops')
    } catch (err) {
      setError(err instanceof Error ? err.message : '登录失败')
    } finally {
      setLoggingIn(false)
    }
  }

  function logout() {
    clearToken()
    setUser(null)
  }

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">正在加载控制台…</div>
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-900 px-4">
        <form onSubmit={submitLogin} className="w-full max-w-md rounded-3xl bg-white p-8 shadow-2xl">
          <div className="mb-6">
            <div className="text-xs font-bold tracking-[0.2em] text-teal-700">MEDAGENT CONSOLE</div>
            <h1 className="mt-2 text-2xl font-semibold text-slate-900">医院运营与数据平台</h1>
            <p className="mt-2 text-sm text-slate-500">面向医院管理员、数据平台管理员和审计员。</p>
          </div>
          <div className="space-y-3">
            <label><span className="label">用户名</span><input className="input" value={username} onChange={(e) => setUsername(e.target.value)} /></label>
            <label><span className="label">密码</span><input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
            {error && <div className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}
            <button className="btn-primary w-full" disabled={loggingIn}>{loggingIn ? '登录中…' : '进入控制台'}</button>
          </div>
          <div className="mt-5 rounded-xl bg-slate-50 p-4 text-xs leading-6 text-slate-500">
            hospital / Hospital@12345 · data / Data@12345 · admin / Admin@12345 · auditor / Auditor@12345
          </div>
        </form>
      </div>
    )
  }

  const canOps = ['admin', 'hospital_admin', 'auditor'].includes(user.role)
  const canData = ['admin', 'data_admin', 'auditor'].includes(user.role)
  const visibleTabs = (['ops', 'quality', 'data', 'audit'] as Tab[]).filter((item) => (item === 'data' ? canData : item === 'audit' ? true : canOps))

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-slate-900 text-lg font-bold text-white">M</div>
            <div>
              <div className="text-sm font-bold text-slate-900">MedAgent Console</div>
              <div className="text-[11px] text-slate-500">医院运营 · 数据治理 · 审计</div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="text-right">
              <div className="text-sm font-semibold text-slate-800">{user.display_name}</div>
              <div className="text-[11px] text-slate-500">{roleLabels[user.role] || user.role}</div>
            </div>
            <button className="btn-secondary" onClick={logout}>退出</button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 py-6">
        {error && <div className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
        <div className="mb-5 flex flex-wrap gap-2">
          {visibleTabs.map((item) => (
            <button key={item} className={`rounded-xl px-4 py-2 text-sm font-semibold ${tab === item ? 'bg-teal-700 text-white' : 'border border-slate-300 bg-white text-slate-700'}`} onClick={() => loadTab(item)}>
              {tabLabels[item]}
            </button>
          ))}
        </div>

        {tab === 'ops' && dashboard && (
          <div className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {[
                ['今日预约', dashboard.appointments_today, '人次'],
                ['候诊队列', dashboard.in_queue, '人'],
                ['床位占用', `${Math.round(dashboard.bed_occupancy * 100)}%`, ''],
                ['设备利用率', `${Math.round(dashboard.equipment_utilization * 100)}%`, ''],
                ['开放预警', dashboard.open_alerts, '条'],
                ['随访完成', `${Math.round(dashboard.followup_completion * 100)}%`, ''],
                ['患者满意度', dashboard.patient_satisfaction, '分'],
                ['质控均分', dashboard.quality_score, '分'],
              ].map(([label, value, unit]) => (
                <div key={String(label)} className="card p-5">
                  <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{String(label)}</div>
                  <div className="mt-2 text-3xl font-semibold text-slate-900">{String(value)}<span className="ml-1 text-sm font-normal text-slate-400">{String(unit)}</span></div>
                </div>
              ))}
            </div>
            <div className="grid gap-5 xl:grid-cols-2">
              <section className="card p-5">
                <h2 className="text-lg font-semibold text-slate-900">候诊时间预测</h2>
                <div className="mt-4 space-y-2">
                  {dashboard.wait_predictions.map((item) => (
                    <div key={`${item.hour}-${item.predicted_wait_minutes}`} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2 text-sm">
                      <span>{String(item.hour).padStart(2, '0')}:00</span>
                      <span className="font-semibold text-slate-800">{item.predicted_wait_minutes} 分钟</span>
                      <span className="text-xs text-slate-400">置信度 {item.confidence}</span>
                    </div>
                  ))}
                </div>
              </section>
              <section className="card p-5">
                <h2 className="text-lg font-semibold text-slate-900">科室负载</h2>
                <div className="mt-4 space-y-2">
                  {dashboard.department_load.map((item) => (
                    <div key={item.department} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2 text-sm">
                      <span>{item.department}</span>
                      <span className="font-semibold text-slate-800">{item.appointments} 人次</span>
                    </div>
                  ))}
                </div>
              </section>
            </div>
            <div className="grid gap-5 xl:grid-cols-2">
              <section className="card p-5">
                <h2 className="text-lg font-semibold text-slate-900">床位状态</h2>
                <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {beds.map((bed) => <div key={bed.id} className={`rounded-xl px-3 py-2 text-sm ${bed.status === 'occupied' ? 'bg-rose-50 text-rose-700' : 'bg-emerald-50 text-emerald-700'}`}>{bed.bed_no} · {bed.status}</div>)}
                </div>
              </section>
              <section className="card p-5">
                <h2 className="text-lg font-semibold text-slate-900">设备与排班</h2>
                <div className="mt-4 space-y-2">
                  {equipment.map((item) => <div key={item.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2 text-sm"><span>{item.name} · {item.modality}</span><span className="text-slate-500">{Math.round(item.utilization * 100)}%</span></div>)}
                  {schedules.slice(0, 4).map((item) => <div key={item.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2 text-sm"><span>{new Date(item.schedule_date).toLocaleDateString()} · {item.shift}</span><span className="text-slate-500">{item.booked}/{item.capacity}</span></div>)}
                </div>
              </section>
            </div>
          </div>
        )}

        {tab === 'quality' && quality && (
          <div className="space-y-5">
            <section className="card p-6">
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">平均质控得分</div>
              <div className="mt-2 text-5xl font-semibold text-slate-900">{quality.average_score}</div>
            </section>
            <section className="card overflow-hidden">
              <div className="border-b border-slate-200 px-5 py-4"><h2 className="text-lg font-semibold text-slate-900">最近质控记录</h2></div>
              <div className="divide-y divide-slate-100">
                {quality.checks.map((check) => (
                  <div key={check.id} className="px-5 py-4">
                    <div className="flex items-center justify-between"><span className="font-semibold text-slate-800">病例 {check.case_id.slice(0, 8)}</span><span className="badge bg-teal-50 text-teal-700">{check.score} 分</span></div>
                    <div className="mt-2 space-y-1">{(check.issues.items || []).map((issue) => <div key={issue.code} className="text-xs text-slate-500">· {issue.message}</div>)}</div>
                  </div>
                ))}
              </div>
            </section>
          </div>
        )}

        {tab === 'data' && (
          <div className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="card p-5"><div className="text-xs text-slate-500">数据源</div><div className="mt-2 text-3xl font-semibold">{sources.length}</div></div>
              <div className="card p-5"><div className="text-xs text-slate-500">知识图谱节点</div><div className="mt-2 text-3xl font-semibold">{graph?.node_count ?? 0}</div></div>
              <div className="card p-5"><div className="text-xs text-slate-500">模型版本</div><div className="mt-2 text-3xl font-semibold">{models.length}</div></div>
            </div>
            <section className="card overflow-hidden">
              <div className="border-b border-slate-200 px-5 py-4"><h2 className="text-lg font-semibold text-slate-900">数据源与同步</h2></div>
              <div className="divide-y divide-slate-100">
                {sources.map((source) => (
                  <div key={source.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                    <div><div className="font-semibold text-slate-800">{source.name}</div><div className="text-xs text-slate-500">{source.source_type} · {source.owner} · {source.status}</div></div>
                    <button className="btn-secondary" disabled={busy || !['admin', 'data_admin'].includes(user.role)} onClick={async () => {
                      setBusy(true)
                      try { await syncDataSource(source.id); const [src, j] = await Promise.all([listDataSources(), listIngestionJobs()]); setSources(src); setJobs(j) } catch (err) { setError(err instanceof Error ? err.message : '同步失败') } finally { setBusy(false) }
                    }}>同步</button>
                  </div>
                ))}
              </div>
            </section>
            <div className="grid gap-5 xl:grid-cols-2">
              <section className="card overflow-hidden">
                <div className="border-b border-slate-200 px-5 py-4"><h2 className="text-lg font-semibold text-slate-900">模型版本</h2></div>
                <div className="divide-y divide-slate-100">
                  {models.map((model) => (
                    <div key={model.id} className="px-5 py-4">
                      <div className="flex items-center justify-between"><span className="font-semibold text-slate-800">{model.name} · {model.version}</span><span className={`badge ${model.status === 'active' ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'}`}>{model.status}</span></div>
                      <div className="mt-1 text-xs text-slate-500">{model.provider} · {JSON.stringify(model.metrics)}</div>
                      {model.status !== 'active' && ['admin', 'data_admin'].includes(user.role) && <button className="btn-secondary mt-2" onClick={async () => { await activateModel(model.id); setModels(await listModels()) }}>设为 active</button>}
                    </div>
                  ))}
                </div>
              </section>
              <section className="card overflow-hidden">
                <div className="border-b border-slate-200 px-5 py-4"><h2 className="text-lg font-semibold text-slate-900">最近同步任务</h2></div>
                <div className="divide-y divide-slate-100">
                  {jobs.slice(0, 8).map((job) => <div key={job.id} className="flex items-center justify-between px-5 py-3 text-sm"><span>{new Date(job.started_at).toLocaleString()}</span><span className="text-slate-500">{job.records} 条</span><span className="badge bg-emerald-50 text-emerald-700">{job.status}</span></div>)}
                </div>
              </section>
            </div>
            <section className="card p-5">
              <h2 className="text-lg font-semibold text-slate-900">院内知识检索</h2>
              <p className="mt-1 text-xs text-slate-500">只读检索指南、制度和院内知识库，返回原文片段和来源，不使用聊天式问答。</p>
              <form className="mt-4 flex flex-wrap gap-2" onSubmit={(e) => {
                e.preventDefault()
                setError('')
                searchKnowledge(knowledgeQuery, 8).then(setKnowledgeResults).catch((err) => setError(err instanceof Error ? err.message : '检索失败'))
              }}>
                <input className="input max-w-xl flex-1" required placeholder="例如：随访制度、抗菌药物、病历质控" value={knowledgeQuery} onChange={(e) => setKnowledgeQuery(e.target.value)} />
                <button className="btn-primary">检索</button>
              </form>
              <div className="mt-4 space-y-3">
                {knowledgeResults.map((item) => (
                  <div key={item.chunk_id} className="rounded-2xl border border-slate-200 p-4">
                    <div className="font-semibold text-slate-900">{item.title}</div>
                    <div className="mt-1 text-[11px] text-slate-400">{item.source}</div>
                    <div className="mt-2 text-sm leading-6 text-slate-600">{item.quote}</div>
                  </div>
                ))}
              </div>
            </section>
            <section className="card p-5">
              <h2 className="text-lg font-semibold text-slate-900">知识图谱概览</h2>
              <div className="mt-4 flex flex-wrap gap-2">
                {graph?.nodes.map((node) => <span key={node.id} className="badge bg-sky-50 text-sky-700">{node.node_type}: {node.name}</span>)}
              </div>
              <div className="mt-3 text-xs text-slate-500">{graph?.edge_count ?? 0} 条关系 · {evaluations.length} 条模型评估记录</div>
            </section>
          </div>
        )}

        {tab === 'audit' && (
          <section className="card overflow-hidden">
            <div className="border-b border-slate-200 px-5 py-4"><h2 className="text-lg font-semibold text-slate-900">审计日志</h2><p className="mt-1 text-xs text-slate-500">只追加、不修改；记录操作者、动作、资源、trace 和 payload 哈希。</p></div>
            <div className="max-h-[70vh] overflow-auto">
              <table className="w-full min-w-[900px] text-left text-sm">
                <thead className="sticky top-0 bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-3">时间</th><th className="px-5 py-3">角色</th><th className="px-5 py-3">动作</th><th className="px-5 py-3">资源</th><th className="px-5 py-3">Trace</th></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {audit.map((event) => <tr key={event.id}><td className="whitespace-nowrap px-5 py-3 text-slate-500">{new Date(event.created_at).toLocaleString()}</td><td className="px-5 py-3">{event.actor_role}</td><td className="px-5 py-3 font-semibold text-slate-800">{event.action}</td><td className="px-5 py-3 text-slate-500">{event.resource_type} / {event.resource_id.slice(0, 8)}</td><td className="px-5 py-3 font-mono text-xs text-slate-400">{event.trace_id.slice(0, 12) || '—'}</td></tr>)}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>
    </div>
  )
}