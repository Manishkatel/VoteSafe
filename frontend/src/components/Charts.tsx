import type { Chart, Tally } from '../types'

// Black / gold palette with enough contrast between neighbours.
const PALETTE = ['#ffd046', '#0b0b0b', '#b8860b', '#8a8a8a', '#fff0b3', '#3d3d3d', '#e0b12a', '#cfcfcf']
const color = (i: number) => PALETTE[i % PALETTE.length]

type Row = Tally['options'][number]

export default function ResultsChart({ type, rows, winners }: { type: Chart; rows: Row[]; winners: number[] }) {
  const max = Math.max(1, ...rows.map((r) => r.votes))
  const isWin = (id: number) => winners.includes(id)

  if (type === 'table') {
    return (
      <div className="table-wrap">
        <table>
          <thead><tr><th>Option</th><th>Votes</th><th>Share</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td><b>{r.label}</b> {isWin(r.id) && <span className="badge gold">Leading</span>}</td>
                <td>{r.votes}</td>
                <td>{r.pct}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )
  }

  if (type === 'bar') {
    return (
      <div className="bars">
        {rows.map((r) => (
          <div key={r.id} className={`bar-row ${isWin(r.id) ? 'win' : ''}`}>
            <div className="bar-label"><b>{r.label}</b><span>{r.votes} · {r.pct}%</span></div>
            <div className="bar-track" role="img" aria-label={`${r.label}: ${r.votes} votes`}>
              <div className="bar-fill" style={{ width: `${(r.votes / max) * 100}%` }} />
            </div>
          </div>
        ))}
      </div>
    )
  }

  if (type === 'column') {
    return (
      <div>
        <div className="columns">
          {rows.map((r) => (
            <div key={r.id} className={`col ${isWin(r.id) ? 'win' : ''}`}>
              <b className="small">{r.votes}</b>
              <div className="col-bar" style={{ height: `${(r.votes / max) * 85}%` }}
                role="img" aria-label={`${r.label}: ${r.votes} votes`} />
            </div>
          ))}
        </div>
        <div className="col-labels">{rows.map((r) => <span key={r.id}>{r.label}</span>)}</div>
      </div>
    )
  }

  // pie / donut drawn as plain SVG paths (no chart library, no inline scripts)
  const total = rows.reduce((s, r) => s + r.votes, 0)
  const R = 100
  let angle = -Math.PI / 2
  const slices = rows.map((r, i) => {
    const frac = total ? r.votes / total : 0
    const a0 = angle
    const a1 = angle + frac * Math.PI * 2
    angle = a1
    if (frac === 0) return null
    if (frac >= 0.9999) return <circle key={r.id} cx="0" cy="0" r={R} fill={color(i)} />
    const large = a1 - a0 > Math.PI ? 1 : 0
    const d = `M0 0 L${R * Math.cos(a0)} ${R * Math.sin(a0)} A${R} ${R} 0 ${large} 1 ${R * Math.cos(a1)} ${R * Math.sin(a1)} Z`
    return <path key={r.id} d={d} fill={color(i)} stroke="#fff" strokeWidth="2" />
  })

  return (
    <div className="chart-wrap">
      <svg viewBox="-105 -105 210 210" role="img" aria-label="Results chart">
        {total === 0 ? <circle r={R} fill="#f0efe9" /> : slices}
        {type === 'donut' && (
          <>
            <circle r="58" fill="#fff" />
            <text textAnchor="middle" y="4" fontSize="32" fontWeight="800" fill="#0b0b0b">{total}</text>
            <text textAnchor="middle" y="24" fontSize="12" fill="#6b6b6b">ballots</text>
          </>
        )}
      </svg>
      <div className="legend">
        {rows.map((r, i) => (
          <div key={r.id} className="legend-row">
            <span className="swatch" style={{ background: color(i) }} />
            <span><b>{r.label}</b> {isWin(r.id) && <span className="badge gold">Leading</span>}</span>
            <span className="muted">{r.votes} · {r.pct}%</span>
          </div>
        ))}
      </div>
    </div>
  )
}
