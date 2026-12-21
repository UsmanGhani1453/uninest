import { useEffect, useRef, useState } from 'react'
import { LngLatBounds, MapLibreMap, Marker, NavigationControl, setWorkerUrl } from 'maplibre-gl'
import type { GeoJSONSourceSpecification } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import 'maplibre-gl/dist/maplibre-gl.css'
import type { Listing, ListingLocation, University } from '../api/client'
import { money } from '../format'
import { ListingCover } from './ListingCover'
import { RatingBadge } from './Reviews'

// Bundling moves MapLibre's worker file, so tell MapLibre where it ended up.
setWorkerUrl(workerUrl)

// Free vector tiles from OpenFreeMap (openfreemap.org), drawn from OpenStreetMap data; no key needed.
const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
const LAHORE: [number, number] = [74.33, 31.5]

type Located = Listing & { location: ListingLocation }

function located(listings: Listing[]): Located[] {
  return listings.filter((listing): listing is Located => Boolean(listing.location))
}

/** Listings in one area share its point, so spread them on a small ring to keep every pin clickable. */
function spread(listings: Located[]): [Located, [number, number]][] {
  const groups = new Map<string, Located[]>()
  for (const listing of listings) {
    const key = `${listing.location.lat},${listing.location.lng}`
    groups.set(key, [...(groups.get(key) ?? []), listing])
  }
  return [...groups.values()].flatMap((group) => group.map((listing, index): [Located, [number, number]] => {
    const { lat, lng } = listing.location
    if (group.length === 1) return [listing, [lng, lat]]
    const angle = (2 * Math.PI * index) / group.length
    return [listing, [lng + 0.0016 * Math.cos(angle), lat + 0.0013 * Math.sin(angle)]]
  }))
}

/** A circle of `metres` around a point, as GeoJSON, to show that a location is approximate. */
function circle({ lat, lng }: ListingLocation, metres: number): GeoJSONSourceSpecification['data'] {
  const points = Array.from({ length: 49 }, (_, i) => {
    const angle = (i / 48) * 2 * Math.PI
    return [lng + (metres / (111_320 * Math.cos((lat * Math.PI) / 180))) * Math.cos(angle), lat + (metres / 110_540) * Math.sin(angle)]
  })
  return { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [points] } }
}

function shortPrice(rent: number) {
  return rent >= 1000 ? `Rs ${Math.round(rent / 100) / 10}k` : `Rs ${rent}`
}

type ListingMapProps =
  | { variant: 'browse'; listings: Listing[]; onOpen: (listing: Listing) => void; campus?: University | null }
  | { variant: 'detail'; listing: Listing & { location: ListingLocation } }

