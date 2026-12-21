// Shared MapLibre setup. Import maps only from lazily loaded modules: the library is large.
import { setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import 'maplibre-gl/dist/maplibre-gl.css'

// Bundling moves MapLibre's worker file, so tell MapLibre where it ended up.
setWorkerUrl(workerUrl)

// Free vector tiles from OpenFreeMap (openfreemap.org), drawn from OpenStreetMap data; no key needed.
export const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
export const LAHORE: [number, number] = [74.33, 31.5]
// Matches the backend's limits for a pin (models/listing.py, LAHORE_BOUNDS).
export const LAHORE_BOUNDS = { lat: [31.2, 31.75], lng: [73.95, 74.6] } as const

export function insideLahore(lat: number, lng: number) {
  return lat >= LAHORE_BOUNDS.lat[0] && lat <= LAHORE_BOUNDS.lat[1] && lng >= LAHORE_BOUNDS.lng[0] && lng <= LAHORE_BOUNDS.lng[1]
}
