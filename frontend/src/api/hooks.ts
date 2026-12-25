import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { type Currency, setCurrency, shownCurrency } from '../lib/format'
import { forgetTactics, lastTactics, rememberTactics, takeBackTactics, tacticsNow } from '../lib/tacticsUndo'
import { ApiError, api } from './client'
import type {
  AdvanceResult,
  CalendarData,
  Career,
  Changelog,
  ClubHistory,
  ClubOverview,
  ClubPlayer,
  ClubSearchResult,
  ClubWorldCupView,
  CollegeConferenceOption,
  Competition,
  Cup,
  CupSummary,
  Draft,
  Europe,
  EuropeList,
  EuropeRankings,
  Finances,
  Fixture,
  Health,
  InternationalOverview,
  LeagueOption,
  LeaguePlayoff,
  MatchReport,
  MyNation,
  Nation,
  NationOption,
  OfferRules,
  PlayerDetail,
  PlayerSeason,
  Qualifiers,
  SaveSlot,
  StartProgress,
  Season,
  SimLeague,
  SimStatus,
  SimTarget,
  SimulationSettings,
  SquadPlayer,
  Table,
  Tactics,
  TacticsTeam,
  TacticsUpdate,
  WorldCupFinals,
  CupHistory,
  Results,
} from './types'

// Refetched on focus once stale, so a tab left open across an update notices the new server.
export const useHealth = () =>
  useQuery({ queryKey: ['health'], queryFn: () => api.get<Health>('/health'), staleTime: 60_000, refetchOnWindowFocus: true })

export const useCareer = () =>
  useQuery({
    queryKey: ['career'],
    queryFn: () => api.get<Career>('/career'),
    retry: (count, error) => !(error instanceof ApiError && error.status === 409) && count < 2,
  })

/** Show money in another currency: kept with the career, whose prices are then quoted as round
 * figures in it, so everything is fetched again. */
export function useChooseCurrency() {
  const invalidate = useInvalidateAll()
  const hasCareer = useCareer().data !== undefined
  return (next: Currency) => {
    setCurrency(next)
    if (hasCareer) void api.put<Career>('/career/currency', { currency: next }).then(invalidate, () => undefined)
  }
}

export const useSaves = () => useQuery({ queryKey: ['saves'], queryFn: () => api.get<SaveSlot[]>('/saves') })

/** How far the career being started has got, polled twice a second while `starting`. */
export const useStartProgress = (starting: boolean) =>
  useQuery({
    queryKey: ['career-starting'],
    queryFn: () => api.get<StartProgress | null>('/saves/starting'),
    enabled: starting,
    refetchInterval: starting ? 500 : false,
    gcTime: 0,
  })

/** The NCAA programs a new career can coach (W9c), by conference (no career needed). */
export const useCollegePrograms = () =>
  useQuery({ queryKey: ['college-programs'], queryFn: () => api.get<CollegeConferenceOption[]>('/world/college-programs'), staleTime: Infinity })

/** The national teams a new career can manage without a club, the strongest first. */
export const useWorldNations = () =>
  useQuery({ queryKey: ['world-national-teams'], queryFn: () => api.get<NationOption[]>('/world/national-teams'), staleTime: Infinity })

export const useWorldLeagues = () =>
  useQuery({ queryKey: ['world-leagues'], queryFn: () => api.get<LeagueOption[]>('/world/leagues'), staleTime: Infinity })

/** The countries with a league or a cup, with their continent and their place in the lists. The
 * order follows the career's UEFA ranking, so it is fetched again whenever the game moves on. */
/** Every league that can be given fast results instead of full simulation (no career needed). */
export const useSimLeagues = () =>
  useQuery({ queryKey: ['sim-leagues'], queryFn: () => api.get<SimLeague[]>('/world/simulation'), staleTime: Infinity })

/** The career's Settings → Simulation: which leagues get fast results. */
export const useSimulation = () =>
  useQuery({ queryKey: ['simulation'], queryFn: () => api.get<SimulationSettings>('/settings/simulation') })

export function useSetSimulation() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (fast: string[]) => api.put<SimulationSettings>('/settings/simulation', { fast }),
    onSuccess: (data) => client.setQueryData(['simulation'], data),
  })
}

/** Settings → Position training: the assistant trains every player's alternate positions. */
export interface TrainingSetting {
  auto: boolean // your club's players
  training: number // your club's players learning a position now
  nation_auto: boolean | null // your national team's squad (null: no national team job)
  nation_training: number | null
  has_club: boolean
}

