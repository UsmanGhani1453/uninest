import { useApp } from '../app-context'
import type { Page } from '../routes'
import { Brand } from './Brand'
import { NotificationsMenu } from './NotificationsMenu'

function navClass(active: boolean) {
  return active ? 'nav-link active' : 'nav-link'
}

export function Header({ page, onSignOut }: { page: Page; onSignOut: () => void }) {
  const { session, goTo } = useApp()
  const role = session?.user.role

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Brand onClick={() => goTo('browse')} />
        <nav aria-label="Main navigation">
          <button className={navClass(page === 'browse' || page === 'detail')} onClick={() => goTo('browse')}>Find a place</button>
          {role === 'student' && <button className={navClass(page === 'student')} onClick={() => goTo('student')}>My bookings</button>}
          {role === 'owner' && <button className={navClass(page === 'owner')} onClick={() => goTo('owner')}>Dashboard</button>}
          {role === 'admin' && <button className={navClass(page === 'admin')} onClick={() => goTo('admin')}>Review listings</button>}
        </nav>
        <div className="account-actions">
          {session
            ? <>
              {/* Keyed by user so a different account never sees the previous one's notifications. */}
              <NotificationsMenu key={session.user.id} session={session} />
              <span className="user-greeting" title={session.user.email}>
                <span className="avatar" aria-hidden="true">{session.user.full_name.slice(0, 1).toUpperCase()}</span>
                <span className="user-name">{session.user.full_name.split(' ')[0]}</span>
              </span>
              <button className="button button-ghost button-small" onClick={onSignOut}>Sign out</button>
            </>
            : <button className="button button-primary button-small" onClick={() => goTo('auth')}>Sign in</button>}
        </div>
      </div>
    </header>
  )
}
