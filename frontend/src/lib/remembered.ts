import { useMemo } from 'react'

import { useUrlState } from './urlState'

// How the player last had a list: its sort, its filters, its tab. The address already brings it back
// with Back (lib/urlState.ts); this brings it back however he returns, from the menu too.

type Where = 'device' | 'visit' // for good on this device, or until the game is closed

const store = (where: Where) => (where === 'device' ? localStorage : sessionStorage)
const PREFIX = 'footsim.last.'

function read(name: string, where: Where): string | null {
  try {
    return store(where).getItem(PREFIX + name)
  } catch {
    return null // a private window
  }
}

function parse<T>(raw: string | null): T | undefined {
  try {
    return raw === null ? undefined : (JSON.parse(raw) as T)
  } catch {
    return undefined
  }
}

export const recall = <T,>(name: string, where: Where): T | undefined => parse<T>(read(name, where))

export function keep(name: string, where: Where, value: unknown) {
  try {
    if (value === undefined || value === null) store(where).removeItem(PREFIX + name)
    else store(where).setItem(PREFIX + name, JSON.stringify(value))
  } catch {
    // a private window: the address still has it
  }
}

/** `useUrlState` that starts as the player last left it (`name` is what it's kept under). An address
 * that says otherwise, such as a link from Home, wins. */
export function useRememberedState<T>(key: string, fallback: T, name: string, where: Where): [T, (value: T | ((current: T) => T)) => void] {
  const raw = read(name, where)
  const last = useMemo(() => parse<T>(raw), [raw]) // the same object until it changes
  const [value, set] = useUrlState<T | undefined>(key, undefined)
  const now = value ?? last ?? fallback
  return [
    now,
    (next) => {
      const chosen = typeof next === 'function' ? (next as (c: T) => T)(now) : next
      keep(name, where, chosen)
      set(() => chosen)
    },
  ]
}
