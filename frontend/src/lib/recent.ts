import { keep, recall } from './remembered'

// The players and clubs opened lately, the last first, for the search to offer before anything is
// typed. Kept until the game is closed, for each career on its own.

export interface Recent {
  kind: 'player' | 'club'
  id: number
  name: string
  detail: string
}

const MOST = 6
const place = (career: string) => `recent.${career}`

export const recents = (career: string): Recent[] => recall<Recent[]>(place(career), 'visit') ?? []

export function addRecent(career: string, seen: Recent) {
  const others = recents(career).filter((r) => r.kind !== seen.kind || r.id !== seen.id)
  keep(place(career), 'visit', [seen, ...others].slice(0, MOST))
}

/** What tells one career from another here. */
export const careerKey = (c: { slot: number; manager: string | null }) => `${c.slot}.${c.manager ?? ''}`
