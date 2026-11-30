import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApiError, errorText, get, patch, post } from '../../api'
import { fromLocalInput, toLocalInput } from '../../format'
import type { Chart, ElectionDetail, Kind, Member, Method, Visibility } from '../../types'
import { Alert, PageHead, Spinner } from '../../components/ui'

const KINDS: [Kind, string, string][] = [
  ['officer', 'Officer election', 'Pick a leader'],
  ['referendum', 'Referendum', 'Yes / No on a proposal'],
  ['poll', 'Poll', 'Quick opinion'],
  ['award', 'Award', 'Recognise someone'],
]
const METHODS: [Method, string, string][] = [
  ['plurality', 'Single choice', 'One pick, most votes wins'],
  ['approval', 'Approval', 'Pick several'],
  ['ranked', 'Ranked choice', 'Instant runoff'],
  ['yes_no', 'Yes / No', 'Yes, No, Abstain'],
]
const VIS: [Visibility, string, string][] = [
  ['live', 'Live', 'Visible while voting'],
  ['after_close', 'After close', 'When voting ends'],
  ['manual', 'Club releases', 'You decide when'],
]
const CHARTS: [Chart, string][] = [['bar', 'Bar'], ['column', 'Column'], ['pie', 'Pie'], ['donut', 'Donut'], ['table', 'Table']]

