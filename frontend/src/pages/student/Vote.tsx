import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { errorText, post } from '../../api'
import { when } from '../../format'
import type { ElectionDetail, ElectionSummary } from '../../types'
import { METHOD_LABEL } from '../../types'
import { Alert, Icon, PhaseBadge, Spinner } from '../../components/ui'

type Step = 'code' | 'ballot' | 'confirm' | 'done'

export default function Vote() {
  // The token lives in the URL fragment (#t=...), which is never sent to the
  // server in requests or leaked through the Referer header.
  const token = useMemo(() => new URLSearchParams(window.location.hash.slice(1)).get('t') ?? '', [])
  const [info, setInfo] = useState<(ElectionSummary & { invite_status: string }) | null>(null)
  const [ballot, setBallot] = useState<ElectionDetail | null>(null)
  const [code, setCode] = useState('')
  const [picked, setPicked] = useState<number[]>([])
  const [step, setStep] = useState<Step>('code')
  const [receipt, setReceipt] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    if (!token) { setLoadError('This page needs the voting link from your invitation.'); return }
    post<ElectionSummary & { invite_status: string }>('/vote/lookup/', { token })
      .then(setInfo).catch((e) => setLoadError(errorText(e)))
  }, [token])

  const verify = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      setBallot(await post<ElectionDetail>('/vote/verify/', { token, code }))
      setStep('ballot')
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  const cast = async () => {
    setError('')
    setBusy(true)
    try {
      const r = await post<{ receipt: string }>('/vote/cast/', { token, code, selection: picked })
      setReceipt(r.receipt)
      setStep('done')
      window.history.replaceState(null, '', '/vote') // drop the dead link from the address bar
    } catch (err) {
      setError(errorText(err))
      setStep('ballot')
    } finally {
      setBusy(false)
    }
  }

  if (loadError) {
    return (
      <div className="vote-shell stack">
        <Alert>{loadError}</Alert>
        <Link className="btn" to="/student">Back to my votes</Link>
      </div>
    )
  }
  if (!info) return <Spinner />

  if (info.invite_status === 'used' && step !== 'done') {
    return (
      <div className="vote-shell stack">
        <h1>{info.title}</h1>
        <Alert kind="info">You already voted. This link has expired.</Alert>
        <Link className="btn" to={`/results/${info.id}`}>See election</Link>
      </div>
    )
  }

  const toggle = (id: number) => {
    if (!ballot) return
    if (ballot.method === 'plurality' || ballot.method === 'yes_no') return setPicked([id])
    if (ballot.method === 'approval') {
      if (picked.includes(id)) return setPicked(picked.filter((x) => x !== id))
      if (picked.length >= ballot.max_choices) return
      return setPicked([...picked, id])
    }
    // ranked: click adds to the end, click again removes
    setPicked(picked.includes(id) ? picked.filter((x) => x !== id) : [...picked, id])
  }
  const move = (i: number, d: -1 | 1) => {
    const next = [...picked]
    const j = i + d
    if (j < 0 || j >= next.length) return
    ;[next[i], next[j]] = [next[j], next[i]]
    setPicked(next)
  }
  const label = (id: number) => ballot?.options.find((o) => o.id === id)?.label ?? ''
  const stepIndex = { code: 0, ballot: 1, confirm: 2, done: 3 }[step]

  return (
    <div className="vote-shell">
      <div className="steps" aria-hidden="true">{[0, 1, 2, 3].map((i) => <span key={i} className={i <= stepIndex ? 'on' : ''} />)}</div>
      <div className="club muted small" style={{ fontWeight: 700, textTransform: 'uppercase' }}>{info.club_name}</div>
      <div className="row" style={{ margin: '4px 0 6px' }}>
        <h1>{info.title}</h1>
        <PhaseBadge phase={info.phase} />
      </div>
      <p className="muted small" style={{ marginBottom: 20 }}>
        {METHOD_LABEL[info.method]} · closes {when(info.ends_at)}
      </p>

      {step === 'code' && (
        <form className="card stack" onSubmit={verify}>
          <h2>Enter your election code</h2>
          <p className="muted small">It is in your invitation. Like a meeting passcode, it works once.</p>
          <input className="input code" value={code} maxLength={9} autoFocus placeholder="XXXX-XXXX"
            aria-label="Election code" onChange={(e) => setCode(e.target.value.toUpperCase())} />
          <Alert>{error}</Alert>
          <button className="btn primary block" disabled={busy || code.replace('-', '').length < 8}>Open ballot</button>
        </form>
      )}

      {step === 'ballot' && ballot && (
        <div className="card stack">
          <h2>
            {ballot.method === 'approval' ? `Choose up to ${ballot.max_choices}`
              : ballot.method === 'ranked' ? 'Tap options in order of preference' : 'Choose one'}
          </h2>
          {ballot.description && <p className="muted small">{ballot.description}</p>}
          <div className="choice-grid">
            {ballot.options.map((o) => {
              const idx = picked.indexOf(o.id)
              return (
                <button key={o.id} type="button" className={`choice ${idx >= 0 ? 'on' : ''}`}
                  aria-pressed={idx >= 0} onClick={() => toggle(o.id)}>
                  <b>{ballot.method === 'ranked' && idx >= 0 ? `${idx + 1}. ` : ''}{o.label}</b>
                  {o.description && <small>{o.description}</small>}
                </button>
              )
            })}
          </div>
          {ballot.method === 'ranked' && picked.length > 0 && (
            <div className="rank-list">
              {picked.map((id, i) => (
                <div key={id} className="rank-item">
                  <span className="rank-num">{i + 1}</span><b style={{ flex: 1 }}>{label(id)}</b>
                  <button type="button" className="btn sm ghost" onClick={() => move(i, -1)} aria-label="Move up">↑</button>
                  <button type="button" className="btn sm ghost" onClick={() => move(i, 1)} aria-label="Move down">↓</button>
                </div>
              ))}
            </div>
          )}
          <Alert>{error}</Alert>
          <button className="btn primary block" disabled={picked.length === 0} onClick={() => setStep('confirm')}>
            Review ballot
          </button>
        </div>
      )}

      {step === 'confirm' && (
        <div className="card stack">
          <h2>Confirm your ballot</h2>
          <div className="rank-list">
            {picked.map((id, i) => (
              <div key={id} className="rank-item">
                <span className="rank-num">{ballot?.method === 'ranked' ? i + 1 : '✓'}</span><b>{label(id)}</b>
              </div>
            ))}
          </div>
          <p className="muted small">Once cast, your ballot is encrypted and separated from your name. It cannot be changed.</p>
          <div className="row">
            <button className="btn" onClick={() => setStep('ballot')}>Change</button>
            <button className="btn primary" style={{ flex: 1 }} disabled={busy} onClick={cast}>
              {busy ? 'Casting…' : 'Cast ballot'}
            </button>
          </div>
        </div>
      )}

      {step === 'done' && (
        <div className="card stack">
          <div className="row">{Icon.shield}<h2>Ballot cast</h2></div>
          <div className="receipt">
            <p className="small muted" style={{ marginBottom: 8 }}>Your receipt</p>
            <div className="mono">{receipt}</div>
          </div>
          <p className="muted small">
            Save it. It proves your ballot was counted, never who you chose. It is shown only once.
            Your link and code have now expired.
          </p>
          <div className="row">
            <button className="btn" onClick={() => navigator.clipboard?.writeText(receipt)}>Copy receipt</button>
            <Link className="btn dark" to="/verify" state={{ receipt }}>Verify now</Link>
            <Link className="btn ghost" to="/student">Done</Link>
          </div>
        </div>
      )}
    </div>
  )
}
