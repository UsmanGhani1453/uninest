const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api/v1').replace(/\/$/, '')
const API_ORIGIN = new URL(API_BASE_URL, window.location.origin).origin

export function listingImageUrl(imageUrl: string) {
  return new URL(imageUrl, API_ORIGIN).toString()
}

export type User = {
  id: string
  full_name: string
  email: string
  role: 'student' | 'owner' | 'admin'
  phone: string | null
  /** Missing from sessions saved before profile pictures existed. */
  avatar_url?: string | null
  /** Whether they have confirmed their email address. */
  is_verified: boolean
}

export type ListingRoom = {
  id: string
  name: string
  seat_count: number
}

export type Listing = {
  id: string
  title: string
  description: string
  accommodation_type: 'hostel' | 'apartment' | 'room'
  rent_per_month: number
  security_deposit: number
  address: string
  area: string
  city: string
  university_names: string[]
  amenities: string[]
  image_urls: string[]
  bedrooms: number
  bathrooms: number
  capacity: number
  rooms: ListingRoom[]
  owner_id: string
  is_verified: boolean
  is_available: boolean
  is_rejected: boolean
  /** An example, not a real place: it can't be requested, messaged about or saved. */
  is_sample?: boolean
  verification_note: string | null
  reviewed_at: string | null
  created_at?: string
  /** The owner's pin if set (approximate: false), else the centre of the listing's area. */
  location?: ListingLocation | null
  /** The owner's exact pin for the building, if they set one. */
  pin?: MapPin | null
  nearby?: Partial<Record<NearbyKind, NearbyPlace>>
  /** Average star rating, or null before the first review. */
  rating?: number | null
  review_count?: number
  /** Metres from the campus in a "near my university" search. */
  distance_m?: number | null
}

export type Review = {
  id: string
  listing_id: string
  booking_id: string
  rating: number
  comment: string
  /** First name and last initial, e.g. "Ayesha K." */
  reviewer_name: string
  created_at: string
}

export type University = { name: string; short: string; lat: number; lng: number }

export type MapPin = { lat: number; lng: number }
export type AreaPoint = { name: string; lat: number; lng: number }

export type ListingLocation = { lat: number; lng: number; approximate: boolean }
export type NearbyKind = 'university' | 'metro' | 'park' | 'hospital' | 'shopping'
/** A nearby place from OpenStreetMap; `name` is null when it has no English name. */
export type NearbyPlace = { name: string | null; m: number }

export type PaymentKind = 'deposit' | 'rent'
/** Ways to pay an owner directly. */
export type PaymentMethod = 'cash' | 'bank' | 'jazzcash' | 'easypaisa' | 'other'

/** Money an owner recorded as received directly from the student, or a deposit paid online. */
export type Payment = {
  id: string
  kind: PaymentKind
  amount: number
  paid_on: string
  method: PaymentMethod | 'online'
  /** Why the student says this record is wrong. */
  question: string | null
  is_removed: boolean
}

export type Booking = {
  id: string
  listing_id: string
  student_id: string
  owner_id: string
  move_in_date: string
  duration_months: number
  room_id: string | null
  room_name: string | null
  seat_number: number | null
  monthly_rent_snapshot: number
  security_deposit_snapshot: number
  status: 'pending' | 'approved' | 'rejected' | 'cancelled' | 'expired'
  resolution_note: string | null
  cancelled_at: string | null
  cancelled_by: string | null
  student_message: string | null
  created_at: string
  /** When a pending request closes if the owner hasn't answered; null once it isn't pending. */
  expires_at: string | null
  listing_title: string | null
  has_review?: boolean
  payments: Payment[]
  /** The deposit can still be paid online. Only in test mode so far. */
  can_pay_online?: boolean
  // Only sent to the listing owner and admins.
  commission_rate_snapshot?: number
  commission_amount_snapshot?: number
  /** At least one month's rent has been received. */
  commission_is_due?: boolean
  student_name?: string
  student_email?: string
  student_phone?: string | null
  student_avatar_url?: string | null
  // Only sent to the student, and only while the booking is approved.
  owner_name?: string
  owner_email?: string
  owner_phone?: string | null
  owner_avatar_url?: string | null
}

