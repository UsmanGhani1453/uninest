import { useRef } from 'react'
import type { Listing, University } from '../api/client'
import { useApp } from '../app-context'
import { distance, money, placeKind, plural } from '../format'
import { growPhoto, rise } from '../motion'
import { Icon } from './Icon'
import { ListingCover } from './ListingCover'
import { RatingBadge } from './Reviews'
import { SaveButton } from './SaveButton'

/** A place in search results or among saved places. `campus` is the one the distance is measured from. */
export function ListingCard({ listing, campus = null, showDeposit = false }: {
  listing: Listing
  campus?: University | null
  showDeposit?: boolean
}) {
  const { openListing } = useApp()
  const photo = useRef<HTMLButtonElement>(null)
  const open = () => growPhoto(photo.current, () => openListing(listing))
  return (
    <article className="listing-card" ref={rise}>
      <button className="listing-image" ref={photo} onClick={open} aria-label={`View ${listing.title}`} tabIndex={-1}>
        <ListingCover listing={listing} />
        {listing.is_sample
          ? <span className="verified-chip">Sample</span>
          : <span className="verified-chip"><Icon name="shield" size={14} /> Verified</span>}
      </button>
      <SaveButton listing={listing} />
      <div className="listing-card-body">
        <h3><button className="listing-title" title={listing.title} onClick={open}>{listing.title}</button></h3>
        {listing.distance_m != null && campus && <p className="listing-distance"><Icon name="school" size={14} /> {distance(listing.distance_m)} from {campus.short}</p>}
        <p className="listing-capacity">{placeKind(listing)}, {plural(listing.rooms?.length ?? listing.bedrooms, 'room')} with {plural(listing.capacity, 'seat')}{showDeposit && `. ${listing.security_deposit > 0 ? `${money(listing.security_deposit)} deposit` : 'No deposit'}`}</p>
        <div className="listing-card-bottom">
          <p className="listing-price">{money(listing.rent_per_month)} a month per seat</p>
          <RatingBadge listing={listing} />
        </div>
      </div>
    </article>
  )
}