export default function ListingMap(props: ListingMapProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MapLibreMap | null>(null)
  const [selected, setSelected] = useState<Listing | null>(null)
  const [failed, setFailed] = useState(false)
  const detail = props.variant === 'detail' ? props.listing : null
  const listings = props.variant === 'browse' ? props.listings : null
  const campus = props.variant === 'browse' ? props.campus ?? null : null
  // The map is created once; a detail map is keyed by listing, so its first listing is the one it shows.
  const initialDetail = useRef(detail)

  useEffect(() => {
    const detail = initialDetail.current
    if (!containerRef.current) return
    const map = new MapLibreMap({
      container: containerRef.current,
      style: STYLE_URL,
      center: detail ? [detail.location.lng, detail.location.lat] : LAHORE,
      zoom: detail ? 13.6 : 11,
      attributionControl: { compact: true },
      // On a listing page, scrolling the page shouldn't zoom the map.
      cooperativeGestures: Boolean(detail),
    })
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    map.on('error', (event) => {
      if (!map.loaded() && /style|fetch|network/i.test(String(event.error?.message))) setFailed(true)
    })
    if (detail) {
      map.on('load', () => {
        map.addSource('approximate', { type: 'geojson', data: circle(detail.location, 450) })
        map.addLayer({ id: 'approximate-fill', type: 'fill', source: 'approximate', paint: { 'fill-color': '#1f5fbf', 'fill-opacity': 0.12 } })
        map.addLayer({ id: 'approximate-line', type: 'line', source: 'approximate', paint: { 'line-color': '#1f5fbf', 'line-width': 2, 'line-opacity': 0.6 } })
      })
    }
    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [])

  // Browse: one price pin per listing, refitted when the results change.
  useEffect(() => {
    const map = mapRef.current
    if (!map || !listings) return
    const placed = spread(located(listings))
    const markers = placed.map(([listing, point]) => {
      const element = document.createElement('button')
      element.type = 'button'
      element.className = 'map-price-pin'
      element.dataset.listingId = listing.id
      element.textContent = shortPrice(listing.rent_per_month)
      element.setAttribute('aria-label', `${listing.title}, ${money(listing.rent_per_month)} per seat`)
      element.addEventListener('click', (event) => {
        event.stopPropagation()
        setSelected(listing)
      })
      return new Marker({ element }).setLngLat(point).addTo(map)
    })
    // In a "near my university" search, pin the campus too and keep it in view.
    if (campus) {
      const element = document.createElement('div')
      element.className = 'map-campus-pin'
      element.textContent = campus.short
      element.title = campus.name
      markers.push(new Marker({ element }).setLngLat([campus.lng, campus.lat]).addTo(map))
    }
    const points = [...placed.map(([, point]) => point), ...(campus ? [[campus.lng, campus.lat] as [number, number]] : [])]
    if (points.length > 0) {
      const bounds = points.reduce((box, point) => box.extend(point), new LngLatBounds(points[0], points[0]))
      map.fitBounds(bounds, { padding: 70, maxZoom: 13.5, duration: 0 })
    }
    // A new search may drop the listing whose card is open.
    setSelected((current) => (current && listings.some((listing) => listing.id === current.id) ? current : null))
    const deselect = () => setSelected(null)
    map.on('click', deselect)
    return () => {
      markers.forEach((marker) => marker.remove())
      map.off('click', deselect)
    }
  }, [listings, campus])

  // Detail: a home pin at the area's point.
  const pinLat = detail?.location.lat
  const pinLng = detail?.location.lng
  useEffect(() => {
    const map = mapRef.current
    if (!map || pinLat === undefined || pinLng === undefined) return
    const element = document.createElement('div')
    element.className = 'map-home-pin'
    element.setAttribute('aria-hidden', 'true')
    const marker = new Marker({ element }).setLngLat([pinLng, pinLat]).addTo(map)
    return () => {
      marker.remove()
    }
  }, [pinLat, pinLng])

  // Highlight the selected pin.
  useEffect(() => {
    const pins = containerRef.current?.querySelectorAll<HTMLElement>('.map-price-pin') ?? []
    pins.forEach((pin) => pin.classList.toggle('selected', pin.dataset.listingId === selected?.id))
  }, [selected])

  return (
    <div className={`listing-map listing-map-${props.variant}`}>
      <div ref={containerRef} className="listing-map-canvas" />
      {failed && <p className="map-fallback">The map couldn’t load. Check your connection and try again.</p>}
      {props.variant === 'browse' && selected && (
        <article className="map-card">
          <button className="map-card-close" aria-label="Close" onClick={() => setSelected(null)}>×</button>
          <button className="map-card-image" onClick={() => props.onOpen(selected)} tabIndex={-1} aria-hidden="true"><ListingCover listing={selected} /></button>
          <div className="map-card-body">
            <span className="listing-type">{selected.accommodation_type} · {selected.area}</span>
            <button className="listing-title" onClick={() => props.onOpen(selected)}>{selected.title}</button>
            <div className="listing-card-bottom">
              <p className="listing-price"><strong>{money(selected.rent_per_month)}</strong> / seat / month</p>
              <RatingBadge listing={selected} />
            </div>
          </div>
        </article>
      )}
    </div>
  )
}
