import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { User } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { messageOf } from '../format'

/** Shown on every page until a student or owner opens the link we emailed them. */
export function ConfirmEmailNotice({ session: { token, user }, onUserChange }: { session: Session; onUserChange: (user: User) => void }) {
  const { showError, showNotice, clearError } = useApp()
  const [checked, setChecked] = useState(false)
  const [sending, setSending] = useState(false)

  // The link often opens in another tab or on a phone, so check again when they come back here.
  useEffect(() => {
    let active = true
    const check = () => {
      api.me(token)
        .then((latest) => {
          if (!active) return
          setChecked(true)
          if (latest.is_verified) onUserChange(latest)
        })
        .catch(() => {}) // nothing to show: the page itself reports connection problems
    }
    check()
    window.addEventListener('focus', check)
    return () => {
      active = false
      window.removeEventListener('focus', check)
    }
  }, [token, onUserChange])

  async function sendAgain() {
    setSending(true)
    clearError()
    showNotice('')
    try {
      await api.resendConfirmation(token)
      showNotice(`We’ve sent a new link to ${user.email}.`)
    } catch (error) {
      showError(messageOf(error, 'Unable to send a new link.'))
    } finally {
      setSending(false)
    }
  }

  if (!checked) return null
  return (
    <aside className="confirm-notice" aria-label="Confirm your email address">
      <p><strong>Confirm your email address</strong> to {user.role === 'owner' ? 'add listings' : 'request a place'}. Open the link we sent to {user.email}. If you can’t find it, look in your spam folder.</p>
      <button className="button button-secondary button-small" disabled={sending} onClick={() => void sendAgain()}>{sending ? 'Sending…' : 'Send a new link'}</button>
    </aside>
  )
}
