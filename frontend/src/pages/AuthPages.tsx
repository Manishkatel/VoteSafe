import { useState } from 'react'
import type { ChangeEvent, FormEvent, ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ApiError, errorText, post } from '../api'
import { homeFor, useAuth } from '../auth'
import Logo from '../components/Logo'
import { Alert } from '../components/ui'
import type { Role } from '../types'

const ROLES: [Role, string][] = [['student', 'Student'], ['club', 'Club'], ['admin', 'Admin']]

function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="auth">
      <aside className="auth-art">
        <div className="row">
          <Logo size={40} onDark still />
          <b style={{ fontSize: 20 }}>Vote<span style={{ color: 'var(--gold)' }}>Safe</span></b>
        </div>
        <div className="hero">
          <Logo size={150} onDark />
          <h2>Every vote counted.<br /><span>No vote traced.</span></h2>
          <div className="pill-row">
            <span className="pill">Single-use ballots</span>
            <span className="pill">Encrypted votes</span>
            <span className="pill">Verifiable receipts</span>
          </div>
        </div>
        <p className="small" style={{ color: '#8d8d8d' }}>Secure elections for USM student clubs.</p>
      </aside>
      <section className="auth-form">
        <div className="auth-box">
          <div className="brand-row">
            <Logo size={44} still />
            <b>VoteSafe</b>
          </div>
          {children}
        </div>
      </section>
    </div>
  )
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: { pathname: string; hash: string } } | null)?.from
  const [role, setRole] = useState<Role>('student')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    if (!email.includes('@') || password.length === 0) {
      setError('Enter your university e-mail and password.')
      return
    }
    setBusy(true)
    try {
      const user = await login(email.trim(), password, role, remember)
      const target = from && user.role === 'student' ? from.pathname + (from.hash || '') : homeFor(user.role)
      navigate(target, { replace: true })
    } catch (err) {
      setError(errorText(err))
      setPassword('')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell>
      <h1>Sign in</h1>
      <form className="stack" onSubmit={submit} noValidate>
        <div className="field">
          <span>Sign in as</span>
          <div className="segmented" role="radiogroup" aria-label="Sign in as">
            {ROLES.map(([value, label]) => (
              <button type="button" key={value} role="radio" aria-checked={role === value}
                className={role === value ? 'on' : ''} onClick={() => setRole(value)}>{label}</button>
            ))}
          </div>
        </div>
        <label className="field">
          <span>University email</span>
          <input className="input" type="email" autoComplete="username" maxLength={254}
            placeholder="first.last@usm.edu" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="field">
          <span>Password</span>
          <input className="input" type="password" autoComplete="current-password" maxLength={128}
            placeholder="••••••••••••" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <div className="auth-row">
          <label className="check">
            <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
            Remember me
          </label>
          <Link to="/forgot" className="link-btn">Forgot password?</Link>
        </div>
        <Alert>{error}</Alert>
        <button className="btn primary block" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        <Link to="/register" className="link-btn auth-foot">Create account</Link>
      </form>
    </AuthShell>
  )
}

const SIGNUP_ROLES: ['student' | 'club', string][] = [['student', 'Student'], ['club', 'Club']]

