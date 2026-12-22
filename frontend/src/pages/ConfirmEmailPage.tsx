import { useEffect, useState } from 'react'
import { ApiError, api } from '../api/client'
import type { User } from '../api/client'
import { useApp } from '../app-context'
import { homePage } from '../routes'

type Result = 'checking' | 'confirmed' | 'refused' | 'failed'

/** Opened from the emailed link, which carries its token after "#". */
export function ConfirmEmailPage({ onUserChange }: { onUserChange: (user: User) => void }) {
  const { session, goTo } = useApp()
  const token = new URLSearchParams(window.location.hash.slice(1)).get('token')
  const [result, setResult] = useState<Result>(token ? 'checking' : 'refused')
  const [attempt, setAttempt] = useState(0)
  const sessionToken = session?.token

  useEffect(() => {
    if (!token) return
    let active = true
    api.confirmEmail(token)
      .then(() => { if (active) setResult('confirmed') })
      .catch((error) => { if (active) setResult(error instanceof ApiError && error.status === 400 ? 'refused' : 'failed') })
    return () => {
      active = false
    }
  }, [token, attempt])

  // Whoever is signed in here may be the person who just confirmed.
  useEffect(() => {
    if (result !== 'confirmed' || !sessionToken) return
    api.me(sessionToken).then(onUserChange).catch(() => {})
  }, [result, sessionToken, onUserChange])

  const next = session
    ? <button className="button button-primary button-wide button-large" onClick={() => goTo(homePage(session.user.role))}>Continue</button>
    : <button className="button button-primary button-wide button-large" onClick={() => goTo('auth')}>Sign in</button>

  return (
    <section className="auth-section">
      <div className="auth-card">
        {result === 'checking' && <><h1>Confirming your email…</h1><p className="auth-subtitle" role="status">This usually takes a moment.</p></>}
        {result === 'confirmed' && <><h1>Your email is confirmed</h1><p className="auth-subtitle" role="status">You can now use everything on UniNest.</p>{next}</>}
        {result === 'refused' && <>
          <h1>This link doesn’t work</h1>
          <p className="auth-subtitle" role="alert">{token ? 'It has expired.' : 'Part of it is missing. Try opening it from the email again.'} {session ? 'You can send yourself a new link from the message at the top of each page.' : 'Sign in to send yourself a new one.'}</p>
          {next}
        </>}
        {result === 'failed' && <>
          <h1>We couldn’t confirm your email</h1>
          <p className="auth-subtitle" role="alert">Check your internet connection, then try again.</p>
          <button className="button button-primary button-wide button-large" onClick={() => { setResult('checking'); setAttempt((count) => count + 1) }}>Try again</button>
        </>}
      </div>
    </section>
  )
}