export const useTrainingSetting = () => useQuery({ queryKey: ['training-setting'], queryFn: () => api.get<TrainingSetting>('/settings/training') })

export function useSetTrainingSetting() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { auto?: boolean; nation_auto?: boolean }) => api.put<TrainingSetting>('/settings/training', body),
    onSuccess: (data) => {
      client.setQueryData(['training-setting'], data)
      void client.invalidateQueries({ queryKey: ['training'] })
    },
  })
}

/** Settings → Transfer offers: whether bids for your players stop the game, wait, or are answered by your prices. */
export const useOfferRules = () => useQuery({ queryKey: ['offer-rules'], queryFn: () => api.get<OfferRules>('/settings/offers') })

export function useSetOfferRules() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { mode: string; value_pct: number | null; loans: string }) => api.put<OfferRules>('/settings/offers', body),
    onSuccess: (data) => client.setQueryData(['offer-rules'], data),
  })
}

/** Your asking price for one of your players, in EUR (null: none). */
export function useSetAskingPrice() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (args: { playerId: number; feeEur: number | null }) => api.put<OfferRules>(`/settings/asking-price/${args.playerId}`, { fee_eur: args.feeEur }),
    onSuccess: (data) => client.setQueryData(['offer-rules'], data),
  })
}

/** International football: the national teams by Elo and the latest results. */
export const useInternational = () =>
  useQuery({ queryKey: ['international'], queryFn: () => api.get<InternationalOverview>('/international') })

/** The World Cup qualifiers: every stage's groups and ties, and who is through. */
export const useQualifiers = () =>
  useQuery({ queryKey: ['wc-qualifiers'], queryFn: () => api.get<Qualifiers>('/international/qualifiers') })

/** The next (or current) FIFA Club World Cup, or ``year``'s. */
export const useClubWorldCup = (year?: number) =>
  useQuery({
    queryKey: ['club-world-cup', year ?? 'current'],
    queryFn: () => api.get<ClubWorldCupView>(year ? `/international/club-world-cup?year=${year}` : '/international/club-world-cup'),
  })

/** The World Cup finals: groups and knockout rounds once drawn (``year``'s, else the current). */
export const useWorldCupFinals = (year?: number) =>
  useQuery({
    queryKey: ['wc-finals', year ?? 'current'],
    queryFn: () => api.get<WorldCupFinals>(year ? `/international/world-cup?year=${year}` : '/international/world-cup'),
  })

/** Every World Cup and Club World Cup final played in the career (GET /international/history). */
export const useCupHistory = () => useQuery({ queryKey: ['cup-history'], queryFn: () => api.get<CupHistory>('/international/history') })

export const useNations = () =>
  useQuery({ queryKey: ['nations'], queryFn: () => api.get<Nation[]>('/world/nations'), staleTime: Infinity, retry: 1 })

export const useCompetitions = () =>
  useQuery({ queryKey: ['competitions'], queryFn: () => api.get<Competition[]>('/competitions') })

export const useTable = (key: string | undefined, season?: number | null, phase?: string | null) =>
  useQuery({
    queryKey: ['table', key, season ?? null, phase ?? null],
    queryFn: () => {
      const query = new URLSearchParams()
      if (season) query.set('season', String(season))
      if (phase) query.set('phase', phase)
      const qs = query.toString()
      return api.get<Table>(`/competitions/${key}/table${qs ? `?${qs}` : ''}`)
    },
    enabled: !!key,
  })

export const usePlayoffs = (key: string | undefined, season?: number | null) =>
  useQuery({
    queryKey: ['playoffs', key, season ?? null],
    queryFn: () => api.get<LeaguePlayoff[]>(`/competitions/${key}/playoffs${season ? `?season=${season}` : ''}`),
    enabled: !!key,
  })

export const useCups = () => useQuery({ queryKey: ['cups'], queryFn: () => api.get<CupSummary[]>('/cups') })

export const useCup = (key: string | undefined, season?: number | null) =>
  useQuery({
    queryKey: ['cup', key, season ?? null],
    queryFn: () => api.get<Cup>(`/cups/${key}${season ? `?season=${season}` : ''}`),
    enabled: !!key,
  })

/** Whether this game has the European competitions, and what is on this season. Only asked once
 * there is a career; a server that predates them answers 404, which reads as "no Europe". */
export const useEuropeList = (enabled = true) =>
  useQuery({ queryKey: ['europe'], queryFn: () => api.get<EuropeList>('/europe'), enabled, retry: false })

