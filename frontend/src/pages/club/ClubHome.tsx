import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { errorText, get } from '../../api'
import { useAuth } from '../../auth'
import { when } from '../../format'
import type { ElectionSummary } from '../../types'
import { KIND_LABEL, METHOD_LABEL } from '../../types'
import { Alert, Empty, PageHead, PhaseBadge, Spinner, Stat } from '../../components/ui'

export default function ClubHome() {
  const { user } = useAuth()
  const [rows, setRows] = useState<ElectionSummary[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    get<ElectionSummary[]>('/club/elections/').then(setRows).catch((e) => setError(errorText(e)))
  }, [])

  if (error) return <Alert>{error}</Alert>
  if (!rows) return <Spinner />
  const open = rows.filter((r) => r.phase === 'open').length
  const ballots = rows.reduce((s, r) => s + (r.voted ?? 0), 0)

  return (
    <>
      <PageHead title={user?.club?.name ?? 'Club'} sub="Run elections for your members.">
        <Link className="btn" to="/club/members">Members</Link>
        <Link className="btn primary" to="/club/new">New election</Link>
      </PageHead>

      <div className="grid grid-4">
        <div className="card dark"><Stat n={open} label="Open now" /></div>
        <div className="card flat"><Stat n={rows.length} label="Elections" /></div>
        <div className="card flat"><Stat n={ballots} label="Ballots cast" /></div>
        <div className="card flat"><Stat n={rows.filter((r) => r.phase === 'draft').length} label="Drafts" /></div>
      </div>

      <div className="section">
        <h2>Elections</h2>
        {rows.length === 0 ? (
          <Empty title="No elections yet"><Link className="btn primary sm" to="/club/new" style={{ marginTop: 10 }}>Create one</Link></Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Title</th><th>Type</th><th>Status</th><th>Turnout</th><th>Closes</th><th /></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <td><b>{r.title}</b><div className="muted small">{METHOD_LABEL[r.method]}</div></td>
                    <td>{KIND_LABEL[r.kind]}</td>
                    <td><PhaseBadge phase={r.phase} /></td>
                    <td>{r.voted ?? 0} / {r.invited ?? 0}</td>
                    <td className="small">{when(r.ends_at)}</td>
                    <td style={{ textAlign: 'right' }}><Link className="btn sm" to={`/club/elections/${r.id}`}>Manage</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  )
}
