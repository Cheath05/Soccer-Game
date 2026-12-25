import { describe, expect, it } from 'vitest'

import type { Kit } from '../protocol'
import { drawMan, suitFor } from './figure'
import { paintFor } from './kit'
import { chance, lookOf } from './look'
import * as pose from './pose'
import { P } from './pose'
import { Raster } from './raster'
import { J, Skeleton } from './skeleton'

const KIT: Kit = { pattern: 'stripes', shirt: '#111111', second: '#ffffff', shorts: '#111111', socks: '#c01020', number: '#c01020', keeper: { shirt: '#c8e645', number: '#111111' } }
const motion = (extra: Partial<pose.Motion> = {}): pose.Motion => ({ phase: 0, speed: 0, mf: 1, ms: 0, leanF: 0, leanS: 0, beat: 0, ...extra })
const run = (extra: Partial<pose.Motion> = {}) => pose.moving(pose.newPose(), motion({ speed: 6, phase: 1, ...extra }))
const from = (base: pose.Pose, over: (p: pose.Pose) => pose.Pose) => over(base)
const stand = () => pose.standing(pose.newPose(), motion(), 0)
const set = () => pose.keeperSet(pose.newPose(), motion(), 1)

const POSES: Record<string, pose.Pose> = {
  standing: stand(),
  ready: pose.ready(pose.newPose(), motion()),
  walk: run({ speed: 1.4 }),
  jog: run({ speed: 2.6 }),
  run: run(),
  sprint: run({ speed: 8, phase: 2.4 }),
  backpedal: run({ speed: 3, mf: -1 }),
  shuffle: run({ speed: 3, mf: 0, ms: 1 }),
  jockey: pose.jockey(pose.newPose(), motion({ speed: 1.5, mf: -1 }), 1),
  jab: pose.jockey(pose.newPose(), motion({ speed: 0.2, beat: 0.2 }), 1, 1),
  dribbling: pose.dribbling(pose.newPose(), motion({ speed: 5 })),
  pass: from(stand(), (p) => pose.kick(p, 0, 'pass', 0.5, 0.1, 0.1, 0, 1)),
  drive: from(run(), (p) => pose.kick(p, -0.2, 'drive', 0.5, 0.1, 0.1, 3, 1)),
  shot: from(run(), (p) => pose.kick(p, 0.15, 'shot', 0.5, 0.1, 0.1, 3, 1)),
  cross: from(run(), (p) => pose.kick(p, 0, 'cross', 0.5, 0.1, 0.1, 3, 1)),
  chest: from(stand(), (p) => pose.control(p, 0, 0.3, 0, 1.2, 1)),
  header: from(stand(), (p) => pose.header(p, 0, 0.4, 1)),
  tackle: from(run(), (p) => pose.tackle(p, 0, 0.7, 0.1, 1)),
  slide: from(run(), (p) => pose.slide(p, 0.2, 1)),
  stumble: from(run(), (p) => pose.stumble(p, 0.3, 1)),
  tumble: from(run(), (p) => pose.tumble(p, 0.8)),
  hurt: pose.hurt(pose.newPose(), 1),
  rise: from(stand(), (p) => pose.rise(p, 0.4)),
  block: from(stand(), (p) => pose.block(p, 0, 1)),
  throw: from(stand(), (p) => pose.throwIn(p, -0.24)),
  wall: pose.wall(pose.newPose(), motion(), 0),
  set: set(),
  'high dive': from(set(), (p) => pose.dive(p, 0, 1, 1)),
  'low dive': from(set(), (p) => pose.dive(p, 0.2, 0.05, 1)),
  take: from(set(), (p) => pose.take(p, 0, 0.4, 0.1, 2.3, 0.3, 1)),
  tip: from(set(), (p) => pose.tipOver(p, 0, 0.6, 1)),
  holding: pose.holding(pose.newPose(), motion()),
  bowl: from(stand(), (p) => pose.bowl(p, 0, 1)),
  roll: from(stand(), (p) => pose.rollOut(p, 0, 1)),
  wings: pose.wings(pose.newPose(), motion({ speed: 6 })),
  leap: pose.leap(pose.newPose(), motion({ beat: 0.3 })),
  'arms up': pose.armsUp(pose.newPose(), motion()),
  knees: pose.kneeSlide(run(), 0.8, 0),
  hug: pose.hug(pose.newPose(), motion()),
  'head down': pose.dejected(pose.newPose(), motion(), 0),
  sitting: pose.seated(pose.newPose(), motion(), 2),
}

const S = 104 // the test's cell: a man at 32 pixels a metre, a jump taken off (it's drawn by moving him)
const sk = new Skeleton()
const raster = new Raster(S, S)
const look = { ...lookOf(77, 'CB'), tall: 1, wide: 1 }
const paint = paintFor(KIT, false, look)
const suit = suitFor(KIT, false, 10)

function picture(p: pose.Pose, yaw: number) {
  const q = p.slice()
  q[P.lift] = 0
  raster.begin(32, S / 2, 78)
  drawMan(raster, sk.solve(q), look, suit, { yaw, pitch: 0.4 })
  raster.end(paint)
  let [n, top, edge] = [0, S, false]
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    if (!raster.rgba[(y * S + x) * 4 + 3]) continue
    n++
    top = Math.min(top, y)
    if (x === 0 || y === 0 || x === S - 1 || y === S - 1) edge = true
  }
  return { n, top, edge, bytes: raster.rgba.slice().join() }
}

