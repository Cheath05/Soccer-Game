import { useEffect, useRef, useSyncExternalStore } from 'react'

import { controller, type Raw } from './controller'

const name = () => controller.name

/** The controller's name, or null while there's none. ``feel`` is given how it stands, all the time.
 * ``keys``: the keyboard can be used in its place. */
export function useController(feel?: (raw: Raw) => void, keys = false): string | null {
  const latest = useRef(feel)
  useEffect(() => {
    latest.current = feel
  })
  useEffect(() => controller.use((raw) => latest.current?.(raw), keys), [keys])
  return useSyncExternalStore(controller.subscribe, name, name)
}

/** What to call it: the browser's name for it has numbers in. */
export const padName = (raw: string) => (/dualsense|054c.*0ce6/i.test(raw) ? 'DualSense' : /dualshock/i.test(raw) ? 'DualShock' : raw.replace(/\s*\(.*$/, '') || 'Controller')
