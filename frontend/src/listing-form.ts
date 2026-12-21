import type { Listing, MapPin } from './api/client'
import { splitList } from './format'

export type ListingForm = {
  title: string
  description: string
  accommodation_type: Listing['accommodation_type']
  rent_per_month: string
  security_deposit: string
  address: string
  area: string
  university_names: string
  amenities: string
  image_urls: string[]
  bathrooms: string
  rooms: Array<{ id?: string; name: string; seat_count: string }>
  /** The building's exact spot, or null to use the area's centre. */
  pin: MapPin | null
}

/** The owner's unsaved listing form; App keeps it so it survives leaving the dashboard. */
export type ListingDraft = {
  form: ListingForm
  newImages: File[]
  editing: Listing | null
}

export const emptyListingForm: ListingForm = {
  title: '',
  description: '',
  accommodation_type: 'hostel',
  rent_per_month: '',
  security_deposit: '0',
  address: '',
  area: '',
  university_names: '',
  amenities: '',
  image_urls: [],
  bathrooms: '1',
  rooms: [{ name: 'Room 1', seat_count: '2' }],
  pin: null,
}

export const emptyListingDraft: ListingDraft = { form: emptyListingForm, newImages: [], editing: null }

export function listingToForm(listing: Listing): ListingForm {
  return {
    title: listing.title,
    description: listing.description,
    accommodation_type: listing.accommodation_type,
    rent_per_month: String(listing.rent_per_month),
    security_deposit: String(listing.security_deposit),
    address: listing.address,
    area: listing.area,
    university_names: listing.university_names.join(', '),
    amenities: listing.amenities.join(', '),
    image_urls: listing.image_urls,
    bathrooms: String(listing.bathrooms),
    rooms: listing.rooms?.length
      ? listing.rooms.map((room) => ({ id: room.id, name: room.name, seat_count: String(room.seat_count) }))
      : [{ name: 'Room 1', seat_count: String(Math.max(listing.capacity, 1)) }],
    pin: listing.pin ?? null,
  }
}

export function formToPayload(form: ListingForm, imageUrls: string[]) {
  return {
    title: form.title,
    description: form.description,
    accommodation_type: form.accommodation_type,
    rent_per_month: Number(form.rent_per_month),
    security_deposit: Number(form.security_deposit || 0),
    address: form.address,
    area: form.area,
    city: 'Lahore',
    university_names: splitList(form.university_names),
    amenities: splitList(form.amenities),
    image_urls: imageUrls,
    bathrooms: Number(form.bathrooms),
    rooms: form.rooms.map((room) => ({
      ...(room.id ? { id: room.id } : {}),
      name: room.name,
      seat_count: Number(room.seat_count),
    })),
    pin: form.pin,
  }
}
