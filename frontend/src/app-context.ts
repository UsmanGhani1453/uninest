import { createContext, useContext } from 'react'
import type { Listing, User } from './api/client'
import type { Page } from './routes'

export type Session = { token: string; user: User }

/** Who to write to: about a listing (students), or about a booking (either side). */
export type MessageTarget = {
  listingId: string
  listingTitle: string
  studentId: string
  bookingId?: string
  /** What to call the other person before they've answered. */
  name: string
}

/** App-wide state and actions that pages share: session, the loading bar, messages and navigation. */
export type AppActions = {
  session: Session | null
  loading: boolean
  setLoading: (loading: boolean) => void
  showError: (message: string) => void
  showNotice: (message: string) => void
  clearError: () => void
  /** Opens the sign-up form with "Property owner" already picked. */
  listProperty: () => void
  goTo: (page: Exclude<Page, 'detail'>) => void
  openListing: (listing: Listing) => void
  openMessages: (target: MessageTarget) => void
  /** Conversations with unread messages. */
  unreadMessages: number
  setUnreadMessages: (count: number) => void
  /** The student's saved places; null until loaded, or when not signed in as a student. */
  savedIds: ReadonlySet<string> | null
  toggleSaved: (listing: Listing) => void
}

export const AppContext = createContext<AppActions | null>(null)

export function useApp(): AppActions {
  const value = useContext(AppContext)
  if (!value) throw new Error('useApp must be used inside AppContext')
  return value
}
