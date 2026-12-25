import { create } from 'zustand'

import type { Tactics, TacticsTeam, TacticsUpdate } from '../api/types'

// Undo for the tactic: how it was before each of the last changes to it, for the club and for the
// national team. Every way of changing it records here (api/hooks.ts), so a new formation, which
// picks the team again, is taken back as easily as a swap. Kept while the game is open.

const MOST = 20

interface Past {
  club: TacticsUpdate[]
  nation: TacticsUpdate[]
}

const usePast = create<Past>(() => ({ club: [], nation: [] }))

/** A tactic as it is saved. */
export function tacticsNow(t: Tactics | undefined): TacticsUpdate | undefined {
  return t && { formation: t.formation, roles: t.roles, lineup: t.lineup, instructions: t.instructions }
}

/** Keep the tactic as it is, before a change to it. */
export function rememberTactics(team: TacticsTeam, before: TacticsUpdate | undefined): TacticsUpdate | undefined {
  if (before) usePast.setState((s) => ({ [team]: [...s[team], before].slice(-MOST) }))
  return before
}

/** The change wasn't made: drop what was kept for it. Without a team, drop everything (another career). */
export function forgetTactics(team?: TacticsTeam, before?: TacticsUpdate) {
  if (!team) usePast.setState({ club: [], nation: [] })
  else usePast.setState((s) => ({ [team]: s[team].filter((x) => x !== before) }))
}

/** What Undo would go back to. */
export const lastTactics = (team: TacticsTeam): TacticsUpdate | undefined => usePast.getState()[team].at(-1)

/** Undo is done: the change before it is the next to take back. */
export const takeBackTactics = (team: TacticsTeam) => usePast.setState((s) => ({ [team]: s[team].slice(0, -1) }))

/** How many changes can be taken back. */
export const useUndoCount = (team: TacticsTeam) => usePast((s) => s[team].length)