export const useEurope = (key: string | undefined, season?: number | null) =>
  useQuery({
    queryKey: ['europe', key, season ?? null],
    queryFn: () => api.get<Europe>(`/europe/${key}${season ? `?season=${season}` : ''}`),
    enabled: !!key,
  })

/** UEFA's country ranking (five seasons) and the club coefficient ranking. */
export const useEuropeRankings = (enabled = true) =>
  useQuery({ queryKey: ['europe', 'rankings'], queryFn: () => api.get<EuropeRankings>('/europe/rankings'), enabled })

/** A competition's matches on a day (its last match day by then; null: its latest results). */
export const useResults = (key: string, day: string | null, season: number | null, conference?: string | null) => {
  const params = new URLSearchParams()
  if (day) params.set('day', day)
  if (season) params.set('season_id', String(season))
  if (conference) params.set('conference', conference)
  return useQuery({
    queryKey: ['results', key, params.toString()],
    queryFn: () => api.get<Results>(`/competitions/${key}/results?${params}`),
    placeholderData: (prev) => (prev?.competition === key ? prev : undefined),
  })
}

export const useSeasons = () => useQuery({ queryKey: ['seasons'], queryFn: () => api.get<Season[]>('/seasons') })

export const useClubHistory = (clubId: number | undefined) =>
  useQuery({ queryKey: ['club-history', clubId], queryFn: () => api.get<ClubHistory>(`/clubs/${clubId}/history`), enabled: !!clubId })

export const useSquad = (clubId: number | undefined) =>
  useQuery({ queryKey: ['squad', clubId], queryFn: () => api.get<SquadPlayer[]>(`/clubs/${clubId}/squad`), enabled: !!clubId })

export const useClub = (clubId: number) =>
  useQuery({ queryKey: ['club', clubId], queryFn: () => api.get<ClubOverview>(`/clubs/${clubId}`) })

export const useClubPlayers = (clubId: number) =>
  useQuery({ queryKey: ['club-players', clubId], queryFn: () => api.get<ClubPlayer[]>(`/clubs/${clubId}/players`), enabled: clubId > 0 })

export const useClubFixtures = (clubId: number | undefined, season?: number | null) =>
  useQuery({
    queryKey: ['fixtures', clubId, season ?? null],
    queryFn: () => api.get<Fixture[]>(`/clubs/${clubId}/fixtures${season ? `?season=${season}` : ''}`),
    enabled: !!clubId,
  })

export const usePlayer = (id: number) =>
  useQuery({ queryKey: ['player', id], queryFn: () => api.get<PlayerDetail>(`/players/${id}`) })

export const usePlayerSeasons = (id: number) =>
  useQuery({ queryKey: ['player-seasons', id], queryFn: () => api.get<PlayerSeason[]>(`/players/${id}/seasons`) })

export const useMatch = (id: number) =>
  useQuery({ queryKey: ['match', id], queryFn: () => api.get<MatchReport>(`/fixtures/${id}`) })

export const useFinances = (enabled = true) =>
  useQuery({ queryKey: ['finances'], queryFn: () => api.get<Finances>('/finances'), enabled })

/** `team` 'nation': the national team the user manages (W8 I5); else his club. */
export const useTactics = (team: TacticsTeam = 'club') =>
  useQuery({ queryKey: ['tactics', team], queryFn: () => api.get<Tactics>(team === 'nation' ? '/tactics?team=nation' : '/tactics') })

/** Anything that moves the game on invalidates every cached view of it. */
function useInvalidateAll() {
  const client = useQueryClient()
  return () => client.invalidateQueries({ predicate: (q) => q.queryKey[0] !== 'world-leagues' })
}

export function useAdvance() {
  const invalidate = useInvalidateAll()
  return useMutation({ mutationFn: () => api.post<AdvanceResult>('/career/advance'), onSuccess: invalidate })
}

/** The latest sim-to-date job, polled twice a second while it runs. */
export const useSimStatus = () =>
  useQuery({
    queryKey: ['sim'],
    queryFn: () => api.get<SimStatus | null>('/career/sim'),
    refetchInterval: (query) => (query.state.data?.running ? 500 : false),
  })

/** The user's calendar between two ISO dates. */
export const useCalendar = (from: string, to: string) =>
  useQuery({
    queryKey: ['calendar', from, to],
    queryFn: () => api.get<CalendarData>(`/calendar?from=${from}&to=${to}`),
    placeholderData: (previous) => previous,
  })

