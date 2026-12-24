import { describe, expect, it } from 'vitest'
import { Pace } from './pace'
import type { Snapshot } from './pitch'
import { Timeline, type Sync } from './timeline'
import { Tape } from './track'

const DT = 1 / 60
const frame = (t: number): Snapshot => ({ t, ball: [50, 34, 0], owner: -1, players: new Float32Array(44) })

// Settled play, an attack from 160 to 190 that comes to a shot, settled play again.
const PACE = new Pace([[100, 18], [140, 18], [158, 2.5], [176, 2.5], [180, 1.5], [188, 1.5], [200, 18], [400, 18]])

/** How much longer than the quickest each message takes, over a poor connection (seconds). */
const LATE = [0, 0.02, 0.06, 0.01, 0.09, 0.04, 0, 0.12, 0.03, 0.07]

/** What the server's doing at a moment: how many times the pace, and whether it's stopped. */
interface Playing {
  speed?: number
  stopped?: boolean
}

/** Watch a server that says where it is 20 times a second. ``see`` gets each picture's step (match
 * seconds) and how far it is from where the server is (real seconds at the match's own pace). */
function watch(seconds: number, playing: (now: number) => Playing, see: (now: number, dm: number, off: number, time: Timeline) => void, holdAt: number | null = null) {
  const tape = new Tape()
  tape.add(Array.from({ length: 12000 }, (_, i) => frame(100 + i / 10)), [])
  const time = new Timeline()
  const post: { at: number; sync: Sync }[] = []
  let sync: Sync | null = null
  let there = 100
  let next = 0
  for (let k = 0; k * DT < seconds; k++) {
    const now = k * DT
    const { speed = 1, stopped = false } = playing(now)
    if (!stopped) there = PACE.after(there, DT * speed)
    if (holdAt !== null) there = Math.min(there, holdAt)
    if (now >= next) {
      next += 1 / 20
      const at = Math.max(now + LATE[Math.round(now * 20) % LATE.length], post.at(-1)?.at ?? 0) // in order, as a socket is
      post.push({ at, sync: { shown: there, wall: now * 1000, speed, pace: PACE, moving: !stopped && there !== holdAt, holdAt } })
    }
    while (post.length && post[0].at <= now) sync = post.shift()!.sync
    if (!sync) continue
    time.step(now * 1000, DT, tape, sync, null)
    see(now, time.dm, PACE.seconds(there, time.pt!), time)
    time.drawn()
  }
}

describe('keeping step with a match whose pace changes', () => {
  it('is where the server is all the way through an attack, over a poor connection', () => {
    let off = 0
    let least = Infinity
    let jumps = 0
    watch(28, () => ({}), (now, dm, gap, time) => {
      if (now < 0.5) return
      off = Math.max(off, Math.abs(gap))
      least = Math.min(least, dm)
      if (time.fresh) jumps++
    })
    expect(off).toBeLessThan(0.02) // real seconds: it knows the pace, so late messages don't matter
    expect(least).toBeGreaterThan(0)
    expect(jumps).toBe(0)
  })

  it("goes by at the match's pace, times the speed", () => {
    const seen: number[] = []
    watch(9, () => ({ speed: 2 }), (_, dm, __, time) => {
      if (time.pt! > 110 && time.pt! < 139) expect(time.rate).toBeCloseTo(36, 0)
      if (time.pt! > 160 && time.pt! < 175) seen.push(dm / DT)
    })
    expect(seen.length).toBeGreaterThan(100)
    expect(Math.max(...seen)).toBeLessThan(5.2)
    expect(Math.min(...seen)).toBeGreaterThan(4.8)
  })

  it('warns the camera before the pace changes, either way', () => {
    let slowed = Infinity // when it was going slowly, and when the camera was told
    let told = Infinity
    let quick = Infinity
    let toldQuick = Infinity
    watch(28, () => ({}), (now, _, __, time) => {
      const pt = time.pt!
      if (pt > 130 && pt < 175 && time.rate < 3) slowed = Math.min(slowed, now)
      if (pt > 130 && pt < 175 && time.soon < 3) told = Math.min(told, now)
      if (pt > 185 && time.rate > 9) quick = Math.min(quick, now)
      if (pt > 185 && time.soon > 9) toldQuick = Math.min(toldQuick, now)
    })
    expect(slowed - told).toBeGreaterThan(0.45)
    expect(slowed - told).toBeLessThan(0.7)
    expect(quick - toldQuick).toBeGreaterThan(0.45)
    expect(quick - toldQuick).toBeLessThan(0.7)
  })

  it('never runs backwards, stops or jumps when the speed is changed, and is soon level again', () => {
    let least = Infinity
    let jumps = 0
    let off = 0
    watch(12, (now) => ({ speed: now < 2 || now > 6 ? 1 : 8 }), (now, dm, gap, time) => {
      if (now < 0.5) return
      least = Math.min(least, dm)
      if (time.fresh) jumps++
      if ((now > 3.5 && now < 6) || now > 8) off = Math.max(off, Math.abs(gap))
    })
    expect(least).toBeGreaterThan(0)
    expect(jumps).toBe(0)
    expect(off).toBeLessThan(0.05)
  })

  it('stays where it is when the match is paused, and goes on from there', () => {
    let least = Infinity
    let moved = 0
    watch(6, (now) => ({ stopped: now > 1 && now < 4 }), (now, dm) => {
      if (now < 0.5) return
      least = Math.min(least, dm)
      if (now > 1.3 && now < 3.9) moved += dm
    })
    expect(least).toBeGreaterThanOrEqual(0)
    expect(moved).toBeLessThan(0.05)
  })

  it('stops on a goal, and not a moment past it', () => {
    let at = 0
    watch(20, () => ({ speed: 4 }), (_, __, ___, time) => {
      at = Math.max(at, time.pt!)
    }, 184.3)
    expect(at).toBe(184.3)
  })

  it('goes straight there when it has been left a long way behind', () => {
    const tape = new Tape()
    tape.add(Array.from({ length: 4000 }, (_, i) => frame(100 + i / 10)), [])
    const time = new Timeline()
    const sync = (shown: number): Sync => ({ shown, wall: 0, speed: 1, pace: PACE, moving: true, holdAt: null })
    time.step(0, DT, tape, sync(100), null)
    time.drawn()
    time.step(0, DT, tape, sync(300), null) // the tab was hidden meanwhile
    expect([time.pt, time.fresh]).toEqual([300, true])
  })
})
