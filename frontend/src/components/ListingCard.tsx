import type { Listing, University } from '../api/client'
import { useApp } from '../app-context'
import { distance, money, plural } from '../format'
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
  return (
    <article className="listing-card">
      <button className="listing-image" onClick={() => openListing(listing)} aria-label={`View ${listing.title}`} tabIndex={-1}>
        <ListingCover listing={listing} />
        {listing.is_sample
          ? <span className="verified-chip sample-chip">Sample, not a real place</span>
          : <span className="verified-chip"><Icon name="shield" size={14} /> Verified</span>}
      </button>
      <SaveButton listing={listing} />
      <div className="listing-card-body">
        <div className="listing-card-top"><span className="listing-type">{listing.accommodation_type}</span><span className="listing-location"><Icon name="pin" size={14} /><span>{listing.area}</span></span></div>
        <h3><button className="listing-title" title={listing.title} onClick={() => openListing(listing)}>{listing.title}</button></h3>
        {listing.distance_m != null && campus && <p className="listing-distance"><Icon name="school" size={14} /> {distance(listing.distance_m)} from {campus.short}</p>}
        <p className="listing-capacity">{plural(listing.rooms?.length ?? listing.bedrooms, 'room')} · {plural(listing.capacity, 'seat')}{showDeposit && ` · ${listing.security_deposit > 0 ? `${money(listing.security_deposit)} deposit` : 'No deposit'}`}</p>
        <div className="listing-card-bottom">
          <p className="listing-price"><strong>{money(listing.rent_per_month)}</strong> / seat / month</p>
          <RatingBadge listing={listing} />
        </div>
      </div>
    </article>
  )
}
