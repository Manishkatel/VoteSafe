import { useEffect, useState } from 'react'
import { errorText, get } from '../api'
import { when } from '../format'
import type { ResultsResponse } from '../types'
import { METHOD_LABEL, VIS_LABEL } from '../types'
import ResultsChart from './Charts'
import { Alert, Icon, PhaseBadge, Spinner, Stat } from './ui'

export default function Results({ electionId, refreshKey = 0 }: { electionId: number; refreshKey?: number }) {
  const [data, setData] = useState<ResultsResponse | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    get<ResultsResponse>(`/elections/${electionId}/results/`).then(setData).catch((e) => setError(errorText(e)))
  }, [electionId, refreshKey])

  if (error) return <Alert>{error}</Alert>
  if (!data) return <Spinner />
  const { election, results } = data
  const t = election.turnout
  const winners = results?.options.filter((o) => results.winner_ids.includes(o.id)) ?? []

  return (
    <div className="stack">
      <div className="grid grid-4">
        <div className="card flat"><Stat n={t.voted} label="Ballots cast" /></div>
        <div className="card flat"><Stat n={t.invited} label="Invited" /></div>
        <div className="card flat">
          <Stat n={t.invited ? `${Math.round((100 * t.voted) / t.invited)}%` : '0%'} label="Turnout" />
        </div>
        <div className="card flat">
          <Stat n={<PhaseBadge phase={election.phase} />} label={`Results: ${VIS_LABEL[election.results_visibility]}`} />
        </div>
      </div>

      {!results ? (
        <div className="card flat">
          <div className="row">{Icon.shield}<b>Results are sealed</b></div>
          <p className="muted small" style={{ marginTop: 6 }}>
            {data.hidden_reason} Voting closes {when(election.ends_at)}.
          </p>
        </div>
      ) : (
        <div className="card">
          <div className="row" style={{ marginBottom: 18 }}>
            <h2>Results</h2>
            <span className="badge">{METHOD_LABEL[results.method]}</span>
            {election.phase === 'open' && <span className="badge open">Live</span>}
            <span className="spacer" />
            {winners.length > 0 && election.phase === 'closed' && (
              <span className="winner">
                <span className="trophy">{Icon.trophy}</span>
                <b>{winners.map((w) => w.label).join(' & ')}</b>
              </span>
            )}
          </div>
          <ResultsChart type={election.chart_type} rows={results.options} winners={results.winner_ids} />

          {results.method === 'ranked' && results.rounds.length > 0 && (
            <div className="section">
              <h3 style={{ marginBottom: 10 }}>Instant-runoff rounds</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Round</th>{results.options.map((o) => <th key={o.id}>{o.label}</th>)}<th>Eliminated</th></tr>
                  </thead>
                  <tbody>
                    {results.rounds.map((r) => (
                      <tr key={r.round}>
                        <td>{r.round}</td>
                        {results.options.map((o) => <td key={o.id}>{r.counts[o.id] ?? '-'}</td>)}
                        <td>{r.eliminated.map((id) => results.options.find((o) => o.id === id)?.label).join(', ') || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="section">
            <h3>Counted ballot fingerprints</h3>
            <p className="muted small" style={{ margin: '4px 0 10px' }}>
              Every counted ballot is listed here. Verify your receipt to get your fingerprint. It never shows your choice.
            </p>
            <div className="fp-list">
              {results.receipts.map((fp) => <span key={fp} className="fp">{fp.slice(0, 16)}</span>)}
              {results.receipts.length === 0 && <span className="muted small">No ballots yet.</span>}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
