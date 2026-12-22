import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { SavedPlaces } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { Icon } from '../components/Icon'
import { ListingCard } from '../components/ListingCard'
import { messageOf, plural } from '../format'

export function SavedPage({ session }: { session: Session }) {
  const { setLoading, showError, goTo } = useApp()
  const [places, setPlaces] = useState<SavedPlaces | null>(null)

  useEffect(() => {
    let active = true
    const load = async () => {
      setLoading(true)
      try {
        const result = await api.savedPlaces(session.token)
        if (active) setPlaces(result)
      } catch (error) {
        if (active) showError(messageOf(error, 'Unable to load your saved places.'))
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => {
      active = false
    }
  }, [session.token, setLoading, showError])

  // A place stays on screen after its heart is cleared, so a slip can be undone.
  return (
    <section className="content-section dashboard-section">
      <div className="dashboard-header">
        <div><h1>Saved places</h1><p>Compare the places you’re thinking about.</p></div>
        <button className="button button-secondary" onClick={() => goTo('browse')}>Find more places</button>
      </div>
      {places && places.unavailable_count > 0 && (
        <p className="map-note">{plural(places.unavailable_count, 'saved place')} {places.unavailable_count === 1 ? 'isn’t' : 'aren’t'} taking requests right now. {places.unavailable_count === 1 ? 'It' : 'They'} will show here again if that changes.</p>
      )}
      {places && (places.listings.length === 0
        ? <div className="empty-state panel-empty"><div className="empty-icon"><Icon name="heart" size={24} /></div><h3>No saved places to show</h3><p>Tap the heart on a place to keep it here.</p><button className="button button-primary" onClick={() => goTo('browse')}>Find a place</button></div>
        : <div className="listing-grid">{places.listings.map((listing) => <ListingCard key={listing.id} listing={listing} showDeposit />)}</div>)}
    </section>
  )
}
