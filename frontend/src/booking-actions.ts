import { useCallback } from 'react'
import { api } from './api/client'
import type { Booking } from './api/client'
import { useApp } from './app-context'
import { messageOf } from './format'

export type BookingStatusChange = 'approved' | 'rejected' | 'cancelled'

/** Approve, reject or cancel a booking, confirming cancellations first, then call `onUpdated`. */
export function useBookingStatusUpdater(token: string, onUpdated: () => void) {
  const { showError, showNotice, clearError } = useApp()

  return useCallback(async (booking: Booking, status: BookingStatusChange) => {
    if (status === 'cancelled') {
      const prompt = booking.status === 'approved'
        ? 'Cancel this approved booking? Its seat will become available for these dates. No payment or refund will be processed.'
        : 'Cancel this booking request? No payment or refund will be processed.'
      if (!window.confirm(prompt)) return
    }
    clearError()
    try {
      const updated = await api.updateBooking(token, booking.id, status)
      showNotice(
        updated.status === 'rejected' && updated.resolution_note
          ? updated.resolution_note
          : updated.status === 'cancelled'
            ? 'Booking cancelled. Its seat is available again for these dates. No payment or refund was processed.'
            : `Booking request ${updated.status}.`,
      )
      onUpdated()
    } catch (error) {
      showError(messageOf(error, 'Unable to update this booking.'))
    }
  }, [token, onUpdated, showError, showNotice, clearError])
}