/** The lowest of a foot's joints over the ground. */
const sole = (p: pose.Pose, side: 'L' | 'R') => {
  sk.solve(p)
  return Math.min(sk.at[J[`ankle${side}`] * 3 + 2] - 0.075, sk.at[J[`toe${side}`] * 3 + 2] - 0.03)
}

describe('the players’ bodies', () => {
  it('every pose is made of numbers and fits its cell from every side', () => {
    for (const [name, p] of Object.entries(POSES)) {
      expect(p.every(Number.isFinite), name).toBe(true)
      for (let k = 0; k < 8; k++) {
        const r = picture(p, (k * Math.PI) / 4)
        expect(r.n, `${name} ${k}`).toBeGreaterThan(350)
        expect(r.edge, `${name} ${k}`).toBe(false)
      }
    }
  })

  it('no part of him is under the grass, and he always touches it unless he has jumped', () => {
    for (const [name, p] of Object.entries(POSES)) {
      sk.solve(p)
      let low = Infinity
      for (let j = 0; j <= J.shoulderR; j++) low = Math.min(low, sk.at[j * 3 + 2])
      expect(low, name).toBeGreaterThan(0)
      if (!p[P.free]) expect(low - p[P.lift], name).toBeLessThan(0.13)
    }
  })

  it('looks different from each side and moves through his stride', () => {
    expect(new Set([0, 1, 2, 3].map((k) => picture(POSES.run, (k * Math.PI) / 2).bytes)).size).toBe(4)
    expect(new Set([0, 1.5, 3, 4.5].map((phase) => picture(run({ phase }), 0).bytes)).size).toBe(4)
  })

  it('a foot on the ground stays where it is on the grass', () => {
    // walking and running: over a stride's first tenth the leading foot goes back as far as he goes on
    for (const speed of [1.4, 3, 6]) {
      const a = run({ speed, phase: 0.1 })
      const b = run({ speed, phase: 0.1 + 0.6 })
      const on = (0.6 / pose.TWO_PI) * pose.cycle(speed)
      expect(b[P.footL] - a[P.footL] + on).toBeCloseTo(0, 2)
      expect(sole(a, 'L')).toBeLessThan(0.07) // on his heel
    }
  })

  it('is low down in a slide and on the ground, and up on his feet running', () => {
    const top = (p: pose.Pose) => picture(p, 0).top
    expect(top(POSES.hurt)).toBeGreaterThan(top(POSES.slide))
    expect(top(POSES.slide)).toBeGreaterThan(top(POSES.set))
    expect(top(POSES.set)).toBeGreaterThan(top(POSES.standing))
  })

  it('the foot is at the ball when he kicks it, and the head when he heads it', () => {
    for (const style of ['pass', 'drive', 'shot', 'cross'] as const) {
      sk.solve(from(stand(), (p) => pose.kick(p, 0, style, 0.5, 0.1, 0.11, 0, 1)))
      const d = Math.hypot(sk.at[J.toeR * 3] - 0.5, sk.at[J.toeR * 3 + 1] - 0.1)
      expect(d, style).toBeLessThan(0.3)
    }
    // his forehead is out in front of him
    sk.solve(POSES.header)
    expect(sk.at[J.head * 3]).toBeGreaterThan(0.05)
  })

  it('a shirt in halves has its first colour on the left, seen from in front', () => {
    const halves: Kit = { ...KIT, pattern: 'halves', shirt: '#1f56c4', second: '#f4f4f0', shorts: '#808080', number: '#808080' }
    // facing us, then away from us
    for (const [yaw, blue] of [[Math.PI / 2, 'left'], [-Math.PI / 2, 'right']] as const) {
      raster.begin(32, S / 2, 78)
      drawMan(raster, sk.solve(stand()), look, suitFor(halves, false, null), { yaw, pitch: 0.4 })
      raster.end(paintFor(halves, false, look))
      const seen = { left: 0, right: 0 }
      for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
        const at = (y * S + x) * 4
        const [r, g, b, a] = raster.rgba.slice(at, at + 4)
        if (a && b > 110 && b > r * 1.6 && b > g * 1.3) seen[x < S / 2 ? 'left' : 'right']++
      }
      expect(seen[blue], blue).toBeGreaterThan(40)
      expect(seen[blue === 'left' ? 'right' : 'left'], blue).toBeLessThan(seen[blue] / 4)
    }
  })

  it('a man standing still is never quite still', () => {
    const at = (beat: number) => pose.standing(pose.newPose(), motion({ beat }), 3).join()
    expect(new Set([0, 0.4, 0.8, 1.2, 1.6].map(at)).size).toBe(5)
  })

  it('a player looks the same every time, and not like the next man', () => {
    expect(lookOf(4321, 'ST')).toEqual(lookOf(4321, 'ST'))
    const seen = new Set(Array.from({ length: 40 }, (_, i) => JSON.stringify(lookOf(i * 37 + 5))))
    expect(seen.size).toBe(40)
    for (let i = 0; i < 200; i++) {
      const c = chance(i * 91, 3)
      expect(c >= 0 && c < 1).toBe(true)
    }
  })
})
