import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { api, listingImageUrl } from '../api/client'
import type { Listing, University } from '../api/client'
import { useApp } from '../app-context'
import { Icon } from '../components/Icon'
import { ListingCard } from '../components/ListingCard'
import { SearchControls } from '../components/SearchControls'
import { messageOf, plural } from '../format'
import { growPhoto } from '../motion'
import { digitsOnly, emptySearch, extraFilterCount, hasFilters, searchParams } from '../search'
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

type BrowsePageProps = {
  search: SearchFilters
  onSearchChange: (search: SearchFilters) => void
  appliedSearch: SearchFilters
  /** Runs the search; pass the filters when they changed in the same event, before state updates. */
  onApplySearch: (next?: SearchFilters) => void
}

const DISTANCES = ['2', '5', '10']
// One tap for the busiest campuses; the list in the search box has all of them.
const CHIPS = ['PU New Campus', 'UMT', 'UCP', 'UOL', 'LUMS', 'GCU', 'FCCU', 'UET']

// Kept from the first results, so searching or coming back doesn't change the photos at the top.
let heroPlaces: Listing[] = []

function HeroPhotos({ loading }: { loading: boolean }) {
  const { openListing } = useApp()
  if (heroPlaces.length === 0) {
    return loading ? <div className="hero-photos" aria-hidden="true"><div className="hero-photo" /><div className="hero-photo" /><div className="hero-photo" /></div> : null
  }
  return (
    <div className="hero-photos">
      {heroPlaces.map((listing) => (
        <button key={listing.id} className="hero-photo" aria-label={`View ${listing.title}`} onClick={(event) => growPhoto(event.currentTarget, () => openListing(listing))}>
          <img src={listingImageUrl(listing.image_urls[0])} alt="" />
        </button>
      ))}
    </div>
  )
}

