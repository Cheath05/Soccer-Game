import { describe, expect, it } from 'vitest'

import { ends, extras, forWho, READY_MADE, sameFind, SORTS, START, tidy } from './finder'

describe('the player search', () => {
  it('knows a ready-made list from the same filters set by hand', () => {
    const prospects = READY_MADE.find((r) => r.label === 'Best prospects')!.filters
    expect(sameFind(prospects, { max_age: 21, name: '', position: [], sort: 'potential', listed_only: false })).toBe(true)
    expect(sameFind(prospects, { ...prospects, country: '9' })).toBe(false)
    expect(tidy({ sort: 'overall', reverse: false, min_age: 0 })).toEqual({ min_age: 0, sort: 'overall' })
  })

  it('offers no two lists alike', () => {
    for (const a of READY_MADE) expect(READY_MADE.filter((b) => sameFind(a.filters, b.filters))).toEqual([a])
  })

  it('leaves out what college has none of', () => {
    expect(tidy(forWho('college', { sort: 'value', max_age: 21, listed_only: true, max_value_eur: 5, league: 'ENG1' }))).toEqual({ max_age: 21, sort: 'overall' })
    expect(tidy(forWho('college', { sort: 'goals' }))).toEqual({ sort: 'goals' })
    expect(tidy(forWho('pro', { sort: 'potential', league: 'ACC', country: '3' }))).toEqual({ country: '3', sort: 'potential' })
  })

  it('counts what is behind More filters, and says which end each order starts from', () => {
    expect(extras(START)).toBe(0)
    expect(extras({ sort: 'overall', country: '3', min_age: 18, max_age: 21, ending: true })).toBe(2)
    for (const s of SORTS) expect(new Set(ends(s.value)).size).toBe(2)
  })
})
