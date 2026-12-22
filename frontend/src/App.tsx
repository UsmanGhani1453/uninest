import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { setSlowServerHandler, setUnauthorizedHandler } from './api/client'
import type { Listing, User } from './api/client'
import { AppContext } from './app-context'
import type { AppActions, Session } from './app-context'
import { Brand } from './components/Brand'
import { ConfirmEmailNotice } from './components/ConfirmEmailNotice'
import { Header } from './components/Header'
import { WelcomeDialog } from './components/WelcomeDialog'
import { emptyListingDraft } from './listing-form'
import { AdminPage } from './pages/AdminPage'
import { AuthPage } from './pages/AuthPage'
import { BrowsePage } from './pages/BrowsePage'
import { ConfirmEmailPage } from './pages/ConfirmEmailPage'
import { ListingDetailPage } from './pages/ListingDetailPage'
import { OwnerDashboard } from './pages/OwnerDashboard'
import { ForgotPasswordPage, ResetPasswordPage } from './pages/PasswordResetPages'
import { ProfilePage } from './pages/ProfilePage'
import { StudentBookingsPage } from './pages/StudentBookingsPage'
import { guardRoute, homePage, parseRoute, useRoute } from './routes'
import type { Page } from './routes'
import { emptySearch } from './search'
import './App.css'

const SESSION_KEY = 'uninest.session'

function readSession(): Session | null {
  const value = localStorage.getItem(SESSION_KEY)
  if (!value) return null
  try {
    return JSON.parse(value) as Session
  } catch {
    localStorage.removeItem(SESSION_KEY)
    return null
  }
}

