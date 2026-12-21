import type { NearbyKind, NearbyPlace } from '../api/client'
import { distance, walkTime } from '../format'
import { Icon } from './Icon'
import type { IconName } from './Icon'

const KINDS: { kind: NearbyKind; label: string; icon: IconName }[] = [
  { kind: 'university', label: 'University', icon: 'school' },
  { kind: 'metro', label: 'Metro or train station', icon: 'train' },
  { kind: 'park', label: 'Park', icon: 'tree' },
  { kind: 'hospital', label: 'Hospital', icon: 'hospital' },
  { kind: 'shopping', label: 'Shops', icon: 'bag' },
]

/** Nearest useful places to a listing's area, measured in a straight line from the area's centre. */
export function NearbyPlaces({ nearby }: { nearby: Partial<Record<NearbyKind, NearbyPlace>> }) {
  const rows = KINDS.filter(({ kind }) => nearby[kind])
  if (rows.length === 0) return null
  return (
    <ul className="nearby-list">
      {rows.map(({ kind, label, icon }) => {
        const place = nearby[kind]!
        const walk = walkTime(place.m)
        return (
          <li key={kind}>
            <span className="nearby-icon"><Icon name={icon} /></span>
            <span className="nearby-text">
              <strong>{place.name ?? label}</strong>
              {place.name && <span>{label}</span>}
            </span>
            <span className="nearby-distance">{distance(place.m)}{walk && <small>{walk}</small>}</span>
          </li>
        )
      })}
    </ul>
  )
}
