import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, api } from '../api/client'
import { useApp } from '../app-context'
import { messageOf } from '../format'

/** Asks for an email address and sends a reset link to it. */
export function ForgotPasswordPage() {
  const { session, showError, clearError, goTo } = useApp()
  const [email, setEmail] = useState(session?.user.email ?? '')
  const [sentTo, setSentTo] = useState<string | null>(null)
  const [sending, setSending] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSending(true)
    clearError()
    try {
      await api.forgotPassword(email)
      setSentTo(email)
    } catch (error) {
      showError(messageOf(error, 'Unable to send a reset link.'))
    } finally {
      setSending(false)
    }
  }

  return (
    <section className="auth-section">
      <div className="auth-card">
        {sentTo
          ? <>
            <h1>Check your email</h1>
            <p className="auth-subtitle auth-sent" role="status">If an account uses <strong>{sentTo}</strong>, we’ve sent it a link to choose a new password. The link works for one hour.</p>
            <p className="muted">Nothing there? Look in your spam folder, or wait a minute and try again.</p>
            <button className="button button-secondary button-wide auth-retry" onClick={() => setSentTo(null)}>Try again</button>
          </>
          : <>
            <h1>Reset your password</h1>
            <p className="auth-subtitle">Enter your account’s email and we’ll send you a link to choose a new password.</p>
            <form className="stacked-form" onSubmit={submit}>
              <label>Email<input value={email} onChange={(event) => setEmail(event.target.value)} type="email" autoComplete="email" placeholder="you@example.com" required /></label>
              <button className="button button-primary button-wide button-large" disabled={sending}>{sending ? 'Sending…' : 'Send reset link'}</button>
            </form>
          </>}
        {session
          ? <button className="back-link auth-back" onClick={() => goTo('profile')}>Back to my profile</button>
          : <button className="back-link auth-back" onClick={() => goTo('auth')}>Back to sign in</button>}
      </div>
    </section>
  )
}

/** Opened from the emailed link, which carries its token after "#". */
export function ResetPasswordPage({ onReset }: { onReset: () => void }) {
  const { showError, clearError, goTo } = useApp()
  const token = new URLSearchParams(window.location.hash.slice(1)).get('token')
  // The token that was refused, rather than a flag, so opening a newer link here starts afresh.
  const [refusedToken, setRefusedToken] = useState<string | null>(null)
  const [mismatch, setMismatch] = useState(false)
  const [saving, setSaving] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token) return
    const data = new FormData(event.currentTarget)
    const password = String(data.get('new_password'))
    clearError()
    if (password !== String(data.get('repeat_password'))) {
      setMismatch(true)
      return
    }
    setSaving(true)
    try {
      await api.resetPassword(token, password)
      onReset()
    } catch (error) {
      if (error instanceof ApiError && error.status === 400) setRefusedToken(token)
      else showError(messageOf(error, 'Unable to save your new password.'))
    } finally {
      setSaving(false)
    }
  }

  if (!token || token === refusedToken) {
    return (
      <section className="auth-section">
        <div className="auth-card">
          <h1>This link doesn’t work</h1>
          <p className="auth-subtitle" role="alert">{token ? 'It has expired or was already used.' : 'Part of it is missing. Try opening it from the email again.'} You can ask for a new one.</p>
          <button className="button button-primary button-wide button-large" onClick={() => goTo('forgot')}>Get a new link</button>
        </div>
      </section>
    )
  }

  return (
    <section className="auth-section">
      <div className="auth-card">
        <h1>Choose a new password</h1>
        <p className="auth-subtitle">You’ll be signed out on every device, then sign in with the new password.</p>
        <form className="stacked-form" onSubmit={submit} onChange={() => setMismatch(false)}>
          <label>New password<input name="new_password" type="password" autoComplete="new-password" minLength={8} maxLength={128} placeholder="At least 8 characters" required /></label>
          <label>
            Repeat new password
            <input name="repeat_password" type="password" autoComplete="new-password" maxLength={128} required aria-invalid={mismatch} aria-describedby={mismatch ? 'password-mismatch' : undefined} />
            {mismatch && <span id="password-mismatch" className="profile-field-error" role="alert">The new passwords don’t match.</span>}
          </label>
          <button className="button button-primary button-wide button-large" disabled={saving}>{saving ? 'Saving…' : 'Save new password'}</button>
        </form>
      </div>
    </section>
  )
}
