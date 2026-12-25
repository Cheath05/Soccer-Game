import type { ClubRef, CupRound, CupTie, Fixture, LeaguePlayoff } from '../api/types'
import type { BracketRound, BracketSide } from '../api/americas'
import { shortDate } from './format'

// A knockout tournament as a tree, whatever its kind: the college tournaments, the All-Division
// Tournament, Europe's knockouts, a league's play-offs, the World Cup and the Club World Cup.
// Each has a function here that turns its answer into nodes; place() then gives every match its
// spot, and components/BracketTree.tsx draws it.

export interface TreeSide {
  club: ClubRef | null
  label: string // the club's name, or where the side comes from while it isn't known
  seed?: number | null
  goals?: number | null
  pens?: number | null
}

/** Where a side comes from. ``sure``: false when it only looks likely (a reseeded round not drawn
 * yet): the match is placed there, but no line is drawn. */
export interface Feed {
  id: string
  sure: boolean
}

export interface TreeNode {
  id: string
  round: number
  a: TreeSide
  b: TreeSide
  from: [Feed | null, Feed | null]
  winner: 'a' | 'b' | null
  note: string | null
  fixture: number | null // the match report to open
}

export interface TreeRound {
  name: string
  when: string | null
}

export interface Tree {
  rounds: TreeRound[]
  nodes: TreeNode[] // the last round's one match is the final
}

const sure = (id: string): Feed => ({ id, sure: true })
const EMPTY: TreeSide = { club: null, label: 'To be decided' }

// --- each kind of tournament ----------------------------------------------------------------

/** A college tournament. A first-round bye isn't a match: the side just starts a round later. */
export function collegeTree(rounds: BracketRound[]): Tree {
  const byes = new Set(rounds.flatMap((r) => r.matches.filter((m) => m.bye).map((m) => `${r.round}-${m.index}`)))
  const feed = (id: string | null) => (id === null || byes.has(id) ? null : sure(id))
  const nodes = rounds.flatMap((r, k) =>
    r.matches
      .filter((m) => !m.bye)
      .map((m): TreeNode => {
        const set = m.a_from !== undefined && m.a_from !== null
        const before = (given: [number, number] | null | undefined, n: number) => (given ? `${rounds[given[0]].round}-${given[1]}` : set || k === 0 ? null : `${rounds[k - 1].round}-${n}`)
        const side = (s: BracketSide | null, from?: string | null): TreeSide => {
          if (!s) return { ...EMPTY, label: from ?? EMPTY.label }
          const home = m.home_club_id === s.club.id
          return { club: s.club, label: s.club.name, seed: s.seed, goals: home ? m.home_goals : m.away_goals, pens: home ? m.home_pens : m.away_pens }
        }
        return {
          id: `${r.round}-${m.index}`,
          round: k,
          a: side(m.a, m.a_from),
          b: side(m.b, m.b_from),
          from: [feed(before(m.a_feed, 2 * m.index)), feed(before(m.b_feed, 2 * m.index + 1))],
          winner: !m.winner ? null : m.winner.seed === m.a?.seed ? 'a' : 'b',
          note: [m.date ? shortDate(m.date) : null, m.extra_time && m.home_pens === null ? 'aet' : null, m.home_pens !== null ? 'pens' : null].filter(Boolean).join(' · ') || null,
          fixture: m.fixture_id !== null && m.home_goals !== null ? m.fixture_id : null,
        }
      }),
  )
  return { rounds: rounds.map((r) => ({ name: r.name, when: shortDate(r.date) })), nodes }
}

/** The World Cup's or Club World Cup's knockouts: matches 2i and 2i+1 of a round feed match i of the
 * next. The rounds not reached yet are filled in, so the whole bracket shows from the start. */
