const AVATAR_SIZE = 512
const LISTING_PHOTO_SIZE = 1600

type Area = { x: number; y: number; width: number; height: number }

/**
 * Redraws part of a photo as a JPEG no larger than `size` on its longer side. Redrawing it also drops
 * the hidden details phones save in photos, such as where they were taken.
 */
async function redraw(file: File, name: string, size: number, quality: number, choose: (image: ImageBitmap) => Area) {
  const image = await createImageBitmap(file).catch(() => {
    throw new Error(`“${file.name}” couldn’t be opened. Choose a JPEG, PNG or WebP photo.`)
  })
  try {
    const area = choose(image)
    const scale = Math.min(1, size / Math.max(area.width, area.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(area.width * scale))
    canvas.height = Math.max(1, Math.round(area.height * scale))
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Your browser couldn’t prepare that photo.')
    // JPEG has no transparency, so see-through parts would otherwise turn black.
    context.fillStyle = '#ffffff'
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.imageSmoothingQuality = 'high'
    context.drawImage(image, area.x, area.y, area.width, area.height, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', quality))
    if (!blob) throw new Error('Your browser couldn’t prepare that photo.')
    return new File([blob], name, { type: 'image/jpeg' })
  } finally {
    image.close()
  }
}

/** Crops a photo to a centred square and shrinks it before upload. */
export function prepareAvatar(file: File): Promise<File> {
  return redraw(file, 'avatar.jpg', AVATAR_SIZE, 0.9, (image) => {
    const side = Math.min(image.width, image.height)
    return { x: (image.width - side) / 2, y: (image.height - side) / 2, width: side, height: side }
  })
}

/** Shrinks a whole photo before upload, to load quickly and save space on the server. */
export function prepareListingPhoto(file: File): Promise<File> {
  return redraw(file, 'photo.jpg', LISTING_PHOTO_SIZE, 0.8, (image) => (
    { x: 0, y: 0, width: image.width, height: image.height }
  ))
}
