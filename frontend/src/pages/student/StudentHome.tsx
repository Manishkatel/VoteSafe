import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { errorText, get } from '../../api'
import { useAuth } from '../../auth'
import { relative, when } from '../../format'
import type { ElectionSummary, Notice } from '../../types'
import { METHOD_LABEL } from '../../types'
import { Alert, Empty, PageHead, PhaseBadge, Spinner } from '../../components/ui'

export default function StudentHome() {
  const { user } = useAuth()
  const [elections, setElections] = useState<ElectionSummary[] | null>(null)
  const [notices, setNotices] = useState<Notice[]>([])
  const [clubs, setClubs] = useState<{ id: number; name: string; is_voting_member: boolean }[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([
      get<ElectionSummary[]>('/me/elections/'),
      get<{ items: Notice[] }>('/notifications/'),
      get<typeof clubs>('/me/clubs/'),
    ]).then(([e, n, c]) => {
      setElections(e)
      setNotices(n.items)
      setClubs(c)
    }).catch((e) => setError(errorText(e)))
  }, [])

  if (error) return <Alert>{error}</Alert>
  if (!elections) return <Spinner />

  const inviteFor = (id: number) => notices.find((n) => n.kind === 'invite' && n.election_id === id && !n.expired)
  const ready = elections.filter((e) => e.invite_status === 'pending' && e.phase === 'open')
  const upcoming = elections.filter((e) => e.invite_status === 'pending' && e.phase === 'upcoming')
  const past = elections.filter((e) => !ready.includes(e) && !upcoming.includes(e))

  return (
    <>
      <PageHead title={`Hi, ${user?.full_name.split(' ')[0]}`}
        sub={ready.length ? `${ready.length} ballot${ready.length > 1 ? 's' : ''} waiting for you.` : 'You are all caught up.'} />

      <h2 style={{ marginBottom: 12 }}>Ready to vote</h2>
      {ready.length === 0 ? (
        <Empty title="No open ballots">New invitations appear here and in your inbox.</Empty>
      ) : (
        <div className="grid grid-2">
          {ready.map((e) => {
            const inv = inviteFor(e.id)
            return (
              <div key={e.id} className="card ecard">
                <div className="ecard-top">
                  <div>
                    <div className="club">{e.club_name}</div>
                    <h2>{e.title}</h2>
                  </div>
                  <PhaseBadge phase={e.phase} />
                </div>
                <div className="meta"><span>{METHOD_LABEL[e.method]}</span><span>Closes {relative(e.ends_at)}</span></div>
                {inv?.code && (
                  <span className="code-chip"><small>Your code</small>{inv.code}</span>
                )}
                {inv?.token ? (
                  <Link className="btn primary" to={`/vote#t=${inv.token}`}>Vote now</Link>
                ) : (
                  <span className="muted small">Open the link from your invitation e-mail.</span>
                )}
              </div>
            )
          })}
        </div>
      )}

      {upcoming.length > 0 && (
        <div className="section">
          <h2>Upcoming</h2>
          <div className="grid grid-2">
            {upcoming.map((e) => (
              <div key={e.id} className="card flat ecard">
                <div className="club">{e.club_name}</div>
                <h3>{e.title}</h3>
                <div className="meta"><span>Opens {when(e.starts_at)}</span></div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="section">
        <h2>History</h2>
        {past.length === 0 ? <Empty title="Nothing yet" /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Election</th><th>Club</th><th>Status</th><th>My ballot</th><th /></tr></thead>
              <tbody>
                {past.map((e) => (
                  <tr key={e.id}>
                    <td><b>{e.title}</b></td>
                    <td>{e.club_name}</td>
                    <td><PhaseBadge phase={e.phase} /></td>
                    <td>{e.invite_status === 'used' ? <span className="badge ok">Cast</span>
                      : e.invite_status === 'locked' ? <span className="badge bad">Locked</span>
                        : <span className="badge">Not cast</span>}</td>
                    <td style={{ textAlign: 'right' }}>
                      <Link className="btn sm" to={`/results/${e.id}`}>{e.results_visible ? 'Results' : 'Details'}</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="section">
        <h2>My clubs</h2>
        <div className="row">
          {clubs.map((c) => <span key={c.id} className="badge gold">{c.name}{!c.is_voting_member && ' (non-voting)'}</span>)}
          {clubs.length === 0 && <span className="muted small">Ask a club to add you as a member.</span>}
        </div>
      </div>
    </>
  )
}