export function finalsTree(played: { name: string; fixtures: Fixture[] }[]): Tree {
  const known = played.filter((r) => r.fixtures.length > 1 || r === played[played.length - 1]).filter((r) => !/third/i.test(r.name))
  const first = known[0]?.fixtures.length ?? 0
  const names: Record<number, string> = { 8: 'Round of 16', 4: 'Quarter-finals', 2: 'Semi-finals', 1: 'Final' }
  const rounds: TreeRound[] = []
  const nodes: TreeNode[] = []
  for (let k = 0, size = first; size >= 1; k++, size = Math.floor(size / 2)) {
    const r = known[k]
    rounds.push({ name: r?.name ?? names[size] ?? `Last ${size * 2}`, when: r ? shortDate(r.fixtures[0].date) : null })
    for (let i = 0; i < size; i++) {
      const f = r?.fixtures[i]
      const from: TreeNode['from'] = k === 0 ? [null, null] : [sure(`${k - 1}-${2 * i}`), sure(`${k - 1}-${2 * i + 1}`)]
      if (!f) {
        nodes.push({ id: `${k}-${i}`, round: k, a: EMPTY, b: EMPTY, from, winner: null, note: null, fixture: null })
        continue
      }
      const done = f.status === 'played'
      const won = (f.home_goals ?? 0) - (f.away_goals ?? 0) || (f.home_pens ?? 0) - (f.away_pens ?? 0)
      nodes.push({
        id: `${k}-${i}`,
        round: k,
        a: { club: f.home, label: f.home.name, goals: f.home_goals, pens: f.home_pens },
        b: { club: f.away, label: f.away.name, goals: f.away_goals, pens: f.away_pens },
        from: untangle(from, f.home.id, nodes),
        winner: !done ? null : won > 0 ? 'a' : 'b',
        note: [shortDate(f.date), f.home_pens !== null ? 'pens' : f.extra_time ? 'aet' : null].filter(Boolean).join(' · '),
        fixture: done ? f.id : null,
      })
    }
  }
  return { rounds, nodes }
}

/** The two matches a tie comes from, the one its first side won first. */
function untangle(from: TreeNode['from'], first: number, nodes: TreeNode[]): TreeNode['from'] {
  const winner = (feed: Feed | null) => {
    const n = nodes.find((x) => x.id === feed?.id)
    return n?.winner ? n[n.winner].club?.id : undefined
  }
  return winner(from[1]) === first ? [from[1], from[0]] : from
}

/** A tie's goals over its matches (a series: its wins), and the last match's penalties. */
export function tieScore(tie: CupTie, club: ClubRef, series = false): { goals: number | null; pens: number | null } {
  const played = tie.fixtures.filter((f) => f.status === 'played')
  if (!played.length) return { goals: null, pens: null }
  const mine = (f: Fixture) => (f.home.id === club.id ? [f.home_goals ?? 0, f.away_goals ?? 0, f.home_pens, f.away_pens] : [f.away_goals ?? 0, f.home_goals ?? 0, f.away_pens, f.home_pens])
  if (series) return { goals: played.filter((f) => { const [a, b, p, q] = mine(f); return a! - b! || (p ?? 0) - (q ?? 0) ? (a! - b! || (p ?? 0) - (q ?? 0)) > 0 : false }).length, pens: null }
  return { goals: played.reduce((n, f) => n + mine(f)[0]!, 0), pens: mine(played[played.length - 1])[2] }
}

/** A cup-style tie as a match of the tree; ``a`` and ``b``: its sides while it isn't drawn. */
export function tieNode(id: string, round: number, tie: CupTie | null, info: CupRound | undefined, from: TreeNode['from'], a: TreeSide, b: TreeSide): TreeNode {
  const series = (info?.games ?? 1) > 1
  const side = (s: TreeSide): TreeSide => (tie && s.club ? { ...s, ...tieScore(tie, s.club, series) } : s)
  const done = tie?.fixtures.filter((f) => f.status === 'played') ?? []
  const last = done[done.length - 1]
  const next = tie && !tie.winner ? tie.fixtures.find((f) => f.status !== 'played') : undefined
  return {
    id,
    round,
    a: side(a),
    b: side(b),
    from,
    winner: !tie?.winner ? null : tie.winner.id === a.club?.id ? 'a' : 'b',
    note: next ? shortDate(next.date) : last?.home_pens != null ? 'pens' : series && last ? 'games won' : (info?.legs ?? 1) > 1 && last ? 'aggregate' : last ? shortDate(last.date) : null,
    fixture: last?.id ?? null,
  }
}

