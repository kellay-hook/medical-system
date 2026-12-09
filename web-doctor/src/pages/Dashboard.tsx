import { FormEvent, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import AppShell from '../components/AppShell'
import { createCase, createInvitation, listCases, listDepartments } from '../api'
import type { CaseSummary, Department, Invitation, User } from '../types'

const statusStyles: Record<string, string> = {
  intake_submitted: 'bg-sky-50 text-sky-700',
  analyzed: 'bg-amber-50 text-amber-700',
  finalized: 'bg-emerald-50 text-emerald-700',
  analysis_failed: 'bg-rose-50 text-rose-700',
}

export default function Dashboard({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [departments, setDepartments] = useState<Department[]>([])
  const [departmentId, setDepartmentId] = useState(user.department_id || '')
  const [invitation, setInvitation] = useState<Invitation | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)
  const [directForm, setDirectForm] = useState({
    patient_ref: '门诊-001',
    chief_complaint: '',
    age: '45',
    sex: '女',
    duration: '2天',
    symptoms: '',
    past_history: '',
    medications: '',
    allergies: '',
    notes: '',
  })

  async function refresh() {
    setLoading(true)
    try {
      const [caseRows, departmentRows] = await Promise.all([listCases(), listDepartments()])
      setCases(caseRows)
      setDepartments(departmentRows)
    } catch (err) {
      setError(err instanceof Error ? err.message : '加载失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refresh()
  }, [])

  async function createInvite(event: FormEvent) {
    event.preventDefault()
    setCreating(true)
    setError('')
    try {
      const result = await createInvitation({
        department_id: departmentId || undefined,
        expires_hours: 24,
      })
      setInvitation(result)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : '创建邀请失败')
    } finally {
      setCreating(false)
    }
  }

  async function createDirectCase(event: FormEvent) {
    event.preventDefault()
    setCreating(true)
    setError('')
    try {
      await createCase({
        patient_ref: directForm.patient_ref,
        department_id: departmentId || undefined,
        chief_complaint: directForm.chief_complaint,
        age: directForm.age ? Number(directForm.age) : undefined,
        sex: directForm.sex,
        duration: directForm.duration,
        associated_symptoms: directForm.symptoms.split(/[，,、\s]+/).filter(Boolean),
        past_history: directForm.past_history,
        medications: directForm.medications,
        allergies: directForm.allergies,
        notes: directForm.notes,
      })
      setDirectForm({ ...directForm, chief_complaint: '', symptoms: '', notes: '' })
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : '创建病例失败')
    } finally {
      setCreating(false)
    }
  }

  return (
    <AppShell user={user} onLogout={onLogout}>
      <div className="mb-6 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">临床工作台</h1>
          <p className="mt-1 text-sm text-slate-500">预问诊、病例分析与医生确认闭环。</p>
        </div>
        <button className="btn-secondary" onClick={refresh}>
          刷新数据
        </button>
      </div>

      {error && <div className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      <div className="grid gap-5 lg:grid-cols-[1.05fr_0.95fr]">
        <section className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900">创建患者预问诊邀请</h2>
            <span className="badge bg-teal-50 text-teal-700">一次性链接</span>
          </div>
          <form className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto]" onSubmit={createInvite}>
            <label>
              <span className="label">科室</span>
              <select className="input" value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
                <option value="">请选择科室</option>
                {departments.map((department) => (
                  <option key={department.id} value={department.id}>
                    {department.name}
                  </option>
                ))}
              </select>
            </label>
            <button className="btn-primary self-end" disabled={creating || !departmentId}>
              生成 H5 邀请
            </button>
          </form>
          {invitation?.patient_url && (
            <div className="mt-4 rounded-xl border border-teal-200 bg-teal-50 p-4">
              <div className="text-xs font-semibold text-teal-800">患者 H5 链接（仅显示一次）</div>
              <div className="mt-2 break-all rounded-lg bg-white px-3 py-2 font-mono text-xs text-slate-700">
                {invitation.patient_url}
              </div>
              <button
                className="btn-secondary mt-3"
                onClick={() => navigator.clipboard.writeText(invitation.patient_url || '')}
              >
                复制链接
              </button>
            </div>
          )}
          <div className="mt-5 rounded-xl bg-slate-50 p-4 text-xs leading-6 text-slate-500">
            患者在独立 H5 完成知情同意和结构化问诊。红旗症状会立即提示急诊；医生端只接收脱敏后的结构化记录。
          </div>
        </section>

        <section className="card p-5">
          <h2 className="text-lg font-semibold text-slate-900">医生直接录入病例</h2>
          <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={createDirectCase}>
            <label>
              <span className="label">病例编号</span>
              <input className="input" value={directForm.patient_ref} onChange={(e) => setDirectForm({ ...directForm, patient_ref: e.target.value })} />
            </label>
            <label>
              <span className="label">年龄</span>
              <input className="input" value={directForm.age} onChange={(e) => setDirectForm({ ...directForm, age: e.target.value })} />
            </label>
            <label className="sm:col-span-2">
              <span className="label">主诉</span>
              <input
                className="input"
                required
                placeholder="例如：胸痛 2 小时，伴大汗"
                value={directForm.chief_complaint}
                onChange={(e) => setDirectForm({ ...directForm, chief_complaint: e.target.value })}
              />
            </label>
            <label>
              <span className="label">持续时间</span>
              <input className="input" value={directForm.duration} onChange={(e) => setDirectForm({ ...directForm, duration: e.target.value })} />
            </label>
            <label>
              <span className="label">伴随症状（逗号分隔）</span>
              <input className="input" value={directForm.symptoms} onChange={(e) => setDirectForm({ ...directForm, symptoms: e.target.value })} />
            </label>
            <label className="sm:col-span-2">
              <span className="label">既往史</span>
              <input className="input" value={directForm.past_history} onChange={(e) => setDirectForm({ ...directForm, past_history: e.target.value })} />
            </label>
            <label className="sm:col-span-2">
              <span className="label">备注</span>
              <textarea className="input min-h-20" value={directForm.notes} onChange={(e) => setDirectForm({ ...directForm, notes: e.target.value })} />
            </label>
            <div className="sm:col-span-2">
              <button className="btn-primary" disabled={creating || !directForm.chief_complaint}>
                创建病例
              </button>
            </div>
          </form>
        </section>
      </div>

      <section className="card mt-5 overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <h2 className="text-lg font-semibold text-slate-900">病例队列</h2>
          <span className="text-xs text-slate-500">{cases.length} 条记录</span>
        </div>
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">加载中…</div>
        ) : cases.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">暂无病例。创建预问诊邀请或直接录入病例开始。</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">病例</th>
                  <th className="px-5 py-3">主诉</th>
                  <th className="px-5 py-3">来源</th>
                  <th className="px-5 py-3">状态</th>
                  <th className="px-5 py-3">创建时间</th>
                  <th className="px-5 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {cases.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-4 font-semibold text-slate-800">{item.patient_ref}</td>
                    <td className="px-5 py-4 text-slate-600">{item.chief_complaint}</td>
                    <td className="px-5 py-4 text-slate-500">{item.source === 'patient_h5' ? '患者 H5' : '医生录入'}</td>
                    <td className="px-5 py-4">
                      <span className={`badge ${statusStyles[item.status] || 'bg-slate-100 text-slate-600'}`}>{item.status}</span>
                    </td>
                    <td className="px-5 py-4 text-slate-500">{new Date(item.created_at).toLocaleString()}</td>
                    <td className="px-5 py-4 text-right">
                      <Link className="btn-secondary px-3 py-1.5" to={`/cases/${item.id}`}>
                        查看
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </AppShell>
  )
}