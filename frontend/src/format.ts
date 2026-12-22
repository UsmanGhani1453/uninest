import type { ReportReason } from './api/client'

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

/** "650 m", "2.6 km". */
export function distance(metres: number) {
  return metres < 1000 ? `${Math.round(metres / 10) * 10} m` : `${(metres / 1000).toFixed(1)} km`
}

/** "8 min walk" for places within easy walking distance, at about 80 metres a minute. */
export function walkTime(metres: number) {
  return metres <= 1500 ? `${Math.max(1, Math.round(metres / 80))} min walk` : null
}