/** A league's play-offs, from its rules: every place shows before it's drawn. */
export function playoffTree(p: LeaguePlayoff): Tree | null {
  if (!p.bracket?.length) return null
  const ties = new Map(p.rounds.flatMap((r) => r.ties.map((t) => [t.tie, t] as const)))
  const used = new Set<string>()
  const nodes = p.bracket.map((slot) => {
    const tie = ties.get(slot.tie) ?? null
    const feed = (from: string[], club: ClubRef | null): Feed | null => {
      if (!from.length) return null
      const won = club && from.find((id) => ties.get(id)?.winner?.id === club.id)
      const id = won || (from.length === 1 ? from[0] : from.find((x) => !used.has(x)))
      if (!id) return null
      used.add(id)
      return { id, sure: !!won || from.length === 1 }
    }
    const a: TreeSide = tie ? { club: tie.home, label: tie.home.name } : { club: null, label: slot.a }
    const b: TreeSide = tie?.away ? { club: tie.away, label: tie.away.name } : { club: null, label: slot.b }
    return { slot, tie, a, b, feed }
  })
  // A round's sure feeds are taken before its guesses, so a guess never takes another's place.
  const built = p.rounds.flatMap((info, round) => {
    const here = nodes.filter((n) => n.slot.round === round)
    const swapped = here.map((n) => (n.tie && n.slot.a_from.length !== n.slot.b_from.length && !fits(n.slot.a_from, n.a.club, ties) ? { ...n, slot: { ...n.slot, a_from: n.slot.b_from, b_from: n.slot.a_from } } : n))
    const from = new Map<string, TreeNode['from']>()
    for (const many of [false, true])
      for (const n of swapped) {
        const old = from.get(n.slot.tie) ?? [null, null]
        const pick = (ids: string[], club: ClubRef | null, was: Feed | null) => (ids.length > 1 === many ? n.feed(ids, club) : was)
        from.set(n.slot.tie, [pick(n.slot.a_from, n.a.club, old[0]), pick(n.slot.b_from, n.b.club, old[1])])
      }
    return swapped.map((n) => tieNode(n.slot.tie, round, n.tie, info, from.get(n.slot.tie)!, n.a, n.b))
  })
  return { rounds: p.rounds.map((r) => ({ name: r.name, when: r.dates[0] ? shortDate(r.dates[0]) : null })), nodes: built }
}

const fits = (from: string[], club: ClubRef | null, ties: Map<string, CupTie>) => (from.length ? from.some((id) => ties.get(id)?.winner?.id === club?.id) : ![...ties.values()].some((t) => t.winner?.id === club?.id))

// --- where everything goes ------------------------------------------------------------------

export interface Spot {
  node: TreeNode
  column: number
  y: number // in rows; a match sits level with the middle of the two it comes from
  side: 'L' | 'R' | 'F' // which half of the bracket; F: the final
}

export interface Line {
  from: Spot
  to: Spot
  slot: 'a' | 'b' // the side of the next match its winner takes
}

export interface Placed {
  spots: Spot[]
  lines: Line[]
  columns: { round: number }[]
  rows: number
}

/** Every match's spot. ``halves``: the two halves of the draw from the outside in, the final in the
 * middle; otherwise every round in one direction, left to right. */
export function place(tree: Tree, halves: boolean): Placed {
  const byId = new Map(tree.nodes.map((n) => [n.id, n]))
  const last = tree.rounds.length - 1
  const final = tree.nodes.find((n) => n.round === last)
  if (!final) return { spots: [], lines: [], columns: [], rows: 0 }
  const spots = new Map<string, Spot>()
  let next = 0
  const put = (id: string | undefined, side: Spot['side']): number | null => {
    const node = id === undefined ? undefined : byId.get(id)
    if (!node || spots.has(node.id)) return null
    const spot: Spot = { node, side, column: side === 'R' ? 2 * last - node.round : node.round, y: 0 }
    spots.set(node.id, spot)
    const under = node.from.map((f) => put(f?.id, side)).filter((y) => y !== null)
    spot.y = under.length ? (Math.min(...under) + Math.max(...under)) / 2 : next++
    return spot.y
  }
  let rows: number
  const [a, b] = final.from
  if (halves && last > 0) {
    const half = (feed: Feed | null, side: 'L' | 'R') => {
      next = 0
      put(feed?.id, side)
      return next
    }
    const left = half(a, 'L')
    const right = half(b, 'R')
    rows = Math.max(left, right, 1)
    for (const s of spots.values()) s.y += (rows - (s.side === 'L' ? left : right)) / 2
    spots.set(final.id, { node: final, side: 'F', column: last, y: (rows - 1) / 2 })
  } else {
    put(final.id, 'L')
    spots.get(final.id)!.side = 'F'
    rows = Math.max(next, 1)
  }
  const lines: Line[] = []
  for (const to of spots.values())
    to.node.from.forEach((f, i) => {
      const from = f?.sure ? spots.get(f.id) : undefined
      if (from) lines.push({ from, to, slot: i === 0 ? 'a' : 'b' })
    })
  const out = tree.rounds.map((_, round) => ({ round }))
  return { spots: [...spots.values()], lines, rows, columns: halves && last > 0 ? [...out, ...out.slice(0, last).reverse()] : out }
}
