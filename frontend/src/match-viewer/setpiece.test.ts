import { describe, expect, it } from 'vitest'

import { Cast, PLAYERS, REFEREE, wrap, type Scene } from './bodies'
import type { PlayerInfo, Snapshot } from './pitch'
import type { Action, Kit } from './protocol'
import { J } from './rig/skeleton'
import { Stage } from './setpiece'
import { Tape } from './track'

const KIT = (shirt: string): Kit => ({ pattern: 'plain', shirt, second: '#ffffff', shorts: '#ffffff', socks: shirt, number: '#ffffff', keeper: { shirt: '#c8e645', number: '#111111' } })
const lineup = (foot: 'left' | 'right'): PlayerInfo[] =>
  Array.from({ length: 22 }, (_, i) => ({ index: i, team: i < 11 ? 0 : 1, name: `P${i}`, number: (i % 11) + 1, position: i % 11 === 0 ? 'GK' : 'CM', player_id: 500 + i * 7, active: true, stamina: 1, foot }))
const SIZE = 1.3
const RATE = 2.5
const TAKER = 9
const FRIEND = 8 // the engine has him right in front of the ball
const WALL = [15, 16, 17]
const KICK = 20

interface Piece {
  kind: string
  variant?: string
  at: [number, number]
  /** Where it goes, and how: a shot, or a pass of some sort. */
  to: [number, number]
  how: 'shot' | 'pass' | 'cross' | 'throw'
  high?: boolean
}
const PIECES: Record<string, Piece> = {
  corner: { kind: 'corner', at: [104.6, 0.4], to: [98, 34], how: 'cross' },
  'far corner': { kind: 'corner', at: [104.6, 67.6], to: [98, 34], how: 'cross' },
  penalty: { kind: 'penalty', at: [94, 34], to: [105, 32], how: 'shot' },
  'free kick at goal': { kind: 'free_kick', variant: 'dangerous_free_kick', at: [82, 30], to: [105, 32], how: 'shot' },
  'free kick played short': { kind: 'free_kick', at: [45, 40], to: [58, 39], how: 'pass' },
  'goal kick': { kind: 'goal_kick', at: [5.5, 38], to: [50, 40], how: 'pass', high: true },
}

const BASE = (i: number): [number, number] => {
  const n = i % 11
  if (n === 0) return i < 11 ? [3, 34] : [103, 34]
  const x = 14 + Math.floor((n - 1) / 4) * 14
  const y = 8 + ((n - 1) % 4) * 17
  return i < 11 ? [x, y] : [105 - x, y]
}

/** Home have a dead ball from 0 s. The engine walks the taker onto it by 6 s, where he stands until he
 * kicks it at 20 s, and leaves him there after. */
function setUp({ kind, variant = kind, at, to, how, high = how !== 'pass' }: Piece): Tape {
  const way = Math.atan2(to[1] - at[1], to[0] - at[0])
  const goal = Math.atan2(34 - at[1], 105 - at[0])
  const frames: Snapshot[] = []
  for (let k = 0; k <= 240; k++) {
    const t = k / 10
    const players = new Float32Array(44)
    for (let i = 0; i < 22; i++) {
      let [x, y] = BASE(i)
      if (i === TAKER) {
        const far = Math.max(0, 6 - t) * 1.8
        ;[x, y] = [at[0] - Math.cos(way + 0.4) * far, at[1] - Math.sin(way + 0.4) * far]
      }
      if (i === FRIEND) [x, y] = [at[0] + Math.cos(way), at[1] + Math.sin(way)]
      const w = WALL.indexOf(i)
      if (w >= 0 && variant === 'dangerous_free_kick') [x, y] = [at[0] + Math.cos(goal) * 9.2 - Math.sin(goal) * (w - 1) * 0.6, at[1] + Math.sin(goal) * 9.2 + Math.cos(goal) * (w - 1) * 0.6]
      players.set([x, y], i * 2)
    }
    const u = Math.min(1, Math.max(0, t - KICK))
    frames.push({ t, ball: [at[0] + (to[0] - at[0]) * u, at[1] + (to[1] - at[1]) * u, high ? 6 * u * (1 - u) : 0], owner: -1, players })
  }
  const place = { x: at[0], y: at[1] }
  const tape = new Tape()
  tape.add(frames, [
    { t: 0, k: 'restart', p: -1, ...place, kind, variant, team: 0 },
    { t: KICK, k: 'taken', p: TAKER, ...place, kind, variant },
    how === 'shot'
      ? { t: KICK, k: 'shot', p: TAKER, ...place, header: false, penalty: kind === 'penalty', free_kick: kind === 'free_kick', outcome: 'off', aim: [to[1], 2.9], xg: 0.1 }
      : { t: KICK, k: 'pass', p: TAKER, ...place, to: 7, kind: how, lofted: high, restart: kind, headed: false },
  ] as Action[])
  return tape
}

