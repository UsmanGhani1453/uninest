import { useCallback, useState } from 'react'

/** A counter to put in a data-loading effect's dependencies, and a stable function that bumps it. */
export function useReload() {
  const [reloadKey, setReloadKey] = useState(0)
  const reload = useCallback(() => setReloadKey((key) => key + 1), [])
  return [reloadKey, reload] as const
}
