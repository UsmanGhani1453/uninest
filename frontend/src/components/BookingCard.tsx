import type { Booking } from '../api/client'
import { localDateString, money } from '../format'

export function BookingCard({ booking, onChange, ownerView = false }: {
  booking: Booking
  onChange: (status: 'approved' | 'rejected' | 'cancelled') => void
  ownerView?: boolean
}) {
  return (
    <article className="booking-item">
      <div className="booking-item-header"><div><span className="eyebrow">REQUEST {booking.id.slice(-6).toUpperCase()}</span><h3>{booking.listing_title ?? 'Removed listing'}</h3><p className="booking-price">{money(booking.monthly_rent_snapshot)}<small> / month</small></p></div><span className={`status-pill status-${booking.status}`}>{booking.status}</span></div>
      <div className="booking-meta"><span>Move-in {booking.move_in_date}</span><span>{booking.duration_months} month{booking.duration_months === 1 ? '' : 's'}</span><span>Deposit {money(booking.security_deposit_snapshot)}</span></div>
      {ownerView && booking.student_name && <p className="booking-student">Requested by <strong>{booking.student_name}</strong>{' · '}<a href={`mailto:${booking.student_email}`}>{booking.student_email}</a>{booking.student_phone && <>{' · '}<a href={`tel:${booking.student_phone}`}>{booking.student_phone}</a></>}</p>}
      {booking.status === 'approved' && booking.room_name && booking.seat_number && <p className="assigned-seat">Assigned: {booking.room_name}, seat {booking.seat_number}</p>}
      {booking.resolution_note && <p className="review-note">{booking.resolution_note}</p>}
      {booking.status === 'cancelled' && booking.cancelled_at && <p className="muted">Cancelled on {booking.cancelled_at.slice(0, 10)}</p>}
      {booking.student_message && <p className="booking-message">“{booking.student_message}”</p>}
      <p className="booking-estimate">Commission estimate: {money(booking.commission_amount_snapshot)} ({Math.round(booking.commission_rate_snapshot * 100)}% of one month’s seat rent). No online payment is collected.</p>
      {booking.status === 'pending' && <div className="booking-actions">
        {ownerView
          ? <><button className="button button-primary button-small" onClick={() => onChange('approved')}>Approve</button><button className="button button-outline button-small" onClick={() => onChange('rejected')}>Reject</button></>
          : <button className="text-button cancel-booking" onClick={() => onChange('cancelled')}>Cancel request</button>}
      </div>}
      {booking.status === 'approved' && (ownerView || booking.move_in_date > localDateString()) && <div className="booking-actions">
        <button className="text-button cancel-booking" onClick={() => onChange('cancelled')}>Cancel booking</button>
      </div>}
      {!ownerView && booking.status === 'approved' && booking.move_in_date <= localDateString() && <p className="muted">After move-in, contact the property owner or UniNest admin to cancel.</p>}
    </article>
  )
}
