import { flushSync } from 'react-dom'

const GLIDE = 'cubic-bezier(0.16, 1, 0.3, 1)'
export const SHOW_HEADER = 'uninest:show-header'

const wantsLessMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

const waiting = new WeakMap<Element, Animation>()
const observer = new IntersectionObserver((entries) => {
  // Things that come into view together follow one another.
  entries.filter((entry) => entry.isIntersecting).forEach((entry, position) => {
    observer.unobserve(entry.target)
    const animation = waiting.get(entry.target)
    animation?.effect?.updateTiming({ delay: Math.min(position, 7) * 80 })
    animation?.play()
  })
})

/** Use as a `ref`: the element glides up the first time it scrolls into view. */
export function rise(element: HTMLElement | null) {
  if (!element || wantsLessMotion()) return
  const animation = element.animate(
    [{ opacity: 0, transform: 'translateY(36px)' }, { opacity: 1, transform: 'none' }],
    { duration: 800, easing: GLIDE, fill: 'backwards' },
  )
  animation.pause()
  waiting.set(element, animation)
  observer.observe(element)
  return () => {
    observer.unobserve(element)
    animation.cancel()
  }
}

/** Opens a listing so that the photo on its card grows into the big one on its page. */
export function growPhoto(photo: HTMLElement | null | undefined, open: () => void) {
  if (!photo || !document.startViewTransition || wantsLessMotion()) {
    open()
    return
  }
  photo.style.viewTransitionName = 'listing-photo'
  const change = document.startViewTransition(async () => {
    flushSync(open)
    // Without this the big photo can start out blank. Never wait long for it.
    const picture = document.querySelector<HTMLImageElement>('.photo-grid img')
    await Promise.race([picture?.decode().catch(() => {}), new Promise((done) => setTimeout(done, 300))])
  })
  change.ready.catch(() => {}) // Skipped by the browser: the page still opens.
  change.finished.catch(() => {}).finally(() => { photo.style.viewTransitionName = '' })
}

/** Sends a copy of the listing's photo to "Saved" in the header. */
export function flyToSaved(picture: HTMLImageElement | null | undefined) {
  const header = document.querySelector('.topbar')
  const saved = document.querySelector('[data-saved]')
  if (!picture || !header || !saved || wantsLessMotion()) return
  window.dispatchEvent(new Event(SHOW_HEADER))
  const from = picture.getBoundingClientRect()
  const to = saved.getBoundingClientRect()
  const x = to.left + to.width / 2 - (from.left + from.width / 2)
  // The header may still be tucked away above the screen, so measure from its own top.
  const y = to.top - header.getBoundingClientRect().top + to.height / 2 - (from.top + from.height / 2)
  const size = 36 / from.width
  const copy = picture.cloneNode() as HTMLImageElement
  copy.className = 'flying-photo'
  copy.alt = ''
  copy.ariaHidden = 'true'
  Object.assign(copy.style, { left: `${from.left}px`, top: `${from.top}px`, width: `${from.width}px`, height: `${from.height}px` })
  document.body.append(copy)
  copy.animate(
    [
      { transform: 'none', opacity: 1 },
      { transform: `translate(${x * 0.35}px, ${y * 0.75}px) scale(${Math.max(size, 0.4)})`, opacity: 1, offset: 0.55 },
      { transform: `translate(${x}px, ${y}px) scale(${size})`, opacity: 0.4 },
    ],
    { duration: 750, easing: 'cubic-bezier(0.5, 0, 0.2, 1)' },
  ).finished.catch(() => {}).finally(() => copy.remove())
}
