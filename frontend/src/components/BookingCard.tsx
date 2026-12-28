import { useState } from 'react'
import type { Booking } from '../api/client'
import { useApp } from '../app-context'
import { dateAndTime, localDateString, money } from '../format'
import { rise } from '../motion'
import { Avatar } from './Avatar'
import { BookingPayments } from './BookingPayments'
import { Icon } from './Icon'
import { ReviewForm } from './Reviews'

export function BookingCard({ booking, onChange, onReload, ownerView = false }: {
  booking: Booking
  onChange: (status: 'approved' | 'rejected' | 'cancelled') => void
  /** Called after a review or payment changes, to load the bookings again. */
  onReload: () => void
  ownerView?: boolean
}) {
  const { session, openMessages } = useApp()
  const [reviewing, setReviewing] = useState(false)
  // Students can review an approved stay once they've moved in, and only once.
  const canReview = !ownerView && booking.status === 'approved' && booking.move_in_date <= localDateString() && booking.listing_title !== null

  return (
    <article className="booking-item" ref={rise}>
      <div className="booking-item-header">
        <div><h3>{booking.listing_title ?? 'Removed listing'}</h3><span className="booking-ref">Request #{booking.id.slice(-6).toUpperCase()}</span></div>
        <span className={`status-pill status-${booking.status}`}>{booking.status[0].toUpperCase() + booking.status.slice(1)}</span>
      </div>
      <dl className="booking-meta">
        <div><dt>Move-in</dt><dd>{booking.move_in_date}</dd></div>
        <div><dt>Stay</dt><dd>{booking.duration_months} month{booking.duration_months === 1 ? '' : 's'}</dd></div>
        <div><dt>Rent</dt><dd>{money(booking.monthly_rent_snapshot)}/mo</dd></div>
        <div><dt>Deposit</dt><dd>{money(booking.security_deposit_snapshot)}</dd></div>
      </dl>
      {ownerView && booking.student_name && <div className="booking-student"><Avatar name={booking.student_name} url={booking.student_avatar_url} /><p>Requested by <strong>{booking.student_name}</strong>{' · '}<a href={`mailto:${booking.student_email}`}>{booking.student_email}</a>{booking.student_phone && <>{' · '}<a href={`tel:${booking.student_phone}`}>{booking.student_phone}</a></>}</p></div>}
      {booking.status === 'approved' && booking.room_name && booking.seat_number && <p className="assigned-seat"><Icon name="bed" size={16} /> Assigned: {booking.room_name}, seat {booking.seat_number}</p>}
      {!ownerView && booking.owner_email && (
        <div className="owner-contact">
          <Avatar name={booking.owner_name ?? ''} url={booking.owner_avatar_url} size={44} />
          <div>
            <strong>Contact the owner: {booking.owner_name}</strong>
            <a href={`mailto:${booking.owner_email}`}>{booking.owner_email}</a>
            {booking.owner_phone && <a href={`tel:${booking.owner_phone}`}>{booking.owner_phone}</a>}
          </div>
        </div>
      )}
      {booking.resolution_note && <p className="review-note">{booking.resolution_note}</p>}
      {booking.status === 'cancelled' && booking.cancelled_at && <p className="muted">Cancelled on {booking.cancelled_at.slice(0, 10)}</p>}
      {booking.student_message && <p className="booking-message">“{booking.student_message}”</p>}
      {booking.listing_title !== null && session && session.user.role !== 'admin' && (
        <button
          className="button button-secondary button-small message-button"
          onClick={() => openMessages({
            listingId: booking.listing_id,
            listingTitle: booking.listing_title ?? '',
            studentId: booking.student_id,
            bookingId: booking.id,
            name: ownerView ? booking.student_name ?? 'The student' : 'The owner',
          })}
        ><Icon name="message" size={16} /> {ownerView ? 'Message the student' : 'Message the owner'}</button>
      )}
      {session && <BookingPayments booking={booking} session={session} onReload={onReload} />}
      <p className="booking-estimate">
        {ownerView && booking.commission_amount_snapshot !== undefined && booking.commission_rate_snapshot !== undefined
          && `Commission estimate: ${money(booking.commission_amount_snapshot)} (${Math.round(booking.commission_rate_snapshot * 100)}% of one month’s seat rent)${booking.commission_is_due ? ', counted because a month’s rent was received' : ''}. `}
        {!booking.can_pay_online && !booking.payments.some((payment) => payment.method === 'online') && 'UniNest doesn’t collect payments.'}
      </p>
      {booking.status === 'pending' && booking.expires_at && (
        <p className="booking-deadline"><Icon name="clock" size={16} /> {ownerView
          ? <>Closes on {dateAndTime(booking.expires_at)} if it isn’t answered.</>
          : <>The owner has until {dateAndTime(booking.expires_at)} to answer. After that, the request closes.</>}</p>
      )}
      {booking.status === 'pending' && <div className="booking-actions">
        {ownerView
          ? <><button className="button button-primary button-small" onClick={() => onChange('approved')}>Approve</button><button className="button button-secondary button-small" onClick={() => onChange('rejected')}>Reject</button></>
          : <button className="text-button cancel-booking" onClick={() => onChange('cancelled')}>Cancel request</button>}
      </div>}
      {booking.status === 'approved' && (ownerView || booking.move_in_date > localDateString()) && <div className="booking-actions">
        <button className="text-button cancel-booking" onClick={() => onChange('cancelled')}>Cancel booking</button>
      </div>}
      {!ownerView && booking.status === 'approved' && booking.move_in_date <= localDateString() && <p className="muted">After move-in, contact the property owner or UniNest admin to cancel.</p>}
      {canReview && booking.has_review && <p className="review-done"><Icon name="check" size={16} /> You reviewed this stay. Thank you!</p>}
      {canReview && !booking.has_review && session && (reviewing
        ? <ReviewForm booking={booking} token={session.token} onCancel={() => setReviewing(false)} onDone={() => { setReviewing(false); onReload() }} />
        : <div className="booking-actions"><button className="button button-secondary button-small" onClick={() => setReviewing(true)}><Icon name="star" size={16} /> Leave a review</button></div>)}
    </article>
  )
}
