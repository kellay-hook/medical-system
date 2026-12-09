import { FormEvent, useEffect, useMemo, useState } from 'react'
import PatientHub from './PatientHub'

const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

interface InvitationView {
  invitation_id: string
  department_name: string
  doctor_name: string
  expires_at: string
  status: string
  already_submitted: boolean
}

interface RedFlag {
  code: string
  label: string
  severity: string
  action: string
}

interface SubmitResult {
  case_id: string
  emergency: boolean
  triage_level: string
  suggested_department: string
  patient_message: string
  red_flags: RedFlag[]
  track_b_enabled: boolean
}

const redFlagQuestions = [
  '胸痛',
  '呼吸困难',
  '口角歪斜',
  '言语不清',
  '一侧无力',
  '意识模糊',
  '晕厥',
  '大出血',
  '呕血',
  '黑便',
  '喉头水肿',
  '自杀',
]

export default function App() {
  const token = useMemo(() => {
    const parts = window.location.pathname.split('/').filter(Boolean)
    return parts[parts.length - 1] || ''
  }, [])
  const [invitation, setInvitation] = useState<InvitationView | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState<SubmitResult | null>(null)
  const [consent, setConsent] = useState(false)
  const [form, setForm] = useState({
    age: '',
    sex: '女',
    chief_complaint: '',
    duration: '',
    severity: '中等',
    symptoms: '',
    past_history: '',
    medications: '',
    allergies: '',
    notes: '',
    systolic: '',
    diastolic: '',
    temperature: '',
    heart_rate: '',
    oxygen: '',
  })
  const [flags, setFlags] = useState<Record<string, boolean>>({})

  useEffect(() => {
    if (!token || token === 'patient') {
      setLoading(false)
      return
    }
    fetch(`${API_BASE}/api/v1/patient/intake/${token}`)
      .then(async (response) => {
        if (!response.ok) throw new Error(await response.text())
        return response.json() as Promise<InvitationView>
      })
      .then(setInvitation)
      .catch((err) => setError(err instanceof Error ? err.message : '邀请链接无效或已过期'))
      .finally(() => setLoading(false))
  }, [token])

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!consent) {
      setError('请先阅读并同意知情同意说明。')
      return
    }
    setSubmitting(true)
    setError('')
    try {
      const vitals: Record<string, string> = {}
      if (form.systolic || form.diastolic) vitals['血压'] = `${form.systolic || '—'}/${form.diastolic || '—'} mmHg`
      if (form.temperature) vitals['体温'] = `${form.temperature} ℃`
      if (form.heart_rate) vitals['心率'] = `${form.heart_rate} 次/分`
      if (form.oxygen) vitals['血氧'] = `${form.oxygen}%`
      const response = await fetch(`${API_BASE}/api/v1/patient/intake/${token}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          consent: true,
          payload: {
            age: form.age ? Number(form.age) : null,
            sex: form.sex,
            chief_complaint: form.chief_complaint,
            duration: form.duration,
            severity: form.severity,
            associated_symptoms: form.symptoms.split(/[，,、\s]+/).filter(Boolean),
            past_history: form.past_history,
            medications: form.medications,
            allergies: form.allergies,
            vitals,
            notes: form.notes,
            red_flag_answers: flags,
          },
        }),
      })
      if (!response.ok) throw new Error(await response.text())
      const data = (await response.json()) as SubmitResult
      setResult(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : '提交失败，请稍后重试')
    } finally {
      setSubmitting(false)
    }
  }

  if (!token || token === 'patient') {
    return <PatientHub />
  }

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">正在加载预问诊…</div>
  }

  if (result) {
    const emergency = result.emergency
    const urgent = result.triage_level === 'urgent'
    return (
      <div className="mx-auto min-h-screen max-w-xl px-5 py-8">
        <div className={`rounded-3xl p-6 text-white shadow-xl ${emergency ? 'bg-rose-700' : urgent ? 'bg-amber-600' : 'bg-teal-700'}`}>
          <div className="text-xs font-semibold uppercase tracking-[0.18em] opacity-80">预问诊已提交</div>
          <h1 className="mt-3 text-2xl font-semibold leading-9">
            {emergency ? '请立即前往急诊' : urgent ? '建议尽快就医' : '医生将复核您的情况'}
          </h1>
          <p className="mt-3 text-sm leading-7 opacity-90">{result.patient_message}</p>
        </div>

        <div className="card mt-5">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">建议就诊科室</div>
          <div className="mt-2 text-2xl font-semibold text-slate-900">{result.suggested_department}</div>
          <div className="mt-2 text-xs text-slate-500">
            {result.track_b_enabled ? '该建议仅供挂号参考，最终以医生面诊为准。' : '临床决策支持模块未启用，请由医生评估。'}
          </div>
        </div>

        {result.red_flags.length > 0 && (
          <div className="card mt-5 border-rose-100 bg-rose-50">
            <div className="text-sm font-bold text-rose-800">需要关注的危险信号</div>
            <div className="mt-3 space-y-2">
              {result.red_flags.map((flag) => (
                <div key={flag.code} className="rounded-2xl bg-white/80 px-4 py-3">
                  <div className="text-sm font-semibold text-rose-800">{flag.label}</div>
                  <div className="mt-1 text-xs leading-5 text-slate-600">{flag.action}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="mt-5 rounded-2xl bg-slate-100 p-4 text-xs leading-6 text-slate-500">
          本系统仅用于预问诊信息采集和医生辅助，不构成诊断或治疗建议，不能替代医生面诊。如症状加重，请立即就医或拨打 120。
        </div>
      </div>
    )
  }

  if (error && !invitation) {
    return (
      <div className="mx-auto flex min-h-screen max-w-xl items-center px-5">
        <div className="card w-full border-rose-100 bg-rose-50 text-center">
          <div className="text-lg font-semibold text-rose-800">无法打开预问诊</div>
          <div className="mt-2 text-sm leading-6 text-rose-700">{error}</div>
        </div>
      </div>
    )
  }

  if (invitation?.already_submitted) {
    return (
      <div className="mx-auto flex min-h-screen max-w-xl items-center px-5">
        <div className="card w-full text-center">
          <div className="text-lg font-semibold text-slate-900">预问诊已提交</div>
          <div className="mt-2 text-sm leading-6 text-slate-500">该邀请链接已使用，请等待医生复核。如需补充信息，请联系医生。</div>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto min-h-screen max-w-xl px-5 pb-10 pt-6">
      <header className="mb-5">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-teal-700 text-lg font-bold text-white">M</div>
          <div>
            <div className="text-sm font-bold text-slate-900">MedAgent 预问诊</div>
            <div className="text-xs text-slate-500">{invitation?.department_name} · {invitation?.doctor_name} 医生</div>
          </div>
        </div>
        <div className="mt-5 flex gap-2 text-[11px] font-semibold text-slate-400">
          <span className="rounded-full bg-teal-700 px-3 py-1 text-white">1 知情同意</span>
          <span className="rounded-full bg-white px-3 py-1">2 症状信息</span>
          <span className="rounded-full bg-white px-3 py-1">3 提交</span>
        </div>
      </header>

      <form onSubmit={submit} className="space-y-4">
        <section className="card">
          <h1 className="text-lg font-semibold text-slate-900">知情同意</h1>
          <p className="mt-2 text-xs leading-6 text-slate-500">
            您填写的信息将用于医生预问诊和本次诊疗辅助。系统会进行脱敏处理，最终诊断和治疗由医生决定。
          </p>
          <label className="mt-4 flex items-start gap-3 rounded-2xl bg-slate-50 p-4 text-sm leading-6 text-slate-700">
            <input type="checkbox" className="mt-1" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            我已阅读并同意上述说明，同意提交本次预问诊信息。
          </label>
        </section>

        <section className="card">
          <h2 className="text-lg font-semibold text-slate-900">基本信息</h2>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <label>
              <span className="label">年龄</span>
              <input className="input" inputMode="numeric" placeholder="岁" value={form.age} onChange={(e) => setForm({ ...form, age: e.target.value })} />
            </label>
            <label>
              <span className="label">性别</span>
              <select className="input" value={form.sex} onChange={(e) => setForm({ ...form, sex: e.target.value })}>
                <option>女</option>
                <option>男</option>
                <option>其他</option>
              </select>
            </label>
          </div>
        </section>

        <section className="card">
          <h2 className="text-lg font-semibold text-slate-900">本次症状</h2>
          <div className="mt-4 space-y-3">
            <label className="block">
              <span className="label">最主要的不适 *</span>
              <input
                className="input"
                required
                placeholder="例如：胸痛、咳嗽、腹痛、头晕"
                value={form.chief_complaint}
                onChange={(e) => setForm({ ...form, chief_complaint: e.target.value })}
              />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label>
                <span className="label">持续多久</span>
                <input className="input" placeholder="例如：2小时/3天" value={form.duration} onChange={(e) => setForm({ ...form, duration: e.target.value })} />
              </label>
              <label>
                <span className="label">严重程度</span>
                <select className="input" value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}>
                  <option>轻微</option>
                  <option>中等</option>
                  <option>严重</option>
                </select>
              </label>
            </div>
            <label className="block">
              <span className="label">伴随症状</span>
              <input
                className="input"
                placeholder="用逗号分隔，例如：发热、恶心、大汗"
                value={form.symptoms}
                onChange={(e) => setForm({ ...form, symptoms: e.target.value })}
              />
            </label>
            <label className="block">
              <span className="label">补充描述</span>
              <textarea
                className="input min-h-24"
                placeholder="什么时候开始、什么情况下加重或缓解、是否影响睡眠等"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
              />
            </label>
          </div>
        </section>

        <section className="card">
          <h2 className="text-lg font-semibold text-slate-900">危险信号快速筛查</h2>
          <p className="mt-1 text-xs text-slate-500">如有以下情况，请勾选；系统会提示您立即就医。</p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            {redFlagQuestions.map((question) => (
              <label key={question} className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={Boolean(flags[question])}
                  onChange={(e) => setFlags({ ...flags, [question]: e.target.checked })}
                />
                {question}
              </label>
            ))}
          </div>
        </section>

        <section className="card">
          <h2 className="text-lg font-semibold text-slate-900">既往史与用药</h2>
          <div className="mt-4 space-y-3">
            <label className="block">
              <span className="label">既往病史</span>
              <textarea className="input min-h-20" placeholder="高血压、糖尿病、心脏病、手术史等" value={form.past_history} onChange={(e) => setForm({ ...form, past_history: e.target.value })} />
            </label>
            <label className="block">
              <span className="label">正在使用的药物</span>
              <textarea className="input min-h-16" placeholder="药名、用法；不确定可写“不清楚”" value={form.medications} onChange={(e) => setForm({ ...form, medications: e.target.value })} />
            </label>
            <label className="block">
              <span className="label">过敏史</span>
              <input className="input" placeholder="药物/食物过敏；没有可写“无”" value={form.allergies} onChange={(e) => setForm({ ...form, allergies: e.target.value })} />
            </label>
          </div>
        </section>

        <section className="card">
          <h2 className="text-lg font-semibold text-slate-900">可选的体征</h2>
          <p className="mt-1 text-xs text-slate-500">如有家用设备可填写，没有可留空。</p>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <label><span className="label">收缩压</span><input className="input" inputMode="numeric" placeholder="mmHg" value={form.systolic} onChange={(e) => setForm({ ...form, systolic: e.target.value })} /></label>
            <label><span className="label">舒张压</span><input className="input" inputMode="numeric" placeholder="mmHg" value={form.diastolic} onChange={(e) => setForm({ ...form, diastolic: e.target.value })} /></label>
            <label><span className="label">体温</span><input className="input" inputMode="decimal" placeholder="℃" value={form.temperature} onChange={(e) => setForm({ ...form, temperature: e.target.value })} /></label>
            <label><span className="label">心率</span><input className="input" inputMode="numeric" placeholder="次/分" value={form.heart_rate} onChange={(e) => setForm({ ...form, heart_rate: e.target.value })} /></label>
            <label className="col-span-2"><span className="label">血氧饱和度</span><input className="input" inputMode="numeric" placeholder="%" value={form.oxygen} onChange={(e) => setForm({ ...form, oxygen: e.target.value })} /></label>
          </div>
        </section>

        {error && <div className="rounded-2xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

        <button className="btn-primary" disabled={submitting || !consent || !form.chief_complaint}>
          {submitting ? '正在提交…' : '提交给医生'}
        </button>
        <div className="pb-6 text-center text-[11px] leading-5 text-slate-400">
          本系统不提供诊断或处方，不能替代医生面诊。如出现胸痛、呼吸困难、意识障碍等紧急情况，请立即拨打 120。
        </div>
      </form>
    </div>
  )
}