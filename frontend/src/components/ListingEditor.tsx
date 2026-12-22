import { lazy, Suspense, useEffect, useState } from 'react'
import type { Dispatch, FormEvent, SetStateAction } from 'react'
import { api, listingImageUrl } from '../api/client'
import type { AreaPoint } from '../api/client'
import { useApp } from '../app-context'
import { messageOf } from '../format'
import { Icon } from './Icon'
import { emptyListingDraft, formToPayload } from '../listing-form'
import type { ListingDraft, ListingForm } from '../listing-form'
import { prepareListingPhoto } from '../photos'

// The map library is large, so the pin map loads only with the form.
const PinPicker = lazy(() => import('./PinPicker'))

const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
// Photos are shrunk before upload; this only stops files too big for a phone to open.
const MAX_IMAGE_BYTES = 25 * 1024 * 1024

type ListingEditorProps = {
  token: string
  draft: ListingDraft
  onDraftChange: Dispatch<SetStateAction<ListingDraft>>
  onSaved: () => void
}

/** Create or edit a listing. The draft lives in App so unsaved input survives navigation. */
export function ListingEditor({ token, draft, onDraftChange, onSaved }: ListingEditorProps) {
  const { loading, setLoading, showError, showNotice, clearError } = useApp()
  const { form, newImages, editing } = draft
  const [areas, setAreas] = useState<AreaPoint[]>([])

  useEffect(() => {
    let active = true
    // Suggestions only: if they fail to load, owners can still type any area.
    api.areas().then((result) => { if (active) setAreas(result.areas) }).catch(() => {})
    return () => {
      active = false
    }
  }, [])

  const matchedArea = areas.find((area) => area.name.toLowerCase() === form.area.trim().toLowerCase()) ?? null
  const areaHint = form.pin
    ? { ok: true, text: 'Shown on the map at your pin' }
    : matchedArea
      ? { ok: true, text: 'Shown at the centre of this area. Pin your building below for exact distances.' }
      : { ok: false, text: 'Pick a suggestion, or pin your building below, to show your place on the map' }

  function updateForm(change: Partial<ListingForm>) {
    onDraftChange((current) => ({ ...current, form: { ...current.form, ...change } }))
  }

  function updateRoom(index: number, change: Partial<ListingForm['rooms'][number]>) {
    onDraftChange((current) => ({
      ...current,
      form: {
        ...current.form,
        rooms: current.form.rooms.map((room, roomIndex) => roomIndex === index ? { ...room, ...change } : room),
      },
    }))
  }

  function addRoom() {
    onDraftChange((current) => ({
      ...current,
      form: {
        ...current.form,
        rooms: [...current.form.rooms, { name: `Room ${current.form.rooms.length + 1}`, seat_count: '2' }],
      },
    }))
  }

  function removeRoom(index: number) {
    onDraftChange((current) => ({
      ...current,
      form: { ...current.form, rooms: current.form.rooms.filter((_, roomIndex) => roomIndex !== index) },
    }))
  }

  function selectImages(files: FileList | null) {
    if (!files) return
    const selected = Array.from(files)
    if (selected.some((file) => !IMAGE_TYPES.includes(file.type) || file.size > MAX_IMAGE_BYTES)) {
      showError('Choose JPEG, PNG, or WebP images that are 25 MB or smaller.')
      return
    }
    clearError()
    onDraftChange((current) => ({ ...current, newImages: [...current.newImages, ...selected] }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoading(true)
    clearError()
    try {
      const uploadedImageUrls: string[] = []
      // One at a time: opening several large photos at once can be too much for a phone.
      for (const file of newImages) uploadedImageUrls.push(await api.uploadListingImage(token, await prepareListingPhoto(file)))
      const imageUrls = [...form.image_urls, ...uploadedImageUrls]
      if (uploadedImageUrls.length > 0) {
        // Keep uploaded photos in the form, so a failed save doesn't upload them again.
        onDraftChange((current) => ({ ...current, form: { ...current.form, image_urls: imageUrls }, newImages: [] }))
      }
      const payload = formToPayload(form, imageUrls)
      if (editing) {
        const updated = await api.updateListing(token, editing.id, payload)
        showNotice(updated.is_verified ? 'Listing saved. No changes needed review.' : 'Listing updated and sent for admin review.')
      } else {
        await api.createListing(token, payload)
        showNotice('Listing submitted. It will be public after admin verification.')
      }
      onDraftChange(emptyListingDraft)
      onSaved()
    } catch (error) {
      showError(messageOf(error, 'Unable to save the listing.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="panel listing-form-panel">
      <div className="panel-heading"><div><h2>{editing ? 'Edit listing' : 'Add a listing'}</h2><p className="muted">{editing ? editing.title : 'New listings appear after an admin verifies them.'}</p></div></div>
      <form className="stacked-form listing-form" onSubmit={submit}>
        <label>Listing title<input value={form.title} onChange={(event) => updateForm({ title: event.target.value })} minLength={5} maxLength={140} required placeholder="A welcoming room near campus" /></label>
        <label>Description<textarea value={form.description} onChange={(event) => updateForm({ description: event.target.value })} minLength={20} maxLength={5000} rows={4} required placeholder="Tell students what makes this place special" /></label>
        <div className="form-row">
          <label>Property type<select value={form.accommodation_type} onChange={(event) => updateForm({ accommodation_type: event.target.value as ListingForm['accommodation_type'] })}><option value="hostel">Hostel</option><option value="apartment">Apartment</option><option value="room">Room</option></select></label>
          <label>Area<input value={form.area} onChange={(event) => updateForm({ area: event.target.value })} list="lahore-areas" autoComplete="off" minLength={2} maxLength={100} required placeholder="Johar Town" />{form.area.trim().length >= 2 && areas.length > 0 && <small className={areaHint.ok ? 'area-hint area-hint-ok' : 'area-hint'}>{areaHint.text}</small>}</label>
          <datalist id="lahore-areas">{areas.map((area) => <option key={area.name} value={area.name} />)}</datalist>
        </div>
        <label>Street address<input value={form.address} onChange={(event) => updateForm({ address: event.target.value })} minLength={5} maxLength={500} required placeholder="Street address, Lahore" /></label>
        <fieldset className="pin-editor">
          <legend>Pin your building <small>Optional</small></legend>
          <p className="muted">Click the map where your building is, then drag the pin to adjust. Students see the pin, and distances to campuses and transport are measured from it.{editing?.is_verified ? ' Changing the pin sends the listing for review again.' : ''}</p>
          <Suspense fallback={<div className="pin-picker-map map-loading" />}>
            {/* A fresh map per listing, so it opens on that listing's pin. */}
            <PinPicker key={editing?.id ?? 'new'} pin={form.pin} onChange={(pin) => updateForm({ pin })} areaCenter={matchedArea} disabled={loading} />
          </Suspense>
        </fieldset>
        <div className="form-row">
          <label>Monthly rent per seat (PKR)<input type="number" min="1" step="1" value={form.rent_per_month} onChange={(event) => updateForm({ rent_per_month: event.target.value })} required /></label>
          <label>Security deposit per seat (PKR)<input type="number" min="0" step="1" value={form.security_deposit} onChange={(event) => updateForm({ security_deposit: event.target.value })} /></label>
        </div>
        <div className="form-row"><label>Bathrooms in property<input type="number" min="1" value={form.bathrooms} onChange={(event) => updateForm({ bathrooms: event.target.value })} required /></label></div>
        <fieldset className="room-editor">
          <legend>Room inventory</legend>
          <p className="muted">Add each room and the number of bookable seats it contains.</p>
          {form.rooms.map((room, index) => (
            <div className="room-editor-row" key={room.id ?? `room-${index}`}>
              <label>Room name<input value={room.name} maxLength={80} onChange={(event) => updateRoom(index, { name: event.target.value })} required /></label>
              <label>Seats<input type="number" min="1" max="100" value={room.seat_count} onChange={(event) => updateRoom(index, { seat_count: event.target.value })} required /></label>
              {form.rooms.length > 1 && <button className="text-button remove-room" type="button" onClick={() => removeRoom(index)}>Remove</button>}
            </div>
          ))}
          <button className="button button-secondary button-small add-room" type="button" onClick={addRoom}><Icon name="plus" size={16} /> Add room</button>
        </fieldset>
        <label>Nearby universities <small>Separate multiple values with commas</small><input value={form.university_names} onChange={(event) => updateForm({ university_names: event.target.value })} placeholder="UOL, GCU" /></label>
        <label>Amenities <small>Separate multiple values with commas</small><input value={form.amenities} onChange={(event) => updateForm({ amenities: event.target.value })} placeholder="WiFi, laundry, furnished" /></label>
        <label>Property photos <small>Choose JPEG, PNG, or WebP images (25 MB max each)</small><input type="file" accept="image/jpeg,image/png,image/webp" multiple disabled={loading} onChange={(event) => { selectImages(event.currentTarget.files); event.currentTarget.value = '' }} /></label>
        {(form.image_urls.length > 0 || newImages.length > 0) && <div className="listing-image-previews">
          {form.image_urls.map((imageUrl, index) => (
            <div className="listing-image-preview" key={`${imageUrl}-${index}`}>
              <img src={listingImageUrl(imageUrl)} alt={`Property photo ${index + 1}`} />
              <button className="text-button" type="button" disabled={loading} onClick={() => updateForm({ image_urls: form.image_urls.filter((_, imageIndex) => imageIndex !== index) })}>Remove</button>
            </div>
          ))}
          {newImages.map((image, index) => (
            <div className="listing-image-file" key={`${image.name}-${image.lastModified}-${index}`}>
              <span>{image.name}</span>
              <button className="text-button" type="button" disabled={loading} onClick={() => onDraftChange((current) => ({ ...current, newImages: current.newImages.filter((_, imageIndex) => imageIndex !== index) }))}>Remove</button>
            </div>
          ))}
        </div>}
        <div className="form-actions">
          <button className="button button-primary" disabled={loading}>{loading ? 'Saving…' : editing ? 'Save changes' : 'Submit for review'}</button>
          {editing && <button className="button button-secondary" type="button" onClick={() => onDraftChange(emptyListingDraft)}>Cancel edit</button>}
        </div>
      </form>
    </section>
  )
}
