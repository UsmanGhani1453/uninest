import type { Booking, PaymentKind, PaymentMethod, ReportReason } from './api/client'

export function money(value: number) {
  return new Intl.NumberFormat('en-PK', {
    style: 'currency',
    currency: 'PKR',
    maximumFractionDigits: 0,
  }).format(value)
}

/** Why someone can report a conversation. */
export const reportReasons: Record<ReportReason, string> = {
  scam: 'A scam or asking for money',
  abusive: 'Rude, threatening or unwanted messages',
  spam: 'Spam or advertising',
  other: 'Something else',
}

export const paymentMethods: Record<PaymentMethod, string> = {
  cash: 'Cash',
  bank: 'Bank transfer',
  jazzcash: 'JazzCash',
  easypaisa: 'Easypaisa',
  other: 'Another way',
}

/** What was paid for a booking, without records that were removed or that the student questions. */
export function countedTotal(booking: Booking, kind: PaymentKind) {
  return booking.payments
    .filter((payment) => payment.kind === kind && !payment.is_removed && !payment.question)
    .reduce((total, payment) => total + payment.amount, 0)
}

/** "23 December 2026" for a plain date such as "2026-12-23". */
export function longDate(value: string) {
  return new Date(`${value}T00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })
}

export function splitList(value: string) {
  return value.split(',').map((item) => item.trim()).filter(Boolean)
}

export function localDateString() {
  const today = new Date()
  const month = String(today.getMonth() + 1).padStart(2, '0')
  const day = String(today.getDate()).padStart(2, '0')
  return `${today.getFullYear()}-${month}-${day}`
}

/** "29 December at 3:40 pm", in the reader's own time zone. */
export function dateAndTime(value: string) {
  return new Date(value).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit', hour12: true })
}

export function messageOf(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback
}

/** "1 room", "3 rooms". */
export function plural(count: number, noun: string) {
  return `${count} ${noun}${count === 1 ? '' : 's'}`
}

/** "Apartment in Gulberg" */
export function placeKind(listing: { accommodation_type: string; area: string }) {
  return `${listing.accommodation_type[0].toUpperCase()}${listing.accommodation_type.slice(1)} in ${listing.area}`
}

/** "650 m", "2.6 km". */
export function distance(metres: number) {
  return metres < 1000 ? `${Math.round(metres / 10) * 10} m` : `${(metres / 1000).toFixed(1)} km`
}

/** "8 min walk" for places within easy walking distance, at about 80 metres a minute. */
export function walkTime(metres: number) {
  return metres <= 1500 ? `${Math.max(1, Math.round(metres / 80))} min walk` : null
}