export type Notification = {
  id: string
  event_type: 'booking_requested' | 'booking_approved' | 'booking_rejected' | 'booking_cancelled' | 'booking_expired' | 'listing_approved' | 'listing_rejected' | 'conversation_reported' | 'payment_recorded' | 'payment_removed' | 'payment_questioned' | 'payment_online'
  title: string
  message: string
  booking_id: string | null
  listing_id: string
  is_read: boolean
  created_at: string
  read_at: string | null
}

/** Public saved places, and how many others aren't public right now. */
export type SavedPlaces = { listings: Listing[]; unavailable_count: number }

export type Conversation = {
  id: string
  listing_id: string
  listing_title: string
  student_id: string
  /** First name and last initial of the other person. */
  other_name: string
  other_avatar_url: string | null
  last_message_text: string
  last_message_mine: boolean
  last_message_at: string
  unread_count: number
  can_reply: boolean
  /** Whether you blocked the other person. If they blocked you, only `can_reply` changes. */
  blocked: boolean
}

export type ReportReason = 'scam' | 'abusive' | 'spam' | 'other'

export type AdminAccount = {
  id: string
  name: string
  email: string
  role: User['role']
  is_suspended: boolean
  suspended_at: string | null
  suspension_reason: string | null
}

export type AdminReport = {
  id: string
  reason: ReportReason
  details: string | null
  created_at: string
  reporter: AdminAccount | null
  reported: AdminAccount | null
  listing_title: string | null
}

export type ReportedMessage = { id: string; text: string; from_reported: boolean; created_at: string }

export type ChatMessage = { id: string; text: string; mine: boolean; created_at: string }

type RequestOptions = {
  method?: string
  token?: string | null
  body?: unknown
}

type ErrorBody = { detail?: unknown } | null

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

let unauthorizedHandler: ((token: string) => void) | null = null

/** Called with the token used when a request is rejected because its session is no longer valid. */
export function setUnauthorizedHandler(handler: ((token: string) => void) | null) {
  unauthorizedHandler = handler
}

const SLOW_AFTER_MS = 5000
let slowRequests = 0
let slowServerHandler: ((slow: boolean) => void) | null = null

/** Called when answers start taking long, and again when they stop. Free hosting takes a minute to wake up. */
export function setSlowServerHandler(handler: ((slow: boolean) => void) | null) {
  slowServerHandler = handler
}

async function fetchAndNoticeDelay(url: string, init: RequestInit) {
  let slow = false
  const timer = setTimeout(() => {
    slow = true
    slowRequests += 1
    slowServerHandler?.(true)
  }, SLOW_AFTER_MS)
  try {
    return await fetch(url, init)
  } finally {
    clearTimeout(timer)
    if (slow) {
      slowRequests -= 1
      slowServerHandler?.(slowRequests > 0)
    }
  }
}

// FastAPI sends a string for HTTPException and a list of issues for validation errors (422).
function errorMessage(body: ErrorBody, fallback: string) {
  const detail = body?.detail
  if (typeof detail === 'string' && detail) return detail
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((issue: { loc?: unknown[]; msg?: string }) => {
      const field = issue.loc?.filter((part) => part !== 'body' && part !== 'query').join(' ')
      // Our own validators' messages arrive as "Value error, …".
      const message = issue.msg?.replace(/^Value error, /, '') ?? 'Invalid value'
      return field ? `${field}: ${message}` : message
    }).join('; ')
  }
  return fallback
}

async function failure(response: Response, fallback: string, token: string | null | undefined) {
  const body = await response.json().catch(() => null) as ErrorBody
  if (response.status === 401 && token) unauthorizedHandler?.(token)
  return new ApiError(errorMessage(body, fallback), response.status)
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers = new Headers()
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')
  if (options.token) headers.set('Authorization', `Bearer ${options.token}`)

  const response = await fetchAndNoticeDelay(`${API_BASE_URL}${path}`, {
    method: options.method ?? 'GET',
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  })
  if (!response.ok) throw await failure(response, `Request failed (${response.status})`, options.token)
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

async function uploadFile<T>(method: string, path: string, token: string, file: File): Promise<T> {
  const formData = new FormData()
  formData.append('file', file)
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  })
  if (!response.ok) throw await failure(response, `Image upload failed (${response.status})`, token)
  return response.json() as Promise<T>
}

