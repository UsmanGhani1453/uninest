import { useState } from 'react'
import { listingImageUrl } from '../api/client'
import type { Listing } from '../api/client'

export function ListingCover({ listing, detail = false }: { listing: Listing; detail?: boolean }) {
  const [imageFailed, setImageFailed] = useState(false)
  const initial = listing.accommodation_type === 'hostel' ? 'H' : listing.accommodation_type === 'room' ? 'R' : 'A'

  if (listing.image_urls[0] && !imageFailed) {
    return <img src={listingImageUrl(listing.image_urls[0])} alt={listing.title} onError={() => setImageFailed(true)} />
  }
  if (detail) {
    return <div className="detail-placeholder"><span>{listing.accommodation_type}</span><strong>{listing.area}</strong></div>
  }
  return <span className="image-initial">{initial}</span>
}
