import { useId, useState } from 'react'
import { AMENITY_FILTERS, digitsOnly, extraFilterCount, noExtraFilters } from '../search'
import type { SearchFilters } from '../search'
import { Icon } from './Icon'

const RATINGS = [{ value: '', label: 'Any' }, { value: '3', label: '3+' }, { value: '4', label: '4+' }, { value: '4.5', label: '4.5+' }]
const TYPES = [{ value: '', label: 'Any' }, { value: 'hostel', label: 'Hostel' }, { value: 'apartment', label: 'Apartment' }, { value: 'room', label: 'Room' }]
const ROOMS = [{ value: '', label: 'Any' }, { value: 'single', label: 'Single room' }, { value: 'shared', label: 'Shared room' }] as const

/** Keyword search, sort menu and extra filters above the results. */
export function SearchControls({ filters, onType, onApply, onChange }: {
  filters: SearchFilters
  /** Typing in a text box, which searches only on Enter or on leaving the box. */
  onType: (change: Partial<SearchFilters>) => void
  onApply: () => void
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
        <form className="keyword-field" role="search" onSubmit={(event) => { event.preventDefault(); onApply() }}>
          <input value={filters.q} onChange={(event) => onType({ q: event.target.value })} placeholder="Search by place or keyword" aria-label="Search by place or keyword" />
          <button className="icon-button" type="submit" aria-label="Search"><Icon name="search" size={18} /></button>
        </form>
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
        <form className="filter-fields" onSubmit={(event) => { event.preventDefault(); onApply() }}>
          <label>Area<input value={filters.area} onChange={(event) => onType({ area: event.target.value })} onBlur={onApply} placeholder="Johar Town" /></label>
          <label>Lowest rent a month<input inputMode="numeric" value={filters.min_rent} onChange={(event) => onType({ min_rent: digitsOnly(event.target.value) })} onBlur={onApply} placeholder="Any" /></label>
          <button className="visually-hidden" tabIndex={-1}>Apply</button>
        </form>
        <fieldset>
          <legend>Type of place</legend>
          <div className="filter-chips">
            {TYPES.map(({ value, label }) => <button key={value} className="filter-chip" aria-pressed={filters.type === value} onClick={() => onChange({ type: value })}>{label}</button>)}
          </div>
        </fieldset>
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
