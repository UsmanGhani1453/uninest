const SIZE = 512

/**
 * Crops a photo to a centred square and shrinks it before upload. Redrawing it also drops the hidden
 * details phones save in photos, such as where they were taken.
 */
export async function prepareAvatar(file: File): Promise<File> {
  const image = await createImageBitmap(file).catch(() => {
    throw new Error('That picture couldn’t be opened. Choose a JPEG, PNG or WebP photo.')
  })
  try {
    const side = Math.min(image.width, image.height)
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = Math.min(SIZE, side)
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Your browser couldn’t prepare that picture.')
    // JPEG has no transparency, so see-through parts would otherwise turn black.
    context.fillStyle = '#ffffff'
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.imageSmoothingQuality = 'high'
    context.drawImage(image, (image.width - side) / 2, (image.height - side) / 2, side, side, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
    if (!blob) throw new Error('Your browser couldn’t prepare that picture.')
    return new File([blob], 'avatar.jpg', { type: 'image/jpeg' })
  } finally {
    image.close()
  }
}