/** The "Sim to…" choices that depend on the fixture list (the next cup match...), refetched when the game moves on. */
export const useSimTargets = (date: string) =>
  useQuery({ queryKey: ['sim-targets', date], queryFn: () => api.get<SimTarget[]>('/career/sim/targets') })

/** Clubs matching a few letters of a name, for the header search. */
export const useClubSearch = (q: string) =>
  useQuery({
    queryKey: ['club-search', q],
    queryFn: () => api.get<ClubSearchResult[]>(`/clubs/search?q=${encodeURIComponent(q)}`),
    enabled: q.trim().length >= 2,
    placeholderData: (previous) => previous,
    staleTime: 30_000,
  })

/** Sim to a date (ISO), or to a server-computed target (a key from `useSimTargets`). */
export function useStartSim() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (to: string | { target: string }) => api.post<SimStatus>('/career/sim', typeof to === 'string' ? { until: to } : to),
    onSuccess: (data) => client.setQueryData(['sim'], data),
  })
}

export function useStopSim() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<SimStatus | null>('/career/sim/stop'),
    onSuccess: (data) => client.setQueryData(['sim'], data),
  })
}

export function usePlayInstant() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (fixtureId: number) => api.post<MatchReport>(`/fixtures/${fixtureId}/play`),
    onSuccess: invalidate,
  })
}

/** Shows a tactic the server has just saved, and asks again for what depends on it. */
function useShowTactics(team: TacticsTeam) {
  const client = useQueryClient()
  return (data: Tactics) => {
    client.setQueryData(['tactics', team], data)
    void client.invalidateQueries({ queryKey: ['lineup-checks', team] })
    void client.invalidateQueries({ queryKey: ['style-training', 'all'] }) // which style your coaches train for
  }
}

/** For the changes to a tactic that Undo takes back (lib/tacticsUndo.ts): the tactic as it is before one. */
function useUndoable(team: TacticsTeam) {
  const client = useQueryClient()
  return {
    onMutate: () => rememberTactics(team, tacticsNow(client.getQueryData<Tactics>(['tactics', team]))) ?? null,
    onError: (_error: Error, _body: unknown, before: TacticsUpdate | null | undefined) => before && forgetTactics(team, before),
  }
}

export function useSaveTactics(team: TacticsTeam = 'club') {
  const show = useShowTactics(team)
  return useMutation({
    mutationFn: (body: TacticsUpdate) => api.put<Tactics>(team === 'nation' ? '/tactics?team=nation' : '/tactics', body),
    ...useUndoable(team),
    onSuccess: show,
  })
}

/** Puts the tactic back as it was before the last change to it. */
export function useUndoTactics(team: TacticsTeam = 'club') {
  const show = useShowTactics(team)
  return useMutation({
    mutationFn: async () => {
      const before = lastTactics(team)
      if (!before) throw new Error('There is nothing to undo.')
      return api.put<Tactics>(team === 'nation' ? '/tactics?team=nation' : '/tactics', before)
    },
    onSuccess: (data) => {
      takeBackTactics(team)
      show(data)
    },
    // Refused (he had a player who has since left, say): say so, and let the next press go one further back.
    onError: (error) => {
      if (error instanceof ApiError) takeBackTactics(team)
    },
  })
}

/** The national team the user manages (W8 I5): the players he can call up and its matches. */
export const useMyNation = (enabled = true) => useQuery({ queryKey: ['my-nation'], queryFn: () => api.get<MyNation>('/international/my-team'), enabled })

export function useNationJob() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (code: string | null) => (code ? api.post<MyNation>('/international/job', { code }) : api.delete<MyNation>('/international/job')),
    onSuccess: invalidate,
  })
}

/** Take (``accept``) or turn down a club's offer to a manager who has only a country. */
export function useClubOffer() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ clubId, accept }: { clubId: number; accept: boolean }) =>
      accept ? api.post<MyNation>(`/international/club-offers/${clubId}`, {}) : api.delete<MyNation>(`/international/club-offers/${clubId}`),
    onSuccess: invalidate,
  })
}

export function useSaveNationSquad() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (playerIds: number[]) => api.put<MyNation>('/international/my-team/squad', { player_ids: playerIds }),
    onSuccess: invalidate,
  })
}

/** "Pick best XI and bench": the automatic line-up, each player in the role he rates highest in. */
export function usePickBestXi(team: TacticsTeam = 'club') {
  const show = useShowTactics(team)
  return useMutation({
    mutationFn: () => api.post<Tactics>(team === 'nation' ? '/tactics/best?team=nation' : '/tactics/best', {}),
    ...useUndoable(team),
    onSuccess: show,
  })
}

