import { useId, useState } from 'react'
import { AMENITY_FILTERS, extraFilterCount, noExtraFilters } from '../search'
import type { SearchFilters } from '../search'
import { Icon } from './Icon'

const RATINGS = [{ value: '', label: 'Any' }, { value: '3', label: '3+' }, { value: '4', label: '4+' }, { value: '4.5', label: '4.5+' }]
const ROOMS = [{ value: '', label: 'Any' }, { value: 'single', label: 'Single room' }, { value: 'shared', label: 'Shared room' }] as const

/** Sort menu and extra filters above the results. Every change applies straight away. */
export function SearchControls({ filters, onChange }: {
  filters: SearchFilters
  onChange: (change: Partial<SearchFilters>) => void
}) {
  const panelId = useId()
  const count = extraFilterCount(filters)
  const [open, setOpen] = useState(false)

  function toggleAmenity(amenity: string) {
    onChange({
      amenities: filters.amenities.includes(amenity)
        ? filters.amenities.filter((item) => item !== amenity)
        : [...filters.amenities, amenity],
    })
  }

  return (
    <div className="search-controls">
      <div className="search-controls-row">
        <button className={count > 0 ? 'filter-toggle active' : 'filter-toggle'} aria-expanded={open} aria-controls={panelId} onClick={() => setOpen(!open)}>
          <Icon name="filter" size={16} /> Filters{count > 0 && ` (${count})`}
        </button>
        <label className="sort-field">
          <span>Sort by</span>
          <select value={filters.sort} onChange={(event) => onChange({ sort: event.target.value })}>
            <option value="">{filters.near ? 'Nearest first' : 'Newest first'}</option>
            {filters.near && <option value="newest">Newest first</option>}
            <option value="price_low">Price: low to high</option>
            <option value="price_high">Price: high to low</option>
            <option value="rating">Highest rated</option>
          </select>
        </label>
        {count > 0 && <button className="text-button" onClick={() => onChange(noExtraFilters)}>Clear filters</button>}
      </div>
      <div id={panelId} className="filter-panel" hidden={!open}>
        <fieldset>
          <legend>Room</legend>
          <div className="filter-chips">
            {ROOMS.map(({ value, label }) => <button key={value} className="filter-chip" aria-pressed={filters.room === value} onClick={() => onChange({ room: value })}>{label}</button>)}
          </div>
        </fieldset>
        <fieldset>
          <legend>Student rating</legend>
          <div className="filter-chips">
            {RATINGS.map(({ value, label }) => <button key={value} className="filter-chip" aria-pressed={filters.min_rating === value} onClick={() => onChange({ min_rating: value })}>{value && <Icon name="star" size={14} />}{label}</button>)}
          </div>
        </fieldset>
        <fieldset>
          <legend>Must have</legend>
          <div className="filter-chips">
            {AMENITY_FILTERS.map(({ value, label }) => <button key={value} className="filter-chip" aria-pressed={filters.amenities.includes(value)} onClick={() => toggleAmenity(value)}>{label}</button>)}
          </div>
        </fieldset>
      </div>
    </div>
  )
}
