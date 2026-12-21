import type { Booking } from '../api/client'
import { localDateString, money } from '../format'
import { Icon } from './Icon'

export function BookingCard({ booking, onChange, ownerView = false }: {
  booking: Booking
  onChange: (status: 'approved' | 'rejected' | 'cancelled') => void
  ownerView?: boolean
}) {
  return (
    <article className="booking-item">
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
      {ownerView && booking.student_name && <p className="booking-student">Requested by <strong>{booking.student_name}</strong>{' · '}<a href={`mailto:${booking.student_email}`}>{booking.student_email}</a>{booking.student_phone && <>{' · '}<a href={`tel:${booking.student_phone}`}>{booking.student_phone}</a></>}</p>}
      {booking.status === 'approved' && booking.room_name && booking.seat_number && <p className="assigned-seat"><Icon name="bed" size={16} /> Assigned: {booking.room_name}, seat {booking.seat_number}</p>}
      {booking.resolution_note && <p className="review-note">{booking.resolution_note}</p>}
      {booking.status === 'cancelled' && booking.cancelled_at && <p className="muted">Cancelled on {booking.cancelled_at.slice(0, 10)}</p>}
      {booking.student_message && <p className="booking-message">“{booking.student_message}”</p>}
      <p className="booking-estimate">Commission estimate: {money(booking.commission_amount_snapshot)} ({Math.round(booking.commission_rate_snapshot * 100)}% of one month’s seat rent). No online payment is collected.</p>
      {booking.status === 'pending' && <div className="booking-actions">
        {ownerView
          ? <><button className="button button-primary button-small" onClick={() => onChange('approved')}>Approve</button><button className="button button-secondary button-small" onClick={() => onChange('rejected')}>Reject</button></>
          : <button className="text-button cancel-booking" onClick={() => onChange('cancelled')}>Cancel request</button>}
      </div>}
      {booking.status === 'approved' && (ownerView || booking.move_in_date > localDateString()) && <div className="booking-actions">
        <button className="text-button cancel-booking" onClick={() => onChange('cancelled')}>Cancel booking</button>
      </div>}
      {!ownerView && booking.status === 'approved' && booking.move_in_date <= localDateString() && <p className="muted">After move-in, contact the property owner or UniNest admin to cancel.</p>}
    </article>
  )
}
