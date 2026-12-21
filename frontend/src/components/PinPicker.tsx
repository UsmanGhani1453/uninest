import { useEffect, useRef, useState } from 'react'
import { MapLibreMap, Marker, NavigationControl } from 'maplibre-gl'
import type { MapPin } from '../api/client'
import { Icon } from './Icon'
import { LAHORE, STYLE_URL, insideLahore } from './map-setup'

type PinPickerProps = {
  pin: MapPin | null
  onChange: (pin: MapPin | null) => void
  /** Centre of the area typed in the form, to start the map there when there's no pin yet. */
  areaCenter: MapPin | null
  disabled?: boolean
}

function rounded({ lat, lng }: MapPin): MapPin {
  // About a metre: plenty for a building, and keeps stored numbers short.
  return { lat: Math.round(lat * 1e5) / 1e5, lng: Math.round(lng * 1e5) / 1e5 }
}

/** A map the owner clicks to drop a pin on their building, then drags to adjust. */
export default function PinPicker({ pin, onChange, areaCenter, disabled = false }: PinPickerProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MapLibreMap | null>(null)
  const markerRef = useRef<Marker | null>(null)
  const onChangeRef = useRef(onChange)
  const disabledRef = useRef(disabled)
  const [message, setMessage] = useState('')
  const [locating, setLocating] = useState(false)
  const initial = useRef({ pin, areaCenter })

  useEffect(() => {
    onChangeRef.current = onChange
    disabledRef.current = disabled
  })

  function place(next: MapPin) {
    if (!insideLahore(next.lat, next.lng)) {
      setMessage('Pins must be in Lahore. Move the map to your building and try again.')
      return
    }
    setMessage('')
    onChangeRef.current(rounded(next))
  }
  const placeRef = useRef(place)
  useEffect(() => {
    placeRef.current = place
  })

  // Create the map once.
  useEffect(() => {
    if (!containerRef.current) return
    const start = initial.current.pin ?? initial.current.areaCenter
    const map = new MapLibreMap({
      container: containerRef.current,
      style: STYLE_URL,
      center: start ? [start.lng, start.lat] : LAHORE,
      zoom: initial.current.pin ? 16 : start ? 14 : 11,
      attributionControl: { compact: true },
      // Scrolling the form shouldn't zoom the map.
      cooperativeGestures: true,
    })
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    map.on('click', (event) => {
      if (!disabledRef.current) placeRef.current({ lat: event.lngLat.lat, lng: event.lngLat.lng })
    })
    mapRef.current = map
    return () => {
      markerRef.current = null
      map.remove()
      mapRef.current = null
    }
  }, [])

  // Keep the marker where the pin is.
  const pinLat = pin?.lat
  const pinLng = pin?.lng
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    if (pinLat === undefined || pinLng === undefined) {
      markerRef.current?.remove()
      markerRef.current = null
      return
    }
    if (!markerRef.current) {
      const marker = new Marker({ color: '#1f5fbf', draggable: true })
      marker.on('dragend', () => {
        const where = marker.getLngLat()
        placeRef.current({ lat: where.lat, lng: where.lng })
      })
      markerRef.current = marker.setLngLat([pinLng, pinLat]).addTo(map)
    } else {
      markerRef.current.setLngLat([pinLng, pinLat])
    }
    markerRef.current.setDraggable(!disabled)
  }, [pinLat, pinLng, disabled])

  // With no pin yet, follow the area the owner types.
  const centerLat = areaCenter?.lat
  const centerLng = areaCenter?.lng
  const hasPin = pin !== null
  useEffect(() => {
    if (hasPin || centerLat === undefined || centerLng === undefined) return
    mapRef.current?.flyTo({ center: [centerLng, centerLat], zoom: 14 })
  }, [hasPin, centerLat, centerLng])

  function useMyLocation() {
    if (!navigator.geolocation) {
      setMessage('Your browser can’t share its location. Click the map instead.')
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocating(false)
        const here = { lat: position.coords.latitude, lng: position.coords.longitude }
        placeRef.current(here)
        if (insideLahore(here.lat, here.lng)) mapRef.current?.flyTo({ center: [here.lng, here.lat], zoom: 17 })
      },
      () => {
        setLocating(false)
        setMessage('We couldn’t get your location. Check the browser’s permission, or click the map instead.')
      },
      { enableHighAccuracy: true, timeout: 10000 },
    )
  }

  return (
    <div className="pin-picker">
      <div className="pin-picker-map" ref={containerRef} aria-label="Map: click to pin your building" role="application" />
      <div className="pin-picker-actions">
        <button className="button button-secondary button-small" type="button" onClick={useMyLocation} disabled={disabled || locating}>
          <Icon name="pin" size={16} /> {locating ? 'Finding you…' : 'Use my current location'}
        </button>
        {pin && <button className="text-button" type="button" onClick={() => { setMessage(''); onChange(null) }} disabled={disabled}>Remove pin</button>}
        <span className="pin-status">{pin ? `Pinned at ${pin.lat.toFixed(5)}, ${pin.lng.toFixed(5)}` : 'No pin yet'}</span>
      </div>
      {message && <p className="field-error pin-message" role="alert">{message}</p>}
    </div>
  )
}
