// Adapted from CFB Coach's lib/live/settings.ts.
// How this device likes to watch: kept here, not in the career.

import { useSyncExternalStore } from 'react'

export type ViewChoice = 'broadcast' | 'tactical'
export type ShowChoice = 'highlights' | 'full'

export interface LiveSettings {
  view: ViewChoice
  /** How much of a match is shown: the chances, or all of it. */
  show: ShowChoice
  /** Everyone's name in the picture, for each view (the man on the ball always has his). */
  names: Record<ViewChoice, boolean>
  radar: boolean
  /** The picture has the whole window (a phone turns on its side for that instead). */
  full: boolean
  /** Speed through the quiet spells between attacks. */
  quick: boolean
  sound: boolean
  volume: number // 0-100
  vibration: boolean
  /** Where a pass or a shot would go is drawn on the grass, for whoever's playing. */
  guides: boolean
  /** What the four buttons do, in the corner. */
  hints: boolean
}

const KEY = 'footsim.live'
export const DEFAULTS: LiveSettings = {
  view: 'broadcast',
  show: 'highlights',
  names: { broadcast: false, tactical: true },
  radar: true,
  full: false,
  quick: true,
  sound: true,
  volume: 60,
  vibration: true,
  guides: true,
  hints: true,
}

const listeners = new Set<() => void>()
let cached: LiveSettings | null = null

export function getSettings(): LiveSettings {
  if (cached) return cached
  let stored: unknown = null
  try {
    stored = JSON.parse(globalThis.localStorage?.getItem(KEY) ?? 'null')
  } catch {
    // not something we wrote
  }
  return (cached = settingsFrom(stored))
}

/** The settings in what was stored, with the usual ones for anything that's missing or makes no sense. */
export function settingsFrom(stored: unknown): LiveSettings {
  const s = fields(stored)
  const names = fields(s.names)
  const on = (v: unknown, usual: boolean) => (typeof v === 'boolean' ? v : usual)
  return {
    view: s.view === 'tactical' ? 'tactical' : 'broadcast',
    show: s.show === 'full' ? 'full' : 'highlights',
    names: { broadcast: on(names.broadcast, DEFAULTS.names.broadcast), tactical: on(names.tactical, DEFAULTS.names.tactical) },
    radar: on(s.radar, DEFAULTS.radar),
    full: on(s.full, DEFAULTS.full),
    quick: on(s.quick, DEFAULTS.quick),
    sound: on(s.sound, DEFAULTS.sound),
    volume: typeof s.volume === 'number' && Number.isFinite(s.volume) ? Math.min(100, Math.max(0, s.volume)) : DEFAULTS.volume,
    vibration: on(s.vibration, DEFAULTS.vibration),
    guides: on(s.guides, DEFAULTS.guides),
    hints: on(s.hints, DEFAULTS.hints),
  }
}

const fields = (v: unknown): Record<string, unknown> => (typeof v === 'object' && v !== null ? (v as Record<string, unknown>) : {})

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
