import { useEffect, useState } from 'react'
import type { Dispatch, SetStateAction } from 'react'
import { api } from '../api/client'
import type { Booking, Listing } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { useBookingStatusUpdater } from '../booking-actions'
import { BookingCard } from '../components/BookingCard'
import { ListingEditor } from '../components/ListingEditor'
import { RatingBadge } from '../components/Reviews'
import { messageOf, money, plural } from '../format'
import { emptyListingDraft, listingToForm } from '../listing-form'
import type { ListingDraft } from '../listing-form'
import { useReload } from '../use-reload'

type OwnerDashboardProps = {
  session: Session
  draft: ListingDraft
  onDraftChange: Dispatch<SetStateAction<ListingDraft>>
}

export function OwnerDashboard({ session, draft, onDraftChange }: OwnerDashboardProps) {
  const { setLoading, showError, showNotice, clearError, openListing } = useApp()
  const [listings, setListings] = useState<Listing[]>([])
  const [bookings, setBookings] = useState<Booking[]>([])
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [reloadKey, reload] = useReload()
  const updateBookingStatus = useBookingStatusUpdater(session.token, reload)

  useEffect(() => {
    let active = true
    const load = async () => {
      setLoading(true)
      try {
        const [ownListings, ownerBookings] = await Promise.all([
          api.myListings(session.token),
          api.ownerBookings(session.token),
        ])
        if (active) {
          setListings(ownListings)
          setBookings(ownerBookings)
        }
      } catch (error) {
        if (active) showError(messageOf(error, 'Unable to load this page.'))
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => {
      active = false
    }
  }, [session.token, reloadKey, setLoading, showError])

  function startEditing(listing: Listing) {
    onDraftChange({ form: listingToForm(listing), newImages: [], editing: listing })
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  async function toggleAvailability(listing: Listing) {
    clearError()
    try {
      await api.updateListing(session.token, listing.id, { is_available: !listing.is_available })
      showNotice(listing.is_available ? 'Listing marked unavailable.' : 'Listing marked available.')
      reload()
    } catch (error) {
      showError(messageOf(error, 'Unable to update availability.'))
    }
  }

  async function deleteListing(listing: Listing) {
    const contents = listing.review_count ? `page, photos and ${plural(listing.review_count, 'review')}` : 'page and photos'
    if (!window.confirm(`Delete “${listing.title}”? Its ${contents} will be removed for good. To hide it for now, choose “Mark unavailable” instead.`)) return
    clearError()
    setDeletingId(listing.id)
    try {
      await api.deleteListing(session.token, listing.id)
      // Don't leave the form editing a listing that no longer exists.
      onDraftChange((current) => (current.editing?.id === listing.id ? emptyListingDraft : current))
      showNotice('Listing deleted.')
      reload()
    } catch (error) {
      showError(messageOf(error, 'Unable to delete this listing.'))
    } finally {
      setDeletingId(null)
    }
  }

  return (
    <section className="dashboard-section content-section">
      <div className="dashboard-header">
        <div><h1>Owner dashboard</h1><p>Manage your listings and respond to student requests.</p></div>
      </div>
      <div className="dashboard-columns">
        <ListingEditor token={session.token} draft={draft} onDraftChange={onDraftChange} onSaved={reload} />
        <div className="dashboard-side">
          <section className="panel">
            <div className="panel-heading"><h2>My listings <span className="count-badge">{listings.length}</span></h2></div>
            {listings.length === 0
              ? <p className="muted empty-inline">Your listings will show here after you submit them.</p>
              : <div className="manage-list">{listings.map((listing) => (
                <article className="manage-item" key={listing.id}>
                  <div className="manage-item-main">
                    <strong>{listing.title}</strong>
                    <span className="manage-item-meta">{listing.area} · {money(listing.rent_per_month)}/seat/mo · {listing.capacity} seats{listing.is_available ? '' : ' · Unavailable'}</span>
                    {(listing.review_count ?? 0) > 0 && <RatingBadge listing={listing} long />}
                    <span className={`status-pill ${listing.is_verified ? 'status-approved' : listing.is_rejected ? 'status-rejected' : 'status-pending'}`}>{listing.is_verified ? 'Verified' : listing.is_rejected ? 'Changes requested' : 'Under review'}</span>
                    {listing.verification_note && <small className="review-note">Admin note: {listing.verification_note}</small>}
                  </div>
                  <div className="manage-actions">
                    <button className="text-button" onClick={() => openListing(listing)}>{listing.is_verified && listing.is_available ? 'View' : 'Preview'}</button>
                    <button className="text-button" onClick={() => startEditing(listing)}>Edit</button>
                    <button className="text-button" onClick={() => void toggleAvailability(listing)}>{listing.is_available ? 'Mark unavailable' : 'Mark available'}</button>
                    <button className="text-button danger-text" disabled={deletingId === listing.id} onClick={() => void deleteListing(listing)}>{deletingId === listing.id ? 'Deleting…' : 'Delete'}</button>
                  </div>
                </article>
              ))}</div>}
          </section>
          <section className="panel">
            <div className="panel-heading"><h2>Booking requests <span className="count-badge">{bookings.length}</span></h2></div>
            {bookings.length === 0
              ? <p className="muted empty-inline">Student booking requests will appear here.</p>
              : <div className="manage-list">{bookings.map((booking) => <BookingCard key={booking.id} booking={booking} onChange={(status) => void updateBookingStatus(booking, status)} onReload={reload} ownerView />)}</div>}
          </section>
        </div>
      </div>
    </section>
  )
}