/** Play it, calling ``see`` after every picture. */
function play(piece: Piece, see: (cast: Cast, t: number) => void, { foot = 'right', rate = RATE, from = 1, to = 22 }: { foot?: 'left' | 'right'; rate?: number; from?: number; to?: number } = {}) {
  const cast = new Cast(setUp(piece))
  cast.dress(lineup(foot), [KIT('#111188'), KIT('#c01020')])
  const dt = 1 / 60
  for (let k = 0, pt = from; pt < to; k++, pt += rate * dt) {
    const s: Scene = { pt, dm: k ? rate * dt : 0, dt, rate, still: false, held: 0, size: SIZE, fresh: k === 0, goal: null, holding: false }
    cast.step(s)
    see(cast, pt)
  }
}

/** Joint ``j`` of man ``i`` on the pitch: x, y and height. */
function joint(cast: Cast, i: number, j: number): [number, number, number] {
  const man = cast.men[i]
  const [f, s, h] = [0, 1, 2].map((k) => man.bones.at[j * 3 + k] * SIZE)
  const [c, n] = [Math.cos(man.face), Math.sin(man.face)]
  return [man.x + c * f - n * s, man.y + n * f + c * s, h + man.up * SIZE]
}
const gap = (a: number[], b: number[]) => Math.hypot(a[0] - b[0], a[1] - b[1])

describe('a kick from a dead ball', () => {
  for (const [name, piece] of Object.entries(PIECES)) {
    const way = Math.atan2(piece.to[1] - piece.at[1], piece.to[0] - piece.at[0])

    it(`${name}: he puts the ball down, stands off it, and runs up to meet it as it goes`, () => {
      const stages = new Set<number>()
      let ready = 0
      let toe = Infinity
      let last: number[] | null = null
      let step = 0
      let fast = 0
      play(piece, (cast, t) => {
        const { ball, taking } = cast
        const man = cast.men[TAKER]
        if (taking.who === TAKER) stages.add(taking.stage)
        if (t > 1.2 && t < KICK) {
          expect(gap([ball.x, ball.y], piece.at), `the ball at ${t}`).toBeLessThan(0.05)
          if (taking.stage === Stage.wait) ready = gap([man.x, man.y], piece.at)
        }
        if (last) {
          const by = gap(last, [man.x, man.y])
          step = Math.max(step, by)
          if (t > KICK - 0.4 && t < KICK) fast = Math.max(fast, by * 60)
        }
        last = [man.x, man.y]
        if (Math.abs(t - KICK) < 0.045) toe = Math.min(toe, gap(joint(cast, TAKER, J.toeR), [ball.x, ball.y]))
      })
      expect([...stages]).toEqual([Stage.come, Stage.set, Stage.back, Stage.wait, Stage.run])
      expect(ready).toBeGreaterThan(piece.how === 'pass' && !piece.high ? 2 : 3)
      expect(ready).toBeLessThan(6)
      expect(toe).toBeLessThan(0.42)
      expect(step, 'metres in a picture').toBeLessThan(0.2)
      expect(fast, 'metres a second at the ball').toBeGreaterThan(1.2)
    })

    it(`${name}: he comes in from the side of his standing foot`, () => {
      for (const foot of ['right', 'left'] as const) {
        let off = 0
        play(piece, (cast) => {
          const man = cast.men[TAKER]
          if (cast.taking.stage === Stage.wait) off = wrap(Math.atan2(man.y - piece.at[1], man.x - piece.at[0]) - way - Math.PI)
        }, { foot })
        // the flag can be where he'd want to stand at a corner
        if (piece.kind !== 'corner') expect(off * (foot === 'right' ? 1 : -1), foot).toBeGreaterThan(0.2)
        expect(Math.abs(off), foot).toBeLessThan(1.3)
      }
    })
  }

  it('a taker at a corner never walks through the flag', () => {
    for (const name of ['corner', 'far corner'])
      for (const foot of ['right', 'left'] as const) {
        let near = Infinity
        play(PIECES[name], (cast, t) => {
          const man = cast.men[TAKER]
          if (t > 6 && t < KICK) near = Math.min(near, gap([man.x, man.y], [105, PIECES[name].at[1] > 34 ? 68 : 0]))
        }, { foot })
        expect(near, `${name}, ${foot}`).toBeGreaterThan(0.3) // the ball itself is 0.57 from it
      }
  })

  it('everybody else keeps clear of the ball and the run-up to it', () => {
    let near = Infinity
    let ref = Infinity
    play(PIECES['free kick at goal'], (cast, t) => {
      if (t < 8 || t > KICK) return
      const taker = cast.men[TAKER]
      for (let i = 0; i < PLAYERS; i++) if (i !== TAKER) near = Math.min(near, gap([cast.men[i].x, cast.men[i].y], PIECES['free kick at goal'].at), gap([cast.men[i].x, cast.men[i].y], [taker.x, taker.y]) + 1)
      const man = cast.men[REFEREE]
      ref = Math.min(ref, gap([man.x, man.y], PIECES['free kick at goal'].at))
    })
    expect(near).toBeGreaterThan(2)
    expect(ref).toBeGreaterThan(3)
  })

  it('the wall stands still until a shot is hit, then jumps, and not for a pass', () => {
    for (const how of ['shot', 'pass'] as const) {
      let before = 0
      let after = 0
      play({ ...PIECES['free kick at goal'], how }, (cast, t) => {
        const up = Math.max(...WALL.map((i) => cast.men[i].up))
        if (t < KICK) before = Math.max(before, up)
        else after = Math.max(after, up)
      })
      expect(before, how).toBe(0)
      if (how === 'shot') expect(after).toBeGreaterThan(0.25)
      else expect(after).toBe(0)
    }
  })

  it('is all there when the page is opened in the middle of it, and at any speed', () => {
    for (const piece of Object.values(PIECES))
      for (const [from, rate] of [[12, 2.5], [19.2, 2.5], [1, 9], [1, 24]]) {
        play(piece, (cast) => {
          for (const man of cast.men) expect(Number.isFinite(man.x + man.y + man.face) && man.bones.at.every(Number.isFinite)).toBe(true)
        }, { from, rate })
      }
  })
})

