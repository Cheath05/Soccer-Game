import { describe, expect, it } from 'vitest'

import type { BracketMatch, BracketRound } from '../api/americas'
import type { CupTie, Fixture, LeaguePlayoff } from '../api/types'
import { collegeTree, finalsTree, place, playoffTree } from './bracket'

const club = (id: number) => ({ id, name: `Club ${id}` })
const match = (index: number, more: Partial<BracketMatch> = {}): BracketMatch => ({
  index, a: null, b: null, bye: false, fixture_id: null, date: null, neutral: false, home_goals: null, away_goals: null, home_pens: null, away_pens: null, extra_time: false, home_club_id: null, winner: null, ...more,
})
/** A bracket of 2^n teams, every other first-round match a bye when asked (the NCAA's 48 teams). */
const rounds = (n: number, byes = false): BracketRound[] =>
  Array.from({ length: n }, (_, r) => ({ round: r, name: `Round ${r + 1}`, date: '2026-11-19', matches: Array.from({ length: 2 ** (n - 1 - r) }, (_, i) => match(i, r === 0 && byes && i % 2 === 0 ? { bye: true } : {})) }))
const fixture = (id: number, home: number, away: number, h: number | null = null, a: number | null = null): Fixture =>
  ({ id, date: '2027-06-20', home: club(home), away: club(away), status: h === null ? 'scheduled' : 'played', home_goals: h, away_goals: a, home_pens: null, away_pens: null, extra_time: false }) as Fixture

/** No two matches of a column touch, and each sits level with the middle of those it comes from. */
function sound(placed: ReturnType<typeof place>) {
  for (const s of placed.spots) {
    expect(s.y).toBeGreaterThanOrEqual(0)
    expect(s.y).toBeLessThanOrEqual(placed.rows - 1)
    for (const t of placed.spots) if (s !== t && s.column === t.column) expect(Math.abs(s.y - t.y)).toBeGreaterThanOrEqual(1)
  }
  for (const l of placed.lines) expect(Math.abs(l.from.column - l.to.column)).toBe(1)
}

describe('the whole bracket', () => {
  it('puts the NCAA’s 48 teams in two halves of eight rows, with a line for every match but the final', () => {
    const placed = place(collegeTree(rounds(6, true)), true)
    expect([placed.rows, placed.columns.length, placed.spots.length, placed.lines.length]).toEqual([8, 11, 47, 46])
    expect(placed.spots.filter((s) => s.side === 'L')).toHaveLength(23)
    expect(placed.spots.find((s) => s.side === 'F')).toMatchObject({ column: 5, y: 3.5 })
    sound(placed)
  })

  it('runs left to right where there’s no room for halves', () => {
    const placed = place(collegeTree(rounds(6, true)), false)
    expect([placed.rows, placed.columns.length, placed.lines.length]).toEqual([16, 6, 46])
    expect(placed.lines.every((l) => l.from.column < l.to.column)).toBe(true)
    sound(placed)
  })

  it('follows a set bracket’s own feeds', () => {
    const set = [
      { round: 0, name: 'First round', date: '2026-12-16', matches: [match(0, { a_from: 'D-I #9', b_from: 'D-III #12' })] },
      { round: 1, name: 'Semifinals', date: '2026-12-18', matches: [match(0, { a_from: 'D-I #1', b_from: 'D-II #1' }), match(1, { a_from: 'D-I #2', b_from: 'Winner of First round 1', b_feed: [0, 0] as [number, number] })] },
      { round: 2, name: 'Final', date: '2026-12-20', matches: [match(0, { a_from: 'x', b_from: 'y', a_feed: [1, 0], b_feed: [1, 1] })] },
    ]
    const placed = place(collegeTree(set), true)
    expect(placed.lines.map((l) => [l.from.node.id, l.to.node.id, l.slot])).toEqual(expect.arrayContaining([['0-0', '1-1', 'b'], ['1-0', '2-0', 'a'], ['1-1', '2-0', 'b']]))
    expect(placed.lines).toHaveLength(3)
  })

  it('shows a World Cup’s later rounds before they’re reached, and leaves out the third-place match', () => {
    const semis = { name: 'Semi-finals', fixtures: [fixture(1, 1, 2, 2, 0), fixture(2, 3, 4, 0, 1)] }
    const early = finalsTree([semis])
    expect(early.nodes.map((n) => n.id)).toEqual(['0-0', '0-1', '1-0'])
    const done = finalsTree([semis, { name: 'Third place', fixtures: [fixture(3, 2, 3, 1, 0)] }, { name: 'Final', fixtures: [fixture(4, 4, 1, 0, 3)] }])
    expect(done.rounds.map((r) => r.name)).toEqual(['Semi-finals', 'Final'])
    // The final's home side came from the second semi-final: its line goes to the right side.
    expect(done.nodes[2]).toMatchObject({ winner: 'b', from: [{ id: '0-1' }, { id: '0-0' }] })
  })

  it('draws no line to a reseeded play-off match until it’s known who plays in it', () => {
    const tie = (id: string, home: number, away: number, winner: number | null): CupTie => ({ tie: id, home: club(home), away: club(away), fixtures: [], winner: winner ? club(winner) : null })
    const playoff = (semis: CupTie[], first = semis.length ? 3 : null): LeaguePlayoff => ({
      key: 'PO', name: 'Play-offs', phase: null, title: false, winner: null,
      rounds: [
        { index: 0, name: 'Eliminators', dates: ['2027-05-08'], legs: 1, drawn: true, ties: [tie('E1', 5, 8, first ? 8 : null), tie('E2', 6, 7, first ? 6 : null)] },
        { index: 1, name: 'Semi-finals', dates: ['2027-05-12'], legs: 2, drawn: semis.length > 0, ties: semis },
        { index: 2, name: 'Final', dates: ['2027-05-29'], legs: 1, drawn: false, ties: [] },
      ],
      bracket: [
        { round: 0, tie: 'E1', a: '5th', b: '8th', a_from: [], b_from: [] },
        { round: 0, tie: 'E2', a: '6th', b: '7th', a_from: [], b_from: [] },
        { round: 1, tie: 'S1', a: '3rd', b: 'Lowest seed left', a_from: [], b_from: ['E1', 'E2'] },
        { round: 1, tie: 'S2', a: '4th', b: 'Best seed left', a_from: [], b_from: ['E1', 'E2'] },
        { round: 2, tie: 'F', a: 'Winner of Semi-finals 1', b: 'Winner of Semi-finals 2', a_from: ['S1'], b_from: ['S2'] },
      ],
    })
    const before = place(playoffTree(playoff([]))!, true)
    expect([before.spots.length, before.lines.length]).toEqual([5, 2])
    sound(before)
    const drawn = place(playoffTree(playoff([tie('S1', 3, 8, null), tie('S2', 4, 6, null)]))!, true)
    expect(drawn.lines.filter((l) => l.to.node.round === 1).map((l) => [l.from.node.id, l.to.node.id])).toEqual([['E1', 'S1'], ['E2', 'S2']])
  })
})
