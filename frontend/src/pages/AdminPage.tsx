import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { AdminReport, Booking, Listing } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { useBookingStatusUpdater } from '../booking-actions'
import { AccountsPanel } from '../components/AccountsPanel'
import { BookingCard } from '../components/BookingCard'
import { Icon } from '../components/Icon'
import { ReportsPanel } from '../components/ReportsPanel'
import { countedTotal, messageOf, money } from '../format'
import { useReload } from '../use-reload'

function paidOnline(booking: Booking) {
  return booking.payments.filter((payment) => payment.method === 'online').reduce((sum, payment) => sum + payment.amount, 0)
}

export function AdminPage({ session }: { session: Session }) {
  const { setLoading, showError, showNotice, clearError, openListing } = useApp()
  const [pendingListings, setPendingListings] = useState<Listing[]>([])
  const [bookings, setBookings] = useState<Booking[]>([])
  const [reports, setReports] = useState<AdminReport[]>([])
  const [reloadKey, reload] = useReload()
  const updateBookingStatus = useBookingStatusUpdater(session.token, reload)

  useEffect(() => {
    let active = true
    const load = async () => {
      setLoading(true)
      try {
        const [pending, allBookings, openReports] = await Promise.all([
          api.pendingListings(session.token),
          api.ownerBookings(session.token),
          api.reports(session.token),
        ])
        if (active) {
          setPendingListings(pending)
          setBookings(allBookings)
          setReports(openReports)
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

  async function reviewListing(listing: Listing, decision: 'verify' | 'reject') {
    clearError()
    try {
      if (decision === 'verify') {
        await api.verifyListing(session.token, listing.id)
      } else {
        const reason = window.prompt('Enter a reason for rejecting this listing:')
        if (reason === null) return
        if (reason.trim().length < 5) {
          showError('Please enter a rejection reason of at least 5 characters.')
          return
        }
        await api.rejectListing(session.token, listing.id, reason.trim())
      }
      showNotice(decision === 'verify' ? 'Listing verified and published.' : 'Listing rejected with feedback.')
      reload()
    } catch (error) {
      showError(messageOf(error, 'Unable to review this listing.'))
    }
  }

  const total = (amount: (booking: Booking) => number) => money(bookings.reduce((sum, booking) => sum + amount(booking), 0))
  const questioned = bookings.flatMap((booking) => booking.payments).filter((payment) => payment.question && !payment.is_removed).length

  return (
    <section className="content-section dashboard-section">
      <div className="dashboard-header">
        <div><h1>Listing review</h1><p>Check listings before students can see them.</p></div>
        <span className="review-count">{pendingListings.length} awaiting review</span>
      </div>
      {pendingListings.length === 0
        ? <div className="empty-state panel-empty"><div className="empty-icon"><Icon name="check" size={24} /></div><h3>You’re all caught up</h3><p>There are no listings waiting for review.</p></div>
        : <div className="admin-list">{pendingListings.map((listing) => (
          <article className="panel admin-card" key={listing.id}>
            <div className="admin-listing-copy">
              <span className="listing-type">{listing.accommodation_type} · {listing.area}</span>
              <h2>{listing.title}</h2>
              <p>{listing.address}, {listing.city}</p>
              <p className="admin-description">{listing.description}</p>
              <div className="admin-tags">
                <span>{money(listing.rent_per_month)} / seat / month</span>
                <span>{listing.capacity} seats in {(listing.rooms ?? []).length || listing.bedrooms} rooms</span>
                {(listing.rooms ?? []).map((room) => <span key={room.id}>{room.name}: {room.seat_count} seats</span>)}
                {(listing.university_names ?? []).map((university) => <span key={university}>{university}</span>)}
                {listing.pin
                  ? <a href={`https://www.openstreetmap.org/?mlat=${listing.pin.lat}&mlon=${listing.pin.lng}#map=18/${listing.pin.lat}/${listing.pin.lng}`} target="_blank" rel="noreferrer">Check the pin on OpenStreetMap</a>
                  : <span>No map pin</span>}
              </div>
              <small>Owner ID: {listing.owner_id}</small>
            </div>
            <div className="admin-review-actions">
              <button className="button button-primary" onClick={() => void reviewListing(listing, 'verify')}><Icon name="check" size={16} /> Verify listing</button>
              <button className="button button-secondary reject-button" onClick={() => void reviewListing(listing, 'reject')}>Request changes</button>
              <button className="text-button" onClick={() => openListing(listing)}>Preview page</button>
            </div>
          </article>
        ))}</div>}
      <ReportsPanel token={session.token} reports={reports} onChanged={reload} />
      <AccountsPanel token={session.token} reloadKey={reloadKey} onChanged={reload} />
      <section className="panel admin-bookings-panel">
        <div className="panel-heading"><h2>All bookings <span className="count-badge">{bookings.length}</span></h2></div>
        <p className="muted">Admins can cancel bookings at any time. Cancelling an approved booking releases its seat for the requested dates; no payment or refund is processed.</p>
        {bookings.some((booking) => booking.payments.length > 0) && <>
          <dl className="booking-meta payment-totals">
            <div><dt>Rent received by owners</dt><dd>{total((booking) => countedTotal(booking, 'rent'))}</dd></div>
            <div><dt>Deposits received by owners</dt><dd>{total((booking) => countedTotal(booking, 'deposit') - paidOnline(booking))}</dd></div>
            {bookings.some((booking) => paidOnline(booking) > 0) && <div><dt>Deposits paid online (test)</dt><dd>{total(paidOnline)}</dd></div>}
            <div><dt>Commission estimate</dt><dd>{total((booking) => booking.commission_is_due ? booking.commission_amount_snapshot ?? 0 : 0)}</dd></div>
            <div><dt>Questioned payments</dt><dd>{questioned}</dd></div>
          </dl>
          <p className="muted payment-totals-note">Recorded by owners. Commission counts once a month’s rent has been received; questioned and removed payments aren’t counted.</p>
        </>}
        {bookings.length === 0
          ? <p className="muted empty-inline">There are no bookings to manage.</p>
          : <div className="manage-list">{bookings.map((booking) => <BookingCard key={booking.id} booking={booking} onChange={(status) => void updateBookingStatus(booking, status)} onReload={reload} ownerView />)}</div>}
      </section>
    </section>
  )
}
