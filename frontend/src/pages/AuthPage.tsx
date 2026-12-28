import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { Icon } from '../components/Icon'
import { messageOf } from '../format'

export function AuthPage({ joinAsOwner, onSignedIn }: { joinAsOwner: boolean; onSignedIn: (session: Session) => void }) {
  const { loading, setLoading, showError, clearError, goTo } = useApp()
  const [mode, setMode] = useState<'login' | 'register'>(joinAsOwner ? 'register' : 'login')
  const [role, setRole] = useState<'student' | 'owner'>(joinAsOwner ? 'owner' : 'student')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setLoading(true)
    clearError()
    try {
      const result = mode === 'login'
        ? await api.login(String(data.get('email')), String(data.get('password')))
        : await api.register({
          full_name: String(data.get('full_name')),
          email: String(data.get('email')),
          password: String(data.get('password')),
          role,
          phone: String(data.get('phone') ?? ''),
        })
      onSignedIn({ token: result.access_token, user: result.user })
    } catch (error) {
      showError(messageOf(error, 'Unable to authenticate.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="auth-section">
      <div className="auth-card">
        <h1>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h1>
        <p className="auth-subtitle">{mode === 'login' ? 'Sign in to manage your bookings and listings.' : 'Find a place near campus, or list your property.'}</p>
        <div className="segmented" role="tablist" aria-label="Account">
          <button role="tab" aria-selected={mode === 'login'} className={mode === 'login' ? 'selected' : ''} onClick={() => setMode('login')}>Sign in</button>
          <button role="tab" aria-selected={mode === 'register'} className={mode === 'register' ? 'selected' : ''} onClick={() => setMode('register')}>Create account</button>
        </div>
        <form className="stacked-form" onSubmit={submit}>
          {mode === 'register' && <>
            <fieldset className="role-choice">
              <legend>I’m joining as</legend>
              <label className={role === 'student' ? 'selected' : ''}>
                <input type="radio" name="role" value="student" checked={role === 'student'} onChange={() => setRole('student')} />
                <Icon name="school" size={22} /><strong>Student</strong><span>Find and request a place</span>
              </label>
              <label className={role === 'owner' ? 'selected' : ''}>
                <input type="radio" name="role" value="owner" checked={role === 'owner'} onChange={() => setRole('owner')} />
                <Icon name="home" size={22} /><strong>Property owner</strong><span>List rooms and seats</span>
              </label>
            </fieldset>
            <label>Full name<input name="full_name" autoComplete="name" minLength={2} maxLength={100} placeholder="Ayesha Khan" required /></label>
          </>}
          <label>Email<input name="email" type="email" autoComplete="email" placeholder="you@example.com" required /></label>
          {mode === 'register' && (
            <label>
              {role === 'owner' ? 'Phone number' : 'Phone number (optional)'}
              <input name="phone" type="tel" autoComplete="tel" maxLength={30} placeholder="0300 1234567" required={role === 'owner'} />
              <small>{role === 'owner' ? 'Students see this only after you approve their booking.' : 'Owners see this when you request a seat.'}</small>
            </label>
          )}
          <label>Password<input name="password" type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} minLength={8} maxLength={128} placeholder="At least 8 characters" required /></label>
          {mode === 'login' && <button type="button" className="text-button auth-forgot" onClick={() => goTo('forgot')}>Forgot your password?</button>}
          <button className="button button-primary button-wide button-large" disabled={loading}>{mode === 'login' ? 'Sign in' : 'Create account'}</button>
        </form>
        <button className="back-link auth-back" onClick={() => goTo('browse')}>Browse without signing in</button>
      </div>
    </section>
  )
}
