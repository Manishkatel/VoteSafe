import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { del, errorText, get, patch, post } from '../../api'
import { relative, when } from '../../format'
import type { ElectionSummary, Role } from '../../types'
import { METHOD_LABEL } from '../../types'
import { Alert, Empty, PageHead, PhaseBadge, Spinner, Stat } from '../../components/ui'

interface Stats {
  users: Partial<Record<Role, number>>
  clubs: number
  elections: number
  ballots: number
  failed_logins_24h: number
  lockouts_24h: number
  locked_now: number
}
interface Lockout { key: string; failures: number; last_failure_at: string; locked_until: string | null; locked: boolean }
interface AuditEvent { id: number; at: string; action: string; ip: string | null; actor: string | null; detail: Record<string, unknown> }

const DANGER = new Set(['login_failed', 'account_locked', 'login_blocked', 'csrf_rejected', 'vote_code_failed',
  'vote_rejected', 'vote_link_invalid'])

export function AdminHome() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [locks, setLocks] = useState<Lockout[]>([])
  const [events, setEvents] = useState<AuditEvent[]>([])
  const [error, setError] = useState('')

  const load = useCallback(() => {
    Promise.all([
      get<Stats>('/admin/stats/'), get<Lockout[]>('/admin/lockouts/'), get<{ events: AuditEvent[] }>('/admin/audit/'),
    ]).then(([s, l, a]) => {
      setStats(s); setLocks(l); setEvents(a.events.filter((e) => DANGER.has(e.action)).slice(0, 8))
    }).catch((e) => setError(errorText(e)))
  }, [])
  useEffect(load, [load])

  if (error) return <Alert>{error}</Alert>
  if (!stats) return <Spinner />
  return (
    <>
      <PageHead title="Admin overview" sub="Accounts, elections and security events." />
      <div className="grid grid-4">
        <div className="card flat"><Stat n={(stats.users.student ?? 0)} label="Students" /></div>
        <div className="card flat"><Stat n={stats.clubs} label="Clubs" /></div>
        <div className="card flat"><Stat n={stats.elections} label="Elections" /></div>
        <div className="card flat"><Stat n={stats.ballots} label="Encrypted ballots" /></div>
        <div className="card dark"><Stat n={stats.failed_logins_24h} label="Failed logins 24h" /></div>
        <div className="card dark"><Stat n={stats.lockouts_24h} label="Lockouts 24h" /></div>
        <div className="card dark"><Stat n={stats.locked_now} label="Locked now" /></div>
      </div>

      <div className="section">
        <h2>Login throttles</h2>
        {locks.length === 0 ? <Empty title="No failed logins recorded" /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Key</th><th>Failures</th><th>Last failure</th><th>Status</th><th /></tr></thead>
              <tbody>
                {locks.map((l) => (
                  <tr key={l.key}>
                    <td className="mono small">{l.key}</td>
                    <td>{l.failures}</td>
                    <td className="small">{relative(l.last_failure_at)}</td>
                    <td>{l.locked ? <span className="badge bad">Locked until {when(l.locked_until!)}</span> : <span className="badge">Counting</span>}</td>
                    <td style={{ textAlign: 'right' }}>
                      <button className="btn sm" onClick={async () => {
                        await del(`/admin/lockouts/?key=${encodeURIComponent(l.key)}`); load()
                      }}>Clear</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="section">
        <div className="row" style={{ marginBottom: 12 }}>
          <h2>Recent security events</h2><span className="spacer" />
          <Link className="btn sm" to="/admin/audit">Full audit log</Link>
        </div>
        <AuditTable events={events} />
      </div>
    </>
  )
}

function AuditTable({ events }: { events: AuditEvent[] }) {
  if (events.length === 0) return <Empty title="No events" />
  return (
    <div className="table-wrap">
      <table>
        <thead><tr><th>Time</th><th>Event</th><th>Actor</th><th>IP</th><th>Detail</th></tr></thead>
        <tbody>
          {events.map((e) => (
            <tr key={e.id}>
              <td className="small">{when(e.at)}</td>
              <td><span className={`badge ${DANGER.has(e.action) ? 'bad' : ''}`}>{e.action}</span></td>
              <td className="small">{e.actor ?? '-'}</td>
              <td className="mono small">{e.ip ?? '-'}</td>
              <td className="mono small" style={{ maxWidth: 320, overflowWrap: 'anywhere' }}>
                {Object.keys(e.detail).length ? JSON.stringify(e.detail) : ''}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function AdminAudit() {
  const [data, setData] = useState<{ events: AuditEvent[]; actions: string[] } | null>(null)
  const [action, setAction] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    get<{ events: AuditEvent[]; actions: string[] }>(`/admin/audit/${action ? `?action=${encodeURIComponent(action)}` : ''}`)
      .then(setData).catch((e) => setError(errorText(e)))
  }, [action])
  if (error) return <Alert>{error}</Alert>
  if (!data) return <Spinner />
  return (
    <>
      <PageHead title="Audit log" sub="Append-only. Never contains passwords, codes or ballot choices." />
      <div className="toolbar">
        <select className="input" value={action} onChange={(e) => setAction(e.target.value)} aria-label="Filter by event">
          <option value="">All events</option>
          {data.actions.map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
      </div>
      <AuditTable events={data.events} />
    </>
  )
}

interface AdminUser {
  id: number; email: string; full_name: string; role: Role; is_active: boolean
  last_login: string | null; club_name: string | null; locked: boolean
}

export function AdminUsers() {
  const [users, setUsers] = useState<AdminUser[] | null>(null)
  const [q, setQ] = useState('')
  const [role, setRole] = useState('')
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [showNew, setShowNew] = useState(false)
  const [form, setForm] = useState({ full_name: '', email: '', role: 'club' as Role, password: '', club_name: '' })

  const load = useCallback(() => {
    const params = new URLSearchParams()
    if (q) params.set('q', q)
    if (role) params.set('role', role)
    get<AdminUser[]>(`/admin/users/?${params}`).then(setUsers).catch((e) => setError(errorText(e)))
  }, [q, role])
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t) }, [load])

  const create = async (e: FormEvent) => {
    e.preventDefault()
    setError(''); setMsg('')
    try {
      await post('/admin/users/', form)
      setMsg(`Created ${form.email}.`)
      setForm({ full_name: '', email: '', role: 'club', password: '', club_name: '' })
      setShowNew(false)
      load()
    } catch (err) { setError(errorText(err)) }
  }

  return (
    <>
      <PageHead title="Users" sub="Create club accounts, deactivate users, clear lockouts.">
        <button className="btn primary" onClick={() => setShowNew(!showNew)}>{showNew ? 'Close' : 'New account'}</button>
      </PageHead>
      {showNew && (
        <form className="card stack" onSubmit={create} style={{ marginBottom: 16 }}>
          <div className="inline-form">
            <label className="field"><span>Role</span>
              <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
                <option value="club">Club</option><option value="student">Student</option><option value="admin">Admin</option>
              </select>
            </label>
            <label className="field"><span>{form.role === 'club' ? 'Club lead name' : 'Full name'}</span>
              <input className="input" maxLength={120} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </label>
            <label className="field"><span>E-mail</span>
              <input className="input" type="email" maxLength={254} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </label>
            {form.role === 'club' && (
              <label className="field"><span>Club name</span>
                <input className="input" maxLength={120} value={form.club_name} onChange={(e) => setForm({ ...form, club_name: e.target.value })} />
              </label>
            )}
            <label className="field"><span>Temporary password</span>
              <input className="input" type="password" maxLength={128} autoComplete="new-password" value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </label>
            <button className="btn primary">Create</button>
          </div>
        </form>
      )}
      <Alert kind="ok">{msg}</Alert>
      <Alert>{error}</Alert>
      <div className="toolbar" style={{ marginTop: 10 }}>
        <input className="input" placeholder="Search name or e-mail" maxLength={100} value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="input" value={role} onChange={(e) => setRole(e.target.value)} aria-label="Filter role">
          <option value="">All roles</option><option value="student">Students</option><option value="club">Clubs</option><option value="admin">Admins</option>
        </select>
      </div>
      {!users ? <Spinner /> : users.length === 0 ? <Empty title="No users match" /> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Name</th><th>Role</th><th>Last login</th><th>Status</th><th /></tr></thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td><b>{u.club_name ?? u.full_name}</b><div className="muted small">{u.email}</div></td>
                  <td><span className="role-tag">{u.role}</span></td>
                  <td className="small">{u.last_login ? relative(u.last_login) : 'Never'}</td>
                  <td>
                    {!u.is_active && u.role === 'club' && !u.last_login ? <span className="badge upcoming">Pending approval</span>
                      : !u.is_active ? <span className="badge bad">Deactivated</span>
                      : u.locked ? <span className="badge bad">Locked out</span> : <span className="badge ok">Active</span>}
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    <div className="row" style={{ justifyContent: 'flex-end' }}>
                      {u.locked && (
                        <button className="btn sm" onClick={async () => { await post(`/admin/users/${u.id}/unlock/`); load() }}>Unlock</button>
                      )}
                      <button className={`btn sm ${u.is_active ? 'danger' : ''}`} onClick={async () => {
                        try { await patch(`/admin/users/${u.id}/`, { is_active: !u.is_active }); load() } catch (x) { setError(errorText(x)) }
                      }}>{u.is_active ? 'Deactivate' : u.role === 'club' && !u.last_login ? 'Approve' : 'Activate'}</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

export function AdminElections() {
  const [rows, setRows] = useState<ElectionSummary[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { get<ElectionSummary[]>('/admin/elections/').then(setRows).catch((e) => setError(errorText(e))) }, [])
  if (error) return <Alert>{error}</Alert>
  if (!rows) return <Spinner />
  return (
    <>
      <PageHead title="All elections" sub="Oversight only. Admins see the same sealed results as everyone else." />
      <div className="table-wrap">
        <table>
          <thead><tr><th>Election</th><th>Club</th><th>Status</th><th>Turnout</th><th>Closes</th><th /></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td><b>{r.title}</b><div className="muted small">{METHOD_LABEL[r.method]}</div></td>
                <td>{r.club_name}</td>
                <td><PhaseBadge phase={r.phase} /></td>
                <td>{r.voted} / {r.invited}</td>
                <td className="small">{when(r.ends_at)}</td>
                <td style={{ textAlign: 'right' }}><Link className="btn sm" to={`/results/${r.id}`}>Results</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
