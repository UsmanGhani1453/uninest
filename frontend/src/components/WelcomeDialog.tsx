import { useEffect, useRef } from 'react'
import type { User } from '../api/client'
import { Icon } from './Icon'

const roleMessages: Record<User['role'], string> = {
  student: 'Find your next place and keep track of your booking requests from your student space.',
  owner: 'Manage your properties and respond to student booking requests from your owner dashboard.',
  admin: 'Review listings and manage bookings from your admin workspace.',
}

/** Shown once after signing in or creating an account; `onClose` clears `user`. */
export function WelcomeDialog({ user, onClose }: { user: User | null; onClose: () => void }) {
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (user && !dialog.open) dialog.showModal()
    else if (!user && dialog.open) dialog.close()
  }, [user])

  return (
    <dialog
      ref={dialogRef}
      className="welcome-dialog"
      aria-labelledby="welcome-title"
      onCancel={(event) => {
        event.preventDefault()
        dialogRef.current?.close()
      }}
      onClose={onClose}
    >
      {user && <>
        <div className="welcome-icon" aria-hidden="true"><Icon name="home" size={26} /></div>
        <h2 id="welcome-title">Welcome, {user.full_name.split(' ')[0]}</h2>
        <p>{roleMessages[user.role]}</p>
        <button className="button button-primary button-wide" autoFocus onClick={() => dialogRef.current?.close()}>
          Continue
        </button>
      </>}
    </dialog>
  )
}
