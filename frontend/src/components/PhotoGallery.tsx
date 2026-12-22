import { useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { listingImageUrl } from '../api/client'
import type { Listing } from '../api/client'
import { plural } from '../format'
import { Icon } from './Icon'
import { ListingCover } from './ListingCover'

/** A listing's photos: up to five tiles, and a full-screen viewer for all of them. */
export function PhotoGallery({ listing }: { listing: Listing }) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [failed, setFailed] = useState<string[]>([])
  const [index, setIndex] = useState(0)

  // Leave out photos that don't load, so the grid has no broken tiles.
  const photos = [...new Set(listing.image_urls)].filter((url) => !failed.includes(url))
  if (photos.length === 0) {
    return <div className="detail-image"><ListingCover listing={{ ...listing, image_urls: [] }} detail /></div>
  }

  const tileCount = photos.length >= 5 ? 5 : Math.min(photos.length, 3)
  const current = Math.min(index, photos.length - 1)
  const markFailed = (url: string) => setFailed((urls) => urls.includes(url) ? urls : [...urls, url])

  function open(at: number) {
    setIndex(at)
    dialogRef.current?.showModal()
  }

  function step(by: number) {
    setIndex((current + by + photos.length) % photos.length)
  }

  function onKeyDown(event: KeyboardEvent) {
    if (photos.length < 2) return
    if (event.key === 'ArrowRight') step(1)
    if (event.key === 'ArrowLeft') step(-1)
  }

  return (
    <>
      <div className={`detail-image photo-grid photo-grid-${tileCount}`}>
        {photos.slice(0, tileCount).map((url, position) => (
          <button key={url} type="button" onClick={() => open(position)} aria-label={`Open photo ${position + 1} of ${photos.length}`}>
            <img src={listingImageUrl(url)} alt={`${listing.title}, photo ${position + 1}`} onError={() => markFailed(url)} />
          </button>
        ))}
        {photos.length > 1 && <button type="button" className="photo-all" onClick={() => open(0)}>Show all {plural(photos.length, 'photo')}</button>}
      </div>
      <dialog ref={dialogRef} className="photo-viewer" aria-label={`Photos of ${listing.title}`} onKeyDown={onKeyDown}>
        <div className="photo-viewer-bar">
          <span aria-live="polite">{current + 1} of {photos.length}</span>
          <button type="button" aria-label="Close photos" onClick={() => dialogRef.current?.close()}><Icon name="x" size={22} /></button>
        </div>
        <img src={listingImageUrl(photos[current])} alt={`${listing.title}, photo ${current + 1}`} loading="lazy" onError={() => markFailed(photos[current])} />
        {photos.length > 1 && <>
          <button type="button" className="photo-previous" aria-label="Previous photo" onClick={() => step(-1)}><Icon name="arrowLeft" size={22} /></button>
          <button type="button" className="photo-next" aria-label="Next photo" onClick={() => step(1)}><Icon name="arrowRight" size={22} /></button>
        </>}
      </dialog>
    </>
  )
}
