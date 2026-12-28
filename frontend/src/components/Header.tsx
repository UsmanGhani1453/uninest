import { useEffect, useState } from 'react'
import { useApp } from '../app-context'
import { SHOW_HEADER } from '../motion'
import type { Page } from '../routes'
import { Avatar } from './Avatar'
import { Brand } from './Brand'
import { NotificationsMenu } from './NotificationsMenu'

function navClass(active: boolean) {
  return active ? 'nav-link active' : 'nav-link'
}

/** True while scrolling down the page, so the header can make room. */
function useTucked() {
  const [tucked, setTucked] = useState(false)
  useEffect(() => {
    let last = window.scrollY
    const onScroll = () => {
      const now = window.scrollY
      // Tiny movements don't count, so the header doesn't flicker.
      if (now > 160 && Math.abs(now - last) < 6) return
      setTucked(now > 160 && now > last)
      last = now
    }
    const show = () => setTucked(false)
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener(SHOW_HEADER, show)
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener(SHOW_HEADER, show)
    }
  }, [])
  return tucked
}

export function Header({ page, onSignOut }: { page: Page; onSignOut: () => void }) {
  const { session, goTo, listProperty, unreadMessages } = useApp()
  const role = session?.user.role
  const tucked = useTucked()

  return (
    <header className={`topbar${tucked ? ' tucked' : ''}${session ? '' : ' signed-out'}`}>
      <div className="topbar-inner">
        <Brand onClick={() => goTo('browse')} />
        <nav aria-label="Main navigation">
          <button className={navClass(page === 'browse' || page === 'detail')} onClick={() => goTo('browse')}>Find a place</button>
          {!session && <button className="nav-link" onClick={listProperty}>List your property</button>}
          {role === 'student' && <button data-saved className={navClass(page === 'saved')} onClick={() => goTo('saved')}>Saved</button>}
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
            : <button className={navClass(page === 'auth')} onClick={() => goTo('auth')}>Sign in</button>}
        </div>
      </div>
    </header>
  )
}
