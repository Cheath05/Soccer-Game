import { describe, expect, it } from 'vitest'

import { Cast, MEN, PLAYERS, TALL, wrap, type Scene } from './bodies'
import type { PlayerInfo, Snapshot } from './pitch'
import type { Action, Kit } from './protocol'
import * as pose from './rig/pose'
import { J } from './rig/skeleton'
import { Tape, Track } from './track'

const KIT = (shirt: string): Kit => ({ pattern: 'plain', shirt, second: '#ffffff', shorts: '#ffffff', socks: shirt, number: '#ffffff', keeper: { shirt: '#c8e645', number: '#111111' } })
const LINEUP: PlayerInfo[] = Array.from({ length: 22 }, (_, i) => ({ index: i, team: i < 11 ? 0 : 1, name: `P${i}`, number: (i % 11) + 1, position: i % 11 === 0 ? 'GK' : 'CM', player_id: 500 + i * 7, active: true, stamina: 1 }))
const SIZE = 1.3

// Home attack the goal at x = 105. Number 7 passes to 9 at 5.0, who takes it down at 6.1, shoots at 8.0;
// the keeper (11) gets to it at 8.9. Number 3 runs, number 14 backs off, everyone else stands.
const BASE = (i: number): [number, number] => {
  const side = i < 11 ? 0 : 1
  const n = i % 11
  if (n === 0) return side ? [102, 34] : [3, 34]
  const x = 14 + Math.floor((n - 1) / 4) * 18
  const y = 10 + ((n - 1) % 4) * 16
  return side ? [105 - x, y] : [x, y]
}
const SEVEN: [number, number] = [60, 30]
const NINE: [number, number] = [84, 36]
const SAVE: [number, number, number] = [103, 37.2, 1.1]

function match(): Tape {
  const frames: Snapshot[] = []
  for (let k = 0; k <= 160; k++) {
    const t = k / 10
    const players = new Float32Array(44)
    for (let i = 0; i < 22; i++) {
      let [x, y] = BASE(i)
      if (i === 7) [x, y] = SEVEN
      if (i === 9) [x, y] = NINE
      if (i === 3) x = 20 + Math.min(t, 10) * 6
      if (i === 14) [x, y] = [70 + Math.max(0, t - 9) * 1.6, 33] // away from the ball he's watching
      players[i * 2] = x
      players[i * 2 + 1] = y
    }
    let ball: [number, number, number]
    let owner = -1
    if (t <= 5) {
      ball = [SEVEN[0] + 0.5, SEVEN[1], 0]
      owner = 7
    } else if (t < 6.1) {
      const u = (t - 5) / 1.1
      ball = [SEVEN[0] + 0.5 + (NINE[0] - SEVEN[0] - 0.5) * u, SEVEN[1] + (NINE[1] - SEVEN[1]) * u, 0]
    } else if (t <= 8) {
      ball = [NINE[0] + 0.5, NINE[1], 0]
      owner = 9
    } else if (t < 8.85) {
      const u = (t - 8) / 0.9
      ball = [NINE[0] + 0.5 + (SAVE[0] - NINE[0] - 0.5) * u, NINE[1] + (SAVE[1] - NINE[1]) * u, SAVE[2] * u]
    } else {
      ball = [SAVE[0], SAVE[1], 0]
      owner = 11
    }
    frames.push({ t, ball, owner, players })
  }
  const actions: Action[] = [
    { t: 5, k: 'pass', p: 7, x: SEVEN[0] + 0.5, y: SEVEN[1], to: 9, kind: 'pass', lofted: false, restart: null, headed: false },
    { t: 6, k: 'receive', p: 9, x: NINE[0], y: NINE[1], won: null },
    { t: 8, k: 'shot', p: 9, x: NINE[0] + 0.5, y: NINE[1], header: false, penalty: false, free_kick: false, outcome: 'saved', aim: [37.4, 1.1], xg: 0.2 },
    { t: 8.8, k: 'save', p: 11, x: SAVE[0], y: SAVE[1], how: 'catch', z: SAVE[2] },
  ]
  const tape = new Tape()
  tape.add(frames, actions)
  return tape
}

