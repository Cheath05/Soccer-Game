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

// The coaches he hires (world/managing/coaches.py).

export interface Coach {
  id: string
  name: string
  nation: string | null
  tier: number // from 1
  tier_name: string
  style: string
  style_name: string
  second: string | null
  second_name: string | null
  pay_eur: number // a year
  fee_eur: number // to sign him, or to let him go once he's hired
  limit: number // 0-1: how well a side can learn his style from him
  second_limit: number
  growth: number // 0 without a club: he only has players to train there
  reputation: number // what the manager's must be
  would_come: boolean
}

export interface Coaches {
  hired: Coach[]
  places: number
  market: Coach[]
  known: { style: string; name: string; known: number; limit: number; weeks: number | null }[]
  tiers: string[]
  savings_eur: number
  pay_eur: number
  income_eur: number
}

const COACHES = [...KEY, 'coaches']

export const useCoaches = () => useQuery({ queryKey: COACHES, queryFn: () => api.get<Coaches>('/manager/coaches') })

function useStaffChange(change: (id: string) => Promise<Coaches>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSuccess: (data) => {
      client.setQueryData(COACHES, data)
      void client.invalidateQueries({ queryKey: ['style-training'] }) // coaches make room for learners
      return client.invalidateQueries({ queryKey: KEY, exact: true }) // his savings
    },
  })
}

export const useHireCoach = () => useStaffChange((id) => api.post<Coaches>('/manager/coaches', { coach_id: id }))
export const useLetCoachGo = () => useStaffChange((id) => api.delete<Coaches>(`/manager/coaches/${id}`))
