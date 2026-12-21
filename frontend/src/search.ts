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
}

export const emptySearch: SearchFilters = { q: '', area: '', min_rent: '', max_rent: '', type: '', near: '', within_km: '' }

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
  return params
}