export default function ElectionForm() {
  const { id } = useParams()
  const editing = Boolean(id)
  const navigate = useNavigate()
  const now = new Date()
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [kind, setKind] = useState<Kind>('officer')
  const [method, setMethod] = useState<Method>('plurality')
  const [maxChoices, setMaxChoices] = useState(2)
  const [options, setOptions] = useState<string[]>(['', ''])
  const [startsAt, setStartsAt] = useState(toLocalInput(new Date(now.getTime() + 5 * 60000)))
  const [endsAt, setEndsAt] = useState(toLocalInput(new Date(now.getTime() + 3 * 86400000)))
  const [visibility, setVisibility] = useState<Visibility>('after_close')
  const [chart, setChart] = useState<Chart>('bar')
  const [members, setMembers] = useState<Member[] | null>(null)
  const [voters, setVoters] = useState<number[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    get<{ members: Member[] }>('/club/members/').then((d) => {
      setMembers(d.members)
      if (!editing) setVoters(d.members.filter((m) => m.is_voting_member).map((m) => m.user_id))
    }).catch((e) => setError(errorText(e)))
    if (editing) {
      get<ElectionDetail>(`/club/elections/${id}/`).then((e) => {
        setTitle(e.title); setDescription(e.description); setKind(e.kind); setMethod(e.method)
        setMaxChoices(e.max_choices); setOptions(e.options.map((o) => o.label))
        setStartsAt(toLocalInput(new Date(e.starts_at))); setEndsAt(toLocalInput(new Date(e.ends_at)))
        setVisibility(e.results_visibility); setChart(e.chart_type); setVoters(e.voter_ids ?? [])
      }).catch((e) => setError(errorText(e)))
    }
  }, [id, editing])

  const yesNo = method === 'yes_no' || kind === 'referendum'
  const cleanOptions = options.map((o) => o.trim()).filter(Boolean)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    // Client-side checks are for usability only; the API re-validates everything.
    if (title.trim().length < 3) return setError('Title needs at least 3 characters.')
    if (!yesNo && cleanOptions.length < 2) return setError('Add at least two options.')
    if (new Date(endsAt) <= new Date(startsAt)) return setError('End time must be after start time.')
    if (voters.length === 0) return setError('Select at least one voter.')
    setBusy(true)
    const body = {
      title: title.trim(), description, kind, method: yesNo ? 'yes_no' : method,
      max_choices: method === 'approval' ? maxChoices : 1,
      options: yesNo ? undefined : cleanOptions.map((label) => ({ label })),
      starts_at: fromLocalInput(startsAt), ends_at: fromLocalInput(endsAt),
      results_visibility: visibility, chart_type: chart, voter_ids: voters,
    }
    try {
      const saved = editing
        ? await patch<ElectionDetail>(`/club/elections/${id}/`, body)
        : await post<ElectionDetail>('/club/elections/', body)
      navigate(`/club/elections/${saved.id}`)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : errorText(err))
    } finally {
      setBusy(false)
    }
  }

  if (!members) return error ? <Alert>{error}</Alert> : <Spinner />
  const votingMembers = members.filter((m) => m.is_voting_member)
  const allOn = votingMembers.length > 0 && votingMembers.every((m) => voters.includes(m.user_id))

  return (
    <form onSubmit={submit} noValidate>
      <PageHead title={editing ? 'Edit election' : 'New election'} sub="Saved as a draft. Publish to send invitations.">
        <button type="button" className="btn" onClick={() => navigate(-1)}>Cancel</button>
        <button className="btn primary" disabled={busy}>{busy ? 'Saving…' : 'Save draft'}</button>
      </PageHead>
      <div className="stack">
        <div className="card stack">
          <h2>Basics</h2>
          <label className="field"><span>Title</span>
            <input className="input" maxLength={150} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Club President 2026" />
          </label>
          <label className="field"><span>Description <span className="muted">(optional)</span></span>
            <textarea className="input" maxLength={2000} value={description} onChange={(e) => setDescription(e.target.value)} />
          </label>
          <div className="field"><span>Type</span>
            <div className="choice-grid">
              {KINDS.map(([v, l, d]) => (
                <button type="button" key={v} className={`choice ${kind === v ? 'on' : ''}`} aria-pressed={kind === v}
                  onClick={() => { setKind(v); if (v === 'referendum') setMethod('yes_no'); else if (method === 'yes_no') setMethod('plurality') }}>
                  <b>{l}</b><small>{d}</small>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="card stack">
          <h2>Voting system</h2>
          <div className="choice-grid">
            {METHODS.map(([v, l, d]) => (
              <button type="button" key={v} className={`choice ${(yesNo ? 'yes_no' : method) === v ? 'on' : ''}`}
                aria-pressed={method === v} disabled={kind === 'referendum' && v !== 'yes_no'}
                onClick={() => setMethod(v)}>
                <b>{l}</b><small>{d}</small>
              </button>
            ))}
          </div>
          {method === 'approval' && !yesNo && (
            <label className="field" style={{ maxWidth: 220 }}><span>Max picks per voter</span>
              <input className="input" type="number" min={1} max={20} value={maxChoices}
                onChange={(e) => setMaxChoices(Number(e.target.value))} />
            </label>
          )}
          {yesNo ? (
            <p className="muted small">Options are fixed: Yes, No, Abstain.</p>
          ) : (
            <div className="field"><span>Options</span>
              <div className="stack">
                {options.map((o, i) => (
                  <div key={i} className="opt-row">
                    <span className="rank-num">{i + 1}</span>
                    <input className="input" maxLength={120} value={o} placeholder={`Option ${i + 1}`}
                      onChange={(e) => setOptions(options.map((x, j) => (j === i ? e.target.value : x)))} />
                    <button type="button" className="btn sm ghost" disabled={options.length <= 2}
                      onClick={() => setOptions(options.filter((_, j) => j !== i))} aria-label="Remove option">✕</button>
                  </div>
                ))}
                {options.length < 20 && (
                  <button type="button" className="btn sm" style={{ alignSelf: 'flex-start' }}
                    onClick={() => setOptions([...options, ''])}>+ Add option</button>
                )}
              </div>
            </div>
          )}
        </div>

        <div className="card stack">
          <h2>Schedule</h2>
          <div className="inline-form">
            <label className="field"><span>Opens</span>
              <input className="input" type="datetime-local" value={startsAt} onChange={(e) => setStartsAt(e.target.value)} />
            </label>
            <label className="field"><span>Closes</span>
              <input className="input" type="datetime-local" value={endsAt} onChange={(e) => setEndsAt(e.target.value)} />
            </label>
          </div>
        </div>

        <div className="card stack">
          <h2>Results</h2>
          <div className="field"><span>When can voters see results?</span>
            <div className="choice-grid">
              {VIS.map(([v, l, d]) => (
                <button type="button" key={v} className={`choice ${visibility === v ? 'on' : ''}`} aria-pressed={visibility === v}
                  onClick={() => setVisibility(v)}><b>{l}</b><small>{d}</small></button>
              ))}
            </div>
          </div>
          <div className="field"><span>Chart</span>
            <div className="segmented">
              {CHARTS.map(([v, l]) => (
                <button type="button" key={v} className={chart === v ? 'on' : ''} onClick={() => setChart(v)}>{l}</button>
              ))}
            </div>
          </div>
        </div>

        <div className="card stack">
          <div className="row">
            <h2>Voters</h2>
            <span className="badge">{voters.length} selected</span>
            <span className="spacer" />
            <button type="button" className="btn sm"
              onClick={() => setVoters(allOn ? [] : votingMembers.map((m) => m.user_id))}>
              {allOn ? 'Clear all' : 'Select all'}
            </button>
          </div>
          <p className="muted small">Each selected member gets a private link and a one-time code.</p>
          {votingMembers.length === 0 ? <Alert kind="info">Add members to your club first.</Alert> : (
            <div className="choice-grid">
              {votingMembers.map((m) => {
                const on = voters.includes(m.user_id)
                return (
                  <button type="button" key={m.user_id} className={`choice ${on ? 'on' : ''}`} aria-pressed={on}
                    onClick={() => setVoters(on ? voters.filter((x) => x !== m.user_id) : [...voters, m.user_id])}>
                    <b>{m.full_name}</b><small>{m.email}</small>
                  </button>
                )
              })}
            </div>
          )}
        </div>
        <Alert>{error}</Alert>
        <button className="btn primary block" disabled={busy}>{busy ? 'Saving…' : 'Save draft'}</button>
      </div>
    </form>
  )
}