describe('a throw-in', () => {
  it('is taken with both hands over his head, his feet down and behind the line', () => {
    let hands = 0
    let feet = 0
    let line = -Infinity
    play({ kind: 'throw_in', at: [60, 68], to: [66, 58], how: 'throw' }, (cast, t) => {
      if (Math.abs(t - KICK) > 0.3) return
      const head = joint(cast, TAKER, J.head)[2]
      if (t <= KICK) hands = Math.max(hands, Math.min(joint(cast, TAKER, J.handL)[2], joint(cast, TAKER, J.handR)[2]) - head)
      feet = Math.max(feet, joint(cast, TAKER, J.toeL)[2], joint(cast, TAKER, J.toeR)[2])
      line = Math.max(line, 68 - cast.men[TAKER].y)
    })
    expect(hands).toBeGreaterThan(0)
    expect(feet).toBeLessThan(0.3)
    expect(line).toBeLessThan(0)
  })
})

describe('the men in a crowd', () => {
  it('are drawn beside each other, not in one place', () => {
    const players = new Float32Array(44)
    for (let i = 0; i < 22; i++) players.set(i === 5 || i === 16 ? [60, 30 + (i === 5 ? 0 : 0.1)] : BASE(i), i * 2)
    const tape = new Tape()
    tape.add(Array.from({ length: 60 }, (_, k): Snapshot => ({ t: k / 10, ball: [30, 60, 0], owner: -1, players })), [])
    const cast = new Cast(tape)
    cast.dress(lineup('right'), [KIT('#111188'), KIT('#c01020')])
    let last = NaN
    for (let k = 0; k < 120; k++) {
      cast.step({ pt: 1 + k / 30, dm: k ? 1 / 30 : 0, dt: 1 / 60, rate: 2, still: false, held: 0, size: SIZE, fresh: k === 0, goal: null, holding: false })
      if (k) expect(Math.abs(cast.men[5].y - last)).toBeLessThan(0.12) // he moves over, he isn't put there
      last = cast.men[5].y
    }
    expect(gap([cast.men[5].x, cast.men[5].y], [cast.men[16].x, cast.men[16].y])).toBeGreaterThan(0.6)
  })
})
