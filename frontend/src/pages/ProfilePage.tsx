import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { api } from '../api/client'
import type { User } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { prepareAvatar } from '../avatar-image'
import { Avatar } from '../components/Avatar'
import { messageOf } from '../format'

type ProfileProps = { session: Session; onUserChange: (user: User, token?: string) => void }

const roleNames: Record<User['role'], string> = { student: 'Student', owner: 'Property owner', admin: 'Admin' }

export function ProfilePage({ session, onUserChange }: ProfileProps) {
  const { token, user } = session
  const { setLoading, showError } = useApp()
  const [ready, setReady] = useState(false)

  // The details saved at sign-in may be out of date, for example after a change on another device.
  useEffect(() => {
    let active = true
    setLoading(true)
    api.me(token)
      .then((latest) => {
        if (!active) return
        onUserChange(latest)
        setReady(true)
      })
      .catch((error) => { if (active) showError(messageOf(error, 'Unable to load your profile.')) })
      .finally(() => { if (active) setLoading(false) })
    return () => {
      active = false
      setLoading(false)
    }
  }, [token, onUserChange, setLoading, showError])

  return (
    <section className="content-section dashboard-section profile-section">
      <div className="dashboard-header">
        <div><h1>My profile</h1><p>{user.email} · {roleNames[user.role]}</p></div>
      </div>
      {ready && (
        <div className="profile-panels">
          <PicturePanel session={session} onUserChange={onUserChange} />
          <DetailsPanel session={session} onUserChange={onUserChange} />
          <PasswordPanel session={session} onUserChange={onUserChange} />
        </div>
      )}
    </section>
  )
}

function PicturePanel({ session: { token, user }, onUserChange }: ProfileProps) {
  const { showError, showNotice, clearError } = useApp()
  const fileInput = useRef<HTMLInputElement>(null)
  const [saving, setSaving] = useState(false)

  async function save(change: () => Promise<User>, done: string) {
    setSaving(true)
    clearError()
    showNotice('')
    try {
      onUserChange(await change())
      showNotice(done)
    } catch (error) {
      showError(messageOf(error, 'Unable to save your picture.'))
    } finally {
      setSaving(false)
    }
  }

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    // Cleared so that choosing the same file again still counts as a change.
    event.target.value = ''
    if (file) void save(async () => api.uploadAvatar(token, await prepareAvatar(file)), 'Profile picture saved.')
  }

  return (
    <div className="panel profile-picture">
      <Avatar name={user.full_name} url={user.avatar_url} size={96} />
      <div>
        <h2>Profile picture</h2>
        <p className="muted">{pictureAudience[user.role]}</p>
        <input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp" aria-label="Choose a profile picture" hidden onChange={choose} />
        <div className="form-actions">
          <button className="button button-secondary button-small" disabled={saving} onClick={() => fileInput.current?.click()}>
            {saving ? 'Saving…' : user.avatar_url ? 'Change picture' : 'Add a picture'}
          </button>
          {user.avatar_url && (
            <button className="button button-ghost button-small" disabled={saving} onClick={() => void save(() => api.removeAvatar(token), 'Profile picture removed.')}>Remove</button>
          )}
        </div>
      </div>
    </div>
  )
}

const pictureAudience: Record<User['role'], string> = {
  student: 'Owners see this with your booking requests.',
  owner: 'Students see this after you approve their booking.',
  admin: 'Only you see this.',
}

function DetailsPanel({ session: { token, user }, onUserChange }: ProfileProps) {
  const { showError, showNotice, clearError } = useApp()
  const [fullName, setFullName] = useState(user.full_name)
  const [phone, setPhone] = useState(user.phone ?? '')
  const [saving, setSaving] = useState(false)
  const isOwner = user.role === 'owner'

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    clearError()
    showNotice('')
    try {
      const saved = await api.updateProfile(token, { full_name: fullName, phone })
      onUserChange(saved)
      setFullName(saved.full_name)
      setPhone(saved.phone ?? '')
      showNotice('Your details are saved.')
    } catch (error) {
      showError(messageOf(error, 'Unable to save your details.'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="panel">
      <div className="panel-heading"><h2>Your details</h2></div>
      <form className="stacked-form" onSubmit={submit}>
        <label>Full name<input value={fullName} onChange={(event) => setFullName(event.target.value)} autoComplete="name" minLength={2} maxLength={100} required /></label>
        <label>
          {isOwner ? 'Phone number' : 'Phone number (optional)'}
          <input value={phone} onChange={(event) => setPhone(event.target.value)} type="tel" autoComplete="tel" maxLength={30} placeholder="0300 1234567" required={isOwner} />
          {user.role !== 'admin' && <small>{isOwner ? 'Students see this only after you approve their booking.' : 'Owners see this when you request a seat.'}</small>}
        </label>
        <div className="form-actions"><button className="button button-primary" disabled={saving}>{saving ? 'Saving…' : 'Save details'}</button></div>
      </form>
    </div>
  )
}

function PasswordPanel({ session: { token, user }, onUserChange }: ProfileProps) {
  const { showError, showNotice, clearError, goTo } = useApp()
  const [mismatch, setMismatch] = useState(false)
  const [saving, setSaving] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const newPassword = String(data.get('new_password'))
    clearError()
    showNotice('')
    if (newPassword !== String(data.get('repeat_password'))) {
      setMismatch(true)
      return
    }
    setSaving(true)
    try {
      const changed = await api.changePassword(token, { current_password: String(data.get('current_password')), new_password: newPassword })
      onUserChange(changed.user, changed.access_token)
      form.reset()
      showNotice('Your password is changed. Other devices are signed out.')
    } catch (error) {
      showError(messageOf(error, 'Unable to change your password.'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="panel">
      <div className="panel-heading"><h2>Change password</h2></div>
      <form className="stacked-form" onSubmit={submit} onChange={() => setMismatch(false)}>
        {/* Tells password managers which account the new password is for. */}
        <input type="email" name="username" autoComplete="username" value={user.email} readOnly hidden />
        <label>Current password<input name="current_password" type="password" autoComplete="current-password" maxLength={128} required /></label>
        <label>New password<input name="new_password" type="password" autoComplete="new-password" minLength={8} maxLength={128} placeholder="At least 8 characters" required /></label>
        <label>
          Repeat new password
          <input name="repeat_password" type="password" autoComplete="new-password" maxLength={128} required aria-invalid={mismatch} aria-describedby={mismatch ? 'password-mismatch' : undefined} />
          {mismatch && <span id="password-mismatch" className="profile-field-error" role="alert">The new passwords don’t match.</span>}
        </label>
        <div className="form-actions"><button className="button button-primary" disabled={saving}>{saving ? 'Saving…' : 'Change password'}</button><button type="button" className="text-button" onClick={() => goTo('forgot')}>Forgot your current password?</button></div>
      </form>
    </div>
  )
}
