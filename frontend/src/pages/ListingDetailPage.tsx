import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, api } from '../api/client'
import type { Listing } from '../api/client'
import { useApp } from '../app-context'
import { Icon } from '../components/Icon'
import { NearbyPlaces } from '../components/NearbyPlaces'
import { PhotoGallery } from '../components/PhotoGallery'
import { ListingReviews, RatingBadge } from '../components/Reviews'
import { SaveButton } from '../components/SaveButton'
import { dateAndTime, localDateString, messageOf, money, placeKind, plural } from '../format'
import { rise } from '../motion'

// The map library is large, so it loads only when a map is shown.
const ListingMap = lazy(() => import('../components/ListingMap'))

type PreviewStatus = { tone: 'live' | 'pending' | 'hidden'; title: string; text: string }

/** Why an owner's or admin's view of a listing differs from what students see. */
function previewStatus(listing: Listing, isPublic: boolean): PreviewStatus {
  if (listing.is_rejected) {
    return { tone: 'hidden', title: 'Changes requested', text: 'Students can’t see this listing. Edit it on your dashboard to send it for review again.' }
  }
  if (!listing.is_verified) {
    return { tone: 'pending', title: 'Preview: under review', text: 'This is how students will see your listing. It goes public once an admin approves it.' }
  }
  if (!listing.is_available) {
    return { tone: 'hidden', title: 'Marked unavailable', text: 'Students can’t find or request this listing. Mark it available on your dashboard to show it again.' }
  }
  if (!isPublic) {
    return { tone: 'hidden', title: 'Not public yet', text: 'Add rooms and seat counts so students can request a seat.' }
  }
  return { tone: 'live', title: 'Your listing is live', text: 'This is the page students see.' }
}

/**
 * `initialListing` is the listing clicked in search results. Opened from a URL there is none,
 * so the page fetches it. Render with `key={listingId}` so each listing starts fresh.
 */
