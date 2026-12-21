import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { messageOf } from '../format'

export function AuthPage({ onSignedIn }: { onSignedIn: (session: Session) => void }) {
  const { loading, setLoading, showError, clearError, goTo } = useApp()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [role, setRole] = useState<'student' | 'owner'>('student')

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
      <div className="auth-illustration"><span className="eyebrow">WELCOME TO UNINEST</span><h1>A place to<br /><em>belong.</em></h1><p>Find a verified home near your campus and settle into student life.</p><div className="auth-illustration-mark">U</div></div>
      <div className="auth-card">
        <div className="auth-tabs">
          <button className={mode === 'login' ? 'selected' : ''} onClick={() => setMode('login')}>Sign in</button>
          <button className={mode === 'register' ? 'selected' : ''} onClick={() => setMode('register')}>Create account</button>
        </div>
        <h2>{mode === 'login' ? 'Welcome back' : 'Join the UniNest community'}</h2>
        <p className="muted">{mode === 'login' ? 'Enter your details to continue.' : 'Create an account to find or list a place.'}</p>
        <form className="stacked-form" onSubmit={submit}>
          {mode === 'register' && <>
            <label>Your name<input name="full_name" autoComplete="name" minLength={2} maxLength={100} placeholder="e.g. Ayesha Khan" required /></label>
            <label className="role-choice">I am joining as<select value={role} onChange={(event) => setRole(event.target.value as 'student' | 'owner')}><option value="student">A student</option><option value="owner">A property owner</option></select></label>
          </>}
          <label>Email address<input name="email" type="email" autoComplete="email" placeholder="you@example.com" required /></label>
          <label>Password<input name="password" type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} minLength={8} maxLength={128} placeholder="At least 8 characters" required /></label>
          <button className="button button-primary button-wide" disabled={loading}>{mode === 'login' ? 'Sign in' : 'Create account'} <span>→</span></button>
        </form>
        <button className="back-link auth-back" onClick={() => goTo('browse')}>← Browse without signing in</button>
      </div>
    </section>
  )
}
