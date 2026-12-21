import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { Booking, Listing, Review } from '../api/client'
import { useApp } from '../app-context'
import { messageOf, plural } from '../format'
import { Icon } from './Icon'

/** "★ 4.6 (12)" for listings with reviews, "New" for those without. */
export function RatingBadge({ listing, long = false }: { listing: Listing; long?: boolean }) {
  const count = listing.review_count ?? 0
  if (!listing.rating || count === 0) return <span className="rating-badge rating-new">New</span>
  return (
    <span className="rating-badge" aria-label={`Rated ${listing.rating} out of 5 from ${plural(count, 'review')}`}>
      <Icon name="star" size={14} />
      <strong>{listing.rating.toFixed(1)}</strong>
      <span>{long ? `· ${plural(count, 'review')}` : `(${count})`}</span>
    </span>
  )
}

/** Five stars, filled up to `rating`. */
export function Stars({ rating, size = 16 }: { rating: number; size?: number }) {
  return (
    <span className="stars" role="img" aria-label={`${rating} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((value) => (
        <span key={value} className={value <= Math.round(rating) ? 'star-filled' : 'star-empty'}><Icon name="star" size={size} /></span>
      ))}
    </span>
  )
}

function reviewDate(value: string) {
  return new Date(value).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })
}

/** The reviews section of a listing page. */
export function ListingReviews({ listing }: { listing: Listing }) {
  const [reviews, setReviews] = useState<Review[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [showAll, setShowAll] = useState(false)

  useEffect(() => {
    let active = true
    api.listingReviews(listing.id)
      .then((result) => { if (active) setReviews(result) })
      .catch(() => { if (active) setFailed(true) })
    return () => {
      active = false
    }
  }, [listing.id])

  const shown = showAll ? reviews ?? [] : (reviews ?? []).slice(0, 6)

  return (
    <div className="detail-block" id="reviews">
      <h2 className="reviews-heading">
        {listing.rating && listing.review_count
          ? <><Icon name="star" size={20} /> {listing.rating.toFixed(1)} · {plural(listing.review_count, 'review')}</>
          : 'Reviews'}
      </h2>
      {failed && <p className="muted">Reviews couldn’t load. Refresh the page to try again.</p>}
      {reviews && reviews.length === 0 && <p className="muted">No reviews yet. Students who stay here can review it after they move in.</p>}
      {reviews && reviews.length > 0 && (
        <ul className="review-list">
          {shown.map((review) => (
            <li key={review.id} className="review-item">
              <div className="review-author">
                <span className="avatar" aria-hidden="true">{review.reviewer_name.slice(0, 1).toUpperCase()}</span>
                <span><strong>{review.reviewer_name}</strong><time dateTime={review.created_at}>{reviewDate(review.created_at)}</time></span>
              </div>
              <Stars rating={review.rating} size={14} />
              <p>{review.comment}</p>
            </li>
          ))}
        </ul>
      )}
      {reviews && reviews.length > shown.length && (
        <button className="button button-secondary" onClick={() => setShowAll(true)}>Show all {plural(reviews.length, 'review')}</button>
      )}
    </div>
  )
}

/** Star picker and comment box for a student's past stay. */
export function ReviewForm({ booking, token, onDone, onCancel }: {
  booking: Booking
  token: string
  onDone: () => void
  onCancel: () => void
}) {
  const { showError, showNotice, clearError } = useApp()
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [saving, setSaving] = useState(false)
  const [missingRating, setMissingRating] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (rating === 0) {
      setMissingRating(true)
      return
    }
    setSaving(true)
    clearError()
    try {
      await api.createReview(token, { booking_id: booking.id, rating, comment })
      showNotice('Thanks! Your review is now on the listing page.')
      onDone()
    } catch (error) {
      showError(messageOf(error, 'Unable to save your review.'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="review-form" onSubmit={submit}>
      <fieldset className="star-picker">
        <legend>How was your stay?</legend>
        {[1, 2, 3, 4, 5].map((value) => (
          <label key={value} className={value <= rating ? 'star-filled' : 'star-empty'}>
            <input type="radio" name={`rating-${booking.id}`} value={value} checked={rating === value} onChange={() => { setRating(value); setMissingRating(false) }} />
            <Icon name="star" size={28} label={plural(value, 'star')} />
          </label>
        ))}
        {missingRating && <span className="field-error" role="alert">Choose a star rating.</span>}
      </fieldset>
      <label>Your review<textarea value={comment} onChange={(event) => setComment(event.target.value)} rows={4} minLength={3} maxLength={1500} required placeholder="What was it like living here? Think about the room, the owner, the area and getting to campus." /></label>
      <div className="form-actions">
        <button className="button button-primary" disabled={saving}>{saving ? 'Posting…' : 'Post review'}</button>
        <button className="button button-secondary" type="button" onClick={onCancel} disabled={saving}>Cancel</button>
      </div>
    </form>
  )
}