export const api = {
  register: (data: { full_name: string; email: string; password: string; role: 'student' | 'owner'; phone: string }) =>
    request<{ access_token: string; user: User }>('/auth/register', { method: 'POST', body: data }),
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>('/auth/login', { method: 'POST', body: { email, password } }),
  forgotPassword: (email: string) =>
    request<{ detail: string }>('/auth/forgot-password', { method: 'POST', body: { email } }),
  resetPassword: (token: string, newPassword: string) =>
    request<void>('/auth/reset-password', { method: 'POST', body: { token, new_password: newPassword } }),
  confirmEmail: (token: string) => request<void>('/auth/confirm-email', { method: 'POST', body: { token } }),
  resendConfirmation: (token: string) =>
    request<void>('/auth/me/confirmation-email', { method: 'POST', token }),
  me: (token: string) => request<User>('/auth/me', { token }),
  updateProfile: (token: string, data: { full_name: string; phone: string }) =>
    request<User>('/auth/me', { method: 'PUT', token, body: data }),
  changePassword: (token: string, data: { current_password: string; new_password: string }) =>
    request<{ access_token: string; user: User }>('/auth/me/password', { method: 'POST', token, body: data }),
  uploadAvatar: (token: string, file: File) => uploadFile<User>('PUT', '/auth/me/avatar', token, file),
  removeAvatar: (token: string) => request<User>('/auth/me/avatar', { method: 'DELETE', token }),
  listings: (filters: URLSearchParams = new URLSearchParams()) =>
    request<Listing[]>(`/listings${filters.size ? `?${filters.toString()}` : ''}`),
  /** With the owner's or an admin's token, an unpublished listing opens too, as a preview. */
  listing: (id: string, token?: string) => request<Listing>(`/listings/${encodeURIComponent(id)}`, { token }),
  listingReviews: (id: string) => request<Review[]>(`/reviews/listing/${encodeURIComponent(id)}`),
  createReview: (token: string, data: { booking_id: string; rating: number; comment: string }) =>
    request<Review>('/reviews', { method: 'POST', token, body: data }),
  areas: () => request<{ areas: AreaPoint[]; attribution: string }>('/areas'),
  universities: () => request<University[]>('/areas/universities'),
  myListings: (token: string) => request<Listing[]>('/listings/mine', { token }),
  createListing: (token: string, data: Record<string, unknown>) =>
    request<Listing>('/listings', { method: 'POST', token, body: data }),
  uploadListingImage: async (token: string, file: File) =>
    (await uploadFile<{ url: string }>('POST', '/listings/images', token, file)).url,
  updateListing: (token: string, id: string, data: Record<string, unknown>) =>
    request<Listing>(`/listings/${encodeURIComponent(id)}`, { method: 'PATCH', token, body: data }),
  deleteListing: (token: string, id: string) =>
    request<void>(`/listings/${encodeURIComponent(id)}`, { method: 'DELETE', token }),
  pendingListings: (token: string) => request<Listing[]>('/admin/listings/pending', { token }),
  verifyListing: (token: string, id: string) =>
    request(`/admin/listings/${encodeURIComponent(id)}/verify`, { method: 'PATCH', token }),
  rejectListing: (token: string, id: string, reason: string) =>
    request(`/admin/listings/${encodeURIComponent(id)}/reject`, { method: 'PATCH', token, body: { reason } }),
  createBooking: (token: string, data: { listing_id: string; move_in_date: string; duration_months: number; student_message: string }) =>
    request<Booking>('/bookings', { method: 'POST', token, body: data }),
  myBookings: (token: string) => request<Booking[]>('/bookings/mine', { token }),
  ownerBookings: (token: string) => request<Booking[]>('/bookings/owner', { token }),
  updateBooking: (token: string, id: string, status: 'approved' | 'rejected' | 'cancelled') =>
    request<Booking>(`/bookings/${encodeURIComponent(id)}/status`, { method: 'PATCH', token, body: { status } }),
  recordPayment: (token: string, bookingId: string, payment: Pick<Payment, 'kind' | 'amount' | 'paid_on'> & { method: PaymentMethod }) =>
    request<Payment>(`/bookings/${encodeURIComponent(bookingId)}/payments`, { method: 'POST', token, body: payment }),
  /** Returns the address of Safepay's payment page. */
  startOnlineDeposit: (token: string, bookingId: string) =>
    request<{ url: string }>(`/bookings/${encodeURIComponent(bookingId)}/online-deposit`, { method: 'POST', token }),
  checkOnlinePayment: (token: string, tracker: string) =>
    request<{ paid: boolean }>(`/online-payments/${encodeURIComponent(tracker)}/check`, { method: 'POST', token }),
  removePayment: (token: string, bookingId: string, id: string) =>
    request<void>(`/bookings/${encodeURIComponent(bookingId)}/payments/${encodeURIComponent(id)}`, { method: 'DELETE', token }),
  questionPayment: (token: string, bookingId: string, id: string, reason: string) =>
    request<void>(`/bookings/${encodeURIComponent(bookingId)}/payments/${encodeURIComponent(id)}/question`, { method: 'PUT', token, body: { reason } }),
  withdrawPaymentQuestion: (token: string, bookingId: string, id: string) =>
    request<void>(`/bookings/${encodeURIComponent(bookingId)}/payments/${encodeURIComponent(id)}/question`, { method: 'DELETE', token }),
  notifications: (token: string) =>
    request<{ items: Notification[]; unread_count: number; unread_messages: number }>('/notifications', { token }),
  markNotificationRead: (token: string, id: string) =>
    request<Notification>(`/notifications/${encodeURIComponent(id)}/read`, { method: 'PATCH', token }),
  markAllNotificationsRead: (token: string) =>
    request<{ updated_count: number }>('/notifications/read-all', { method: 'PATCH', token }),
  savedPlaces: (token: string) => request<SavedPlaces>('/saved', { token }),
  savePlace: (token: string, listingId: string) =>
    request<void>(`/saved/${encodeURIComponent(listingId)}`, { method: 'PUT', token }),
  removeSavedPlace: (token: string, listingId: string) =>
    request<void>(`/saved/${encodeURIComponent(listingId)}`, { method: 'DELETE', token }),
  conversations: (token: string) => request<Conversation[]>('/conversations', { token }),
  startConversation: (token: string, data: { text: string; listing_id?: string; booking_id?: string }) =>
    request<Conversation>('/conversations', { method: 'POST', token, body: data }),
  /** Also marks the conversation as read. */
  messages: (token: string, id: string) =>
    request<{ conversation: Conversation; messages: ChatMessage[] }>(`/conversations/${encodeURIComponent(id)}/messages`, { token }),
  sendMessage: (token: string, id: string, text: string) =>
    request<ChatMessage>(`/conversations/${encodeURIComponent(id)}/messages`, { method: 'POST', token, body: { text } }),
  /** Blocks or unblocks the other person in a conversation, everywhere on UniNest. */
  setBlocked: (token: string, id: string, blocked: boolean) =>
    request<void>(`/conversations/${encodeURIComponent(id)}/block`, { method: blocked ? 'PUT' : 'DELETE', token }),
  reportConversation: (token: string, id: string, report: { reason: ReportReason; details: string }) =>
    request<void>(`/conversations/${encodeURIComponent(id)}/report`, { method: 'POST', token, body: report }),
  reports: (token: string) => request<AdminReport[]>('/admin/reports', { token }),
  reportedMessages: (token: string, id: string) =>
    request<ReportedMessage[]>(`/admin/reports/${encodeURIComponent(id)}/messages`, { token }),
  handleReport: (token: string, id: string) =>
    request<void>(`/admin/reports/${encodeURIComponent(id)}/handled`, { method: 'PATCH', token }),
  /** Accounts matching a name or email; the suspended ones for an empty query. */
  accounts: (token: string, query: string) =>
    request<AdminAccount[]>(`/admin/accounts?${new URLSearchParams({ q: query })}`, { token }),
  suspendAccount: (token: string, id: string, reason: string) =>
    request<{ open_bookings: number }>(`/admin/accounts/${encodeURIComponent(id)}/suspension`, { method: 'PUT', token, body: { reason } }),
  restoreAccount: (token: string, id: string) =>
    request<void>(`/admin/accounts/${encodeURIComponent(id)}/suspension`, { method: 'DELETE', token }),
}
