// Adapted from CFB Coach's lib/live/settings.ts.
// How this device likes to watch: kept here, not in the career.

import { useSyncExternalStore } from 'react'

export type ViewChoice = 'broadcast' | 'tactical'

export interface LiveSettings {
  view: ViewChoice
  /** Everyone's name in the picture, for each view (the man on the ball always has his). */
  names: Record<ViewChoice, boolean>
  radar: boolean
  sound: boolean
  volume: number // 0-100
  vibration: boolean
}

const KEY = 'footsim.live'
export const DEFAULTS: LiveSettings = {
  view: 'broadcast',
  names: { broadcast: false, tactical: true },
  radar: true,
  sound: true,
  volume: 60,
  vibration: true,
}

const listeners = new Set<() => void>()
let cached: LiveSettings | null = null

export function getSettings(): LiveSettings {
  if (cached) return cached
  let stored: Partial<LiveSettings> = {}
  try {
    stored = JSON.parse(globalThis.localStorage?.getItem(KEY) ?? '{}') as Partial<LiveSettings>
  } catch {
    stored = {}
  }
  cached = { ...DEFAULTS, ...stored, names: { ...DEFAULTS.names, ...stored.names } }
  if (cached.view !== 'tactical') cached.view = 'broadcast'
  return cached
}

export function setSettings(change: Partial<LiveSettings>) {
  cached = { ...getSettings(), ...change }
  try {
    globalThis.localStorage?.setItem(KEY, JSON.stringify(cached))
  } catch {
    // private browsing: they last this visit
  }
  for (const listener of listeners) listener()
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function useSettings(): LiveSettings {
  return useSyncExternalStore(subscribe, getSettings, getSettings)
}
