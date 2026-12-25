// The Americas (W9a): MLS's roster rules for the user's club (api/mls.py) and US college soccer
// (api/college.py). Money in euros a year, as the server keeps it.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError, api } from './client'
import type { ClubRef } from './types'

// --- MLS --------------------------------------------------------------------------------------

export type Designation = 'senior' | 'supplemental' | 'dp' | 'u22' | 'homegrown' | 'generation_adidas'

export interface MlsCharge {
  base_eur: number // before allocation money
  tam_eur: number // bought down with TAM
  gam_eur: number // bought down with GAM
  charge_eur: number // against the budget
}

export interface MlsPlayer {
  id: number
  name: string
  age: number
  position: string
  overall: number
  salary_eur: number // a year
  designation: Designation
  roster: 'senior' | 'supplemental'
  international: boolean
  canadian: boolean
  homegrown: boolean
  generation_adidas: boolean
  loan: 'in' | 'out' | null
  charge: MlsCharge
  options: string[] // "designation:roster" pairs he may take
}

export interface MlsRoster {
  club: ClubRef
  yours: boolean
  season_id: number
  roster_model: number
  model_choosable: boolean
  usd_per_euro: number
  budget_eur: number
  budget_used_eur: number
  budget_left_eur: number
  max_charge_eur: number
  empty_senior_slots_charged: number
  allocation: {
    tam_eur: number
    tam_used_eur: number
    tam_left_eur: number
    gam_eur: number
    gam_expiring_eur: number
    gam_used_eur: number
    gam_left_eur: number
  }
  slots: {
    senior: number
    senior_slots: number
    supplemental: number
    supplemental_slots: number
    designated_players: number
    designated_slots: number
    u22: number
    u22_slots: number
    internationals: number
    international_slots: number
  }
  compliant: boolean
  problems: string[]
  adding_blocked: boolean
  players: MlsPlayer[]
}

export interface SlotSellers {
  price_eur: number
  gam_left_eur: number
  sellers: { club: ClubRef; spare: number }[]
}

export const MLS_LEAGUE = 'USA1'

export const useMlsRoster = (enabled = true) =>
  useQuery({
    queryKey: ['mls-roster'],
    queryFn: () => api.get<MlsRoster>('/mls/roster'),
    enabled,
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 2,
  })

export const useSlotSellers = (enabled: boolean) =>
  useQuery({ queryKey: ['mls-slot-sellers'], queryFn: () => api.get<SlotSellers>('/mls/international-slot'), enabled })

/** The user's roster choices: each answers the roster as it now stands (409 with the rule that
 * blocks it). */
function useRosterAction<T>(method: 'put' | 'post', path: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: T) => (method === 'put' ? api.put<MlsRoster>(path, body) : api.post<MlsRoster>(path, body)),
    onSuccess: (data) => {
      client.setQueryData(['mls-roster'], data)
      void client.invalidateQueries({ queryKey: ['mls-slot-sellers'] })
    },
  })
}

export const useSetDesignation = () =>
  useRosterAction<{ player_id: number; designation: Designation; roster?: string }>('put', '/mls/designation')
export const useSetRosterModel = () => useRosterAction<{ model: number }>('put', '/mls/roster-model')
export const useBuySlot = () => useRosterAction<{ from_club_id: number }>('post', '/mls/international-slot')

// --- college ----------------------------------------------------------------------------------

// A team's record over every college game this season: conference, non-conference and tournaments.
export interface CollegeRecord {
  played: number
  won: number
  drawn: number
  lost: number
  goals_for: number
  goals_against: number
}

export interface ConferenceRow {
  position: number
  club: ClubRef
  played: number
  won: number
  drawn: number
  lost: number
  goals_for: number
  goals_against: number
  points: number
  in_tournament: boolean
  overall?: CollegeRecord // every college game, not only the conference's
}

export interface Conference {
  key: string
  name: string
  short_name: string
  tournament: number // teams in its tournament; 0: none
  regular_season_champion: ClubRef | null
  tournament_champion: ClubRef | null
  rows: ConferenceRow[]
}

export interface Ranking {
  rank: number
  club: ClubRef
  conference: string
  rpi: number
  overall?: CollegeRecord
}

/** A record as W-D-L. */
export const wdl = (r?: CollegeRecord) => (r ? `${r.won}-${r.drawn}-${r.lost}` : '–')

export interface BracketSide {
  seed: number
  club: ClubRef
}

