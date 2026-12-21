import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Listing } from '../api/client'
import { useApp } from '../app-context'
import { ListingCover } from '../components/ListingCover'
import { messageOf, money } from '../format'
import { searchParams } from '../search'
import type { SearchFilters } from '../search'

type BrowsePageProps = {
  search: SearchFilters
  onSearchChange: (search: SearchFilters) => void
  appliedSearch: SearchFilters
  onApplySearch: () => void
}

export function BrowsePage({ search, onSearchChange, appliedSearch, onApplySearch }: BrowsePageProps) {
  const { loading, setLoading, showError, openListing } = useApp()
  const [listings, setListings] = useState<Listing[]>([])

  useEffect(() => {
    let active = true
    const load = async () => {
      setLoading(true)
      try {
        const result = await api.listings(searchParams(appliedSearch))
        if (active) setListings(result)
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
  }, [appliedSearch, setLoading, showError])

  return (
    <>
      <section className="hero-section">
        <div className="hero-copy">
          <span className="eyebrow"><span className="eyebrow-dot" /> MADE FOR STUDENT LIFE IN LAHORE</span>
          <h1>Find a place<br />to <em>feel at home.</em></h1>
          <p>Discover verified hostels, apartments and rooms near the places that matter to you.</p>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="art-sun" />
          <div className="art-building building-back"><span /><span /><span /><span /></div>
          <div className="art-building building-front"><span /><span /><span /><span /><span /><span /></div>
          <div className="art-plant"><i /><i /><i /><b /></div>
          <div className="art-caption">Your next chapter starts here</div>
        </div>
        <form className="search-panel" onSubmit={(event) => { event.preventDefault(); onApplySearch() }}>
          <label className="search-field">
            <span>Area in Lahore</span>
            <input value={search.area} onChange={(event) => onSearchChange({ ...search, area: event.target.value })} placeholder="e.g. Johar Town" />
          </label>
          <label className="search-field">
            <span>Monthly budget per seat</span>
            <div className="budget-inputs">
              <input inputMode="numeric" value={search.min_rent} onChange={(event) => onSearchChange({ ...search, min_rent: event.target.value })} placeholder="Min" aria-label="Minimum monthly rent" />
              <span>–</span>
              <input inputMode="numeric" value={search.max_rent} onChange={(event) => onSearchChange({ ...search, max_rent: event.target.value })} placeholder="Max" aria-label="Maximum monthly rent" />
            </div>
          </label>
          <label className="search-field type-field">
            <span>Stay type</span>
            <select value={search.type} onChange={(event) => onSearchChange({ ...search, type: event.target.value })}>
              <option value="">Any type</option>
              <option value="hostel">Hostel</option>
              <option value="apartment">Apartment</option>
              <option value="room">Room</option>
            </select>
          </label>
          <button className="button button-primary search-button" type="submit">Search places <span>→</span></button>
        </form>
      </section>

      <section className="content-section listings-section">
        <div className="section-heading">
          <div><span className="eyebrow">A GOOD PLACE TO START</span><h2>Places students love</h2></div>
          <label className="keyword-search">
            <span aria-hidden="true">⌕</span>
            <input
              value={search.q}
              onChange={(event) => onSearchChange({ ...search, q: event.target.value })}
              onKeyDown={(event) => { if (event.key === 'Enter') { event.preventDefault(); onApplySearch() } }}
              placeholder="Search listings"
            />
          </label>
        </div>
        {listings.length === 0 && !loading
          ? <div className="empty-state"><div className="empty-icon">⌂</div><h3>No places found yet</h3><p>Try another area or budget. Verified listings will appear here.</p></div>
          : <div className="listing-grid">{listings.map((listing, index) => (
            <article className="listing-card" key={listing.id}>
              <button className={`listing-image image-tone-${index % 4}`} onClick={() => openListing(listing)} aria-label={`View ${listing.title}`}>
                <ListingCover listing={listing} />
                <span className="verified-chip"><span>✓</span> Verified</span>
              </button>
              <div className="listing-card-body">
                <div className="listing-card-top"><span className="listing-type">{listing.accommodation_type}</span><span className="listing-capacity">{listing.rooms?.length ?? listing.bedrooms} rooms · {listing.capacity} seats</span></div>
                <button className="listing-title" onClick={() => openListing(listing)}>{listing.title}</button>
                <p className="listing-location"><span>⌖</span> {listing.area}, {listing.city}</p>
                <div className="listing-card-footer"><strong>{money(listing.rent_per_month)}<small> / seat / month</small></strong><button aria-label={`See ${listing.title}`} onClick={() => openListing(listing)}>View <span>→</span></button></div>
              </div>
            </article>
          ))}</div>}
      </section>
      <section className="trust-strip"><span>✓ Listings reviewed by our team</span><span>⌖ Student-friendly areas</span><span>♡ No booking fee collected online</span></section>
    </>
  )
}
