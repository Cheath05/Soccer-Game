import { describe, expect, it } from 'vitest'
import { Script, type Roles } from './acts'
import { cueOf } from './cues'
import type { Snapshot } from './pitch'
import type { Action } from './protocol'
import { contact, Tape, Track } from './track'

const ROLES: Roles = { keeper: (team) => team * 11, lefty: () => false }
const frame = (t: number): Snapshot => ({ t, ball: [80, 34, 0], owner: -1, players: new Float32Array(44).fill(30) })
const frames = (from: number, to: number) => Array.from({ length: Math.round((to - from) * 10) + 1 }, (_, i) => frame(from + i / 10))
const did = (t: number, k: Action['k'], p: number, more: object = {}) => ({ t, k, p, x: 80, y: 34, ...more }) as Action
const pass = (t: number, p: number, to: number, more: object = {}) => did(t, 'pass', p, { to, kind: 'pass', lofted: false, restart: null, headed: false, ...more })

/** The script of a match with these actions in it. */
function script(actions: Action[]): { tape: Tape; script: Script } {
  const tape = new Tape()
  tape.add(frames(0, 20), actions)
  const s = new Script(tape, new Track(tape), ROLES)
  s.catchUp()
  return { tape, script: s }
}

describe('a match somebody plays in, told what is coming', () => {
  /** Told that ``coming`` is next, then that ``then`` happened and ``next`` is coming. */
  const told = (coming: Action[], then: Action[], next: Action[]) => {
    const tape = new Tape()
    tape.add(frames(0, 5), [], { frames: frames(5.1, 6.5), actions: coming })
    const s = new Script(tape, new Track(tape), ROLES)
    s.catchUp()
    const first = s.acts.flat()[0]
    if (first) first.a = -0.2 // he has begun on it
    tape.add(frames(5.1, 5.2), then, { frames: frames(5.3, 6.7), actions: next })
    s.catchUp()
    return s
  }

  it('goes on with a kick he has begun, told of it again or a moment later', () => {
    for (const t of [5.4, 5.5]) {
      const s = told([pass(5.4, 3, 9)], [], [pass(t, 3, 9)])
      expect(s.acts[3].map((a) => [a.kind, a.t, a.a])).toEqual([['drive', t, -0.2]])
    }
    const done = told([pass(5.2, 3, 9)], [pass(5.2, 3, 9)], [])
    expect(done.acts[3].map((a) => [a.kind, a.a])).toEqual([['drive', -0.2]])
  })

  it('forgets one that is not coming after all, and what came of it', () => {
    const s = told([pass(5.4, 3, 9), did(6.2, 'receive', 9, { won: null })], [], [])
    expect(s.acts.flat()).toEqual([])
    expect(s.flights).toEqual([])
    const other = told([pass(5.4, 3, 9)], [], [did(5.4, 'shot', 3, { header: false, penalty: false, free_kick: false, outcome: 'off', aim: [40, 3], xg: 0.1 })])
    expect(other.acts[3].map((a) => [a.kind, a.a])).toEqual([['shot', -Infinity]])
  })

  it('shows a tackle at nobody, and a step-over', () => {
    const { script: s } = script([did(5, 'lunge', 9, { slide: true }), did(8, 'skill', 9)])
    expect(s.acts[9].map((a) => [a.kind, a.beaten])).toEqual([['slide', true], ['feint', false]])
  })
})

