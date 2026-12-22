import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import type { Listing, University } from '../api/client'
import { useApp } from '../app-context'
import { Icon } from '../components/Icon'
import { ListingCover } from '../components/ListingCover'
import { RatingBadge } from '../components/Reviews'
import { SearchControls } from '../components/SearchControls'
import { distance, messageOf, money, plural } from '../format'
import { emptySearch, extraFilterCount, hasFilters, searchParams } from '../search'
import type { SearchFilters } from '../search'

// The map library is large, so it loads only when the map view is opened.
const ListingMap = lazy(() => import('../components/ListingMap'))
const VIEW_KEY = 'uninest.browseView'
const PAGE_SIZE = 20

/** One page of results; asks for one extra to learn whether another page exists. */
async function fetchPage(filters: SearchFilters, skip: number) {
  const params = searchParams(filters)
  params.set('skip', String(skip))
  params.set('limit', String(PAGE_SIZE + 1))
  const result = await api.listings(params)
  return { items: result.slice(0, PAGE_SIZE), hasMore: result.length > PAGE_SIZE }
}

/** Budget fields keep digits only, so "15,000" becomes 15000 instead of an error. */
function digitsOnly(value: string) {
  return value.replace(/\D/g, '')
}

type BrowsePageProps = {
  search: SearchFilters
  onSearchChange: (search: SearchFilters) => void
  appliedSearch: SearchFilters
  /** Runs the search; pass the filters when they changed in the same event, before state updates. */
  onApplySearch: (next?: SearchFilters) => void
}

const DISTANCES = ['2', '5', '10']

