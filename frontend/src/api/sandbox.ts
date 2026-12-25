// The sandbox (api/sandbox.py): money for the user's club and for himself, in any career.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from './client'

export interface Sandbox {
  club_for: 'transfers' | 'program' | null // null: his team has no money of its own
  club_eur: number
  own_eur: number
  any_coach: boolean
  full_rides: boolean | null // a classic college program's; null: not one
}

const KEY = ['sandbox']

export const useSandbox = () => useQuery({ queryKey: KEY, queryFn: () => api.get<Sandbox>('/settings/sandbox'), retry: false })

export function useSandboxChange() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (change: { club_eur?: number; own_eur?: number; any_coach?: boolean; full_rides?: boolean }) => api.post<Sandbox>('/settings/sandbox', change),
    onSuccess: (data) => {
      client.setQueryData(KEY, data)
      return client.invalidateQueries() // budgets and savings show on many pages
    },
  })
}