describe('what everybody does, from what the engine wrote down', () => {
  it('shows a header to a team-mate as one header, by an attacker or a defender', () => {
    for (const [p, to, won] of [[9, 7, 'attack'], [14, 17, 'defence']] as const) {
      const header = did(6, 'header', p, { o: null, won })
      const on = pass(6, p, to, { headed: true })
      const { script: s } = script([pass(5, 3, 9, { lofted: true }), header, on, did(7, 'receive', to, { won: null })])
      expect(s.acts[p].map((a) => a.kind)).toEqual(['header'])
      expect(s.acts[to].map((a) => a.kind)).toEqual(['control'])
      // on its way from the moment it's met, to the man it's for
      expect(s.flight(6.05)!.from).toBe(3)
      expect(s.flight(6.2)).toMatchObject({ from: p, to })
      // and heard once
      expect(cueOf(header, null, 0)!.sounds).toHaveLength(1)
      expect(cueOf(on, null, 0)).toBeNull()
    }
  })

  it('shows a pass headed on by the man it was for, or headed at goal, as one header', () => {
    const header = did(6, 'header', 9, { o: 14, won: 'attack' })
    const got = did(6, 'receive', 9, { won: null }) // the pass to him is complete
    const shot = did(6, 'shot', 9, { header: true, penalty: false, free_kick: false, outcome: 'off', aim: [40, 3], xg: 0.1 })
    for (const last of [[pass(6, 9, 7, { headed: true })], [shot], []]) {
      const { script: s } = script([pass(5, 3, 9, { lofted: true }), header, got, ...last])
      expect(s.acts[9].map((a) => [a.kind, a.t])).toEqual([['header', 6.1]])
    }
  })

  it('has a man brought down get up in time to take the free kick himself', () => {
    const foul = did(3, 'foul', 14, { o: 7, card: null, penalty: false })
    const { script: s } = script([foul, pass(7, 7, 9, { restart: 'free_kick' })])
    const [fall, kick] = s.acts[7]
    expect([fall.kind, kick.own]).toEqual(['fall', true])
    expect(fall.to).toBeLessThan((kick.t - fall.t) * 0.75)
    expect(fall.to - fall.lie).toBeCloseTo(2.05) // all of going down and getting up
  })

  it('shows a ball headed clear as one header too', () => {
    const { script: s } = script([pass(5, 3, 9, { lofted: true }), did(6, 'header', 14, { o: 9, won: 'defence' }), did(6, 'clear', 14, { headed: true })])
    expect(s.acts[14].map((a) => a.kind)).toEqual(['header'])
    expect(s.acts[9].map((a) => a.kind)).toEqual(['header']) // the man he beat goes up as well
  })

  it('has a keeper who drops a ball reach for it, and not keep hold of it', () => {
    for (const [k, hands] of [['receive', true], ['touch', false]] as const) {
      const cross = pass(5, 3, 9, { kind: 'cross', lofted: true })
      const { script: s } = script([cross, { ...did(6, k, 11, k === 'receive' ? { won: 'intercepted' } : {}), x: 98 } as Action])
      expect(s.acts[11].map((a) => [a.kind, a.hands])).toEqual([['gather', hands]])
    }
  })

  it('starts another part of the match with nothing left over from the last', () => {
    const { tape, script: s } = script([pass(5, 3, 9), did(8, 'restart', -1, { kind: 'corner', variant: 'corner', team: 0 })])
    expect(s.dead(9)!.kind).toBe('corner')
    tape.restart(frames(100, 120), [pass(103, 4, 6)], 100)
    s.catchUp()
    expect(s.dead(101)).toBeNull()
    expect(s.flight(101)).toBeNull()
    expect(s.acts.flat().map((a) => a.t)).toEqual([103])
    expect(s.calls).toHaveLength(0)
  })

  it('looks up the ball as it is at a moment, however much is known of what comes after', () => {
    const { script: s } = script([pass(2, 3, 9), did(3, 'receive', 9, { won: null }), pass(5, 9, 7), did(6, 'receive', 7, { won: null }), pass(9, 14, 16)])
    expect(s.sent(1)).toBeNull()
    expect(s.sent(4)!.from).toBe(3)
    expect(s.sent(7)!.from).toBe(9)
    expect(s.flight(4)).toBeNull()
  })

  it("isn't stopped by something it can't make sense of", () => {
    const tape = new Tape()
    const odd = did(4, 'shot', 9) // with none of what a shot comes with
    tape.add(frames(0, 20), [odd, pass(5, 3, 9)])
    const s = new Script(tape, new Track(tape), ROLES)
    expect(() => s.catchUp()).toThrow()
    s.catchUp()
    expect(s.acts[3].map((a) => a.t)).toEqual([5])
  })
})

describe('a shootout', () => {
  it('has each side in turn attack the same goal, until one has won it', () => {
    const turn = (t: number, team: number) => did(t, 'restart', -1, { kind: 'penalty', variant: 'penalty', team, shootout: true, x: 94 })
    const { script: s } = script([turn(1, 0), did(5, 'pen', 9, { scored: true, winner: -1 }), turn(6, 1), did(9, 'pen', 20, { scored: false, winner: 0 })])
    expect(s.turns.map((k) => k.right)).toEqual([0, 1])
    expect(s.won).toEqual({ t: 9, team: 0 })
  })
})

describe('when a thing is seen', () => {
  it('blows for the end of a half in its last picture, not after it', () => {
    // the whistle is written down at the same moment as the last frame there is
    expect(contact(did(2790.4, 'period', -1, { period: 1 }))).toBe(2790.4)
  })

  it('sends a headed ball on when it reaches his head, and a kicked one when he kicks it', () => {
    expect(contact(pass(6, 9, 7, { headed: true }))).toBeCloseTo(6.1, 6)
    expect(contact(pass(6, 9, 7))).toBe(6)
  })
})
