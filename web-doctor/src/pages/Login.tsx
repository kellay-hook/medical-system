import { FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login, me, setToken } from '../api'
import type { User } from '../types'

export default function Login({ onLogin, message = '' }: { onLogin: (user: User) => void; message?: string }) {
  const navigate = useNavigate()
  const [username, setUsername] = useState('doctor')
  const [password, setPassword] = useState('Doctor@12345')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      const token = await login(username, password)
      setToken(token.access_token)
      const user = await me()
      onLogin(user)
      navigate('/', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : '登录失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_left,_#dff5f1,_transparent_45%),radial-gradient(circle_at_bottom_right,_#e7edf7,_transparent_45%)] px-4">
      <div className="grid w-full max-w-5xl overflow-hidden rounded-3xl border border-white/70 bg-white shadow-2xl lg:grid-cols-[1.1fr_0.9fr]">
        <div className="hidden bg-slate-900 p-10 text-white lg:block">
          <div className="mb-8 inline-flex rounded-full bg-teal-400/15 px-3 py-1 text-xs font-semibold text-teal-200">
            MedAgent · Clinical Copilot
          </div>
          <h1 className="text-4xl font-semibold leading-tight">医生端临床辅助工作台</h1>
          <p className="mt-5 text-sm leading-7 text-slate-300">
            预问诊、红旗识别、指南检索、鉴别候选与审计留痕。所有输出均为 AI 辅助草稿，需医生最终确认。
          </p>
          <div className="mt-10 space-y-3 text-sm text-slate-300">
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">受控多 Agent 工作流，不自由发挥</div>
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">Qdrant 混合检索，所有结论带引用</div>
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">科室数据隔离、RBAC 与不可变审计</div>
          </div>
        </div>
        <form onSubmit={submit} className="p-8 sm:p-10">
          <h2 className="text-2xl font-semibold text-slate-900">登录</h2>
          <p className="mt-2 text-sm text-slate-500">本地演示账号已预置，生产环境请接入医院账号体系。</p>
          <div className="mt-8 space-y-4">
            <label className="block">
              <span className="label">用户名</span>
              <input className="input" value={username} onChange={(e) => setUsername(e.target.value)} />
            </label>
            <label className="block">
              <span className="label">密码</span>
              <input
                className="input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </label>
            {error && <div className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}
            <button className="btn-primary w-full" disabled={loading}>
              {loading ? '登录中…' : '进入工作台'}
            </button>
          </div>
          <div className="mt-6 rounded-xl bg-slate-50 p-4 text-xs leading-6 text-slate-500">
            演示账号：doctor / Doctor@12345；admin / Admin@12345；auditor / Auditor@12345。
          </div>
        </form>
      </div>
    </div>
  )
}