import { useApp } from '../app-context'
import type { Page } from '../routes'
import { NotificationsMenu } from './NotificationsMenu'

function navClass(active: boolean) {
  return active ? 'nav-link active' : 'nav-link'
}

export function Header({ page, onSignOut }: { page: Page; onSignOut: () => void }) {
  const { session, goTo } = useApp()
  const role = session?.user.role

  return (
    <header className="topbar">
      <button className="brand" type="button" onClick={() => goTo('browse')}>
        <span className="brand-mark">U</span>
        <span>UniNest<span className="brand-dot">.</span></span>
      </button>
      <nav aria-label="Main navigation">
        <button className={navClass(page === 'browse' || page === 'detail')} onClick={() => goTo('browse')}>Find a place</button>
        {role === 'student' && <button className={navClass(page === 'student')} onClick={() => goTo('student')}>My bookings</button>}
        {role === 'owner' && <button className={navClass(page === 'owner')} onClick={() => goTo('owner')}>Owner dashboard</button>}
        {role === 'admin' && <button className={navClass(page === 'admin')} onClick={() => goTo('admin')}>Review listings</button>}
      </nav>
      <div className="account-actions">
        {session
          ? <>
            <span className="user-greeting">Hi, {session.user.full_name.split(' ')[0]}</span>
            {/* Keyed by user so a different account never sees the previous one's notifications. */}
            <NotificationsMenu key={session.user.id} session={session} />
            <button className="button button-outline button-small" onClick={onSignOut}>Sign out</button>
          </>
          : <button className="button button-outline button-small" onClick={() => goTo('auth')}>Sign in</button>}
      </div>
    </header>
  )
}
