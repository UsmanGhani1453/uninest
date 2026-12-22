import { useCallback, useEffect, useState } from 'react'
import { api } from './api/client'
import type { Listing } from './api/client'
import type { Session } from './app-context'
import { messageOf } from './format'

/** The ids of the student's saved places (null until loaded, or when not signed in as a student). */
export function useSavedPlaces(session: Session | null, showError: (message: string) => void) {
  const [saved, setSaved] = useState<{ userId: string; ids: ReadonlySet<string> } | null>(null)
  const studentId = session?.user.role === 'student' ? session.user.id : null
  const token = session?.token

  useEffect(() => {
    if (!studentId || !token) return
    let active = true
    api.savedPlaces(token)
      .then((result) => { if (active) setSaved({ userId: studentId, ids: new Set(result.listings.map((listing) => listing.id)) }) })
      // Saving still works, so the hearts just start empty.
      .catch(() => { if (active) setSaved((current) => (current?.userId === studentId ? current : { userId: studentId, ids: new Set() })) })
    return () => {
      active = false
    }
  }, [studentId, token])

  // Never one account's saved places for another.
  const savedIds = saved && saved.userId === studentId ? saved.ids : null

  const setSavedPlace = useCallback(async (listing: Listing, save: boolean) => {
    if (!token) return
    const change = (add: boolean) => setSaved((current) => {
      if (current?.userId !== studentId) return current
      const ids = new Set(current.ids)
      if (add) ids.add(listing.id)
      else ids.delete(listing.id)
      return { ...current, ids }
    })
    // Shown at once, and put back if the server refuses.
    change(save)
    try {
      await (save ? api.savePlace(token, listing.id) : api.removeSavedPlace(token, listing.id))
    } catch (error) {
      change(!save)
      showError(messageOf(error, 'Unable to update your saved places.'))
    }
  }, [studentId, token, showError])

  return [savedIds, setSavedPlace] as const
}
