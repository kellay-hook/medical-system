import { Link, useNavigate } from 'react-router-dom'
import { clearToken } from '../api'
import type { User } from '../types'

export default function AppShell({
  user,
  onLogout,
  children,
}: {
  user: User
  onLogout: () => void
  children: React.ReactNode
}) {
  const navigate = useNavigate()
  const canAdmin = user.role === 'admin' || user.role === 'auditor'

  function logout() {
    clearToken()
    onLogout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
          <div className="flex items-center gap-6">
            <Link to="/" className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-teal-700 text-lg font-bold text-white">
                M
              </div>
              <div>
                <div className="text-sm font-bold tracking-wide text-slate-900">MedAgent</div>
                <div className="text-[11px] text-slate-500">临床辅助工作台</div>
              </div>
            </Link>
            <nav className="hidden items-center gap-1 sm:flex">
              <Link className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100" to="/">
                工作台
              </Link>
              <Link className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100" to="/clinical">
                临床工具
              </Link>
              {canAdmin && (
                <Link className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100" to="/admin">
                  管理与审计
                </Link>
              )}
            </nav>
          </div>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <div className="text-sm font-semibold text-slate-800">{user.display_name}</div>
              <div className="text-[11px] text-slate-500">{user.role}</div>
            </div>
            <button className="btn-secondary px-3 py-1.5" onClick={logout}>
              退出
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-5 py-6">{children}</main>
    </div>
  )
}