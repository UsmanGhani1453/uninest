import { useCallback, useEffect, useRef, useState } from 'react'

export type Page = 'browse' | 'detail' | 'auth' | 'owner' | 'student' | 'admin' | 'saved' | 'messages' | 'profile' | 'forgot' | 'reset' | 'confirm'
export type Route = { page: Page; listingId?: string }
type Role = 'student' | 'owner' | 'admin'

const pagePaths: Record<Exclude<Page, 'detail'>, string> = {
  browse: '/',
  auth: '/sign-in',
  student: '/bookings',
  saved: '/saved',
  messages: '/messages',  // also linked from emails
  owner: '/owner',
  admin: '/admin',
  profile: '/profile',
  forgot: '/forgot-password',
  // Emails link to these two, so the backend knows their paths too.
  reset: '/reset-password',
  confirm: '/confirm-email',
}

export function parseRoute(pathname: string): Route {
  const path = pathname.replace(/\/+$/, '') || '/'
  const detail = /^\/listings\/([^/]+)$/.exec(path)
  if (detail) {
    try {
      return { page: 'detail', listingId: decodeURIComponent(detail[1]) }
    } catch {
      return { page: 'browse' }
    }
  }
  const match = Object.entries(pagePaths).find(([, pagePath]) => pagePath === path)
  return { page: (match?.[0] as Page | undefined) ?? 'browse' }
}

export function routePath(route: Route) {
  return route.page === 'detail'
    ? `/listings/${encodeURIComponent(route.listingId ?? '')}`
    : pagePaths[route.page]
}

export function homePage(role: Role): Exclude<Page, 'detail'> {
  return role === 'owner' ? 'owner' : role === 'admin' ? 'admin' : 'browse'
}

/** Sends signed-out visitors to sign-in and other roles away from dashboards that aren't theirs. */
export function guardRoute(route: Route, role: Role | null): Route {
  if (route.page === 'auth' && role) return { page: homePage(role) }
  if (route.page === 'profile' && !role) return { page: 'auth' }
  if (route.page === 'saved') return role === 'student' ? route : { page: role ? 'browse' : 'auth' }
  if (route.page === 'messages') return role === 'admin' ? { page: 'browse' } : role ? route : { page: 'auth' }
  if (route.page === 'owner' || route.page === 'student' || route.page === 'admin') {
    if (!role) return { page: 'auth' }
    if (role !== route.page) return { page: 'browse' }
  }
  return route
}

/**
 * Keeps the current page in the address bar, so refresh, Back/Forward and shared links work.
 * `resolve` adjusts a route read from the address bar (on load and on Back/Forward), for example to
 * redirect; `onBrowserNavigation` runs when the user moves with the browser's own Back/Forward buttons.
 */
export function useRoute(options: {
  resolve: (route: Route) => Route
  onBrowserNavigation: () => void
}) {
  const [route, setRoute] = useState<Route>(() => options.resolve(parseRoute(window.location.pathname)))
  const optionsRef = useRef(options)

  useEffect(() => {
    optionsRef.current = options
  })

  // Show the address of the page actually displayed: fixes unknown paths, trailing slashes and redirects.
  useEffect(() => {
    const path = routePath(route)
    if (path !== window.location.pathname) window.history.replaceState(null, '', path)
  }, [route])

  useEffect(() => {
    const onPopState = () => {
      optionsRef.current.onBrowserNavigation()
      setRoute(optionsRef.current.resolve(parseRoute(window.location.pathname)))
    }
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  const navigate = useCallback((next: Route, navigation: { replace?: boolean } = {}) => {
    const path = routePath(next)
    if (path !== window.location.pathname) {
      if (navigation.replace) window.history.replaceState(null, '', path)
      else window.history.pushState(null, '', path)
      if (!navigation.replace) window.scrollTo({ top: 0 })
    }
    setRoute(next)
  }, [])

  return [route, navigate] as const
}