/** `budget` is the sandbox: euros for fees and wages to start with (null: the board's own).
 * `boardEnabled` false plays without a board. */
export function useNewCareer() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (args: { slot: number; clubId: number | null; collegeProgram?: string | null; collegeMode?: 'classic' | 'builder'; nationCode?: string | null; manager: string; budget?: number | null; ownMoney?: number | null; boardEnabled?: boolean; fastLeagues?: string[] }) =>
      api.post<Career>(`/saves/${args.slot}/new`, {
        club_id: args.clubId,
        college_program: args.collegeProgram ?? null,
        college_mode: args.collegeMode ?? 'classic',
        nation_code: args.nationCode ?? null,
        manager_name: args.manager,
        budget_eur: args.budget ?? null,
        own_money_eur: args.ownMoney ?? null,
        board_enabled: args.boardEnabled ?? true,
        currency: shownCurrency(),
        fast_leagues: args.fastLeagues ?? [],
      }),
    onSuccess: () => {
      forgetTactics() // another career, with nothing of this one's to undo
      return invalidate()
    },
  })
}

/** Turn the user's board on or off: the budget is worked out again, so the finances (and the
 * club's overview, which shows the budget) are refetched. The answer is the new finances: the
 * page shows them at once, and the refetch only confirms them. */
export function useSetBoard() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (enabled: boolean) => api.put<Finances>('/career/board', { enabled }),
    onSuccess: (data) => {
      client.setQueryData(['finances'], data)
      void client.invalidateQueries({ queryKey: ['finances'] })
      void client.invalidateQueries({ queryKey: ['club'] })
    },
  })
}

export function useLoadCareer() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (args: { slot: number; autosave?: boolean }) =>
      api.post<Career>(`/saves/${args.slot}/load${args.autosave ? '?autosave=true' : ''}`),
    onSuccess: () => {
      forgetTactics()
      return invalidate()
    },
  })
}

/** Delete a slot's career for good (its save, autosave and backups); the one being played is
 * closed first. */
export function useDeleteCareer() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (slot: number) => api.delete<SaveSlot[]>(`/saves/${slot}`),
    onSuccess: invalidate,
  })
}

export function useReleasePlayer() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (playerId: number) => api.post<PlayerDetail>(`/players/${playerId}/release`),
    onSuccess: invalidate,
  })
}

export function useSaveGame() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<SaveSlot[]>('/saves/save'),
    onSuccess: (data) => client.setQueryData(['saves'], data),
  })
}

/** The user's saved tactics (api/routes.py tactics/presets). */
export interface TacticPreset {
  id: number
  name: string
  formation: string
  with_lineup: boolean // saved with its line-up
  saved: string // the game date
}

export const useTacticPresets = () =>
  useQuery({ queryKey: ['tactic-presets'], queryFn: () => api.get<TacticPreset[]>('/tactics/presets') })

export function useSaveTacticPreset() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { name: string; with_lineup: boolean }) => api.post<TacticPreset[]>('/tactics/presets', body),
    onSuccess: (data) => client.setQueryData(['tactic-presets'], data),
  })
}

export function useLoadTacticPreset() {
  const show = useShowTactics('club')
  return useMutation({
    mutationFn: (id: number) => api.post<Tactics>(`/tactics/presets/${id}/load`, {}),
    ...useUndoable('club'),
    onSuccess: show,
  })
}

export function useDeleteTacticPreset() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api.delete<TacticPreset[]>(`/tactics/presets/${id}`),
    onSuccess: (data) => client.setQueryData(['tactic-presets'], data),
  })
}

/** The patch notes, fetched when the What's new window opens (`enabled`) and kept for a while. */
export const useChangelog = (enabled: boolean) =>
  useQuery({ queryKey: ['changelog'], queryFn: () => api.get<Changelog>('/changelog'), enabled, staleTime: 10 * 60_000, retry: 1 })

export const useDraft = (enabled = true) =>
  useQuery({ queryKey: ['draft'], queryFn: () => api.get<Draft>('/draft'), enabled, retry: false })

export function useDraftBoard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (playerIds: number[]) => api.put<Draft>('/draft/board', { player_ids: playerIds }),
    onSuccess: (data) => qc.setQueryData(['draft'], data),
  })
}

export function useSignPick() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (playerId: number) => api.post<Draft>(`/draft/sign/${playerId}`),
    onSuccess: (data) => {
      qc.setQueryData(['draft'], data)
      void qc.invalidateQueries({ queryKey: ['squad'] })
    },
  })
}
