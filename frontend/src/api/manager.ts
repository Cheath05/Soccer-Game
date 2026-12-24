import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from './client'
import type { ClubRef } from './types'

// The manager's own career (api/manager.py): pay, savings, coaching skills and the job market.

export interface Skill {
  key: string
  name: string
  level: number
  levels: number
  does: string
  now: string
  next: string | null // null: nothing left to learn
  cost_eur: number | null
  weeks: number | null
}

export interface JobClub {
  club: ClubRef
  league: string | null
  nation: string | null
  college: boolean
  reputation: number
}

export interface JobOffer extends JobClub {
  salary_eur: number
  years: number
  until: string
  renewal: boolean // his own club's new contract
  talked: boolean // he has asked for more already
}

export interface Vacancy extends JobClub {
  opened: string
  sacked: boolean
  salary_eur: number
  chance: number // 0-1
  applied: boolean
  answer_by: string | null
  refused: boolean
}

export interface Spell {
  club: ClubRef
  start: string
  end: string | null
  played: number
  won: number
  drawn: number
  lost: number
}

export interface Manager {
  name: string | null
  club: JobClub | null
  nation: ClubRef | null
  reputation: number
  salary_eur: number
  nation_salary_eur: number
  contract_until: string | null
  savings_eur: number
  skills: Skill[]
  course: { skill: string; done: string } | null
  offers: JobOffer[]
  vacancies: Vacancy[]
  applications: number
  max_applications: number
  rises: number[]
  spells: Spell[]
  ledger: { day: string; amount_eur: number; what: string }[]
}

const KEY = ['manager']

export const useManager = () => useQuery({ queryKey: KEY, queryFn: () => api.get<Manager>('/manager') })

function useChange<V>(change: (value: V) => Promise<Manager>) {
  const client = useQueryClient()
  return useMutation({ mutationFn: change, onSuccess: (data) => client.setQueryData(KEY, data) })
}

export const useStartCourse = () => useChange((skill: string) => api.post<Manager>('/manager/course', { skill }))
export const useApply = () => useChange((clubId: number) => api.post<Manager>('/manager/applications', { club_id: clubId }))
export const useWithdraw = () => useChange((clubId: number) => api.delete<Manager>(`/manager/applications/${clubId}`))
export const useDecline = () => useChange((clubId: number) => api.delete<Manager>(`/manager/offers/${clubId}`))

/** Ask for more on an offer, once: says how it went. */
export function useAskForMore() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ clubId, percent }: { clubId: number; percent: number }) =>
      api.post<{ said: string; manager: Manager }>(`/manager/offers/${clubId}/rise`, { percent }),
    onSuccess: (data) => client.setQueryData(KEY, data.manager),
  })
}

/** Sign an offer. A new club changes everything on screen, so every query starts again. */
export function useSign() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (clubId: number) => api.post<Manager>(`/manager/offers/${clubId}`),
    onSuccess: () => client.invalidateQueries(),
  })
}
