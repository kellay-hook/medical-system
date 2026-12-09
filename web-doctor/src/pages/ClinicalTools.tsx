import { useEffect, useState } from 'react'
import AppShell from '../components/AppShell'
import {
  acknowledgeCriticalValue,
  acknowledgeFollowupAlert,
  createFollowupPlan,
  generateDocument,
  generateImagingReport,
  listCases,
  listCriticalValues,
  listFollowupAlerts,
  listFollowupPlans,
  listImagingStudies,
  runQualityCheck,
  searchKnowledge,
} from '../api'
import type {
  CaseSummary,
  ClinicalAlert,
  ClinicalDocument,
  CriticalValue,
  FollowUpPlan,
  ImagingStudy,
  KnowledgeResult,
  QualityCheck,
  User,
} from '../types'

type Tab = 'quality' | 'documents' | 'critical' | 'imaging' | 'knowledge' | 'followup'

const tabLabels: Record<Tab, string> = {
  quality: '病历质控',
  documents: '智能文书',
  critical: '危急值',
  imaging: '影像中心',
  knowledge: '知识检索',
  followup: '随访管理',
}

export default function ClinicalTools({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [tab, setTab] = useState<Tab>('quality')
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [selectedCase, setSelectedCase] = useState('')
  const [quality, setQuality] = useState<QualityCheck | null>(null)
  const [document, setDocument] = useState<ClinicalDocument | null>(null)
  const [docType, setDocType] = useState('outpatient_note')
  const [critical, setCritical] = useState<CriticalValue[]>([])
  const [imaging, setImaging] = useState<ImagingStudy[]>([])
  const [plans, setPlans] = useState<FollowUpPlan[]>([])
  const [alerts, setAlerts] = useState<ClinicalAlert[]>([])
  const [followupUrl, setFollowupUrl] = useState('')
  const [knowledgeQuery, setKnowledgeQuery] = useState('')
  const [knowledgeResults, setKnowledgeResults] = useState<KnowledgeResult[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function refreshBase() {
    try {
      const [caseRows, criticalRows, imagingRows, planRows, alertRows] = await Promise.all([
        listCases(),
        listCriticalValues(),
        listImagingStudies(),
        listFollowupPlans(),
        listFollowupAlerts(),
      ])
      setCases(caseRows)
      setCritical(criticalRows)
      setImaging(imagingRows)
      setPlans(planRows)
      setAlerts(alertRows)
      if (!selectedCase && caseRows.length) setSelectedCase(caseRows[0].id)
    } catch (err) {
      setError(err instanceof Error ? err.message : '加载失败')
    }
  }

  useEffect(() => {
    refreshBase()
  }, [])

  async function withBusy(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (err) {
      setError(err instanceof Error ? err.message : '操作失败')
    } finally {
      setBusy(false)
    }
  }

  const selected = cases.find((item) => item.id === selectedCase)

  return (
    <AppShell user={user} onLogout={onLogout}>
      <div className="mb-6">
        <h1 className="text-2xl font-semibold text-slate-900">临床工具中心</h1>
        <p className="mt-1 text-sm text-slate-500">病历质控、智能文书、危急值、影像草稿与随访管理。</p>
      </div>

      {error && <div className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      <div className="mb-5 flex flex-wrap gap-2">
        {(Object.keys(tabLabels) as Tab[]).map((item) => (
          <button
            key={item}
            className={`rounded-xl px-4 py-2 text-sm font-semibold ${tab === item ? 'bg-teal-700 text-white' : 'border border-slate-300 bg-white text-slate-700'}`}
            onClick={() => setTab(item)}
          >
            {tabLabels[item]}
          </button>
        ))}
      </div>

      <section className="card p-5">
        <label className="block max-w-xl">
          <span className="label">选择病例</span>
          <select className="input" value={selectedCase} onChange={(e) => setSelectedCase(e.target.value)}>
            <option value="">请选择病例</option>
            {cases.map((item) => (
              <option key={item.id} value={item.id}>{item.patient_ref} · {item.chief_complaint}</option>
            ))}
          </select>
        </label>
      </section>

      {tab === 'quality' && (
        <section className="card mt-5 p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900">病历质控</h2>
            <button
              className="btn-primary"
              disabled={!selected || busy}
              onClick={() => withBusy(async () => setQuality(await runQualityCheck(selected!.id)))}
            >
              运行质控
            </button>
          </div>
          {quality ? (
            <div className="mt-4">
              <div className="rounded-2xl bg-slate-900 p-5 text-white">
                <div className="text-xs text-slate-400">质控得分</div>
                <div className="mt-1 text-4xl font-semibold">{quality.score}</div>
                <div className="mt-2 text-xs text-slate-300">{quality.issues.summary}</div>
              </div>
              <div className="mt-3 space-y-2">
                {quality.issues.items?.length ? quality.issues.items.map((issue) => (
                  <div key={issue.code} className="rounded-xl border border-slate-200 px-4 py-3 text-sm">
                    <span className={`badge mr-2 ${issue.severity === 'high' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'}`}>{issue.severity}</span>
                    {issue.message}
                  </div>
                )) : <div className="text-sm text-emerald-700">未发现明显质控问题。</div>}
              </div>
            </div>
          ) : (
            <div className="mt-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-500">选择病例后运行质控。</div>
          )}
        </section>
      )}

      {tab === 'documents' && (
        <section className="card mt-5 p-5">
          <h2 className="text-lg font-semibold text-slate-900">智能文书生成</h2>
          <div className="mt-4 flex flex-wrap items-end gap-3">
            <label>
              <span className="label">文书类型</span>
              <select className="input" value={docType} onChange={(e) => setDocType(e.target.value)}>
                <option value="outpatient_note">门诊记录</option>
                <option value="discharge_summary">出院小结</option>
                <option value="followup_plan">随访计划</option>
              </select>
            </label>
            <button
              className="btn-primary"
              disabled={!selected || busy}
              onClick={() => withBusy(async () => setDocument(await generateDocument(selected!.id, docType)))}
            >
              生成草稿
            </button>
          </div>
          {document && (
            <pre className="mt-4 whitespace-pre-wrap rounded-2xl bg-slate-50 p-5 text-sm leading-7 text-slate-700">{document.content}</pre>
          )}
        </section>
      )}

      {tab === 'critical' && (
        <section className="card mt-5 overflow-hidden">
          <div className="border-b border-slate-200 px-5 py-4">
            <h2 className="text-lg font-semibold text-slate-900">危急值提醒</h2>
          </div>
          <div className="divide-y divide-slate-100">
            {critical.length === 0 && <div className="p-5 text-sm text-slate-500">暂无开放危急值。</div>}
            {critical.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div>
                  <div className="font-semibold text-slate-800">{item.patient_ref} · {item.value_type}</div>
                  <div className="mt-1 text-sm text-rose-700">{item.value}</div>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`badge ${item.severity === 'critical' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'}`}>{item.severity}</span>
                  <button
                    className="btn-secondary"
                    disabled={busy}
                    onClick={() => withBusy(async () => {
                      await acknowledgeCriticalValue(item.id)
                      setCritical(await listCriticalValues())
                    })}
                  >
                    确认处理
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {tab === 'imaging' && (
        <section className="card mt-5 p-5">
          <h2 className="text-lg font-semibold text-slate-900">影像中心</h2>
          <p className="mt-1 text-xs text-slate-500">当前为演示影像队列；真实 DICOM/PACS 接入和影像 AI 需单独验证与注册。</p>
          <div className="mt-4 space-y-3">
            {imaging.map((study) => (
              <div key={study.id} className="rounded-2xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-semibold text-slate-900">{study.patient_ref} · {study.modality} {study.body_part}</span>
                    <span className={`badge ml-2 ${study.priority === 'critical' ? 'bg-rose-100 text-rose-800' : study.priority === 'urgent' ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-600'}`}>{study.priority}</span>
                  </div>
                  <button
                    className="btn-secondary"
                    disabled={busy}
                    onClick={() => withBusy(async () => setImaging(await listImagingStudies()))}
                  >
                    刷新队列
                  </button>
                </div>
                <div className="mt-2 text-xs text-slate-500">{study.status} · 置信度 {study.ai_confidence ?? '—'}</div>
                <div className="mt-2 text-sm text-slate-700">{Object.entries(study.findings).map(([key, value]) => `${key}：${String(value)}`).join('；')}</div>
                {study.report_draft && <pre className="mt-3 whitespace-pre-wrap rounded-xl bg-slate-50 p-3 text-xs leading-6 text-slate-600">{study.report_draft}</pre>}
                <button
                  className="btn-primary mt-3"
                  disabled={busy}
                  onClick={() => withBusy(async () => {
                    const updated = await generateImagingReport(study.id, study.findings)
                    setImaging((rows) => rows.map((row) => row.id === updated.id ? updated : row))
                  })}
                >
                  生成影像报告草稿
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      {tab === 'knowledge' && (
        <section className="card mt-5 p-5">
          <h2 className="text-lg font-semibold text-slate-900">医学知识检索</h2>
          <p className="mt-1 text-xs text-slate-500">用于查指南、共识、药品说明书和院内诊疗路径。返回原文片段和来源，不做聊天式诊断。</p>
          <form className="mt-4 flex flex-wrap gap-2" onSubmit={(e) => {
            e.preventDefault()
            setError('')
            searchKnowledge(knowledgeQuery, 8).then(setKnowledgeResults).catch((err) => setError(err instanceof Error ? err.message : '检索失败'))
          }}>
            <input className="input max-w-xl flex-1" required placeholder="例如：胸痛 肌钙蛋白、社区获得性肺炎 抗菌药物" value={knowledgeQuery} onChange={(e) => setKnowledgeQuery(e.target.value)} />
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
      )}

      {tab === 'followup' && (
        <div className="mt-5 grid gap-5 xl:grid-cols-2">
          <section className="card p-5">
            <h2 className="text-lg font-semibold text-slate-900">随访计划</h2>
            <div className="mt-4 space-y-3">
              {plans.map((plan) => (
                <div key={plan.id} className="rounded-2xl border border-slate-200 p-4">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-800">{plan.patient_ref}</span>
                    <span className="badge bg-teal-50 text-teal-700">{plan.plan_type}</span>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">{plan.status} · {new Date(plan.start_date).toLocaleDateString()}</div>
                </div>
              ))}
              {selected && (
                <button
                  className="btn-primary"
                  disabled={busy}
                  onClick={() => withBusy(async () => {
                    const plan = await createFollowupPlan(selected.id, selected.patient_ref, 'chronic')
                    setFollowupUrl(plan.patient_url || '')
                    setPlans(await listFollowupPlans())
                  })}
                >
                  为当前病例创建随访计划
                </button>
              )}
              {followupUrl && <div className="break-all rounded-xl bg-teal-50 p-3 font-mono text-xs text-teal-800">{followupUrl}</div>}
            </div>
          </section>
          <section className="card p-5">
            <h2 className="text-lg font-semibold text-slate-900">异常预警</h2>
            <div className="mt-4 space-y-3">
              {alerts.length === 0 && <div className="text-sm text-slate-500">暂无开放预警。</div>}
              {alerts.map((alert) => (
                <div key={alert.id} className="rounded-2xl border border-rose-100 bg-rose-50 p-4">
                  <div className="font-semibold text-rose-800">{alert.patient_ref} · {alert.alert_type}</div>
                  <div className="mt-1 text-sm text-rose-700">{alert.message}</div>
                  <button
                    className="btn-secondary mt-3"
                    disabled={busy}
                    onClick={() => withBusy(async () => {
                      await acknowledgeFollowupAlert(alert.id)
                      setAlerts(await listFollowupAlerts())
                    })}
                  >
                    标记已处理
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </AppShell>
  )
}