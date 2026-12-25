import { describe, expect, it } from 'vitest'

import { type CareerKind, MENUS, type NavContext, resolveMenu } from './nav'

const context = (kind: CareerKind, more: Partial<NavContext> = {}): NavContext => ({ kind, clubId: 7, mls: false, europe: true, country: false, ...more })
const items = (c: NavContext, path = '/', tab = '') => resolveMenu(c, path, tab).flatMap((g) => g.items)
const active = (c: NavContext, path: string, tab = '') => {
  const lit = items(c, path, tab).filter((i) => i.active)
  expect(lit.length).toBeLessThanOrEqual(1)
  return lit[0] && [lit[0].label, lit[0].pages.find((p) => p.active)?.label]
}

describe('each career’s menu', () => {
  it.each(Object.keys(MENUS) as CareerKind[])('%s: a short menu, no two entries alike, four of them the phone’s tabs', (kind) => {
    const shown = items(context(kind, { mls: true, country: kind !== 'nation' }))
    expect(shown.length).toBeLessThanOrEqual(12)
    expect(new Set(shown.map((i) => i.label)).size).toBe(shown.length)
    expect(shown.filter((i) => i.phoneTab)).toHaveLength(4)
  })

  it('leaves out what a career does not have', () => {
    const labels = (kind: CareerKind) => items(context(kind)).flatMap((i) => [i.label, ...i.pages.map((p) => p.label)])
    expect(labels('club')).not.toContain('Recruiting')
    expect(labels('club')).not.toContain('MLS roster')
    for (const none of ['Transfers', 'Finances', 'Competitions']) expect(labels('college')).not.toContain(none)
    for (const none of ['Transfers', 'Finances', 'Club & history', 'Conference']) expect(labels('nation')).not.toContain(none)
  })

  it('opens every kind of football to every kind of career', () => {
    const routes = (kind: CareerKind) => items(context(kind)).flatMap((i) => [i.to, ...i.pages.map((p) => p.to)])
    for (const kind of Object.keys(MENUS) as CareerKind[]) expect(routes(kind)).toEqual(expect.arrayContaining(['/league', '/cups', '/europe', '/international', '/college']))
    expect(active(context('college'), '/cups')).toEqual(['World football', 'Cups'])
    expect(active(context('nation'), '/college', 'ncaa')).toEqual(['Club football', 'College'])
  })

  it('shows MLS’s pages, Europe and a second team only where there are any', () => {
    const mls = items(context('club', { mls: true, europe: false }))
    expect(mls.find((i) => i.label === 'Squad')?.pages.map((p) => p.label)).toEqual(['Squad', 'MLS roster'])
    expect(mls.find((i) => i.label === 'Transfers')?.pages.map((p) => p.label)).toEqual(['Transfers', 'SuperDraft'])
    expect(mls.find((i) => i.label === 'Competitions')?.pages.map((p) => p.label)).not.toContain('Europe')
    expect(items(context('club')).find((i) => i.label === 'Squad')?.pages).toEqual([]) // one page needs no tabs
    expect(items(context('club', { country: true })).map((i) => i.label)).toContain('My country')
  })
})

describe('the entry for an address', () => {
  it('finds a page under its entry', () => {
    expect(active(context('club'), '/')).toEqual(['Home', undefined])
    expect(active(context('club'), '/matchday')).toEqual(['Home', undefined])
    expect(active(context('club'), '/cups')).toEqual(['Competitions', 'Cups'])
    expect(active(context('club'), '/clubs/7')).toEqual(['Club & history', 'Club page'])
    expect(active(context('club'), '/clubs/70')).toBeUndefined() // another club
  })

  it('tells the pages of one route apart by its tab', () => {
    expect(active(context('college'), '/college')).toEqual(['Conference', 'Tables'])
    expect(active(context('college'), '/college', 'results')).toEqual(['Conference', 'Results'])
    expect(active(context('college'), '/college', 'ncaa')).toEqual(['Rankings & NCAAs', 'NCAA tournament'])
    expect(active(context('nation'), '/international')).toEqual(['Squad', undefined])
    expect(active(context('nation'), '/international', 'cwc')).toEqual(['World Cup', 'Club World Cup'])
    expect(active(context('club', { country: true }), '/international', 'mine')).toEqual(['My country', undefined])
    expect(active(context('club'), '/international', 'mine')).toEqual(['Competitions', 'International'])
    // My country isn't one of the Competitions tabs, though it shares International's address.
    const marked = resolveMenu(context('club', { country: true }), '/international', 'mine').flatMap((g) => g.items).flatMap((i) => i.pages).filter((p) => p.active)
    expect(marked).toEqual([])
  })

  it('puts the SuperDraft under Transfers for an MLS club, and by college soccer for the rest', () => {
    expect(active(context('club', { mls: true }), '/draft')).toEqual(['Transfers', 'SuperDraft'])
    expect(active(context('club'), '/draft')?.[0]).toBe('Competitions')
    expect(active(context('college'), '/draft')?.[0]).toBe('Rankings & NCAAs')
  })
})
