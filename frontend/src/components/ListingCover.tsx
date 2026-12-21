import { useState } from 'react'
import { listingImageUrl } from '../api/client'
import type { Listing } from '../api/client'
import { Icon } from './Icon'

export function ListingCover({ listing, detail = false }: { listing: Listing; detail?: boolean }) {
  const [imageFailed, setImageFailed] = useState(false)

  if (listing.image_urls[0] && !imageFailed) {
    return <img src={listingImageUrl(listing.image_urls[0])} alt={listing.title} loading={detail ? undefined : 'lazy'} onError={() => setImageFailed(true)} />
  }
  if (detail) {
    return <div className="detail-placeholder"><span>{listing.accommodation_type}</span><strong>{listing.area}</strong></div>
  }
  return <span className={`image-placeholder image-placeholder-${listing.accommodation_type}`}><span><Icon name={listing.accommodation_type === 'room' ? 'bed' : 'home'} size={30} /></span></span>
}
