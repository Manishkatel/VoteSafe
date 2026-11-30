import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { del, errorText, get, patch, post } from '../../api'
import { when } from '../../format'
import type { Member } from '../../types'
import { Alert, Empty, PageHead, Spinner } from '../../components/ui'

export default function Members() {
  const [data, setData] = useState<{ club: { name: string }; members: Member[] } | null>(null)
  const [email, setEmail] = useState('')
  const [voting, setVoting] = useState(true)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  const load = useCallback(() => {
    get<typeof data>('/club/members/').then(setData).catch((e) => setError(errorText(e)))
  }, [])
  useEffect(load, [load])

  const add = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setMsg('')
    try {
      await post('/club/members/', { email: email.trim(), is_voting_member: voting })
      setMsg(`${email} added.`)
      setEmail('')
      load()
    } catch (err) {
      setError(errorText(err))
    }
  }

  if (!data) return error ? <Alert>{error}</Alert> : <Spinner />
  return (
    <>
      <PageHead title="Members" sub={`${data.club.name} · ${data.members.length} members`} />
      <form className="card inline-form" onSubmit={add}>
        <label className="field"><span>Student e-mail</span>
          <input className="input" type="email" maxLength={254} value={email} placeholder="first.last@usm.edu"
            onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="check" style={{ height: 50 }}>
          <input type="checkbox" checked={voting} onChange={(e) => setVoting(e.target.checked)} />
          Voting member
        </label>
        <button className="btn primary">Add member</button>
      </form>
      <div style={{ marginTop: 12 }}><Alert kind="ok">{msg}</Alert><Alert>{error}</Alert></div>

      <div className="section">
        {data.members.length === 0 ? <Empty title="No members yet" /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>E-mail</th><th>Voting</th><th>Joined</th><th /></tr></thead>
              <tbody>
                {data.members.map((m) => (
                  <tr key={m.id}>
                    <td><b>{m.full_name}</b></td>
                    <td>{m.email}</td>
                    <td>
                      <label className="check">
                        <input type="checkbox" checked={m.is_voting_member} onChange={async (e) => {
                          await patch(`/club/members/${m.id}/`, { is_voting_member: e.target.checked }).catch((x) => setError(errorText(x)))
                          load()
                        }} />
                        {m.is_voting_member ? 'Yes' : 'No'}
                      </label>
                    </td>
                    <td className="small">{when(m.joined_at)}</td>
                    <td style={{ textAlign: 'right' }}>
                      <button className="btn sm danger" onClick={async () => {
                        if (!window.confirm(`Remove ${m.full_name}?`)) return
                        await del(`/club/members/${m.id}/`).catch((x) => setError(errorText(x)))
                        load()
                      }}>Remove</button>
                    </td>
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
