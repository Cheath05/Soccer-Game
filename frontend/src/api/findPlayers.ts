// Finding players anywhere (api/find_players.py): the professionals, or college's, narrowed and put
// in order by the server, a page at a time.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from './client'
import type { ClubRef } from './types'

export type Who = 'pro' | 'college'
export type FindSort =
  | 'overall' | 'potential' | 'growth' | 'value' | 'wage' | 'age' | 'name' | 'country' | 'club' | 'league' | 'position' | 'contract'
  | 'apps' | 'goals' | 'assists' | 'rating' | 'added'

export interface FoundPlayer {
  id: number
  name: string
  age: number
  position: string
  overall: number
  potential_low: number
  potential_high: number
  country: string | null
  club: ClubRef | null
  league: string | null
  value_eur: number | null
  wage_eur: number | null
  contract_end: string | null
  listed: boolean
  shortlisted: boolean
  yours: boolean
  apps: number
  goals: number
  assists: number
  rating: number | null
}

export interface FoundPlayers {
  total: number
  players: FoundPlayer[]
}

/** What to look for; anything left out doesn't matter. `sort` starts from the end most want first,
 * `reverse` from the other. */
export interface FindFilters {
  sort: FindSort
  reverse?: boolean
  name?: string
  position?: string[]
  country?: string
  region?: string
  league?: string
  min_overall?: number
  max_overall?: number
  min_potential?: number
  min_age?: number
  max_age?: number
  max_value_eur?: number
  max_wage_eur?: number
  free_agents?: boolean
  listed_only?: boolean
  ending?: boolean
  shortlisted?: boolean
}

export interface Choice {
  key: string
  name: string
  players: number
}
export interface CountryChoice extends Choice {
  code: string | null
  region: string | null
}
export interface FindChoices {
  countries: CountryChoice[]
  leagues: Choice[]
  shortlisted: number
}

export const FOUND = 'found-players' // the queries' key: what a star pressed anywhere changes

export function useFindPlayers(who: Who, filters: FindFilters, offset: number, limit: number) {
  const params = new URLSearchParams({ who, mine: 'true', offset: String(offset), limit: String(limit) })
  for (const [key, value] of Object.entries(filters)) {
    if (Array.isArray(value)) value.forEach((v) => params.append(key, v))
    else if (value !== undefined && value !== '' && value !== false) params.set(key, String(value))
  }
  return useQuery({ queryKey: [FOUND, params.toString()], queryFn: () => api.get<FoundPlayers>(`/market/players?${params}`), placeholderData: (previous) => previous })
}

export const useFindChoices = (who: Who) =>
  useQuery({ queryKey: [FOUND, 'choices', who], queryFn: () => api.get<FindChoices>(`/market/players/choices?who=${who}`), placeholderData: (previous) => previous })

/** What has become of the saved players lately (world/watching.py), the latest first. */
export interface SavedUpdates {
  unread: number
  lines: { day: string; player_id: number | null; text: string }[]
}

const UPDATES = ['saved-updates']

export const useSavedUpdates = () => useQuery({ queryKey: UPDATES, queryFn: () => api.get<SavedUpdates>('/market/saved/updates') })

export function useReadUpdates() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.put<SavedUpdates>('/market/saved/updates/read', {}),
    onSuccess: (updates) => client.setQueryData(UPDATES, updates),
  })
}
