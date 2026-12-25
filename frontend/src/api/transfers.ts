// The user's transfer market (W4-6): search, terms, offers, bids for the user's players,
// listing and history. Money in euros, as the server keeps it.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from './client'
import type { ClubRef, PlayerDetail } from './types'

export interface MarketPlayer {
  id: number
  name: string
  age: number
  position: string
  overall: number
  club: ClubRef | null
  league: string | null
  value_eur: number
  contract_end: string | null
  listed: boolean
  shortlisted?: boolean
}

export interface Terms {
  player_id: number
  value_eur: number
  wage_eur: number
  years: number
  listed: boolean
  free_agent: boolean
  window_open: boolean
  // Added by the backend alongside the offer screen; optional so older servers still work.
  budget_eur?: number
  weeks_left?: number
  max_rounds?: number
  talks?: Talks | null
  clauses?: SaleClauses // what his club writes into a sale to you (its price allows for them)
}

/** Clauses in a sale: a sell-on percentage (0: none) and a buy-back (until null: none). */
export interface SaleClauses {
  sell_on_percent: number
  buy_back_eur: number
  buy_back_until: string | null
}

/** One length a loan could run, and whether it ends by his contract's end. */
export interface LoanOption {
  length: LoanLength
  label: string
  end: string
  allowed: boolean
}
export type LoanLength = 'half' | 'season' | 'two_seasons'

/** The clauses the user writes into a sale. */
export interface ClausesIn {
  sell_on_percent?: number
  buy_back_eur?: number
  buy_back_years?: number
}

export interface Talks {
  their_price_eur: number
  your_last_bid_eur: number
  rounds_used: number
  rounds_left: number
  final: boolean
  ended: boolean
}

export interface OfferResult {
  status: 'accepted' | 'countered' | 'rejected' | 'refused'
  message: string
  fee_eur: number
  wage_eur: number
  years: number
  final?: boolean
  rounds_left?: number
  ended?: boolean // the club has ended talks for this window
}

export interface Bid {
  id: number
  kind: 'transfer' | 'loan' // a loan: they ask to borrow him until loan_end; wage_eur is their share
  player: ClubRef
  bidder: ClubRef
  fee_eur: number
  wage_eur: number
  years: number
  expires: string
  loan_end?: string | null
  loan_options?: LoanOption[] // the lengths you may lend him for instead
}

export interface ClauseQuote {
  fee_eur: number
  discount: number
  too_much: boolean
  problem: string | null
}

export interface HistoryRow {
  date: string
  player: ClubRef
  from_club: ClubRef | null
  to_club: ClubRef | null
  kind: string
  fee_eur: number
  yours: boolean
}

export interface SearchFilters {
  position?: string
  min_overall?: number
  max_overall?: number
  max_age?: number
  max_value_eur?: number
  league?: string
  free_agents?: boolean
  listed_only?: boolean
  name?: string
}

function query(filters: SearchFilters): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== '' && value !== false) params.set(key, String(value))
  }
  return params.toString()
}

export const useMarketSearch = (filters: SearchFilters | null) =>
  useQuery({
    queryKey: ['market-search', filters],
    queryFn: () => api.get<MarketPlayer[]>(`/transfers/search?${query(filters ?? {})}`),
    enabled: filters !== null,
  })

/** The players you keep an eye on, the last added first. */
export const useShortlist = (enabled = true) => useQuery({ queryKey: ['shortlist'], queryFn: () => api.get<MarketPlayer[]>('/transfers/shortlist'), enabled })

/** Puts a player on the shortlist or takes him off. */
export function useSetShortlisted() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (args: { playerId: number; shortlisted: boolean }) => api.put<{ shortlisted: boolean }>(`/transfers/shortlist/${args.playerId}`, { shortlisted: args.shortlisted }),
    onSuccess: ({ shortlisted }, { playerId }) => {
      client.setQueryData<PlayerDetail>(['player', playerId], (p) => p && { ...p, shortlisted })
      client.setQueriesData<MarketPlayer[]>({ queryKey: ['market-search'] }, (list) => list?.map((p) => (p.id === playerId ? { ...p, shortlisted } : p)))
      void client.invalidateQueries({ queryKey: ['shortlist'] })
    },
  })
}

export const useTerms = (playerId: number | null) =>
  useQuery({
    queryKey: ['terms', playerId],
    queryFn: () => api.get<Terms>(`/transfers/terms/${playerId}`),
    enabled: playerId !== null,
  })

export const useBids = (enabled = true) => useQuery({ queryKey: ['bids'], queryFn: () => api.get<Bid[]>('/transfers/bids'), enabled })

export const useListed = () => useQuery({ queryKey: ['listed'], queryFn: () => api.get<number[]>('/transfers/listed') })

export const useTransferHistory = (mine: boolean) =>
  useQuery({ queryKey: ['transfer-history', mine], queryFn: () => api.get<HistoryRow[]>(`/transfers/history?mine=${mine}`) })

/** Anything that moves a player invalidates every cached view (squads, finances, the market). */
function useInvalidate() {
  const client = useQueryClient()
  return () => client.invalidateQueries({ predicate: (q) => q.queryKey[0] !== 'world-leagues' })
}

export function useMakeOffer() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (body: { player_id: number; fee_eur: number; wage_eur?: number; years?: number }) =>
      api.post<OfferResult>('/transfers/offer', body),
    onSuccess: (result) => {
      if (result.status === 'accepted') void invalidate()
    },
  })
}

