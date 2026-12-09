import { FormEvent, useEffect, useState } from 'react'
import AppShell from '../components/AppShell'
import { createKnowledge, createUser, getLicense, listAudit, listDepartments, listKnowledge, listUsers } from '../api'
import type { AuditEvent, KnowledgeDocument, LicenseStatus, User } from '../types'

type Tab = 'users' | 'knowledge' | 'audit' | 'license'

export default function Admin({ user, onLogout }: { user: User; onLogout: () => void }) {
  const isAdmin = user.role === 'admin'
  const [tab, setTab] = useState<Tab>(isAdmin ? 'users' : 'audit')
  const [users, setUsers] = useState<User[]>([])
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([])
  const [audit, setAudit] = useState<AuditEvent[]>([])
  const [license, setLicense] = useState<LicenseStatus | null>(null)
  const [departments, setDepartments] = useState<Array<{ id: string; name: string }>>([])
  const [userForm, setUserForm] = useState({
    username: '',
    password: '',
    display_name: '',
    role: 'doctor' as 'patient' | 'doctor' | 'admin' | 'auditor',
    department_id: '',
  })
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({
    title: '',
    source: '公开指南/机构文档',
    version: '1.0',
    content: '',
    publish: true,
  })

  async function loadTab(nextTab: Tab) {
    setError('')
    try {
      if (nextTab === 'users' && isAdmin) {
        const [userRows, departmentRows] = await Promise.all([listUsers(), listDepartments()])
        setUsers(userRows)
        setDepartments(departmentRows)
      }
      if (nextTab === 'knowledge') setDocuments(await listKnowledge())
      if (nextTab === 'audit') setAudit(await listAudit())
      if (nextTab === 'license' && isAdmin) setLicense(await getLicense())
    } catch (err) {
      setError(err instanceof Error ? err.message : '加载失败')
    }
  }

  useEffect(() => {
    loadTab(tab)
  }, [tab])

  async function submitUser(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      await createUser({
        username: userForm.username,
        password: userForm.password,
        display_name: userForm.display_name,
        role: userForm.role,
        department_id: userForm.department_id || null,
      })
      setUserForm({ username: '', password: '', display_name: '', role: 'doctor', department_id: '' })
      setUsers(await listUsers())
    } catch (err) {
      setError(err instanceof Error ? err.message : '创建用户失败')
    } finally {
      setSaving(false)
    }
  }

  async function submitKnowledge(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      await createKnowledge(form)
      setForm({ ...form, title: '', content: '' })
      setDocuments(await listKnowledge())
    } catch (err) {
      setError(err instanceof Error ? err.message : '保存知识文档失败')
    } finally {
      setSaving(false)
    }
  }

  const tabs: Array<{ id: Tab; label: string; visible: boolean }> = [
    { id: 'users', label: '用户与权限', visible: isAdmin },
    { id: 'knowledge', label: '知识库', visible: true },
    { id: 'audit', label: '审计日志', visible: true },
    { id: 'license', label: 'License', visible: isAdmin },
  ]

  return (
    <AppShell user={user} onLogout={onLogout}>
      <div className="mb-6">
        <h1 className="text-2xl font-semibold text-slate-900">管理与审计</h1>
        <p className="mt-1 text-sm text-slate-500">RBAC、知识库版本、审计日志和 License 状态。</p>
      </div>

      {error && <div className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      <div className="mb-5 flex flex-wrap gap-2">
        {tabs.filter((item) => item.visible).map((item) => (
          <button
            key={item.id}
            className={`rounded-xl px-4 py-2 text-sm font-semibold ${tab === item.id ? 'bg-teal-700 text-white' : 'border border-slate-300 bg-white text-slate-700'}`}
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'users' && isAdmin && (
        <div className="space-y-5">
          <section className="card p-5">
            <h2 className="text-lg font-semibold text-slate-900">创建用户</h2>
            <form className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5" onSubmit={submitUser}>
              <label><span className="label">用户名</span><input className="input" required value={userForm.username} onChange={(e) => setUserForm({ ...userForm, username: e.target.value })} /></label>
              <label><span className="label">姓名</span><input className="input" required value={userForm.display_name} onChange={(e) => setUserForm({ ...userForm, display_name: e.target.value })} /></label>
              <label><span className="label">初始密码</span><input className="input" required minLength={8} type="password" value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} /></label>
              <label><span className="label">角色</span><select className="input" value={userForm.role} onChange={(e) => setUserForm({ ...userForm, role: e.target.value as typeof userForm.role })}><option value="doctor">医生</option><option value="admin">管理员</option><option value="auditor">审计员</option><option value="patient">患者</option></select></label>
              <label><span className="label">科室</span><select className="input" value={userForm.department_id} onChange={(e) => setUserForm({ ...userForm, department_id: e.target.value })}><option value="">不分配</option>{departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}</select></label>
              <div className="sm:col-span-2 lg:col-span-5"><button className="btn-primary" disabled={saving}>{saving ? '创建中…' : '创建用户'}</button></div>
            </form>
          </section>
          <section className="card overflow-hidden">
          <div className="border-b border-slate-200 px-5 py-4">
            <h2 className="text-lg font-semibold text-slate-900">用户与角色</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">用户名</th>
                  <th className="px-5 py-3">姓名</th>
                  <th className="px-5 py-3">角色</th>
                  <th className="px-5 py-3">科室</th>
                  <th className="px-5 py-3">状态</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((item) => (
                  <tr key={item.id}>
                    <td className="px-5 py-3 font-semibold text-slate-800">{item.username}</td>
                    <td className="px-5 py-3 text-slate-600">{item.display_name}</td>
                    <td className="px-5 py-3"><span className="badge bg-slate-100 text-slate-600">{item.role}</span></td>
                    <td className="px-5 py-3 text-slate-500">{item.department_id || '—'}</td>
                    <td className="px-5 py-3 text-slate-500">{item.active ? '启用' : '停用'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </section>
        </div>
      )}

      {tab === 'knowledge' && (
        <div className="grid gap-5 xl:grid-cols-[1fr_1.1fr]">
          <section className="card p-5">
            <h2 className="text-lg font-semibold text-slate-900">新增知识文档</h2>
            <p className="mt-1 text-xs text-slate-500">管理员可粘贴 Markdown 或纯文本；正式交付需替换为授权指南并记录版本。</p>
            {!isAdmin && <div className="mt-3 rounded-xl bg-amber-50 p-3 text-xs text-amber-700">审计员只读，不能新增文档。</div>}
            <form className="mt-4 space-y-3" onSubmit={submitKnowledge}>
              <label className="block">
                <span className="label">标题</span>
                <input className="input" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
              </label>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block">
                  <span className="label">来源</span>
                  <input className="input" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} />
                </label>
                <label className="block">
                  <span className="label">版本</span>
                  <input className="input" value={form.version} onChange={(e) => setForm({ ...form, version: e.target.value })} />
                </label>
              </div>
              <label className="block">
                <span className="label">内容</span>
                <textarea className="input min-h-56" required value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} />
              </label>
              <label className="flex items-center gap-2 text-sm text-slate-600">
                <input type="checkbox" checked={form.publish} onChange={(e) => setForm({ ...form, publish: e.target.checked })} />
                保存后立即发布
              </label>
              <button className="btn-primary" disabled={!isAdmin || saving}>
                {saving ? '保存中…' : '保存并建立索引'}
              </button>
            </form>
          </section>
          <section className="card overflow-hidden">
            <div className="border-b border-slate-200 px-5 py-4">
              <h2 className="text-lg font-semibold text-slate-900">知识库文档</h2>
            </div>
            <div className="divide-y divide-slate-100">
              {documents.length === 0 && <div className="p-6 text-sm text-slate-500">暂无文档。</div>}
              {documents.map((document) => (
                <div key={document.id} className="px-5 py-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-semibold text-slate-800">{document.title}</div>
                    <span className={`badge ${document.published ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>
                      {document.published ? '已发布' : '草稿'}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">{document.source} · v{document.version}</div>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {tab === 'audit' && (
        <section className="card overflow-hidden">
          <div className="border-b border-slate-200 px-5 py-4">
            <h2 className="text-lg font-semibold text-slate-900">审计日志</h2>
            <p className="mt-1 text-xs text-slate-500">只追加、不修改；包含操作者、动作、资源、trace ID 和 payload 哈希。</p>
          </div>
          <div className="max-h-[70vh] overflow-auto">
            <table className="w-full min-w-[920px] text-left text-sm">
              <thead className="sticky top-0 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">时间</th>
                  <th className="px-5 py-3">角色</th>
                  <th className="px-5 py-3">动作</th>
                  <th className="px-5 py-3">资源</th>
                  <th className="px-5 py-3">Trace</th>
                  <th className="px-5 py-3">哈希</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {audit.map((event) => (
                  <tr key={event.id}>
                    <td className="whitespace-nowrap px-5 py-3 text-slate-500">{new Date(event.created_at).toLocaleString()}</td>
                    <td className="px-5 py-3 text-slate-600">{event.actor_role}</td>
                    <td className="px-5 py-3 font-semibold text-slate-800">{event.action}</td>
                    <td className="px-5 py-3 text-slate-500">{event.resource_type} / {event.resource_id.slice(0, 8)}</td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-500">{event.trace_id.slice(0, 12) || '—'}</td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-400">{event.payload_hash.slice(0, 12) || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === 'license' && isAdmin && (
        <section className="card p-5">
          <h2 className="text-lg font-semibold text-slate-900">License 状态</h2>
          {license ? (
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl bg-slate-50 p-4"><div className="text-xs text-slate-500">有效</div><div className="mt-1 font-semibold">{license.valid ? '是' : '否'}</div></div>
              <div className="rounded-xl bg-slate-50 p-4"><div className="text-xs text-slate-500">租户</div><div className="mt-1 font-semibold">{license.tenant_id || '开发模式'}</div></div>
              <div className="rounded-xl bg-slate-50 p-4"><div className="text-xs text-slate-500">版本</div><div className="mt-1 font-semibold">{license.edition || '—'}</div></div>
              <div className="rounded-xl bg-slate-50 p-4"><div className="text-xs text-slate-500">到期</div><div className="mt-1 font-semibold">{license.expires_at || '—'}</div></div>
              <div className="sm:col-span-2 lg:col-span-4 rounded-xl bg-slate-900 p-4 font-mono text-xs text-slate-300">
                {JSON.stringify(license.features, null, 2)}
              </div>
              {license.error && <div className="sm:col-span-2 lg:col-span-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-700">{license.error}</div>}
            </div>
          ) : (
            <div className="mt-4 text-sm text-slate-500">加载中…</div>
          )}
        </section>
      )}
    </AppShell>
  )
}