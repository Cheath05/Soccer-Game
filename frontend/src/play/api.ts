// A match played as one of the user's own men (api/play.py): a friendly the career never hears about.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '../api/client'
import { keep, recall } from '../lib/remembered'
import { assists } from './assists'

export interface PlayOptions {
  club: { id: number; name: string }
  men: { player_id: number; name: string; number: number; position: string; rating: number; starts: boolean }[]
  opponents: { id: number; name: string }[]
  halves: number[] // how long a half can be, in real minutes
  usual: number
  tempo: Tempo // how fast the play goes by, unless he says
  under_way: boolean
}
export type Tempo = 'slow' | 'normal' | 'fast'

export interface PlayChoice {
  player_id: number
  opponent_id: number
  plays: 'full' | 'moments'
  minutes: number
  tempo: Tempo
}

const KEY = ['play']
export const usePlayOptions = () => useQuery({ queryKey: KEY, queryFn: () => api.get<PlayOptions>('/play'), staleTime: 0 })

export function useStartPlaying() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (choice: PlayChoice) => api.post<{ seed: number }>('/play', { ...choice, assist: assists() }),
    onSuccess: (_, choice) => {
      keep('play', 'device', choice)
      return client.invalidateQueries({ queryKey: KEY })
    },
  })
}

/** What was picked last time on this device. */
export const lastChoice = () => recall<Partial<PlayChoice>>('play', 'device') ?? {}