export function useAnswerBid() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (args: { id: number; action: 'accept' | 'reject' | 'counter'; fee_eur?: number; clauses?: ClausesIn; loan_length?: LoanLength }) =>
      api.post<OfferResult>(`/transfers/bids/${args.id}`, {
        action: args.action,
        fee_eur: args.fee_eur ?? null,
        loan_length: args.loan_length ?? null,
        ...(args.clauses ?? {}),
      }),
    onSuccess: () => void invalidate(),
  })
}

/** What a bid becomes with the clauses you'd write in (nothing is written). */
export const useClauseQuote = (offerId: number | null, clauses: ClausesIn, feeEur?: number) =>
  useQuery({
    queryKey: ['clause-quote', offerId, clauses, feeEur ?? null],
    queryFn: () => api.post<ClauseQuote>(`/transfers/bids/${offerId}/quote`, { ...clauses, fee_eur: feeEur ?? null }),
    enabled: offerId !== null,
  })

export interface Clause {
  id: number
  kind: 'sell_on' | 'buy_back'
  player: ClubRef
  holder: ClubRef
  buyer: ClubRef
  percent: number | null
  fee_eur: number | null
  until: string | null
  yours: boolean // your club holds it (else it's on a player you bought)
  signed: string
}

export interface ClauseList {
  clauses: Clause[]
  rules: { sell_on_max: number; sell_on_step: number; buy_back_max_years: number; buy_back_min_ratio: number }
  window_open: boolean
}

export const useClauses = () => useQuery({ queryKey: ['clauses'], queryFn: () => api.get<ClauseList>('/transfers/clauses') })

export function useBuyBack() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (clauseId: number) => api.post<OfferResult>(`/transfers/clauses/${clauseId}/buy-back`, {}),
    onSuccess: (result) => {
      if (result.status === 'accepted') void invalidate()
    },
  })
}

export const useLoanOptions = (playerId: number | null) =>
  useQuery({
    queryKey: ['loan-options', playerId],
    queryFn: () => api.get<LoanOption[]>(`/transfers/loan-options/${playerId}`),
    enabled: playerId !== null,
  })

export function useSetListed() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (args: { playerId: number; listed: boolean }) =>
      api.put<{ listed: boolean }>(`/transfers/listed/${args.playerId}?listed=${args.listed}`, {}),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['listed'] }),
  })
}

export interface Availability {
  transfer: number[]
  loan: number[]
}
export type AvailabilityStatus = 'none' | 'transfer' | 'loan'

export const useAvailability = () =>
  useQuery({ queryKey: ['availability'], queryFn: () => api.get<Availability>('/transfers/availability') })

export function useSetAvailability() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (args: { playerId: number; status: AvailabilityStatus }) =>
      api.put<Availability>(`/transfers/availability/${args.playerId}`, { status: args.status }),
    onSuccess: () => {
      for (const key of ['availability', 'listed', 'squad', 'player']) void client.invalidateQueries({ queryKey: [key] })
    },
  })
}

export interface Expiring {
  player_id: number
  name: string
  age: number
  overall: number
  end_date: string
  wage_eur: number
  asks_eur: number
  years: number // the length he wants
  willing: boolean
  max_years?: number // the longest he'll sign
  asks_by_years?: Record<string, number> // the wage he asks for each length
}

export const useExpiring = (enabled = true) => useQuery({ queryKey: ['expiring'], queryFn: () => api.get<Expiring[]>('/transfers/contracts'), enabled })

export function useRenew() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (args: { playerId: number; wage_eur?: number; years?: number }) =>
      api.post<{ message: string }>(`/transfers/contracts/${args.playerId}/renew`, { wage_eur: args.wage_eur ?? null, years: args.years ?? null }),
    onSuccess: () => void invalidate(),
  })
}

export interface LoanRow {
  player: ClubRef
  parent: ClubRef
  borrower: ClubRef
  end: string
  wage_eur: number
  yours_out: boolean
}

export const useLoans = () => useQuery({ queryKey: ['loans'], queryFn: () => api.get<LoanRow[]>('/transfers/loans') })

export function useAskLoan() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (body: { player_id: number; share: number; length?: LoanLength }) => api.post<OfferResult>('/transfers/loan', body),
    onSuccess: (result) => {
      if (result.status === 'accepted') void invalidate()
    },
  })
}

export interface OverviewPlayer {
  player: ClubRef
  age: number
  position: string
  overall: number
  club: ClubRef | null
  value_eur: number
}

export interface OverviewTransfer {
  date: string
  player: ClubRef
  age: number | null
  position: string | null
  overall: number | null
  from_club: ClubRef | null
  to_club: ClubRef | null
  fee_eur: number
  yours: boolean
}

export interface OverviewProspect extends OverviewPlayer {
  potential_low: number
  potential_high: number
  potential_label: string
}

export interface MarketOverview {
  season: string
  biggest_transfers: OverviewTransfer[]
  most_valuable: OverviewPlayer[]
  prospects: OverviewProspect[]
}

/** The world's biggest moves this season, most valuable players and best young prospects. */
export const useMarketOverview = () => useQuery({ queryKey: ['market-overview'], queryFn: () => api.get<MarketOverview>('/market/overview') })
