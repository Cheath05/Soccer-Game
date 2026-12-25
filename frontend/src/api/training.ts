// Position training for the user's own players. Familiarity runs 0..natural (18).
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from './client'

export interface Training {
  position: string | null
  progress: number // 0-1 towards the next point of familiarity
  natural: number
  rate_per_month: number
  positions: { position: string; familiarity: number }[]
}

export const useTraining = (playerId: number, enabled: boolean) =>
  useQuery({
    queryKey: ['training', playerId],
    queryFn: () => api.get<Training>(`/players/${playerId}/training`),
    enabled,
  })

export function useSetTraining(playerId: number) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (position: string | null) => api.put<Training>(`/players/${playerId}/training`, { position }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['training', playerId] })
      void client.invalidateQueries({ queryKey: ['player', playerId] })
      void client.invalidateQueries({ queryKey: ['training-setting'] })
    },
  })
}

// Training a player to play a style: points move into what it asks of his position, out of what it doesn't.
export interface StyleOption {
  key: string
  name: string
  about: string
  points: number // better (or worse) than usual at what it asks, for a player as good as he is
  goal: number // how well training can make him suit it
  months: number | null // about how long; null: nothing to gain, or more than ten years
  asks: { rating: string; share: number; value: number; usual: number; gained: number }[]
}

export interface StyleTraining {
  style: string | null
  start: number
  waiting: boolean // for a place: you have let a coach go since
  learning: number
  places: number
  full: boolean // no place for another (one your coaches chose would make way)
  options: StyleOption[]
}

export interface Learner {
  id: number
  name: string
  style_name: string
  start: number
  points: number
  goal: number
  months: number | null
  waiting: boolean
  picked: boolean // by your coaches, not by you
}

export interface Learners {
  places: number
  players: Learner[]
  auto: string | null // what your coaches pick players for: a style, "played", or null (you pick)
  can_auto: boolean
  played: { key: string; name: string } | null // the style your side plays, unless it asks nothing special
  styles: { key: string; name: string }[]
}

export const useStyleTraining = (playerId: number) =>
  useQuery({ queryKey: ['style-training', playerId], queryFn: () => api.get<StyleTraining>(`/players/${playerId}/style-training`) })

export const useLearners = () =>
  useQuery({ queryKey: ['style-training', 'all'], queryFn: () => api.get<Learners>('/style-training') })

export function useSetStyleTraining(playerId: number) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (style: string | null) => api.put<StyleTraining>(`/players/${playerId}/style-training`, { style }),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['style-training'] }),
  })
}

/** Leave it to your coaches who learns a style: a style, "played" (the one your side plays), or null. */
export function useSetStyleCoaching() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (auto: string | null) => api.put<Learners>('/style-training', { auto }),
    onSuccess: (data) => {
      client.setQueryData(['style-training', 'all'], data)
      void client.invalidateQueries({ queryKey: ['style-training'] }) // the players' own pages
    },
  })
}
