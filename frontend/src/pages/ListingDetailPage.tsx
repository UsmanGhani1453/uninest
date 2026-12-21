import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, api } from '../api/client'
import type { Listing } from '../api/client'
import { useApp } from '../app-context'
import { ListingCover } from '../components/ListingCover'
import { localDateString, messageOf, money } from '../format'

/**
 * `initialListing` is the listing clicked in search results. Opened from a URL there is none,
 * so the page fetches it. Render with `key={listingId}` so each listing starts fresh.
 */
export function ListingDetailPage({ listingId, initialListing }: { listingId: string; initialListing: Listing | null }) {
  const { session, loading, setLoading, showError, showNotice, clearError, goTo } = useApp()
  const [listing, setListing] = useState<Listing | null>(initialListing)
  const [missing, setMissing] = useState(false)

  useEffect(() => {
    if (listing) return
    let active = true
    api.listing(listingId)
      .then((result) => { if (active) setListing(result) })
      .catch((error) => {
        if (!active) return
        setMissing(true)
        if (!(error instanceof ApiError && error.status === 404)) {
          showError(messageOf(error, 'Unable to load this listing.'))
        }
      })
    return () => {
      active = false
    }
  }, [listing, listingId, showError])

  async function submitBooking(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!session || !listing) return
    const data = new FormData(event.currentTarget)
    setLoading(true)
    clearError()
    try {
      await api.createBooking(session.token, {
        listing_id: listing.id,
        move_in_date: String(data.get('move_in_date')),
        duration_months: Number(data.get('duration_months')),
        student_message: String(data.get('student_message') ?? ''),
      })
      goTo('student')
      showNotice('Booking request sent to the property owner.')
    } catch (error) {
      showError(messageOf(error, 'Unable to send the booking request.'))
    } finally {
      setLoading(false)
    }
  }

  if (!listing) {
    if (!missing) return <div className="loading-bar" aria-label="Loading" />
    return (
      <section className="content-section detail-section">
        <button className="back-link" onClick={() => goTo('browse')}>← Back to places</button>
        <div className="empty-state"><div className="empty-icon">⌂</div><h3>This place isn’t available</h3><p>It may have been removed or is no longer taking requests.</p></div>
      </section>
    )
  }

  return (
    <section className="content-section detail-section">
      <button className="back-link" onClick={() => goTo('browse')}>← Back to places</button>
      <div className="detail-layout">
        <article className="detail-main">
          <div className="detail-image">
            <ListingCover listing={listing} detail />
            <span className="verified-chip"><span>✓</span> Verified listing</span>
          </div>
          <div className="detail-title-row">
            <div><span className="listing-type">{listing.accommodation_type}</span><h1>{listing.title}</h1><p className="listing-location">⌖ {listing.address}, {listing.area}, {listing.city}</p></div>
            <strong className="detail-price">{money(listing.rent_per_month)}<small>/seat/month</small></strong>
          </div>
          <div className="detail-facts"><span>{listing.rooms?.length ?? listing.bedrooms} rooms</span><span>{listing.bathrooms} bathrooms</span><span>{listing.capacity} seats total</span></div>
          {listing.rooms?.length > 0 && <><h2>Rooms and seats</h2><div className="amenities">{listing.rooms.map((room) => <span key={room.id}>{room.name}: {room.seat_count} seats</span>)}</div></>}
          <h2>About this place</h2><p className="detail-description">{listing.description}</p>
          {listing.amenities.length > 0 && <><h2>What this place offers</h2><div className="amenities">{listing.amenities.map((amenity) => <span key={amenity}>✓ {amenity}</span>)}</div></>}
          {listing.university_names.length > 0 && <p className="nearby-schools"><strong>Near:</strong> {listing.university_names.join(' · ')}</p>}
        </article>
        <aside className="booking-card">
          <span className="eyebrow">MAKE IT YOURS</span><h2>Request this place</h2>
          <p>Request a seat at the monthly price shown. The owner approves the request and UniNest assigns the first available seat across the rooms.</p>
          {session?.user.role === 'student'
            ? <form className="stacked-form" onSubmit={submitBooking}>
              <label>Move-in date<input name="move_in_date" type="date" min={localDateString()} required /></label>
              <label>Length of stay<select name="duration_months" defaultValue="6"><option value="1">1 month</option><option value="3">3 months</option><option value="6">6 months</option><option value="12">12 months</option><option value="24">24 months</option></select></label>
              <label>Message to owner<textarea name="student_message" rows={3} maxLength={1000} placeholder="Introduce yourself or ask a question" /></label>
              <button className="button button-primary button-wide" disabled={loading}>Send booking request</button>
            </form>
            : <div className="sign-in-prompt"><p>Sign in as a student to request a booking.</p><button className="button button-primary button-wide" onClick={() => goTo('auth')}>Sign in to continue</button></div>}
          <div className="booking-note">No payment is taken online. A request is not a confirmed tenancy.</div>
        </aside>
      </div>
    </section>
  )
}