export function RegisterPage() {
  // Admin is deliberately not offered: admin accounts are never self-registered.
  const [role, setRole] = useState<'student' | 'club'>('student')
  const [form, setForm] = useState({ full_name: '', email: '', password: '', confirm: '', club_name: '', club_description: '' })
  const [error, setError] = useState('')
  const [done, setDone] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof form) => (e: ChangeEvent<HTMLInputElement>) =>
    setForm({ ...form, [k]: e.target.value })
  const isClub = role === 'club'

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    if (isClub && form.club_name.trim().length < 3) return setError('Enter your club name.')
    if (form.password.length < 10) return setError('Password must be at least 10 characters.')
    if (form.password !== form.confirm) return setError('Passwords do not match.')
    setBusy(true)
    try {
      const r = await post<{ detail: string }>('/auth/register/', {
        role, full_name: form.full_name, email: form.email, password: form.password,
        ...(isClub ? { club_name: form.club_name, club_description: form.club_description } : {}),
      })
      setDone(r.detail)
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell>
      <h1>Create account</h1>
      {done ? (
        <>
          <Alert kind="ok">{done}</Alert>
          <Link to="/login" className="btn primary block">Go to sign in</Link>
        </>
      ) : (
        <form className="stack" onSubmit={submit} noValidate>
          <div className="field">
            <span>Sign up as</span>
            <div className="segmented" role="radiogroup" aria-label="Sign up as">
              {SIGNUP_ROLES.map(([value, label]) => (
                <button type="button" key={value} role="radio" aria-checked={role === value}
                  className={role === value ? 'on' : ''} onClick={() => setRole(value)}>{label}</button>
              ))}
            </div>
          </div>
          {isClub && (
            <>
              <label className="field"><span>Club name</span>
                <input className="input" maxLength={120} value={form.club_name} onChange={set('club_name')} />
              </label>
              <label className="field"><span>About the club <span className="muted">(optional)</span></span>
                <input className="input" maxLength={500} value={form.club_description} onChange={set('club_description')} />
              </label>
            </>
          )}
          <label className="field"><span>{isClub ? 'Club lead name' : 'Full name'}</span>
            <input className="input" maxLength={120} value={form.full_name} onChange={set('full_name')} autoComplete="name" />
          </label>
          <label className="field"><span>University email</span>
            <input className="input" type="email" maxLength={254} value={form.email} onChange={set('email')}
              placeholder="first.last@usm.edu" autoComplete="email" />
          </label>
          <label className="field"><span>Password</span>
            <input className="input" type="password" maxLength={128} value={form.password} onChange={set('password')}
              autoComplete="new-password" />
            <span className="hint">10+ characters, not a common password.</span>
          </label>
          <label className="field"><span>Confirm password</span>
            <input className="input" type="password" maxLength={128} value={form.confirm} onChange={set('confirm')}
              autoComplete="new-password" />
          </label>
          {isClub && <p className="hint">Club accounts are activated after an admin approves them.</p>}
          <Alert>{error}</Alert>
          <button className="btn primary block" disabled={busy}>Create account</button>
          <Link to="/login" className="link-btn auth-foot">I already have an account</Link>
        </form>
      )}
    </AuthShell>
  )
}

export function ForgotPage() {
  const [email, setEmail] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    try {
      const r = await post<{ detail: string }>('/auth/password/reset/', { email })
      setMsg(r.detail)
    } catch (err) {
      setError(errorText(err))
    }
  }
  return (
    <AuthShell>
      <h1>Reset password</h1>
      <p className="muted small">We will e-mail you a one-time link.</p>
      <form className="stack" onSubmit={submit} noValidate>
        <label className="field"><span>University email</span>
          <input className="input" type="email" maxLength={254} value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <Alert kind="ok">{msg}</Alert>
        <Alert>{error}</Alert>
        <button className="btn primary block">Send link</button>
        <Link to="/login" className="link-btn auth-foot">Back to sign in</Link>
      </form>
    </AuthShell>
  )
}

export function ResetPage() {
  const params = new URLSearchParams(window.location.hash.slice(1))
  const [pw, setPw] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    try {
      const r = await post<{ detail: string }>('/auth/password/reset/confirm/', {
        uid: params.get('uid') ?? '', token: params.get('token') ?? '', new_password: pw,
      })
      window.history.replaceState(null, '', '/reset')
      setMsg(r.detail)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : errorText(err))
    }
  }
  return (
    <AuthShell>
      <h1>Choose a new password</h1>
      {msg ? (
        <><Alert kind="ok">{msg}</Alert><Link to="/login" className="btn primary block">Sign in</Link></>
      ) : (
        <form className="stack" onSubmit={submit} noValidate>
          <label className="field"><span>New password</span>
            <input className="input" type="password" maxLength={128} value={pw} onChange={(e) => setPw(e.target.value)}
              autoComplete="new-password" />
          </label>
          <Alert>{error}</Alert>
          <button className="btn primary block">Update password</button>
        </form>
      )}
    </AuthShell>
  )
}
