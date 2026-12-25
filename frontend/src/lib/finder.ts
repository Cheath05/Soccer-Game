import type { FindFilters, FindSort, Who } from '../api/findPlayers'

// What the player search offers: ready-made lists, the orders, and what's been narrowed.

export interface Find extends FindFilters {
  who: Who
}

/** A sensible start for either kind of player, and for "Clear". */
export const START: FindFilters = { sort: 'overall' }

export interface ReadyMade {
  label: string
  filters: FindFilters
  /** Only the professionals have contracts, clubs to leave and a price. */
  pro?: boolean
}

export const READY_MADE: ReadyMade[] = [
  { label: 'Best players', filters: START },
  { label: 'Best prospects', filters: { sort: 'potential', max_age: 21 } },
  { label: 'Most valuable', filters: { sort: 'value' }, pro: true },
  { label: 'Most room to grow', filters: { sort: 'growth', max_age: 23 } },
  { label: 'Top scorers', filters: { sort: 'goals' } },
  { label: 'Most assists', filters: { sort: 'assists' } },
  { label: 'Best this season', filters: { sort: 'rating' } },
  { label: 'For sale', filters: { sort: 'overall', listed_only: true }, pro: true },
  { label: 'Contract ending', filters: { sort: 'overall', ending: true }, pro: true },
  { label: 'Free agents', filters: { sort: 'overall', free_agents: true }, pro: true },
]

export const SORTS: { value: FindSort; label: string; pro?: boolean }[] = [
  { value: 'overall', label: 'Overall' },
  { value: 'potential', label: 'Potential' },
  { value: 'growth', label: 'Room to grow' },
  { value: 'value', label: 'Value', pro: true },
  { value: 'wage', label: 'Wage', pro: true },
  { value: 'age', label: 'Age' },
  { value: 'name', label: 'Name' },
  { value: 'country', label: 'Country' },
  { value: 'club', label: 'Club' },
  { value: 'league', label: 'League' },
  { value: 'position', label: 'Position' },
  { value: 'contract', label: 'Contract end', pro: true },
  { value: 'goals', label: 'Goals' },
  { value: 'assists', label: 'Assists' },
  { value: 'apps', label: 'Matches played' },
  { value: 'rating', label: 'Average rating' },
]

/** The two ends of each order, the one it starts from first. */
export function ends(sort: FindSort): [string, string] {
  if (sort === 'age') return ['Youngest first', 'Oldest first']
  if (sort === 'contract') return ['Soonest first', 'Latest first']
  if (sort === 'position') return ['Goalkeepers first', 'Strikers first']
  if (sort === 'added') return ['Newest first', 'Oldest first']
  if (['name', 'country', 'club', 'league'].includes(sort)) return ['A to Z', 'Z to A']
  return ['Highest first', 'Lowest first']
}

/** The same filters with what doesn't matter left out, to compare and to send. */
export function tidy(filters: FindFilters): FindFilters {
  return Object.fromEntries(
    Object.entries(filters)
      .filter(([, v]) => v !== undefined && v !== '' && v !== false && !(Array.isArray(v) && v.length === 0))
      .sort(([a], [b]) => a.localeCompare(b)),
  ) as unknown as FindFilters
}

export const sameFind = (a: FindFilters, b: FindFilters) => JSON.stringify(tidy(a)) === JSON.stringify(tidy(b))

/** The filters college has none of go when the search turns to it. */
export function forWho(who: Who, filters: FindFilters): FindFilters {
  if (who === 'pro') return { ...filters, league: undefined } // a conference isn't a league
  const { listed_only: _a, ending: _b, free_agents: _c, max_value_eur: _d, max_wage_eur: _e, league: _f, ...rest } = filters
  return { ...rest, sort: SORTS.find((s) => s.value === rest.sort)?.pro ? 'overall' : rest.sort }
}

/** How many of the filters behind "More filters" are set. */
export function extras(f: FindFilters): number {
  return [
    f.min_overall !== undefined || f.max_overall !== undefined,
    f.min_age !== undefined || f.max_age !== undefined,
    f.min_potential,
    f.max_value_eur !== undefined,
    f.max_wage_eur !== undefined,
    f.free_agents,
    f.listed_only,
    f.ending,
  ].filter(Boolean).length
}
