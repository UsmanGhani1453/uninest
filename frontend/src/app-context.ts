import { createContext, useContext } from 'react'
import type { Listing, User } from './api/client'
import type { Page } from './routes'

export type Session = { token: string; user: User }

/** App-wide state and actions that pages share: session, the loading bar, messages and navigation. */
export type AppActions = {
  session: Session | null
  loading: boolean
  setLoading: (loading: boolean) => void
  showError: (message: string) => void
  showNotice: (message: string) => void
  clearError: () => void
  goTo: (page: Exclude<Page, 'detail'>) => void
  openListing: (listing: Listing) => void
}

export const AppContext = createContext<AppActions | null>(null)

export function useApp(): AppActions {
  const value = useContext(AppContext)
  if (!value) throw new Error('useApp must be used inside AppContext')
  return value
}
