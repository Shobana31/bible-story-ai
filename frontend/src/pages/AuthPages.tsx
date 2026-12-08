import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { ApiError } from '../api/client'
import type { Role } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { ErrorMessage } from '../components/ui'

/** Where to go once signed in: the protected page that sent the user here, or home. */
function useReturnTo(): string {
  const location = useLocation()
  return (location.state as { from?: string } | null)?.from ?? '/'
}

function FieldError({ error, field }: { error: unknown; field: string }) {
  const message = error instanceof ApiError ? error.field(field) : undefined
  if (!message) return null
  return (
    <span className="field-error" data-testid={`${field}-error`}>
      {message}
    </span>
  )
}

export function LoginPage() {
  const { user, login } = useAuth()
  const returnTo = useReturnTo()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  // Signing in makes `user` appear, and this sends the user on.
  if (user) return <Navigate to={returnTo} replace />

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await login(email.trim(), password)
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 401
          ? new Error('Wrong e-mail or password.')
          : err,
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth-card card" data-testid="login-page">
      <h1>Welcome back</h1>
      <p className="muted">Log in to make stories and worksheets.</p>
      <form onSubmit={submit} className="form" data-testid="login-form">
        <label>
          E-mail
          <input
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            data-testid="login-email"
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            data-testid="login-password"
          />
        </label>
        <ErrorMessage error={error} testId="login-error" />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={busy}
          data-testid="login-submit"
        >
          {busy ? 'Logging in…' : 'Log in'}
        </button>
      </form>
      <p className="small">
        New here?{' '}
        <Link to="/register" data-testid="go-register">
          Create an account
        </Link>
      </p>
    </section>
  )
}

export function RegisterPage() {
  const { user, register } = useAuth()
  const returnTo = useReturnTo()
  const [form, setForm] = useState({
    email: '',
    password: '',
    first_name: '',
    last_name: '',
    role: 'parent' as Role,
  })
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  // Signing in makes `user` appear, and this sends the user on.
  if (user) return <Navigate to={returnTo} replace />

  const set = (key: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [key]: e.target.value }))

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await register({ ...form, email: form.email.trim() })
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const fieldErrors = error instanceof ApiError && Object.keys(error.fields).length > 0

  return (
    <section className="auth-card card" data-testid="register-page">
      <h1>Create your account</h1>
      <p className="muted">For parents and teachers.</p>
      <form onSubmit={submit} className="form" data-testid="register-form">
        <div className="form-row">
          <label>
            First name
            <input
              value={form.first_name}
              onChange={set('first_name')}
              autoComplete="given-name"
              data-testid="register-first-name"
            />
          </label>
          <label>
            Last name
            <input
              value={form.last_name}
              onChange={set('last_name')}
              autoComplete="family-name"
              data-testid="register-last-name"
            />
          </label>
        </div>
        <label>
          E-mail
          <input
            type="email"
            required
            value={form.email}
            onChange={set('email')}
            autoComplete="email"
            data-testid="register-email"
          />
          <FieldError error={error} field="email" />
        </label>
        <label>
          Password
          <input
            type="password"
            required
            minLength={8}
            value={form.password}
            onChange={set('password')}
            autoComplete="new-password"
            data-testid="register-password"
          />
          <FieldError error={error} field="password" />
        </label>
        <fieldset className="choice-row">
          <legend>I am a</legend>
          {(['parent', 'teacher'] as Role[]).map((role) => (
            <label key={role} className="radio">
              <input
                type="radio"
                name="role"
                value={role}
                checked={form.role === role}
                onChange={set('role')}
                data-testid={`register-role-${role}`}
              />
              {role === 'parent' ? 'Parent' : 'Teacher'}
            </label>
          ))}
        </fieldset>
        {!fieldErrors && <ErrorMessage error={error} testId="register-error" />}
        <button
          type="submit"
          className="btn btn-primary"
          disabled={busy}
          data-testid="register-submit"
        >
          {busy ? 'Creating account…' : 'Create account'}
        </button>
      </form>
      <p className="small">
        Already have an account?{' '}
        <Link to="/login" data-testid="go-login">
          Log in
        </Link>
      </p>
    </section>
  )
}
