export type SearchFilters = {
  q: string
  area: string
  min_rent: string
  max_rent: string
  type: string
  /** A campus name from the API's list; results then come nearest first. */
  near: string
  /** Kilometres from `near`, or '' for any distance. */
  within_km: string
  room: '' | 'single' | 'shared'
  /** Lowest average rating to show, or ''. */
  min_rating: string
  /** Values from AMENITY_FILTERS; places must have all of them. */
  amenities: string[]
  /** '' is the usual order: nearest first with a campus, otherwise newest first. */
  sort: string
}

/** The API recognises each of these however the owner typed it, for example "wi-fi" or "Internet". */
export const AMENITY_FILTERS = [
  { value: 'wifi', label: 'WiFi' },
  { value: 'meals', label: 'Meals' },
  { value: 'laundry', label: 'Laundry' },
  { value: 'air_conditioning', label: 'Air conditioning' },
  { value: 'furnished', label: 'Furnished' },
  { value: 'attached_bath', label: 'Attached bath' },
  { value: 'power_backup', label: 'Power backup' },
  { value: 'kitchen', label: 'Kitchen' },
  { value: 'parking', label: 'Parking' },
  { value: 'security', label: 'Security' },
]

/** The filters behind the "Filters" button, all cleared. */
export const noExtraFilters = { type: '', area: '', min_rent: '', room: '', min_rating: '', amenities: [] } satisfies Partial<SearchFilters>

export const emptySearch: SearchFilters = { q: '', max_rent: '', near: '', within_km: '', ...noExtraFilters, sort: '' }

export function searchParams(filters: SearchFilters) {
  const params = new URLSearchParams()
  if (filters.q.trim()) params.set('q', filters.q.trim())
  if (filters.area.trim()) params.set('area', filters.area.trim())
  if (filters.min_rent) params.set('min_rent', filters.min_rent)
  if (filters.max_rent) params.set('max_rent', filters.max_rent)
  if (filters.type) params.set('accommodation_type', filters.type)
  if (filters.near) {
    params.set('near', filters.near)
    if (filters.within_km) params.set('within_km', filters.within_km)
  }
  if (filters.room) params.set('room', filters.room)
  if (filters.min_rating) params.set('min_rating', filters.min_rating)
  for (const amenity of filters.amenities) params.append('amenities', amenity)
  if (filters.sort) params.set('sort', filters.sort)
  return params
}

/** Rent fields keep digits only, so "15,000" becomes 15000 instead of an error. */
export function digitsOnly(value: string) {
  return value.replace(/\D/g, '')
}

/** How many filters behind the "Filters" button are on. */
export function extraFilterCount(filters: SearchFilters) {
  return [filters.type, filters.area.trim(), filters.min_rent, filters.room].filter(Boolean).length + Number(filters.min_rating !== '') + filters.amenities.length
}

/** Whether anything narrows the results; sorting doesn't. */
export function hasFilters(filters: SearchFilters) {
  return searchParams({ ...filters, sort: '' }).size > 0
}