function App() {
  const [session, setSession] = useState<Session | null>(readSession)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [slowServer, setSlowServer] = useState(false)
  const [welcomeUser, setWelcomeUser] = useState<User | null>(null)
  // The listing clicked in search results, so its page can show it without fetching again.
  const [selectedListing, setSelectedListing] = useState<Listing | null>(null)
  // Kept here rather than in the pages, so they survive navigating away and back.
  const [search, setSearch] = useState(emptySearch)
  const [appliedSearch, setAppliedSearch] = useState(emptySearch)
  const [listingDraft, setListingDraft] = useState(emptyListingDraft)

  // The page the site was opened on, for example from a link in an email, so signing in can lead there.
  const [openedPage, setOpenedPage] = useState<Page | null>(() => parseRoute(window.location.pathname).page)

  const sessionRef = useRef(session)
  useEffect(() => {
    sessionRef.current = session
  }, [session])
  const [route, navigate] = useRoute({
    // Pages opened from the address bar or Back/Forward still need the right role.
    resolve: (next) => guardRoute(next, sessionRef.current?.user.role ?? null),
    // Back/Forward change the page without going through goTo, so clear stale messages here too.
    onBrowserNavigation: () => {
      setError('')
      setNotice('')
    },
  })
  const page = route.page

  const goTo = useCallback((nextPage: Exclude<Page, 'detail'>) => {
    setError('')
    setNotice('')
    setSelectedListing(null)
    setOpenedPage(null)
    navigate({ page: nextPage })
  }, [navigate])

  const openListing = useCallback((listing: Listing) => {
    setError('')
    setNotice('')
    setSelectedListing(listing)
    setOpenedPage(null)
    navigate({ page: 'detail', listingId: listing.id })
  }, [navigate])

  const clearError = useCallback(() => setError(''), [])

  const signIn = useCallback((nextSession: Session) => {
    localStorage.setItem(SESSION_KEY, JSON.stringify(nextSession))
    setSession(nextSession)
    const role = nextSession.user.role
    // Only pages that needed signing in, and only if this account may see them.
    const wanted = openedPage === 'student' || openedPage === 'owner' || openedPage === 'admin' || openedPage === 'profile' ? openedPage : null
    goTo(wanted && guardRoute({ page: wanted }, role).page === wanted ? wanted : homePage(role))
    setWelcomeUser(nextSession.user)
  }, [goTo, openedPage])

  /** Saves changed account details, with a new token if the change replaced it. */
  const updateUser = useCallback((user: User, token?: string) => {
    const current = sessionRef.current
    // The answer may arrive after signing out, or for a different account.
    if (current?.user.id !== user.id) return
    const nextSession = { token: token ?? current.token, user }
    localStorage.setItem(SESSION_KEY, JSON.stringify(nextSession))
    setSession(nextSession)
  }, [])

  const signOut = useCallback(() => {
    localStorage.removeItem(SESSION_KEY)
    setSession(null)
    setWelcomeUser(null)
    // An unsaved listing belongs to the account that wrote it.
    setListingDraft(emptyListingDraft)
    goTo('browse')
  }, [goTo])

  const finishPasswordReset = useCallback(() => {
    // The reset ended every sign-in to that account, which may include this one.
    if (sessionRef.current) signOut()
    goTo('auth')
    setNotice('Your new password is saved. Sign in to continue.')
  }, [goTo, signOut])

  useEffect(() => {
    if (!session) return
    // An expired or revoked token ends the session instead of failing every request.
    setUnauthorizedHandler((token) => {
      // An answer to a request sent just before the password change gave us a new token.
      if (token !== sessionRef.current?.token) return
      // The password was changed in another tab, which saved the new token for us to pick up.
      const saved = readSession()
      if (saved && saved.token !== token && saved.user.id === sessionRef.current.user.id) {
        setSession(saved)
        return
      }
      signOut()
      setError('Your session has expired. Please sign in again.')
    })
    return () => setUnauthorizedHandler(null)
  }, [session, signOut])

  useEffect(() => {
    setSlowServerHandler(setSlowServer)
    return () => setSlowServerHandler(null)
  }, [])

  const actions = useMemo<AppActions>(() => ({
    session,
    loading,
    setLoading,
    showError: setError,
    showNotice: setNotice,
    clearError,
    goTo,
    openListing,
  }), [session, loading, clearError, goTo, openListing])

  return (
    <AppContext value={actions}>
      <div className="app-shell">
        <Header page={page} onSignOut={signOut} />
        <main>
          <div className="alerts">
            {error && <div className="alert alert-error" role="alert"><span>{error}</span><button aria-label="Dismiss error" onClick={() => setError('')}>×</button></div>}
            {notice && <div className="alert alert-success" role="status"><span>{notice}</span><button aria-label="Dismiss message" onClick={() => setNotice('')}>×</button></div>}
            {slowServer && <div className="alert alert-info" role="status"><span>This is taking longer than usual. Please wait a moment.</span></div>}
          </div>
          {session && !session.user.is_verified && session.user.role !== 'admin' && page !== 'confirm' && (
            <ConfirmEmailNotice key={session.user.id} session={session} onUserChange={updateUser} />
          )}
          {loading && <div className="loading-bar" aria-label="Loading" />}

          {page === 'browse' && (
            <BrowsePage
              search={search}
              onSearchChange={setSearch}
              appliedSearch={appliedSearch}
              onApplySearch={(next) => setAppliedSearch(next ?? search)}
            />
          )}
          {page === 'detail' && route.listingId && (
            <ListingDetailPage
              key={route.listingId}
              listingId={route.listingId}
              initialListing={selectedListing?.id === route.listingId ? selectedListing : null}
            />
          )}
          {page === 'auth' && <AuthPage onSignedIn={signIn} />}
          {page === 'owner' && session?.user.role === 'owner' && (
            <OwnerDashboard session={session} draft={listingDraft} onDraftChange={setListingDraft} />
          )}
          {page === 'student' && session?.user.role === 'student' && <StudentBookingsPage session={session} />}
          {page === 'forgot' && <ForgotPasswordPage />}
          {page === 'reset' && <ResetPasswordPage onReset={finishPasswordReset} />}
          {page === 'confirm' && <ConfirmEmailPage onUserChange={updateUser} />}
          {page === 'profile' && session && <ProfilePage key={session.user.id} session={session} onUserChange={updateUser} />}
          {page === 'admin' && session?.user.role === 'admin' && <AdminPage session={session} />}
        </main>
        <footer className="site-footer">
          <div className="site-footer-inner">
            <Brand onClick={() => goTo('browse')} />
            <span>Verified student housing in Lahore</span>
            <span>No payments are taken online</span>
          </div>
        </footer>
        <WelcomeDialog user={welcomeUser} onClose={() => setWelcomeUser(null)} />
      </div>
    </AppContext>
  )
}

export default App
