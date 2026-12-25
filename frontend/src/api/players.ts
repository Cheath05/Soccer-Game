import { useQuery } from '@tanstack/react-query'

import { api } from './client'
import type { LineupCheck, PlayerSearchResult, TacticsTeam } from './types'

/** Players matching a few letters of a name, for the search in the header. */
export const usePlayerSearch = (q: string) =>
  useQuery({
    queryKey: ['player-search', q],
    queryFn: () => api.get<PlayerSearchResult[]>(`/players/search?q=${encodeURIComponent(q)}`),
    enabled: q.trim().length >= 2,
    placeholderData: (previous) => previous,
    staleTime: 30_000,
  })

/** What's worth putting right in the eleven before kick-off. */
export const useLineupChecks = (team: TacticsTeam = 'club') =>
  useQuery({ queryKey: ['lineup-checks', team], queryFn: () => api.get<LineupCheck[]>(team === 'nation' ? '/tactics/checks?team=nation' : '/tactics/checks') })
