import { useState } from 'react'
import { listingImageUrl } from '../api/client'

/** A person's profile picture, or their initial if they have none (or it can't load). */
export function Avatar({ name, url, size = 32 }: { name: string; url?: string | null; size?: number }) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null)
  return (
    <span className="avatar" style={{ width: size, height: size, fontSize: Math.round(size * 0.44) }} aria-hidden="true">
      {url && url !== failedUrl
        ? <img src={listingImageUrl(url)} alt="" onError={() => setFailedUrl(url)} />
        : name.slice(0, 1).toUpperCase()}
    </span>
  )
}