/** Play it at ``rate``, calling ``see`` after every picture. */
function play(rate: number, see: (cast: Cast, t: number, dt: number) => void, to = 13) {
  const cast = new Cast(match())
  cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
  const dt = 1 / 60
  let fresh = true
  for (let pt = 1; pt < to; pt += rate * dt) {
    const s: Scene = { pt, dm: fresh ? 0 : rate * dt, dt, rate, still: false, held: 0, size: SIZE, fresh, goal: null, holding: false }
    cast.step(s)
    fresh = false
    see(cast, pt, dt)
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

describe('the men on the pitch', () => {
  it('nobody on his feet ever freezes', () => {
    const last: string[] = []
    const still = new Float64Array(MEN)
    let worst = 0
    play(2, (cast, _t, dt) => {
      for (let i = 0; i < MEN; i++) {
        const now = Array.from(cast.men[i].bones.at, (v) => v.toFixed(4)).join()
        still[i] = now === last[i] ? still[i] + dt : 0
        last[i] = now
        worst = Math.max(worst, still[i])
      }
    })
    expect(worst).toBeLessThan(0.2)
  })

  it('has the ball at the kicker’s boot as he kicks it, and he faces about where it goes', () => {
    let near = Infinity
    play(2, (cast, t) => {
      if (Math.abs(t - 5) > 0.04) return
      const man = cast.men[7]
      const toe = joint(cast, 7, man.look.left ? J.toeL : J.toeR)
      near = Math.min(near, gap(toe, [cast.ball.x, cast.ball.y]))
      expect(Math.abs(wrap(Math.atan2(NINE[1] - SEVEN[1], NINE[0] - SEVEN[0]) - man.face))).toBeLessThan(0.65)
    })
    expect(near).toBeLessThan(0.35)
  })

  it('the ball stays with the man who has it, and never jumps', () => {
    let last: [number, number] | null = null
    let widest = 0
    play(2, (cast, t) => {
      const { ball } = cast
      if (t > 6.4 && t < 7.8) expect(gap([ball.x, ball.y], [cast.men[9].x, cast.men[9].y])).toBeLessThan(1.4)
      if (last) widest = Math.max(widest, gap(last, [ball.x, ball.y]))
      last = [ball.x, ball.y]
    })
    expect(widest).toBeLessThan(2) // a hard shot covers about a metre a picture at this rate
  })

  it('the keeper dives to the side the ball goes, gets his hands to it and has it after', () => {
    let hands = Infinity
    let over = 0
    play(1.8, (cast, t) => {
      const man = cast.men[11]
      if (Math.abs(t - 8.9) < 0.04) {
        const l = joint(cast, 11, J.handL)
        const r = joint(cast, 11, J.handR)
        hands = Math.min(hands, gap([(l[0] + r[0]) / 2, (l[1] + r[1]) / 2], [cast.ball.x, cast.ball.y]))
        expect(Math.abs((l[2] + r[2]) / 2 / TALL - cast.ball.z)).toBeLessThan(0.75)
        over = joint(cast, 11, J.head)[1] - joint(cast, 11, J.ankleL)[1]
      }
      if (t > 9.6 && t < 10) {
        expect(cast.ball.man).toBe(11)
        expect(cast.ball.hands).toBe(true)
        expect(man.prop).toBe('ball')
      }
    })
    expect(hands).toBeLessThan(0.7)
    expect(over).toBeGreaterThan(0.5) // stretched toward +y, where the ball is
  })

  it('a man running faces the way he goes; one giving ground keeps the ball in front of him', () => {
    play(2, (cast, t) => {
      if (t > 3 && t < 9) expect(Math.abs(cast.men[3].face)).toBeLessThan(0.35)
      if (t > 11 && t < 12.5) {
        const man = cast.men[14]
        const ball = Math.atan2(cast.ball.y - man.y, cast.ball.x - man.x)
        expect(Math.abs(wrap(ball - man.face))).toBeLessThan(1)
      }
    })
  })

  it('turning takes time', () => {
    const last = new Float64Array(MEN)
    let first = true
    play(2, (cast, t, dt) => {
      for (let i = 0; i < PLAYERS; i++) {
        const man = cast.men[i]
        if (!first && !man.act) expect(Math.abs(wrap(man.face - last[i])) / dt, `${i} at ${t}`).toBeLessThan(9.5)
        last[i] = man.face
      }
      first = false
    })
  })

  it('a running man’s planted foot stays put on the grass', () => {
    // measured on the foot that's down, against the ground he covers
    let slid = 0
    let ran = 0
    let before: { foot: number; at: [number, number, number]; x: number } | null = null
    play(1.5, (cast, t) => {
      if (t < 3 || t > 9) return
      const l = joint(cast, 3, J.ankleL)
      const r = joint(cast, 3, J.ankleR)
      const foot = l[2] < r[2] ? J.ankleL : J.ankleR
      const now = foot === J.ankleL ? l : r
      const { x } = cast.men[3]
      if (before && before.foot === foot && now[2] < 0.13 && before.at[2] < 0.13) {
        slid += Math.abs(now[0] - before.at[0])
        ran += x - before.x
      }
      before = { foot, at: now, x }
    })
    expect(ran).toBeGreaterThan(3)
    expect(slid / ran).toBeLessThan(0.4)
  })

  it('is all numbers at any speed, and legs never blur', () => {
    for (const rate of [0.5, 3, 9, 20, 72]) {
      const was = new Float64Array(MEN)
      let first = true
      play(rate, (cast, _t, dt) => {
        for (let i = 0; i < MEN; i++) {
          const man = cast.men[i]
          expect(man.bones.at.every(Number.isFinite) && Number.isFinite(man.x + man.y + man.face)).toBe(true)
          if (!first) expect((man.phase - was[i]) / (Math.PI * 2) / dt).toBeLessThan(2.7)
          was[i] = man.phase
        }
        first = false
      })
    }
  })

  // Number 7 crosses from the right at 5.0 and number 14, two metres off, gets something on it.
  const crossed = (how: string, by: number, restart: { kind: string; x: number; y: number } | null): Cast => {
    const frames: Snapshot[] = []
    for (let k = 0; k <= 140; k++) {
      const t = k / 10
      const players = new Float32Array(44)
      for (let i = 0; i < 22; i++) players.set(i === 7 ? [88, 9] : i === 14 ? [90.2, 9.6] : BASE(i), i * 2)
      // the engine leaves it where it was hit until it's put down for the restart
      const ball: [number, number, number] = restart && t > 7.5 ? [restart.x, restart.y, 0] : restart || t <= 5 ? [88.5, 9, 0] : [88.5 - (t - 5) * 3, 9, 0]
      frames.push({ t, ball, owner: t <= 5 ? 7 : -1, players })
    }
    const tape = new Tape()
    tape.add(frames, [
      { t: 5, k: 'pass', p: 7, x: 88.5, y: 9, to: 9, kind: 'cross', lofted: true, restart: null, headed: false },
      { t: 5, k: 'block', p: by, x: 88.5, y: 9, how },
      ...(restart ? [{ t: 5, k: 'restart', p: -1, x: restart.x, y: restart.y, kind: restart.kind, variant: restart.kind, team: 0 } as Action] : []),
    ])
    const cast = new Cast(tape)
    cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
    return cast
  }
  const watch = (cast: Cast, to: number, see: (t: number) => void, from = 3) => {
    const rate = 3
    for (let k = 0, t = from; t < to; k++, t += rate / 60) {
      cast.step({ pt: t, dm: k ? rate / 60 : 0, dt: 1 / 60, rate, still: false, held: 0, size: SIZE, fresh: k === 0, goal: null, holding: false })
      see(t)
    }
  }

  it('a cross blocked for a throw-in runs out at the side; one blocked for a corner, over the goal line', () => {
    let side = 99
    let line = 0
    const thrown = crossed('throw', 14, { kind: 'throw_in', x: 88.5, y: 0 })
    watch(thrown, 7.3, () => {
      side = Math.min(side, thrown.ball.y)
      line = Math.max(line, thrown.ball.x)
    })
    expect(side).toBeLessThan(0)
    expect(line).toBeLessThan(104)
    let over = 0
    const corner = crossed('corner', 14, { kind: 'corner', x: 105, y: 0 })
    watch(corner, 7.3, () => (over = Math.max(over, corner.ball.x)))
    expect(over).toBeGreaterThan(105)
  })

  it('draws a block it has never heard of as an ordinary one, and leaves out one by nobody', () => {
    for (const how of ['pass', 'loose', 'something new']) {
      const cast = crossed(how, 14, null)
      let blocked = false
      watch(cast, 9, () => {
        const man = cast.men[14]
        blocked ||= man.act?.kind === 'block'
        for (const v of [cast.ball.x, cast.ball.y, cast.ball.z, man.x, man.y, man.face, ...man.pose]) expect(Number.isFinite(v)).toBe(true)
      })
      expect(blocked).toBe(true)
    }
    const nobody = crossed('loose', -1, null)
    watch(nobody, 9, () => expect(Number.isFinite(nobody.ball.x)).toBe(true))
  })

  // Number 9 shoots at 5.0 from (88, 36), the ball crosses the line at 5.8, 1.9 metres up and out of the
  // keeper's reach. ``dead``: it's a penalty or a free kick, waiting since the start.
  const scored = (dead: string | null, from: [number, number] = [88, 36], to = 31.5, keeper: [number, number] = BASE(11) as [number, number]): Cast => {
    const frames: Snapshot[] = []
    for (let k = 0; k <= 140; k++) {
      const t = k / 10
      const players = new Float32Array(44)
      for (let i = 0; i < 22; i++) players.set(i === 9 ? [from[0] - 0.7, from[1]] : i === 11 ? keeper : BASE(i), i * 2)
      const u = (t - 5) / 0.8
      // over the line, the engine has it dead on the grass
      const ball: [number, number, number] = t <= 5 ? [...from, 0] : t < 5.75 ? [from[0] + (105 - from[0]) * u, from[1] + (to - from[1]) * u, 0.1 + 1.8 * u] : [105.6, to, 0]
      frames.push({ t, ball, owner: t <= 5 && !dead ? 9 : -1, players })
    }
    const place = { x: from[0], y: from[1] }
    const tape = new Tape()
    tape.add(frames, [
      ...(dead ? [{ t: 0, k: 'restart', p: -1, ...place, kind: dead, variant: dead, team: 0 }, { t: 5, k: 'taken', p: 9, ...place, kind: dead, variant: dead }] as Action[] : []),
      { t: 5, k: 'shot', p: 9, ...place, header: false, penalty: dead === 'penalty', free_kick: false, outcome: 'goal', aim: [to, 1.9], xg: 0.3 },
      { t: 5.7, k: 'goal', p: 9, x: 105, y: to, team: 0, own_goal: false, penalty: dead === 'penalty', assist: null },
    ])
    const cast = new Cast(tape)
    cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
    return cast
  }

  it('a goal goes in under the bar: the keeper it beats never touches it', () => {
    const cast = scored(null)
    let high = 0
    let dived = false
    watch(cast, 5.7, () => {
      high = Math.max(high, cast.ball.z)
      dived ||= cast.men[11].act?.kind === 'dive'
    })
    expect(dived).toBe(true)
    expect(high).toBeLessThan(2)
  })

  it('a keeper dives across his goal, even for a ball from beside it', () => {
    for (const to of [31.2, 36.8]) {
      const cast = scored(null, [102.5, to > 34 ? 27 : 41], to)
      let along = 0
      let out = 0
      watch(cast, 6.1, () => {
        const man = cast.men[11]
        if (man.act?.kind !== 'dive' || man.a < 0) return
        const [head, foot] = [joint(cast, 11, J.head), joint(cast, 11, J.ankleL)]
        along = Math.max(along, (head[1] - foot[1]) * Math.sign(to - 34))
        out = Math.max(out, Math.abs(head[0] - foot[0]))
      })
      expect(along, `to ${to}`).toBeGreaterThan(1)
      expect(out, `to ${to}`).toBeLessThan(along)
    }
  })

  it('a keeper goes down at the feet of a man who brings it right up to him', () => {
    const frames: Snapshot[] = []
    for (let k = 0; k <= 60; k++) {
      const t = k / 10
      const players = new Float32Array(44)
      for (let i = 0; i < 22; i++) players.set(BASE(i), i * 2)
      const x = Math.min(88 + t * 4, 98)
      players.set([x, 34], 18)
      players.set([99.5, 34.6], 22)
      frames.push({ t, ball: t < 2.6 ? [x + 0.5, 34, 0] : [99.2, 34.4, 0], owner: t < 2.6 ? 9 : 11, players })
    }
    const tape = new Tape()
    tape.add(frames, [{ t: 2.6, k: 'duel', p: 11, x: 98.6, y: 34, o: 9, outcome: 'won', slide: true, smother: true }])
    const cast = new Cast(tape)
    cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
    let head = Infinity
    watch(cast, 4.5, () => {
      if (cast.men[11].act?.kind === 'dive') head = Math.min(head, joint(cast, 11, J.head)[2])
    })
    expect(head).toBeLessThan(0.9) // down there, hands first, not a slide tackle
  })

  it('a man facing up to the one on the ball keeps jabbing a foot at it', () => {
    const forward = (close: number) => {
      let most = 0
      for (let beat = 0; beat < 3; beat += 0.05) {
        const p = pose.jockey(pose.newPose(), { phase: 0, speed: 0.2, mf: 1, ms: 0, leanF: 0, leanS: 0, beat }, 1, close)
        most = Math.max(most, p[pose.P.footL], p[pose.P.footR])
      }
      return most
    }
    expect(forward(1)).toBeGreaterThan(forward(0) + 0.25)
  })

  it('a keeper caught out of his goal doesn’t dive at a ball that’s past him, or well wide of him', () => {
    for (const [name, keeper, dives] of [['behind the shooter', [84, 40], false], ['off to one side', [94, 44], false], ['in its way', [97, 32], true]] as [string, [number, number], boolean][]) {
      const cast = scored(null, [88, 36], 31.5, keeper)
      let dived = 0
      watch(cast, 7, () => {
        if (cast.men[11].act?.kind === 'dive') dived ||= cast.men[11].act.t
      })
      expect(dived > 0, name).toBe(dives)
      // as it passes him, not when it gets to the goal behind him
      if (dives) expect(dived, name).toBeLessThan(5.6)
    }
  })

  it('a shot leaves from where the ball is, in open play and from a run-up', () => {
    for (const dead of [null, 'penalty', 'free_kick']) {
      const cast = scored(dead)
      const last = [NaN, NaN, NaN, NaN]
      let widest = 0
      let step = 0
      watch(cast, 5.7, (t) => {
        const man = cast.men[9]
        if (t > 3.2) {
          widest = Math.max(widest, gap(last, [cast.ball.x, cast.ball.y]))
          step = Math.max(step, gap([man.x, man.y], last.slice(2)))
        }
        last.splice(0, 4, cast.ball.x, cast.ball.y, man.x, man.y)
      }, 0.5)
      expect(widest, `${dead}: the ball`).toBeLessThan(1.6) // it goes 1.1 metres a picture
      expect(step, `${dead}: the man`).toBeLessThan(0.6)
    }
  })

  it('a ball put down for a restart is there at once: it does not slide across the pitch', () => {
    const players = new Float32Array(44)
    for (let i = 0; i < 22; i++) players.set(BASE(i), i * 2)
    const tape = new Tape()
    tape.add(Array.from({ length: 60 }, (_, k): Snapshot => ({ t: k / 10, ball: k < 40 ? [105.4, 36, 0] : [99.5, 29, 0], owner: -1, players })), [])
    const cast = new Cast(tape)
    cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
    watch(cast, 5, () => expect([105.4, 99.5].some((x) => Math.abs(cast.ball.x - x) < 0.05)).toBe(true))
  })

  it('a pass is seen all the way, however hard it was hit', () => {
    const players = new Float32Array(44)
    for (let i = 0; i < 22; i++) players.set(BASE(i), i * 2)
    const tape = new Tape()
    // frames 0.7 s apart, as in fast-forward, and a ball doing 47 m/s
    tape.add(Array.from({ length: 6 }, (_, k): Snapshot => ({ t: k * 0.7, ball: [k < 2 ? 20 : Math.min(20 + 33 * (k - 1), 86), 20, 0], owner: -1, players })),
      [{ t: 0.7, k: 'pass', p: 5, x: 20, y: 20, to: 9, kind: 'pass', lofted: false, restart: null, headed: false } as Action])
    const track = new Track(tape)
    const out = new Float64Array(3)
    track.ball(1.05, out)
    expect(out[0]).toBeCloseTo(36.5, 0)
  })

  it('keeps a man who is sent off on the pitch for the card, then walks him off', () => {
    const frames = Array.from({ length: 700 }, (_, k): Snapshot => {
      const players = new Float32Array(44)
      for (let i = 0; i < 22; i++) players.set(i === 14 && k > 50 ? [-10, 34] : BASE(i), i * 2)
      return { t: k / 10, ball: [50, 34, 0], owner: -1, players }
    })
    const red: Action = { t: 5, k: 'foul', p: 14, o: 7, x: 60, y: 30, card: 'red', penalty: false }
    const tape = new Tape()
    tape.add(frames, [red])
    const cast = new Cast(tape)
    cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
    const [x, y] = BASE(14)
    const at = (seconds: number, rate: number) => {
      for (let t = 0; t < seconds; t += 1 / 60) {
        const fresh = pt === 4
        if (!fresh) pt += rate / 60
        cast.step({ pt, dm: fresh ? 0 : rate / 60, dt: 1 / 60, rate, still: false, held: 0, size: SIZE, fresh, goal: null, holding: false })
        if (fresh) pt += 1e-6
      }
      return cast.men[14]
    }
    let pt = 4
    let man = at(1.6, 2.5) // the card has just come out
    expect(cast.men[22].prop).toBe('card')
    expect([man.on, Math.hypot(man.x - x, man.y - y) < 0.5]).toEqual([true, true])
    man = at(2.5, 6)
    expect(man.on).toBe(true)
    expect(Math.hypot(man.x - x, man.y - y)).toBeGreaterThan(5)
    man = at(2, 18)
    expect(man.on).toBe(false)
  })

  it('knows which way a side is going with a keeper sent off and nobody in his place', () => {
    // the sides as they are after the change of ends: home on the right
    const frames = Array.from({ length: 40 }, (_, k): Snapshot => {
      const players = new Float32Array(44)
      for (let i = 0; i < 22; i++) {
        const [x, y] = BASE(i)
        players.set([i === 0 ? -10 : 105 - x, y], i * 2)
      }
      return { t: k / 10, ball: [50, 34, 0], owner: 5, players }
    })
    const tape = new Tape()
    tape.add(frames, [])
    const cast = new Cast(tape)
    cast.dress(LINEUP.map((p) => (p.index === 0 ? { ...p, active: false } : p)), [KIT('#111188'), KIT('#c01020')])
    cast.step({ pt: 1, dm: 0, dt: 1 / 60, rate: 3, still: false, held: 0, size: SIZE, fresh: true, goal: null, holding: false })
    expect(cast.right).toBe(1)
  })

  it('a ball taken out of the air comes down as it falls: it does not drop to the grass', () => {
    const players = new Float32Array(44)
    for (let i = 0; i < 22; i++) players.set(i === 11 ? [100, 34] : BASE(i), i * 2)
    // to the engine it's on the ground, and his, in the step after it's caught at 1.9 metres
    const frames = Array.from({ length: 80 }, (_, k): Snapshot => {
      const u = k / 10 - 4
      return { t: k / 10, ball: u < 0.05 ? [100 + u * 9, 34 + u, 1.9 - u * 4] : [100, 34, 0], owner: u < 0.05 ? -1 : 11, players }
    })
    const tape = new Tape()
    tape.add(frames, [{ t: 4, k: 'receive', p: 11, x: 100, y: 34, won: 'recovered' } as Action])
    const cast = new Cast(tape)
    cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
    let last = NaN
    let most = 0
    watch(cast, 6, (t) => {
      if (t > 3.6) most = Math.max(most, Math.abs(cast.ball.z - last))
      last = cast.ball.z
    })
    expect(most).toBeLessThan(0.5)
  })

  it('the referee does not stand where a man is standing', () => {
    // right where he'd watch this ball from
    const players = new Float32Array(44)
    for (let i = 0; i < 22; i++) players.set(i === 5 ? [45, 38.5] : BASE(i), i * 2)
    const tape = new Tape()
    tape.add(Array.from({ length: 160 }, (_, k): Snapshot => ({ t: k / 10, ball: [k < 40 ? 80 : 52, 30, 0], owner: -1, players })), [])
    const cast = new Cast(tape)
    cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
    let near = Infinity
    watch(cast, 15, () => (near = Math.min(near, gap([cast.men[22].x, cast.men[22].y], [cast.men[5].x, cast.men[5].y]))), 1)
    expect(near).toBeGreaterThan(0.6)
    expect(near).toBeLessThan(6) // he does come over
  })

  it('has a referee on the pitch and an assistant on each touchline', () => {
    play(3, (cast, t) => {
      if (t < 4) return
      const [ref, far, near] = [22, 23, 24].map((i) => cast.men[i])
      expect(ref.x > 0 && ref.x < 105 && ref.y > 0 && ref.y < 68).toBe(true)
      expect(far.y).toBeLessThan(0)
      expect(near.y).toBeGreaterThan(68)
    })
  })

  it('has the referee stay out of the crowd in front of goal, and up the field from a keeper with the ball', () => {
    play(1.5, (cast, t) => {
      const ref = cast.men[22]
      expect(ref.x).toBeLessThan(90)
      if (t > 11.5) expect(cast.men[11].x - ref.x).toBeGreaterThan(18)
    })
  })
})

describe('waiting for a dead ball', () => {
  // A corner to the home side: everybody has been in his place for a while before it's taken at 40.
  const corner = (): Tape => {
    const frames: Snapshot[] = []
    for (let k = 0; k <= 420; k++) {
      const players = new Float32Array(44)
      for (let i = 0; i < 22; i++) players.set(i === 7 ? [104.4, 0.6] : BASE(i), i * 2)
      frames.push({ t: k / 10, ball: [104.5, 0.5, 0], owner: -1, players })
    }
    const tape = new Tape()
    tape.add(frames, [{ t: 1, k: 'restart', p: -1, kind: 'corner', variant: 'corner', team: 0, x: 104.5, y: 0.5 }])
    return tape
  }

  it.each([2.5, 14, 28])('the men move about their places at %s times life', (rate) => {
    const cast = new Cast(corner())
    cast.dress(LINEUP, [KIT('#111188'), KIT('#c01020')])
    const dt = 1 / 60
    let walked = 0
    let furthest = 0
    let quickest = 0
    let pictures = 0
    let fresh = true
    for (let pt = 3; pt < 40; pt += rate * dt) {
      const was = cast.men.map((man) => [man.x, man.y])
      cast.step({ pt, dm: fresh ? 0 : rate * dt, dt, rate, still: false, held: 0, size: SIZE, fresh, goal: null, holding: false })
      fresh = false
      if (pt < 3 + rate) continue // it takes them a moment to get going
      pictures++
      for (let i = 1; i < 11; i++) {
        if (i === 7) continue
        const man = cast.men[i]
        const went = Math.hypot(man.x - was[i][0], man.y - was[i][1])
        walked += went / 9
        quickest = Math.max(quickest, went / dt)
        furthest = Math.max(furthest, Math.hypot(man.x - man.ex, man.y - man.ey))
      }
    }
    expect(walked / (pictures * dt)).toBeGreaterThan(0.3) // metres a real second: before, none
    expect(quickest).toBeLessThan(2) // at a walk
    expect(furthest).toBeLessThan(1)
  })
})
