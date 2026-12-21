import { useEffect, useState } from 'react'
import type { Dispatch, SetStateAction } from 'react'
import { api } from '../api/client'
import type { Booking, Listing } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { useBookingStatusUpdater } from '../booking-actions'
import { BookingCard } from '../components/BookingCard'
import { ListingEditor } from '../components/ListingEditor'
import { messageOf, money } from '../format'
import { listingToForm } from '../listing-form'
import type { ListingDraft } from '../listing-form'
import { useReload } from '../use-reload'

type OwnerDashboardProps = {
  session: Session
  draft: ListingDraft
  onDraftChange: Dispatch<SetStateAction<ListingDraft>>
}

export function OwnerDashboard({ session, draft, onDraftChange }: OwnerDashboardProps) {
  const { setLoading, showError, showNotice, clearError } = useApp()
  const [listings, setListings] = useState<Listing[]>([])
  const [bookings, setBookings] = useState<Booking[]>([])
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

  return (
    <section className="dashboard-section content-section">
      <div className="dashboard-header">
        <div><span className="eyebrow">OWNER SPACE</span><h1>Your listings & requests</h1><p>Manage your property details and respond to student requests.</p></div>
        <span className="dashboard-avatar">{session.user.full_name.slice(0, 1).toUpperCase()}</span>
      </div>
      <div className="dashboard-columns">
        <ListingEditor token={session.token} draft={draft} onDraftChange={onDraftChange} onSaved={reload} />
        <div className="dashboard-side">
          <section className="panel">
            <div className="panel-heading"><div><span className="eyebrow">YOUR PROPERTIES</span><h2>My listings <span className="count-badge">{listings.length}</span></h2></div></div>
            {listings.length === 0
              ? <p className="muted empty-inline">Your listings will show here after you submit them.</p>
              : <div className="manage-list">{listings.map((listing) => (
                <article className="manage-item" key={listing.id}>
                  <div className="manage-item-main">
                    <strong>{listing.title}</strong>
                    <span>{listing.area} · {money(listing.rent_per_month)}/seat/mo · {listing.capacity} seats</span>
                    <span className={`status-pill ${listing.is_verified ? 'status-approved' : listing.is_rejected ? 'status-rejected' : 'status-pending'}`}>{listing.is_verified ? 'Verified' : listing.is_rejected ? 'Changes requested' : 'Under review'}</span>
                    {listing.verification_note && <small className="review-note">Admin note: {listing.verification_note}</small>}
                  </div>
                  <div className="manage-actions">
                    <button className="text-button" onClick={() => startEditing(listing)}>Edit</button>
                    <button className="text-button" onClick={() => void toggleAvailability(listing)}>{listing.is_available ? 'Mark unavailable' : 'Mark available'}</button>
                  </div>
                </article>
              ))}</div>}
          </section>
          <section className="panel">
            <div className="panel-heading"><div><span className="eyebrow">STUDENT INTEREST</span><h2>Booking requests <span className="count-badge">{bookings.length}</span></h2></div></div>
            {bookings.length === 0
              ? <p className="muted empty-inline">Student booking requests will appear here.</p>
              : <div className="manage-list">{bookings.map((booking) => <BookingCard key={booking.id} booking={booking} onChange={(status) => void updateBookingStatus(booking, status)} ownerView />)}</div>}
          </section>
        </div>
      </div>
    </section>
  )
}
