import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { errorText, get, post } from '../api'
import { useAuth } from '../auth'
import { relative } from '../format'
import type { Notice } from '../types'
import Results from '../components/Results'
import { Alert, Empty, Icon, PageHead, Spinner } from '../components/ui'

export function InboxPage() {
  const [items, setItems] = useState<Notice[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    get<{ items: Notice[] }>('/notifications/')
      .then((d) => { setItems(d.items); return post('/notifications/read/') })
      .catch((e) => setError(errorText(e)))
  }, [])

  if (error) return <Alert>{error}</Alert>
  if (!items) return <Spinner />
  return (
    <>
      <PageHead title="Inbox" sub="Vote invitations and results." />
      {items.length === 0 ? <Empty title="No notifications" /> : (
        <div className="stack">
          {items.map((n) => (
            <div key={n.id} className={`card ${n.is_read ? 'flat' : ''} ecard`}>
              <div className="ecard-top">
                <div>
                  <h3>{n.title}</h3>
                  <p className="muted small">{n.body}</p>
                </div>
                <span className="muted small">{relative(n.created_at)}</span>
              </div>
              {n.kind === 'invite' && (n.expired ? (
                <span className="badge">Link expired</span>
              ) : (
                <div className="row">
                  {n.code && <span className="code-chip"><small>Code</small>{n.code}</span>}
                  {n.token && <Link className="btn primary" to={`/vote#t=${n.token}`}>Open ballot</Link>}
                </div>
              ))}
              {n.kind === 'results' && n.election_id && (
                <Link className="btn sm" to={`/results/${n.election_id}`}>View results</Link>
              )}
            </div>
          ))}
        </div>
      )}
    </>
  )
}

interface ReceiptCheck {
  valid: boolean
  fingerprint?: string
  election?: { id: number; title: string; club_name: string; phase: string; results_visible: boolean }
}

export function VerifyPage() {
  const location = useLocation()
  const initial = (location.state as { receipt?: string } | null)?.receipt ?? ''
  const [receipt, setReceipt] = useState(initial)
  const [result, setResult] = useState<ReceiptCheck | null>(null)
  const [error, setError] = useState('')

  const check = async (e?: FormEvent) => {
    e?.preventDefault()
    setError('')
    setResult(null)
    try {
      setResult(await post<ReceiptCheck>('/receipts/verify/', { receipt }))
    } catch (err) {
      setError(errorText(err))
    }
  }

  useEffect(() => { if (initial) check() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="vote-shell">
      <PageHead title="Verify a receipt" sub="Check that a ballot was counted without revealing the choice." />
      <form className="card stack" onSubmit={check}>
        <input className="input code" style={{ fontSize: 17 }} value={receipt} maxLength={40}
          placeholder="VS-XXXX-XXXX-XXXX-XXXX" aria-label="Receipt"
          onChange={(e) => setReceipt(e.target.value.toUpperCase())} />
        <button className="btn primary block" disabled={receipt.length < 10}>Verify</button>
        <Alert>{error}</Alert>
        {result && (result.valid && result.election ? (
          <div className="alert ok stack">
            <div className="row">{Icon.shield}<b>Counted in “{result.election.title}”</b></div>
            <span>{result.election.club_name} · fingerprint <span className="mono">{result.fingerprint}</span></span>
            <span className="small">Look for this fingerprint in the published list of counted ballots.</span>
            {result.election.results_visible && (
              <Link className="btn sm" to={`/results/${result.election.id}`}>Open results</Link>
            )}
          </div>
        ) : <Alert>No ballot matches this receipt.</Alert>)}
      </form>
    </div>
  )
}

export function ResultsPage() {
  const { id } = useParams()
  const { user } = useAuth()
  return (
    <>
      <div className="row" style={{ marginBottom: 16 }}>
        <Link className="btn sm" to={user?.role === 'admin' ? '/admin/elections' : user?.role === 'club' ? `/club/elections/${id}` : '/student'}>← Back</Link>
      </div>
      <Results electionId={Number(id)} />
    </>
  )
}

export function AccountPage() {
  const { user } = useAuth()
  const [form, setForm] = useState({ current_password: '', new_password: '' })
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setMsg('')
    setError('')
    try {
      const r = await post<{ detail: string }>('/auth/password/change/', form)
      setMsg(r.detail)
      setForm({ current_password: '', new_password: '' })
    } catch (err) {
      setError(errorText(err))
    }
  }
  return (
    <div className="vote-shell">
      <PageHead title="Account" />
      <div className="card stack">
        <dl className="kv">
          <dt>Name</dt><dd>{user?.full_name}</dd>
          <dt>E-mail</dt><dd>{user?.email}</dd>
          <dt>Role</dt><dd><span className="role-tag">{user?.role}</span></dd>
          {user?.club && (<><dt>Club</dt><dd>{user.club.name}</dd></>)}
        </dl>
      </div>
      <form className="card stack section" onSubmit={submit}>
        <h2>Change password</h2>
        <label className="field"><span>Current password</span>
          <input className="input" type="password" autoComplete="current-password" maxLength={128}
            value={form.current_password} onChange={(e) => setForm({ ...form, current_password: e.target.value })} />
        </label>
        <label className="field"><span>New password</span>
          <input className="input" type="password" autoComplete="new-password" maxLength={128}
            value={form.new_password} onChange={(e) => setForm({ ...form, new_password: e.target.value })} />
        </label>
        <Alert kind="ok">{msg}</Alert>
        <Alert>{error}</Alert>
        <button className="btn primary">Update password</button>
      </form>
    </div>
  )
}