export function ListingDetailPage({ listingId, initialListing }: { listingId: string; initialListing: Listing | null }) {
  const { session, loading, setLoading, showError, showNotice, clearError, goTo, openMessages } = useApp()
  const [listing, setListing] = useState<Listing | null>(initialListing)
  const [missing, setMissing] = useState(false)
  // The bottom bar only leads to the booking card. Beside the card it would look like a second, broken
  // button, and cover the field that the browser asks to fill in.
  const [cardOnScreen, setCardOnScreen] = useState(false)
  const bookingCard = useCallback((card: HTMLElement | null) => {
    if (!card) return
    const observer = new IntersectionObserver(([entry]) => setCardOnScreen(entry.isIntersecting))
    observer.observe(card)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    if (listing) return
    let active = true
    api.listing(listingId, session?.token)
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
  }, [listing, listingId, session?.token, showError])

  async function submitBooking(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!session || !listing) return
    const data = new FormData(event.currentTarget)
    setLoading(true)
    clearError()
    try {
      const booking = await api.createBooking(session.token, {
        listing_id: listing.id,
        move_in_date: String(data.get('move_in_date')),
        duration_months: Number(data.get('duration_months')),
        student_message: String(data.get('student_message') ?? ''),
      })
      goTo('student')
      showNotice(`Booking request sent. ${booking.expires_at ? `The owner has until ${dateAndTime(booking.expires_at)} to answer.` : ''}`.trim())
    } catch (error) {
      showError(messageOf(error, 'Unable to send the booking request.'))
    } finally {
      setLoading(false)
    }
  }

  function messageOwner() {
    if (!listing) return
    if (session) {
      openMessages({ listingId: listing.id, listingTitle: listing.title, studentId: session.user.id, name: 'The owner' })
      return
    }
    goTo('auth')
    showNotice('Sign in with a student account to message the owner.')
  }

  if (!listing) {
    if (!missing) return <div className="loading-bar" aria-label="Loading" />
    return (
      <section className="content-section detail-section">
        <button className="back-link" onClick={() => goTo('browse')}><Icon name="arrowLeft" size={16} /> Back to places</button>
        <div className="empty-state"><div className="empty-icon"><Icon name="home" size={24} /></div><h3>This place isn’t available</h3><p>It may have been removed or is no longer taking requests.</p></div>
      </section>
    )
  }

  const isPublic = listing.is_verified && !listing.is_rejected && listing.is_available && listing.rooms?.length > 0
  const isOwner = session?.user.role === 'owner' && session.user.id === listing.owner_id
  const isAdmin = session?.user.role === 'admin'
  // Owners and admins see how the page looks to students, with a note on why it isn't public yet.
  const isSample = listing.is_sample === true
  const preview = !isSample && (isOwner || isAdmin) ? previewStatus(listing, isPublic) : null
  const location = listing.location

  return (
    <section className="content-section detail-section">
      {preview
        ? <button className="back-link" onClick={() => goTo(isOwner ? 'owner' : 'admin')}><Icon name="arrowLeft" size={16} /> {isOwner ? 'Back to dashboard' : 'Back to listing review'}</button>
        : <button className="back-link" onClick={() => goTo('browse')}><Icon name="arrowLeft" size={16} /> Back to places</button>}
      {preview && (
        <div className={`preview-banner preview-${preview.tone}`} role="status">
          <Icon name={preview.tone === 'live' ? 'check' : 'shield'} size={20} />
          <div>
            <strong>{preview.title}</strong>
            <p>{preview.text}</p>
            {listing.is_rejected && listing.verification_note && <p className="preview-note">Admin note: {listing.verification_note}</p>}
          </div>
        </div>
      )}
      <PhotoGallery listing={listing} />
      <div className="detail-layout">
        <article className="detail-main">
          <div className="detail-title-row"><h1>{listing.title}</h1>{!preview && <SaveButton listing={listing} long />}</div>
          <p className="detail-area">{placeKind(listing)}, {listing.city}, {plural(listing.rooms?.length ?? listing.bedrooms, 'room')} with {plural(listing.capacity, 'seat')}</p>
          {!isSample && <p className="detail-subtitle">
            {listing.is_verified && <span className="verified-inline"><Icon name="shield" size={16} /> Verified</span>}
            <a className="rating-link" href="#reviews" onClick={(event) => { event.preventDefault(); document.getElementById('reviews')?.scrollIntoView({ behavior: 'smooth' }) }}><RatingBadge listing={listing} long /></a>
            <span><Icon name="pin" size={16} /> {listing.address}</span>
          </p>}
          {isSample && <p className="sample-banner" role="note">This is a sample, not a real place. It shows how a listing looks on UniNest, so you can’t request a seat here.</p>}
          <p className="detail-description">{listing.description}</p>
          {listing.rooms?.length > 0 && <div className="detail-block" ref={rise}><h2>Rooms and seats</h2><ul className="room-list">{listing.rooms.map((room) => <li key={room.id}><strong>{room.name}</strong>{plural(room.seat_count, 'seat')}</li>)}</ul></div>}
          <div className="detail-block" ref={rise}><h2>What you get</h2><ul className="amenities">{listing.amenities.map((amenity) => <li key={amenity}>{amenity}</li>)}<li>{plural(listing.bathrooms, 'bathroom')}</li></ul></div>
          {listing.university_names.length > 0 && <div className="detail-block" ref={rise}><h2>Universities nearby</h2><ul className="amenities">{listing.university_names.map((university) => <li key={university}>{university}</li>)}</ul></div>}
          {location && (
            <div className="detail-block" ref={rise}>
              <h2>Where it is</h2>
              <p className="location-note">{isSample
                ? `The map shows the centre of ${listing.area}. There is no real building.`
                : location.approximate
                ? `The map shows the centre of ${listing.area}, not the building itself. Distances are straight-line from there.`
                : 'The pin is the building’s location, set by the owner. Distances are straight-line from it.'}</p>
              <Suspense fallback={<div className="listing-map listing-map-detail map-loading" />}>
                <ListingMap variant="detail" listing={{ ...listing, location }} />
              </Suspense>
              <NearbyPlaces nearby={listing.nearby ?? {}} />
              <p className="data-credit">Places © OpenStreetMap contributors</p>
            </div>
          )}
          {!isSample && <ListingReviews listing={listing} />}
        </article>
        <aside className="booking-card" id="booking-card" ref={bookingCard}>
          <p className="booking-card-price"><strong>{money(listing.rent_per_month)}</strong><span>a month per seat</span></p>
          {listing.security_deposit > 0 && <p className="booking-card-deposit"><span>Deposit</span><span>{money(listing.security_deposit)}</span></p>}
          {isSample
            ? <p className="sign-in-prompt">On a real listing, students request a seat here.</p>
            : preview
            ? <p className="sign-in-prompt">{isPublic ? 'Students request seats here.' : 'Students will request seats here once the listing is public.'}</p>
            : session?.user.role === 'student'
            ? <form className="stacked-form" onSubmit={submitBooking}>
              <div className="form-row">
                <label>Move-in date<input name="move_in_date" type="date" min={localDateString()} required /></label>
                <label>Stay<select name="duration_months" defaultValue="6"><option value="1">1 month</option><option value="3">3 months</option><option value="6">6 months</option><option value="12">12 months</option><option value="24">24 months</option></select></label>
              </div>
              <label>Message to owner<textarea name="student_message" rows={3} maxLength={1000} placeholder="Introduce yourself or ask a question" /></label>
              <button className="button button-primary button-wide button-large" disabled={loading}>Request a seat</button>
            </form>
            : session
              ? <p className="sign-in-prompt">Only student accounts can request a seat.</p>
              : <div className="sign-in-prompt"><button className="button button-primary button-wide button-large" onClick={() => goTo('auth')}>Sign in to request a seat</button><p>Booking requests are for student accounts.</p></div>}
          {!preview && !isSample && (!session || session.user.role === 'student') && (
            <button
              className="button button-secondary button-wide message-button"
              onClick={messageOwner}
            ><Icon name="message" size={16} /> Message the owner</button>
          )}
          {!isSample && <p className="booking-note">You won’t be charged. The owner reviews your request, and UniNest assigns the first free seat once it’s approved. You’ll then see the owner’s contact details.</p>}
        </aside>
      </div>
      {!preview && !isSample && !cardOnScreen && <div className="mobile-booking-bar">
        <p><strong>{money(listing.rent_per_month)}</strong><span>a month per seat</span></p>
        <button className="button button-primary" onClick={() => document.getElementById('booking-card')?.scrollIntoView({ behavior: 'smooth', block: 'start' })}>Request a seat</button>
      </div>}
    </section>
  )
}
