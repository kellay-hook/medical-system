import { useEffect, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { clearToken, me } from './api'
import type { User } from './types'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import CaseDetail from './pages/CaseDetail'
import Admin from './pages/Admin'
import ClinicalTools from './pages/ClinicalTools'

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [authMessage, setAuthMessage] = useState('')

  useEffect(() => {
    const token = localStorage.getItem('medagent_token')
    if (!token) {
      setLoading(false)
      return
    }
    me()
      .then((value) => {
        if (!['doctor', 'admin'].includes(value.role)) {
          clearToken()
          setAuthMessage('医生工作台仅支持医生或管理员账号，请使用 doctor 账号登录。')
          setUser(null)
          return
        }
        setUser(value)
      })
      .catch(() => clearToken())
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        正在加载工作台…
      </div>
    )
  }

  return (
    <Routes>
      <Route path="/login" element={<Login onLogin={(value) => { setAuthMessage(''); setUser(value) }} message={authMessage} />} />
      <Route
        path="/"
        element={user ? <Dashboard user={user} onLogout={() => setUser(null)} /> : <Navigate to="/login" replace />}
      />
      <Route
        path="/cases/:caseId"
        element={user ? <CaseDetail user={user} onLogout={() => setUser(null)} /> : <Navigate to="/login" replace />}
      />
      <Route
        path="/clinical"
        element={user ? <ClinicalTools user={user} onLogout={() => setUser(null)} /> : <Navigate to="/login" replace />}
      />
      <Route
        path="/admin"
        element={user ? <Admin user={user} onLogout={() => setUser(null)} /> : <Navigate to="/login" replace />}
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}