export function BrowsePage({ search, onSearchChange, appliedSearch, onApplySearch }: BrowsePageProps) {
  const { loading, setLoading, showError, openListing } = useApp()
  const [listings, setListings] = useState<Listing[]>([])
  const [hasMore, setHasMore] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [universities, setUniversities] = useState<University[]>([])

  useEffect(() => {
    let active = true
    // Only the campus picker needs this; search still works if it fails.
    api.universities().then((result) => { if (active) setUniversities(result) }).catch(() => {})
    return () => {
      active = false
    }
  }, [])

  const campus = universities.find((university) => university.name === appliedSearch.near) ?? null

  // The search currently on screen, so "Show more" can tell if it changed while loading.
  const currentSearch = useRef(appliedSearch)
  useEffect(() => {
    currentSearch.current = appliedSearch
  }, [appliedSearch])

  /** Campus, distance, filters and sorting apply as soon as they're picked. */
  function applyNow(change: Partial<SearchFilters>) {
    const next = { ...search, ...change }
    onSearchChange(next)
    onApplySearch(next)
  }

  function changeCampus(near: string) {
    applyNow({
      near,
      within_km: near ? search.within_km : '',
      // "Newest first" is only a separate choice with a campus; without one it's the usual order.
      sort: !near && search.sort === 'newest' ? '' : search.sort,
    })
  }

  // Remembered for the session, so coming back from a listing keeps the same view.
  const [view, setView] = useState<'list' | 'map'>(() => (sessionStorage.getItem(VIEW_KEY) === 'map' ? 'map' : 'list'))

  function changeView(next: 'list' | 'map') {
    sessionStorage.setItem(VIEW_KEY, next)
    setView(next)
  }

  const unplaced = listings.filter((listing) => !listing.location).length
  const showMap = view === 'map' && listings.length > 0

  useEffect(() => {
    let active = true
    const load = async () => {
      setLoading(true)
      try {
        const page = await fetchPage(appliedSearch, 0)
        if (active) {
          setListings(page.items)
          setHasMore(page.hasMore)
        }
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

  async function showMore() {
    setLoadingMore(true)
    try {
      const page = await fetchPage(appliedSearch, listings.length)
      if (currentSearch.current !== appliedSearch) return
      // Skip any listing already shown, in case new ones were published in between.
      setListings((current) => [...current, ...page.items.filter((item) => !current.some((shown) => shown.id === item.id))])
      setHasMore(page.hasMore)
    } catch (error) {
      showError(messageOf(error, 'Unable to load more places.'))
    } finally {
      setLoadingMore(false)
    }
  }

  return (
    <>
      <section className="hero-section">
        <div className="hero-inner">
          <h1>Student housing in Lahore</h1>
          <p>Verified hostels, apartments and rooms near your campus.</p>
          <form className="search-bar" role="search" onSubmit={(event) => { event.preventDefault(); onApplySearch() }}>
            <label className="search-field search-keyword">
              <span>Search</span>
              <input value={search.q} onChange={(event) => onSearchChange({ ...search, q: event.target.value })} placeholder="University, place or keyword" />
            </label>
            <label className="search-field">
              <span>Area</span>
              <input value={search.area} onChange={(event) => onSearchChange({ ...search, area: event.target.value })} placeholder="Johar Town" />
            </label>
            <div className="search-field">
              <span id="budget-label">Budget per seat</span>
              <div className="budget-inputs" role="group" aria-labelledby="budget-label">
                <input inputMode="numeric" value={search.min_rent} onChange={(event) => onSearchChange({ ...search, min_rent: digitsOnly(event.target.value) })} placeholder="Min" aria-label="Minimum monthly rent" />
                <span aria-hidden="true">–</span>
                <input inputMode="numeric" value={search.max_rent} onChange={(event) => onSearchChange({ ...search, max_rent: digitsOnly(event.target.value) })} placeholder="Max" aria-label="Maximum monthly rent" />
              </div>
            </div>
            <label className="search-field">
              <span>Type</span>
              <select value={search.type} onChange={(event) => onSearchChange({ ...search, type: event.target.value })}>
                <option value="">Any type</option>
                <option value="hostel">Hostel</option>
                <option value="apartment">Apartment</option>
                <option value="room">Room</option>
              </select>
            </label>
            <button className="search-submit" type="submit" aria-label="Search places"><Icon name="search" size={20} /><span>Search</span></button>
          </form>
          <div className="near-row">
            <label className="near-field">
              <Icon name="school" size={18} />
              <span className="visually-hidden">Near university</span>
              <select value={search.near} onChange={(event) => changeCampus(event.target.value)}>
                <option value="">Near my university…</option>
                {universities.map((university) => <option key={university.name} value={university.name}>{university.name} ({university.short})</option>)}
              </select>
            </label>
            {search.near && (
              <label className="near-field">
                <span className="visually-hidden">Distance from campus</span>
                <select value={search.within_km} onChange={(event) => applyNow({ within_km: event.target.value })}>
                  <option value="">Any distance</option>
                  {DISTANCES.map((km) => <option key={km} value={km}>Within {km} km</option>)}
                </select>
              </label>
            )}
          </div>
          <ul className="trust-row">
            <li><Icon name="shield" size={16} /> Every listing reviewed</li>
            <li><Icon name="school" size={16} /> Near major campuses</li>
            <li><Icon name="check" size={16} /> No online booking fees</li>
          </ul>
        </div>
      </section>

      <section className="content-section listings-section" aria-labelledby="results-title">
        <div className="section-heading">
          <div className="results-title">
            <h2 id="results-title">{campus ? `Places near ${campus.short}` : 'Places to stay'}</h2>
            {!loading && <span className="result-count">{hasMore ? `${listings.length}+ places` : plural(listings.length, 'place')}</span>}
          </div>
          {campus && <button className="text-button clear-near" onClick={() => changeCampus('')}>Clear university</button>}
          <div className="view-switch" role="group" aria-label="Show results as">
            <button aria-pressed={view === 'list'} onClick={() => changeView('list')}><Icon name="list" size={16} /> List</button>
            <button aria-pressed={view === 'map'} onClick={() => changeView('map')}><Icon name="map" size={16} /> Map</button>
          </div>
        </div>
        <SearchControls filters={search} onChange={applyNow} />
        {showMap && <>
          <Suspense fallback={<div className="listing-map listing-map-browse map-loading" />}>
            <ListingMap variant="browse" listings={listings} onOpen={openListing} campus={campus} />
          </Suspense>
          <p className="map-note">
            Pins show the building when the owner has pinned it, otherwise the centre of its area.
            {unplaced > 0 && ` ${plural(unplaced, 'place')} with an area we can’t map ${unplaced === 1 ? 'is' : 'are'} only in the list.`}
          </p>
        </>}
        {campus && listings.length > 0 && <p className="map-note near-note">{appliedSearch.sort ? 'Distances are' : 'Nearest first,'} measured in a straight line from {campus.name} to each building, or to the centre of its area if the owner hasn’t pinned it. Places we can’t map aren’t included.</p>}
        {!showMap && (listings.length === 0 && !loading
          ? <div className="empty-state"><div className="empty-icon"><Icon name="search" size={24} /></div><h3>No places match your search</h3><p>{extraFilterCount(appliedSearch) > 0 ? 'Try removing a filter or two.' : campus ? `Try a wider distance from ${campus.short}, or a different budget.` : 'Try a different area or a wider budget.'}</p>{hasFilters(appliedSearch) && <button className="button button-secondary" onClick={() => applyNow(emptySearch)}>Clear all filters</button>}</div>
          : <div className="listing-grid">{listings.map((listing) => (
            <article className="listing-card" key={listing.id}>
              <button className="listing-image" onClick={() => openListing(listing)} aria-label={`View ${listing.title}`} tabIndex={-1}>
                <ListingCover listing={listing} />
                <span className="verified-chip"><Icon name="shield" size={14} /> Verified</span>
              </button>
              <div className="listing-card-body">
                <div className="listing-card-top"><span className="listing-type">{listing.accommodation_type}</span><span className="listing-location"><Icon name="pin" size={14} /><span>{listing.area}</span></span></div>
                <h3><button className="listing-title" title={listing.title} onClick={() => openListing(listing)}>{listing.title}</button></h3>
                {listing.distance_m != null && campus && <p className="listing-distance"><Icon name="school" size={14} /> {distance(listing.distance_m)} from {campus.short}</p>}
                <p className="listing-capacity">{plural(listing.rooms?.length ?? listing.bedrooms, 'room')} · {plural(listing.capacity, 'seat')}</p>
                <div className="listing-card-bottom">
                  <p className="listing-price"><strong>{money(listing.rent_per_month)}</strong> / seat / month</p>
                  <RatingBadge listing={listing} />
                </div>
              </div>
            </article>
          ))}</div>)}
        {hasMore && (
          <div className="show-more">
            <button className="button button-secondary" onClick={() => void showMore()} disabled={loadingMore}>
              {loadingMore ? 'Loading…' : 'Show more places'}
            </button>
          </div>
        )}
      </section>
    </>
  )
}
