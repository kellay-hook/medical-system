import { FormEvent, useEffect, useMemo, useState } from 'react'

const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

interface Department { id: string; name: string }
interface RedFlag { code: string; label: string; severity: string; action: string }
interface TriageResult {
  triage_id: string
  recommended_department: string
  priority: string
  suggested_doctor_name?: string | null
  red_flags: RedFlag[]
  rationale: string
  disclaimer: string
}
interface Navigation { department_name: string; building: string; floor: string; room: string; instructions: string }
interface AppointmentResult {
  access_code: string
  patient_ref: string
  scheduled_at: string
  status: string
  queue_no: string
}
interface ReportResult {
  summary: string
  abnormal_items: Array<{ term: string; meaning: string; severity: string }>
  possible_meanings: string[]
  suggested_next_steps: string[]
  citations: Array<{ title: string; quote: string }>
  risk_level: string
  disclaimer: string
}
interface KnowledgeResult { doc_id: string; chunk_id: string; title: string; source: string; quote: string; score: number }
interface FollowUpData {
  plan: { patient_ref: string; plan_type: string; status: string; start_date: string; end_date?: string | null }
  tasks: { items?: Array<{ day: number; task: string }>; checkin_frequency?: string }
  checkins: Array<{ id: string; metrics: Record<string, unknown>; symptoms: string; abnormal: boolean; created_at: string }>
  reminders: Array<{ id: string; drug_name: string; dose_text: string; schedule: string }>
  alerts: Array<{ id: string; message: string; severity: string; status: string }>
}

type Tab = 'triage' | 'appointment' | 'report' | 'knowledge' | 'followup'

const tabs: Array<{ id: Tab; label: string }> = [
  { id: 'triage', label: '智能导诊' },
  { id: 'appointment', label: '预约挂号' },
  { id: 'report', label: '报告解读' },
  { id: 'knowledge', label: '健康知识' },
  { id: 'followup', label: '我的随访' },
]

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) throw new Error(await response.text())
  return response.json() as Promise<T>
}

