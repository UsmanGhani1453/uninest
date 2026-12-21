export type SearchFilters = { q: string; area: string; min_rent: string; max_rent: string; type: string }

export const emptySearch: SearchFilters = { q: '', area: '', min_rent: '', max_rent: '', type: '' }

export function searchParams(filters: SearchFilters) {
  const params = new URLSearchParams()
  if (filters.q.trim()) params.set('q', filters.q.trim())
  if (filters.area.trim()) params.set('area', filters.area.trim())
  if (filters.min_rent) params.set('min_rent', filters.min_rent)
  if (filters.max_rent) params.set('max_rent', filters.max_rent)
  if (filters.type) params.set('accommodation_type', filters.type)
  return params
}