export interface BracketMatch {
  index: number
  a: BracketSide | null
  b: BracketSide | null
  bye: boolean
  fixture_id: number | null
  date: string | null
  neutral: boolean
  home_goals: number | null
  away_goals: number | null
  home_pens: number | null
  away_pens: number | null
  extra_time: boolean
  home_club_id: number | null
  winner: BracketSide | null
  a_from?: string | null // where an undecided side comes from (the All-Division Tournament)
  b_from?: string | null
  a_feed?: [number, number] | null // and that match: its round and place in it
  b_feed?: [number, number] | null
}

export interface BracketRound {
  round: number
  name: string
  date: string
  matches: BracketMatch[]
}

export interface Bracket {
  event: string
  name: string
  season: string
  seeded: number
  entrants: { seed: number; club: ClubRef; conference: string; bid: string | null; rank: number | null; rpi: number | null }[]
  rounds: BracketRound[]
  champion: ClubRef | null
}

export interface Prospect {
  player_id: number
  name: string
  college: ClubRef
  class_year: string
  age: number
  position: string
  overall: number
  potential: number // hidden: not shown
  ga: boolean
}

const noRetryOn404 = (count: number, error: Error) => !(error instanceof ApiError && error.status === 404) && count < 2

export const useConferences = (enabled = true, division = 1) =>
  useQuery({
    queryKey: ['college', 'conferences', division],
    queryFn: () => api.get<Conference[]>(division === 1 ? '/college/conferences' : `/college/conferences?division=${division}`),
    retry: noRetryOn404,
    enabled,
  })

export const useRankings = (enabled: boolean, division = 1) =>
  useQuery({
    queryKey: ['college', 'rankings', division],
    queryFn: () => api.get<Ranking[]>(`/college/rankings?limit=50${division === 1 ? '' : `&division=${division}`}`),
    enabled,
    retry: noRetryOn404,
  })

export const useBracket = (event: string, enabled: boolean) =>
  useQuery({
    queryKey: ['college', 'bracket', event],
    queryFn: () => api.get<Bracket>(`/college/bracket?event=${encodeURIComponent(event)}`),
    enabled,
    retry: noRetryOn404,
  })

// GET /api/college/all-division (world/college/all_division.py): D-I, D-II and D-III's best after
// the national finals.
export interface AllDivisionEntrant {
  seed: number
  club: ClubRef
  division: number
  division_name: string
  rank: number
  enters: string
}

export interface AllDivision {
  name: string
  season: string
  selection: string
  entrants: AllDivisionEntrant[]
  rounds: BracketRound[]
  champion: ClubRef | null
  champion_division: string | null
}

export const useAllDivision = (enabled = true) =>
  useQuery({
    queryKey: ['college', 'all-division'],
    queryFn: () => api.get<AllDivision>('/college/all-division'),
    enabled,
    retry: noRetryOn404,
  })

export const useDraftPool = (enabled: boolean) =>
  useQuery({ queryKey: ['college', 'draft-pool'], queryFn: () => api.get<Prospect[]>('/college/draft-pool'), enabled, retry: noRetryOn404 })

// A college coach's next season (api/college.py /next-season): who stays, leaves and joins.
export interface OutlookPlayer {
  id: number
  name: string
  position: string
  overall: number
  class_year: string
  note: string | null
}

export interface OutlookRecruit {
  id: number
  name: string
  position: string
  stars: number
  status: 'committed' | 'signed'
  overall_low: number
  overall_high: number
  portal_from: string | null
}

export interface NextSeason {
  season: string
  roster_max: number
  staying: number
  leaving: number
  may_leave: number
  joining: number
  lines: { line: string; staying: OutlookPlayer[]; leaving: OutlookPlayer[]; joining: OutlookRecruit[] }[]
}

export const useNextSeason = (enabled = true) =>
  useQuery({ queryKey: ['college', 'next-season'], queryFn: () => api.get<NextSeason>('/college/next-season'), enabled, retry: noRetryOn404 })

/** Ask one of your underclassmen not to leave early for the draft (once a season). */
export function useAskToStay() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (playerId: number) => api.post<{ stays: boolean; message: string }>(`/college/players/${playerId}/stay`, {}),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['college', 'next-season'] })
      void client.invalidateQueries({ queryKey: ['squad'] })
      void client.invalidateQueries({ queryKey: ['player'] })
    },
  })
}