export function BrowsePage({ search, onSearchChange, appliedSearch, onApplySearch }: BrowsePageProps) {
  const { session, loading, setLoading, showError, goTo, listProperty, openListing } = useApp()
  const [listings, setListings] = useState<Listing[]>([])
  const [hasMore, setHasMore] = useState(false)
  const [loadedOnce, setLoadedOnce] = useState(false)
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
  const chips = universities.filter((university) => CHIPS.includes(university.short) || university.name === search.near)
  const resultsRef = useRef<HTMLElement>(null)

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

  /** Runs the search for what was typed, unless nothing changed since the last one. */
  function applyTyped() {
    if (String(searchParams(search)) !== String(searchParams(appliedSearch))) onApplySearch()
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
        if (heroPlaces.length === 0) heroPlaces = page.items.filter((listing) => listing.image_urls.length > 0).slice(0, 3)
        if (active) {
          setListings(page.items)
          setHasMore(page.hasMore)
        }
      } catch (error) {
        if (active) showError(messageOf(error, 'Unable to load this page.'))
      } finally {
        if (active) {
          setLoading(false)
          setLoadedOnce(true)
        }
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
          <div className="hero-text">
            <h1><span>Find a room near your university</span></h1>
            <p>Hostels, flats and rooms for students in Lahore. See the rent, ask for a seat and message the owner in one place.</p>
            <form className="hero-search" role="search" onSubmit={(event) => { event.preventDefault(); applyTyped(); resultsRef.current?.scrollIntoView({ behavior: 'smooth' }) }}>
              <label className="hero-field">
                <span>I study at</span>
                <select value={search.near} onChange={(event) => changeCampus(event.target.value)}>
                  <option value="">Any university</option>
                  {universities.map((university) => <option key={university.name} value={university.name}>{university.name} ({university.short})</option>)}
                </select>
              </label>
              <label className="hero-field">
                <span>I can pay a month</span>
                <input inputMode="numeric" value={search.max_rent} onChange={(event) => onSearchChange({ ...search, max_rent: digitsOnly(event.target.value) })} placeholder="Any rent" />
              </label>
              <button className="button button-primary button-large">Find places</button>
            </form>
          </div>
          <HeroPhotos loading={!loadedOnce} />
        </div>
      </section>

      <section className="content-section listings-section" aria-labelledby="results-title" ref={resultsRef}>
        <div className="section-heading">
          <div className="results-title">
            <h2 id="results-title">{campus ? `Places near ${campus.short}` : 'Places for students'}</h2>
            {loadedOnce && !loading && <span className="result-count">{hasMore ? `${listings.length}+ places` : plural(listings.length, 'place')}</span>}
          </div>
          <div className="view-switch" role="group" aria-label="Show results as">
            <button aria-pressed={view === 'list'} onClick={() => changeView('list')}><Icon name="list" size={16} /> List</button>
            <button aria-pressed={view === 'map'} onClick={() => changeView('map')}><Icon name="map" size={16} /> Map</button>
          </div>
        </div>
        {listings.length > 0 && listings.every((listing) => listing.is_sample) && <p className="sample-note">These are samples that show how a listing looks. They are not real places to rent.</p>}
        <div className="campus-chips" role="group" aria-label="University">
          <button className="campus-chip" aria-pressed={!search.near} onClick={() => changeCampus('')}>All universities</button>
          {chips.map((university) => <button key={university.name} className="campus-chip" aria-pressed={search.near === university.name} title={university.name} onClick={() => changeCampus(university.name)}>{university.short}</button>)}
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
        <SearchControls filters={search} onType={(change) => onSearchChange({ ...search, ...change })} onApply={applyTyped} onChange={applyNow} />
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
        {!loadedOnce && <div className="listing-grid listing-grid-lead" aria-hidden="true">{Array.from({ length: 5 }, (_, index) => (
          <div className="listing-card card-loading" key={index}><div className="listing-image" /><div className="bar" /><div className="bar" /></div>
        ))}</div>}
        {loadedOnce && !showMap && (listings.length === 0 && !loading
          ? <div className="empty-state"><div className="empty-icon"><Icon name="search" size={24} /></div><h3>No places match your search</h3><p>{extraFilterCount(appliedSearch) > 0 ? 'Try removing a filter or two.' : campus ? `Try a wider distance from ${campus.short}, or a different budget.` : 'Try a different area or a wider budget.'}</p>{hasFilters(appliedSearch) && <button className="button button-secondary" onClick={() => applyNow(emptySearch)}>Clear all filters</button>}</div>
          : <div className="listing-grid listing-grid-lead">{listings.map((listing) => (
            <ListingCard key={listing.id} listing={listing} campus={campus} />
          ))}</div>)}
        {hasMore && (
          <div className="show-more">
            <button className="button button-secondary" onClick={() => void showMore()} disabled={loadingMore}>
              {loadingMore ? 'Loading…' : 'Show more places'}
            </button>
          </div>
        )}
      </section>

      <section className="how-band" aria-labelledby="how-title">
        <div className="band-inner">
          <div>
            <h2 id="how-title">From first look to moving in</h2>
            <p>You can message an owner without showing your phone number or email.</p>
          </div>
          <ol className="how-steps">
            <li><div><h3>Find a place you like</h3><p>Search by university, area and rent, and see the photos and rooms.</p></div></li>
            <li><div><h3>Request a seat</h3><p>Choose the date you want to move in and how long you want to stay.</p></div></li>
            <li><div><h3>The owner answers</h3><p>When they approve, you get a seat and see their phone number and email. A request with no answer closes by itself after 7 days.</p></div></li>
            <li><div><h3>Pay the owner directly</h3><p>UniNest does not take your rent. The owner can record your payments so you both see them.</p></div></li>
          </ol>
        </div>
      </section>

      {(!session || session.user.role === 'owner') && (
        <section className="owner-band" aria-labelledby="owner-title">
          <div className="band-inner">
            <div>
              <h2 id="owner-title">Have rooms to rent to students?</h2>
              <p>Add your photos, rooms and rent. We check each listing before students see it. Listing is free at the moment.</p>
            </div>
            <button className="button button-dark button-large" onClick={() => session ? goTo('owner') : listProperty()}>List your property</button>
          </div>
        </section>
      )}
    </>
  )
}