export default function PatientHub() {
  const initialFollowup = useMemo(() => new URLSearchParams(window.location.search).get('followup') || '', [])
  const [tab, setTab] = useState<Tab>(initialFollowup ? 'followup' : 'triage')
  const [departments, setDepartments] = useState<Department[]>([])
  const [error, setError] = useState('')

  const [triageForm, setTriageForm] = useState({ symptoms: '', duration: '', severity: '中等', associated: '' })
  const [triage, setTriage] = useState<TriageResult | null>(null)
  const [navigation, setNavigation] = useState<Navigation | null>(null)

  const [appointmentForm, setAppointmentForm] = useState({ patient_ref: '', patient_name: '', phone: '', department_id: '', scheduled_at: '' })
  const [appointment, setAppointment] = useState<AppointmentResult | null>(null)
  const [lookupCode, setLookupCode] = useState('')

  const [reportForm, setReportForm] = useState({ report_type: '检验报告', raw_text: '' })
  const [report, setReport] = useState<ReportResult | null>(null)
  const [knowledgeQuery, setKnowledgeQuery] = useState('')
  const [knowledgeResults, setKnowledgeResults] = useState<KnowledgeResult[]>([])
  const [knowledgeDisclaimer, setKnowledgeDisclaimer] = useState('')

  const [followupToken, setFollowupToken] = useState(initialFollowup || 'demo-followup-token')
  const [followup, setFollowup] = useState<FollowUpData | null>(null)
  const [checkinForm, setCheckinForm] = useState({ systolic: '', diastolic: '', glucose: '', temperature: '', oxygen: '', symptoms: '' })

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/patient/services/departments`)
      .then((r) => r.json())
      .then((rows: Department[]) => {
        setDepartments(rows)
        if (rows.length) setAppointmentForm((form) => ({ ...form, department_id: form.department_id || rows[0].id }))
      })
      .catch(() => setError('无法加载科室列表'))
  }, [])

  useEffect(() => {
    if (initialFollowup) loadFollowup(initialFollowup)
  }, [initialFollowup])

  async function loadFollowup(token = followupToken) {
    setError('')
    try {
      const response = await fetch(`${API_BASE}/api/v1/patient/services/followups/${encodeURIComponent(token)}`)
      if (!response.ok) throw new Error(await response.text())
      setFollowup(await response.json() as FollowUpData)
      setTab('followup')
    } catch (err) {
      setError(err instanceof Error ? err.message : '随访计划加载失败')
    }
  }

  return (
    <div className="mx-auto min-h-screen max-w-xl px-4 pb-10 pt-5">
      <header className="mb-5">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-teal-700 text-lg font-bold text-white">M</div>
          <div>
            <div className="text-sm font-bold text-slate-900">MedAgent 患者服务</div>
            <div className="text-xs text-slate-500">导诊 · 预约 · 报告 · 问答 · 随访</div>
          </div>
        </div>
        <div className="mt-4 grid grid-cols-5 gap-1 rounded-2xl bg-white p-1 shadow-sm">
          {tabs.map((item) => (
            <button
              key={item.id}
              className={`rounded-xl px-1 py-2 text-[11px] font-semibold ${tab === item.id ? 'bg-teal-700 text-white' : 'text-slate-500'}`}
              onClick={() => setTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
      </header>

      {error && <div className="mb-4 rounded-2xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      {tab === 'triage' && (
        <section className="space-y-4">
          <div className="card">
            <h1 className="text-xl font-semibold text-slate-900">不知道挂什么科？</h1>
            <p className="mt-1 text-xs leading-5 text-slate-500">描述主要不适，系统给出科室和就诊优先级参考。</p>
            <form className="mt-4 space-y-3" onSubmit={(e) => {
              e.preventDefault()
              setError('')
              post<TriageResult>('/api/v1/patient/services/triage', {
                symptoms: triageForm.symptoms,
                duration: triageForm.duration,
                severity: triageForm.severity,
                associated_symptoms: triageForm.associated.split(/[，,、\s]+/).filter(Boolean),
              }).then(setTriage).catch((err) => setError(err instanceof Error ? err.message : '导诊失败'))
            }}>
              <label><span className="label">主要不适 *</span><input className="input" required placeholder="例如：胸痛、咳嗽、腹痛" value={triageForm.symptoms} onChange={(e) => setTriageForm({ ...triageForm, symptoms: e.target.value })} /></label>
              <div className="grid grid-cols-2 gap-3">
                <label><span className="label">持续多久</span><input className="input" placeholder="2小时/3天" value={triageForm.duration} onChange={(e) => setTriageForm({ ...triageForm, duration: e.target.value })} /></label>
                <label><span className="label">严重程度</span><select className="input" value={triageForm.severity} onChange={(e) => setTriageForm({ ...triageForm, severity: e.target.value })}><option>轻微</option><option>中等</option><option>严重</option></select></label>
              </div>
              <label><span className="label">伴随症状</span><input className="input" placeholder="用逗号分隔" value={triageForm.associated} onChange={(e) => setTriageForm({ ...triageForm, associated: e.target.value })} /></label>
              <button className="btn-primary">获取导诊建议</button>
            </form>
          </div>
          {triage && (
            <div className={`card ${triage.priority === 'emergency' ? 'border-rose-200 bg-rose-50' : ''}`}>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">建议就诊科室</div>
              <div className="mt-2 text-3xl font-semibold text-slate-900">{triage.recommended_department}</div>
              <div className="mt-2 text-sm text-slate-600">优先级：{triage.priority}{triage.suggested_doctor_name ? ` · 推荐医生：${triage.suggested_doctor_name}` : ''}</div>
              {triage.red_flags.length > 0 && <div className="mt-3 rounded-xl bg-white/80 p-3 text-sm text-rose-700">{triage.red_flags.map((flag) => flag.label + '：' + flag.action).join('；')}</div>}
              <div className="mt-3 text-xs leading-5 text-slate-500">{triage.rationale}</div>
              <div className="mt-3 text-[11px] text-slate-400">{triage.disclaimer}</div>
            </div>
          )}
        </section>
      )}

      {tab === 'appointment' && (
        <section className="space-y-4">
          <div className="card">
            <h1 className="text-xl font-semibold text-slate-900">预约挂号</h1>
            <form className="mt-4 space-y-3" onSubmit={(e) => {
              e.preventDefault()
              setError('')
              post<AppointmentResult>('/api/v1/patient/services/appointments', {
                patient_ref: appointmentForm.patient_ref,
                patient_name: appointmentForm.patient_name,
                phone: appointmentForm.phone,
                department_id: appointmentForm.department_id,
                scheduled_at: new Date(appointmentForm.scheduled_at).toISOString(),
              }).then(setAppointment).catch((err) => setError(err instanceof Error ? err.message : '预约失败'))
            }}>
              <div className="grid grid-cols-2 gap-3">
                <label><span className="label">就诊人 *</span><input className="input" required value={appointmentForm.patient_name} onChange={(e) => setAppointmentForm({ ...appointmentForm, patient_name: e.target.value })} /></label>
                <label><span className="label">患者编号 *</span><input className="input" required placeholder="可填手机号后四位" value={appointmentForm.patient_ref} onChange={(e) => setAppointmentForm({ ...appointmentForm, patient_ref: e.target.value })} /></label>
              </div>
              <label><span className="label">科室 *</span><select className="input" value={appointmentForm.department_id} onChange={(e) => setAppointmentForm({ ...appointmentForm, department_id: e.target.value })}>{departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}</select></label>
              <label><span className="label">就诊时间 *</span><input className="input" type="datetime-local" required value={appointmentForm.scheduled_at} onChange={(e) => setAppointmentForm({ ...appointmentForm, scheduled_at: e.target.value })} /></label>
              <button className="btn-primary">提交预约</button>
            </form>
          </div>
          {appointment && (
            <div className="card border-teal-100 bg-teal-50">
              <div className="text-xs font-semibold text-teal-800">预约成功</div>
              <div className="mt-2 font-mono text-2xl font-bold text-teal-900">{appointment.access_code}</div>
              <div className="mt-2 text-sm text-teal-800">排队号 {appointment.queue_no} · 状态 {appointment.status}</div>
              <div className="mt-1 text-xs text-teal-700">{new Date(appointment.scheduled_at).toLocaleString()}</div>
            </div>
          )}
          <div className="card">
            <h2 className="text-lg font-semibold text-slate-900">查询/取消预约</h2>
            <div className="mt-3 flex gap-2">
              <input className="input" placeholder="输入预约码" value={lookupCode} onChange={(e) => setLookupCode(e.target.value.toUpperCase())} />
              <button className="btn-secondary" onClick={() => fetch(`${API_BASE}/api/v1/patient/services/appointments/${lookupCode}`).then((r) => r.json()).then(setAppointment).catch(() => setError('未找到预约'))}>查询</button>
            </div>
          </div>
        </section>
      )}

      {tab === 'report' && (
        <section className="space-y-4">
          <div className="card">
            <h1 className="text-xl font-semibold text-slate-900">报告解读</h1>
            <p className="mt-1 text-xs leading-5 text-slate-500">粘贴检验或影像报告文字，系统帮助理解异常项，不替代医生诊断。</p>
            <form className="mt-4 space-y-3" onSubmit={(e) => {
              e.preventDefault()
              setError('')
              post<ReportResult>('/api/v1/patient/services/reports/interpret', reportForm).then(setReport).catch((err) => setError(err instanceof Error ? err.message : '解读失败'))
            }}>
              <label><span className="label">报告类型</span><select className="input" value={reportForm.report_type} onChange={(e) => setReportForm({ ...reportForm, report_type: e.target.value })}><option>检验报告</option><option>胸部CT</option><option>超声报告</option><option>体检报告</option></select></label>
              <label><span className="label">报告内容 *</span><textarea className="input min-h-36" required value={reportForm.raw_text} onChange={(e) => setReportForm({ ...reportForm, raw_text: e.target.value })} /></label>
              <button className="btn-primary">解读报告</button>
            </form>
          </div>
          {report && (
            <div className="card">
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">解读结果</div>
              <div className="mt-2 text-lg font-semibold text-slate-900">{report.summary}</div>
              <div className="mt-3 space-y-2">
                {report.abnormal_items.map((item) => <div key={item.term} className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800">{item.term}：{item.meaning}</div>)}
              </div>
              <div className="mt-3 text-sm text-slate-600">建议：{report.suggested_next_steps.join('；')}</div>
              <div className="mt-3 text-[11px] text-slate-400">{report.disclaimer}</div>
            </div>
          )}
        </section>
      )}

      {tab === 'knowledge' && (
        <section className="space-y-4">
          <div className="card">
            <h1 className="text-xl font-semibold text-slate-900">健康知识检索</h1>
            <p className="mt-1 text-xs leading-5 text-slate-500">按关键词查就医流程、报告指标、用药说明和健康科普。系统返回知识库条目和来源，不使用聊天式问答，不做诊断或处方。</p>
            <form className="mt-4 space-y-3" onSubmit={(e) => {
              e.preventDefault()
              setError('')
              post<{ results: KnowledgeResult[]; disclaimer: string }>('/api/v1/patient/services/knowledge/search', { query: knowledgeQuery, top_k: 6 })
                .then((data) => { setKnowledgeResults(data.results); setKnowledgeDisclaimer(data.disclaimer) })
                .catch((err) => setError(err instanceof Error ? err.message : '检索失败'))
            }}>
              <input className="input" required placeholder="例如：空腹抽血、肺结节、降压药注意事项" value={knowledgeQuery} onChange={(e) => setKnowledgeQuery(e.target.value)} />
              <div className="flex flex-wrap gap-2">
                {['报告指标', '用药说明', '就医流程', '咳嗽发热', '高血压', '肺结节'].map((preset) => (
                  <button key={preset} type="button" className="rounded-full bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-600" onClick={() => setKnowledgeQuery(preset)}>
                    {preset}
                  </button>
                ))}
              </div>
              <button className="btn-primary">检索知识库</button>
            </form>
          </div>
          {knowledgeResults.length > 0 && (
            <div className="card">
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">检索结果</div>
              <div className="mt-3 space-y-3">
                {knowledgeResults.map((item) => (
                  <div key={item.chunk_id} className="rounded-2xl border border-slate-200 p-4">
                    <div className="font-semibold text-slate-900">{item.title}</div>
                    <div className="mt-1 text-[11px] text-slate-400">{item.source}</div>
                    <div className="mt-2 text-sm leading-6 text-slate-600">{item.quote}</div>
                  </div>
                ))}
              </div>
              <div className="mt-3 text-[11px] leading-5 text-slate-400">{knowledgeDisclaimer}</div>
            </div>
          )}
        </section>
      )}

      {tab === 'followup' && (
        <section className="space-y-4">
          <div className="card">
            <h1 className="text-xl font-semibold text-slate-900">我的随访</h1>
            <div className="mt-3 flex gap-2">
              <input className="input" value={followupToken} onChange={(e) => setFollowupToken(e.target.value)} placeholder="随访链接 token" />
              <button className="btn-secondary" onClick={() => loadFollowup()}>加载</button>
            </div>
            <div className="mt-2 text-[11px] text-slate-400">演示 token：demo-followup-token</div>
          </div>
          {followup && (
            <>
              <div className="card">
                <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">随访计划</div>
                <div className="mt-2 text-lg font-semibold text-slate-900">{followup.plan.patient_ref} · {followup.plan.plan_type}</div>
                <div className="mt-1 text-xs text-slate-500">{followup.plan.status} · {new Date(followup.plan.start_date).toLocaleDateString()} 至 {followup.plan.end_date ? new Date(followup.plan.end_date).toLocaleDateString() : '—'}</div>
                <div className="mt-3 space-y-2">
                  {(followup.tasks.items || []).map((task) => <div key={task.day} className="rounded-xl bg-slate-50 px-3 py-2 text-sm text-slate-700">第 {task.day} 天：{task.task}</div>)}
                </div>
              </div>
              {followup.alerts.length > 0 && <div className="card border-rose-100 bg-rose-50"><div className="font-semibold text-rose-800">异常提醒</div>{followup.alerts.map((alert) => <div key={alert.id} className="mt-2 text-sm text-rose-700">{alert.message}</div>)}</div>}
              <form className="card space-y-3" onSubmit={(e) => {
                e.preventDefault()
                setError('')
                post(`/api/v1/patient/services/followups/${encodeURIComponent(followupToken)}/checkins`, {
                  metrics: {
                    systolic: checkinForm.systolic,
                    diastolic: checkinForm.diastolic,
                    glucose: checkinForm.glucose,
                    temperature: checkinForm.temperature,
                    oxygen: checkinForm.oxygen,
                  },
                  symptoms: checkinForm.symptoms,
                }).then(() => loadFollowup()).catch((err) => setError(err instanceof Error ? err.message : '打卡失败'))
              }}>
                <h2 className="text-lg font-semibold text-slate-900">症状打卡</h2>
                <div className="grid grid-cols-2 gap-3">
                  <label><span className="label">收缩压</span><input className="input" inputMode="numeric" value={checkinForm.systolic} onChange={(e) => setCheckinForm({ ...checkinForm, systolic: e.target.value })} /></label>
                  <label><span className="label">舒张压</span><input className="input" inputMode="numeric" value={checkinForm.diastolic} onChange={(e) => setCheckinForm({ ...checkinForm, diastolic: e.target.value })} /></label>
                  <label><span className="label">血糖</span><input className="input" inputMode="decimal" value={checkinForm.glucose} onChange={(e) => setCheckinForm({ ...checkinForm, glucose: e.target.value })} /></label>
                  <label><span className="label">体温</span><input className="input" inputMode="decimal" value={checkinForm.temperature} onChange={(e) => setCheckinForm({ ...checkinForm, temperature: e.target.value })} /></label>
                  <label><span className="label">血氧</span><input className="input" inputMode="numeric" value={checkinForm.oxygen} onChange={(e) => setCheckinForm({ ...checkinForm, oxygen: e.target.value })} /></label>
                </div>
                <label><span className="label">症状变化</span><textarea className="input min-h-20" value={checkinForm.symptoms} onChange={(e) => setCheckinForm({ ...checkinForm, symptoms: e.target.value })} /></label>
                <button className="btn-primary">提交打卡</button>
              </form>
              {followup.checkins.length > 0 && <div className="card"><div className="text-sm font-semibold text-slate-900">最近打卡</div>{followup.checkins.slice(0, 5).map((item) => <div key={item.id} className={`mt-2 rounded-xl px-3 py-2 text-sm ${item.abnormal ? 'bg-rose-50 text-rose-700' : 'bg-slate-50 text-slate-600'}`}>{new Date(item.created_at).toLocaleString()} · {item.abnormal ? '异常' : '正常'} · {Object.entries(item.metrics).map(([k, v]) => `${k}:${v}`).join(' ')}</div>)}</div>}
            </>
          )}
        </section>
      )}

      <div className="mt-6 text-center text-[11px] leading-5 text-slate-400">
        本系统提供预问诊、导诊、报告解读和健康科普，不构成诊断或处方。紧急情况请立即拨打120。
      </div>
    </div>
  )
}