// GET /api/draft/history: every SuperDraft made in the career, pick by pick, the latest first.
export interface DraftHistoryPick {
  season: string
  pick: number
  round: number
  mls_club: ClubRef
  player_id: number
  name: string
  position: string
  college: ClubRef | null
  alumnus: boolean
  ga: boolean
  signed: boolean
  age: number
  overall: number
  value_eur: number
  now: 'with_club' | 'free_agent' | 'retired'
  club: ClubRef | null
  pro_apps: number
  pro_goals: number
  pro_assists: number
}

export const useDraftHistory = (enabled = true) =>
  useQuery({ queryKey: ['draft-history'], queryFn: () => api.get<DraftHistoryPick[]>('/draft/history'), enabled, retry: noRetryOn404 })

// --- trading SuperDraft picks (GET/POST /api/draft/trades) ---------------------------------

export type PickKey = [number, number, number] // [season_id, round, original club id]

export interface PickAsset {
  season_id: number
  round: number
  original_club: ClubRef // whose place in the order it is
  label: string
  value_eur: number // its worth in GAM
}

export interface TradePlayer {
  id: number
  name: string
  position: string
  age: number
  overall: number
  value_eur: number
  wage_eur: number // a year
  tradeable: boolean // an AI club won't trade its best players
}

export interface TradeClub {
  club: ClubRef
  picks: PickAsset[]
  gam_eur: number // GAM it may trade
  players: TradePlayer[]
}

export interface TradeLogEntry {
  date: string
  a: ClubRef
  b: ClubRef
  a_gives: string
  b_gives: string
  yours: boolean
}

export interface Trades {
  in_mls: boolean
  seasons: number[]
  mine: TradeClub | null
  partner: TradeClub | null
  clubs: ClubRef[]
  log: TradeLogEntry[]
}

export interface TradeSide {
  picks: PickKey[]
  gam_eur: number
  player_id: number | null
}

export interface TradeProposal {
  club_id: number
  give: TradeSide
  get: TradeSide
}

export interface TradeVerdict {
  accepted: boolean
  message: string
}

export const pickKey = (p: PickAsset): PickKey => [p.season_id, p.round, p.original_club.id]

export const useTrades = (clubId: number | null, enabled = true) =>
  useQuery({
    queryKey: ['draft-trades', clubId],
    queryFn: () => api.get<Trades>(`/draft/trades${clubId ? `?club_id=${clubId}` : ''}`),
    enabled,
    retry: noRetryOn404,
  })

/** Would the other club take it? (Nothing is made.) */
export function useEvaluateTrade() {
  return useMutation({ mutationFn: (body: TradeProposal) => api.post<TradeVerdict>('/draft/trades/evaluate', body) })
}

/** Propose the trade: made if the other club takes it (409 with why not). */
export function useMakeTrade() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: TradeProposal) => api.post<TradeVerdict>('/draft/trades', body),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['draft-trades'] })
      void client.invalidateQueries({ queryKey: ['draft'] })
      void client.invalidateQueries({ queryKey: ['mls-roster'] })
      void client.invalidateQueries({ queryKey: ['squad'] })
    },
  })
}

// --- MLS's Re-Entry Draft (GET /api/draft/re-entry) ------------------------------------------

export interface ReEntryPlayer {
  player_id: number
  name: string
  age: number
  position: string
  overall: number
  last_club: ClubRef
  mls_seasons: number
  last_wage_eur: number // a year
  stage1_wage_eur: number
  stage2_wage_eur: number
  selected_by: ClubRef | null
  mine: boolean // selected by your club
  stage: number | null
  signed: boolean
  now: ClubRef | null
  list1: number | null
  list2: number | null
}

export interface ReEntry {
  season: string
  drawn_up: boolean
  stage1: string
  stage2: string
  stages_done: number[]
  in_mls: boolean
  rules: string
  players: ReEntryPlayer[]
  lists: Record<string, number[]>
}

export const useReEntry = (enabled = true) =>
  useQuery({ queryKey: ['re-entry'], queryFn: () => api.get<ReEntry>('/draft/re-entry'), enabled, retry: noRetryOn404 })

export function useReEntryList() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { stage: number; player_ids: number[] }) => api.put<ReEntry>('/draft/re-entry/list', body),
    onSuccess: (data) => client.setQueryData(['re-entry'], data),
  })
}

export function useSignReEntry() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (playerId: number) => api.post<ReEntry>(`/draft/re-entry/sign/${playerId}`, {}),
    onSuccess: (data) => {
      client.setQueryData(['re-entry'], data)
      void client.invalidateQueries({ queryKey: ['squad'] })
      void client.invalidateQueries({ queryKey: ['mls-roster'] })
    },
  })
}
