import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { del, errorText, get, post } from '../../api'
import { when } from '../../format'
import type { ElectionDetail } from '../../types'
import { KIND_LABEL, METHOD_LABEL, VIS_LABEL } from '../../types'
import Results from '../../components/Results'
import { Alert, PhaseBadge, Spinner } from '../../components/ui'

interface VoterRow {
  user_id: number
  full_name: string
  email: string
  is_voting_member: boolean
  eligible: boolean
  invite_id: number | null
  status: 'pending' | 'used' | 'locked' | 'revoked' | null
  used_at?: string | null
}

const STATUS: Record<string, [string, string]> = {
  pending: ['Invited', 'upcoming'],
  used: ['Voted', 'ok'],
  locked: ['Locked', 'bad'],
  revoked: ['Revoked', 'draft'],
}

export default function ElectionManage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [e, setE] = useState<ElectionDetail | null>(null)
  const [voters, setVoters] = useState<VoterRow[]>([])
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [tick, setTick] = useState(0)

  const load = useCallback(() => {
    get<ElectionDetail>(`/club/elections/${id}/`).then(setE).catch((x) => setError(errorText(x)))
    get<VoterRow[]>(`/club/elections/${id}/invites/`).then(setVoters).catch(() => undefined)
    setTick((t) => t + 1)
  }, [id])
  useEffect(load, [load])

  const act = async (path: string, done: string, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return
    setBusy(true)
    setError('')
    setMsg('')
    try {
      await post(`/club/elections/${id}/${path}`)
      setMsg(done)
      load()
    } catch (x) {
      setError(errorText(x))
    } finally {
      setBusy(false)
    }
  }

  if (!e) return error ? <Alert>{error}</Alert> : <Spinner />
  const notInvited = voters.filter((v) => v.is_voting_member && !v.invite_id)

  return (
    <>
      <div className="row" style={{ marginBottom: 14 }}>
        <Link className="btn sm" to="/club">← Elections</Link>
      </div>
      <div className="page-head">
        <div>
          <div className="row"><h1>{e.title}</h1><PhaseBadge phase={e.phase} /></div>
          <p>{KIND_LABEL[e.kind]} · {METHOD_LABEL[e.method]} · {when(e.starts_at)} to {when(e.ends_at)}</p>
        </div>
        <div className="row">
          {e.status === 'draft' && (
            <>
              <button className="btn danger" disabled={busy} onClick={async () => {
                if (!window.confirm('Delete this draft?')) return
                await del(`/club/elections/${id}/`); navigate('/club')
              }}>Delete</button>
              <Link className="btn" to={`/club/elections/${id}/edit`}>Edit</Link>
              <button className="btn primary" disabled={busy}
                onClick={() => act('publish/', 'Published. Invitations sent.',
                  `Publish and send ${e.voter_ids?.length ?? 0} invitation(s)? The ballot can no longer be edited.`)}>
                Publish &amp; send invites
              </button>
            </>
          )}
          {e.status === 'published' && (
            <button className="btn dark" disabled={busy}
              onClick={() => act('close/', 'Voting closed.', 'Close voting now? Unused links will expire.')}>
              Close voting
            </button>
          )}
          {e.phase === 'closed' && e.results_visibility === 'manual' && !e.results_released && (
            <button className="btn primary" disabled={busy} onClick={() => act('release/', 'Results released.')}>
              Release results
            </button>
          )}
        </div>
      </div>
      <Alert kind="ok">{msg}</Alert>
      <Alert>{error}</Alert>

      <div className="grid grid-2" style={{ marginTop: 14 }}>
        <div className="card flat">
          <dl className="kv">
            <dt>Options</dt><dd>{e.options.map((o) => o.label).join(', ')}</dd>
            {e.method === 'approval' && (<><dt>Max picks</dt><dd>{e.max_choices}</dd></>)}
            <dt>Results</dt><dd>{VIS_LABEL[e.results_visibility]}{e.results_released ? ' (released)' : ''}</dd>
            <dt>Chart</dt><dd style={{ textTransform: 'capitalize' }}>{e.chart_type}</dd>
          </dl>
        </div>
        <div className="card flat">
          {e.description ? <p className="small">{e.description}</p> : <p className="muted small">No description.</p>}
        </div>
      </div>

      {e.status !== 'draft' && (
        <div className="section">
          <Results electionId={e.id} refreshKey={tick} />
        </div>
      )}

      <div className="section">
        <div className="row" style={{ marginBottom: 12 }}>
          <h2>Voters</h2>
          <span className="muted small">Shows who voted, never how.</span>
          <span className="spacer" />
          {e.status === 'published' && e.phase !== 'closed' && notInvited.length > 0 && (
            <button className="btn sm" disabled={busy} onClick={async () => {
              setBusy(true)
              try {
                const r = await post<{ sent: number }>(`/club/elections/${id}/invites/`, { user_ids: notInvited.map((v) => v.user_id) })
                setMsg(`Sent ${r.sent} new invitation(s).`); load()
              } catch (x) { setError(errorText(x)) } finally { setBusy(false) }
            }}>Invite remaining members ({notInvited.length})</button>
          )}
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Member</th><th>Status</th><th>Voted</th><th /></tr></thead>
            <tbody>
              {voters.filter((v) => v.eligible || v.invite_id).map((v) => {
                const [label, cls] = v.status ? STATUS[v.status] : ['Selected', 'draft']
                return (
                  <tr key={v.user_id}>
                    <td><b>{v.full_name}</b><div className="muted small">{v.email}</div></td>
                    <td><span className={`badge ${cls}`}>{label}</span></td>
                    <td className="small">{v.used_at ? when(v.used_at) : '-'}</td>
                    <td style={{ textAlign: 'right' }}>
                      {v.invite_id && v.status !== 'used' && e.phase !== 'closed' && (
                        <div className="row" style={{ justifyContent: 'flex-end' }}>
                          <button className="btn sm" disabled={busy}
                            onClick={() => act(`invites/${v.invite_id}/reissue/`, `New link and code sent to ${v.full_name}.`)}>
                            Re-send
                          </button>
                          {v.status !== 'revoked' && (
                            <button className="btn sm danger" disabled={busy}
                              onClick={() => act(`invites/${v.invite_id}/revoke/`, 'Invitation revoked.', `Revoke ${v.full_name}'s invitation?`)}>
                              Revoke
                            </button>
                          )}
                        </div>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </>
  )
}
