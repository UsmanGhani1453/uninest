import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Booking } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { useBookingStatusUpdater } from '../booking-actions'
import { BookingCard } from '../components/BookingCard'
import { messageOf } from '../format'
import { useReload } from '../use-reload'

export function StudentBookingsPage({ session }: { session: Session }) {
  const { setLoading, showError, goTo } = useApp()
  const [bookings, setBookings] = useState<Booking[]>([])
  const [reloadKey, reload] = useReload()
  const updateBookingStatus = useBookingStatusUpdater(session.token, reload)

  useEffect(() => {
    let active = true
    const load = async () => {
      setLoading(true)
      try {
        const result = await api.myBookings(session.token)
        if (active) setBookings(result)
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

  return (
    <section className="content-section dashboard-section">
      <div className="dashboard-header">
        <div><span className="eyebrow">STUDENT SPACE</span><h1>Your booking requests</h1><p>Keep track of places you’ve reached out to.</p></div>
        <button className="button button-primary" onClick={() => goTo('browse')}>Explore places <span>→</span></button>
      </div>
      {bookings.length === 0
        ? <div className="empty-state panel-empty"><div className="empty-icon">⌂</div><h3>Your next home is out there</h3><p>You haven’t requested a booking yet. Explore verified places around Lahore.</p><button className="button button-primary" onClick={() => goTo('browse')}>Find a place</button></div>
        : <div className="booking-list">{bookings.map((booking) => <BookingCard key={booking.id} booking={booking} onChange={(status) => void updateBookingStatus(booking, status)} />)}</div>}
    </section>
  )
}
