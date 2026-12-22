import { useApp } from '../app-context'
import type { Page } from '../routes'
import { Avatar } from './Avatar'
import { Brand } from './Brand'
import { NotificationsMenu } from './NotificationsMenu'

function navClass(active: boolean) {
  return active ? 'nav-link active' : 'nav-link'
}

export function Header({ page, onSignOut }: { page: Page; onSignOut: () => void }) {
  const { session, goTo, unreadMessages } = useApp()
  const role = session?.user.role

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Brand onClick={() => goTo('browse')} />
        <nav aria-label="Main navigation">
          <button className={navClass(page === 'browse' || page === 'detail')} onClick={() => goTo('browse')}>Find a place</button>
          {role === 'student' && <button className={navClass(page === 'saved')} onClick={() => goTo('saved')}>Saved</button>}
          {role === 'student' && <button className={navClass(page === 'student')} onClick={() => goTo('student')}>My bookings</button>}
          {role === 'owner' && <button className={navClass(page === 'owner')} onClick={() => goTo('owner')}>Dashboard</button>}
          {role === 'admin' && <button className={navClass(page === 'admin')} onClick={() => goTo('admin')}>Review listings</button>}
          {(role === 'student' || role === 'owner') && (
            <button className={navClass(page === 'messages')} onClick={() => goTo('messages')}>
              Messages{unreadMessages > 0 && <span className="message-count" aria-label={`, ${unreadMessages} unread`}>{unreadMessages}</span>}
            </button>
          )}
        </nav>
        <div className="account-actions">
          {session
            ? <>
              {/* Keyed by user so a different account never sees the previous one's notifications. */}
              <NotificationsMenu key={session.user.id} session={session} />
              <button className={page === 'profile' ? 'user-greeting active' : 'user-greeting'} title="My profile" aria-label="My profile" onClick={() => goTo('profile')}>
                <Avatar name={session.user.full_name} url={session.user.avatar_url} />
                <span className="user-name">{session.user.full_name.split(' ')[0]}</span>
              </button>
              <button className="button button-ghost button-small" onClick={onSignOut}>Sign out</button>
            </>
            : <button className="button button-primary button-small" onClick={() => goTo('auth')}>Sign in</button>}
        </div>
      </div>
    </header>
  )
}
