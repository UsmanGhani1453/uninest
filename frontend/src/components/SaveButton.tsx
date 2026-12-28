import type { Listing } from '../api/client'
import { useApp } from '../app-context'
import { flyToSaved } from '../motion'
import { Icon } from './Icon'

/** Lets students keep a place for later. Signed-out visitors are asked to sign in; owners and admins don't see it, and samples can't be saved. */
export function SaveButton({ listing, long = false }: { listing: Listing; long?: boolean }) {
  const { session, savedIds, toggleSaved } = useApp()
  if (listing.is_sample || (session && session.user.role !== 'student')) return null
  const saved = savedIds?.has(listing.id) ?? false
  const label = saved ? 'Saved' : 'Save'

  return (
    <button
      type="button"
      className={`${long ? 'button button-secondary button-small' : 'icon-button card-save'} save-button${saved ? ' is-saved' : ''}`}
      aria-pressed={saved}
      aria-label={`${label} ${listing.title}`}
      title={saved ? 'Remove from saved places' : 'Save this place'}
      // Until the saved places have loaded, a click couldn't know whether to add or remove.
      disabled={session !== null && savedIds === null}
      onClick={(event) => {
        if (savedIds && !saved) {
          const card = event.currentTarget.closest('.listing-card')
          flyToSaved(card ? card.querySelector<HTMLImageElement>('.listing-image img') : document.querySelector<HTMLImageElement>('.photo-grid img'))
        }
        toggleSaved(listing)
      }}
    >
      <Icon name="heart" size={long ? 16 : 20} />
      {long && label}
    </button>
  )
}
