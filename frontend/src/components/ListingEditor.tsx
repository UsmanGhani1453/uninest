import type { Dispatch, FormEvent, SetStateAction } from 'react'
import { api, listingImageUrl } from '../api/client'
import { useApp } from '../app-context'
import { messageOf } from '../format'
import { emptyListingDraft, formToPayload } from '../listing-form'
import type { ListingDraft, ListingForm } from '../listing-form'

const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const MAX_IMAGE_BYTES = 5 * 1024 * 1024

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
      showError('Choose JPEG, PNG, or WebP images that are 5 MB or smaller.')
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
      const uploadedImageUrls = await Promise.all(newImages.map((file) => api.uploadListingImage(token, file)))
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
      <div className="panel-heading"><div><span className="eyebrow">{editing ? 'UPDATE PROPERTY' : 'ADD A PROPERTY'}</span><h2>{editing ? 'Edit your listing' : 'List a place'}</h2></div></div>
      <form className="stacked-form listing-form" onSubmit={submit}>
        <label>Listing title<input value={form.title} onChange={(event) => updateForm({ title: event.target.value })} minLength={5} maxLength={140} required placeholder="A welcoming room near campus" /></label>
        <label>Description<textarea value={form.description} onChange={(event) => updateForm({ description: event.target.value })} minLength={20} maxLength={5000} rows={4} required placeholder="Tell students what makes this place special" /></label>
        <div className="form-row">
          <label>Property type<select value={form.accommodation_type} onChange={(event) => updateForm({ accommodation_type: event.target.value as ListingForm['accommodation_type'] })}><option value="hostel">Hostel</option><option value="apartment">Apartment</option><option value="room">Room</option></select></label>
          <label>Area<input value={form.area} onChange={(event) => updateForm({ area: event.target.value })} minLength={2} maxLength={100} required placeholder="Johar Town" /></label>
        </div>
        <label>Street address<input value={form.address} onChange={(event) => updateForm({ address: event.target.value })} minLength={5} maxLength={500} required placeholder="Street address, Lahore" /></label>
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
          <button className="button button-outline button-small add-room" type="button" onClick={addRoom}>+ Add another room</button>
        </fieldset>
        <label>Nearby universities <small>Separate multiple values with commas</small><input value={form.university_names} onChange={(event) => updateForm({ university_names: event.target.value })} placeholder="UOL, GCU" /></label>
        <label>Amenities <small>Separate multiple values with commas</small><input value={form.amenities} onChange={(event) => updateForm({ amenities: event.target.value })} placeholder="WiFi, laundry, furnished" /></label>
        <label>Property photos <small>Choose JPEG, PNG, or WebP images (5 MB max each)</small><input type="file" accept="image/jpeg,image/png,image/webp" multiple disabled={loading} onChange={(event) => { selectImages(event.currentTarget.files); event.currentTarget.value = '' }} /></label>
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
          {editing && <button className="button button-outline" type="button" onClick={() => onDraftChange(emptyListingDraft)}>Cancel edit</button>}
        </div>
        <p className="form-footnote">New or edited listings need admin verification before they appear publicly.</p>
      </form>
    </section>
  )
}
