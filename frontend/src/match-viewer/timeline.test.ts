import { describe, expect, it } from 'vitest'
import type { Snapshot } from './pitch'
import { Timeline, type Going, type Sync } from './timeline'
import { Tape } from './track'

const DT = 1 / 60
const going: Going = { holding: null, playRate: 9, highlights: false, going: true }
const frame = (t: number): Snapshot => ({ t, ball: [50, 34, 0], owner: -1, players: new Float32Array(44) })

/** How much longer than the quickest each message takes, over a poor connection (seconds). */
const LATE = [0, 0.02, 0.06, 0.01, 0.09, 0.04, 0, 0.12, 0.03, 0.07]

/** Watch a server whose pace is ``rate(real seconds)``: it says where it is 30 times a second, and the
 * page knows when each message was sent, not how the pace has changed since. ``see`` gets each picture's
 * step and how far it is from where the server is. */
function watch(seconds: number, rate: (t: number) => number, see: (now: number, dm: number, off: number, fresh: boolean) => void, moving: (t: number) => boolean = () => true) {
  const tape = new Tape()
  tape.add(Array.from({ length: 20000 }, (_, i) => frame(i / 10)), [])
  const time = new Timeline()
  const post: { at: number; sync: Sync }[] = []
  let sync: Sync | null = null
  let there = 100
  let next = 0
  for (let k = 0; k * DT < seconds; k++) {
    const now = k * DT
    if (moving(now)) there += rate(now) * DT
    if (now >= next) {
      next += 1 / 30
      const at = Math.max(now + LATE[Math.round(now * 30) % LATE.length], post.at(-1)?.at ?? 0) // in order, as a socket is
      post.push({ at, sync: { shown: there, wall: now * 1000, rate: rate(now), moving: moving(now), holdAt: null } })
    }
    while (post.length && post[0].at <= now) sync = post.shift()!.sync
    if (!sync) continue
    time.step(now * 1000, DT, tape, sync, going)
    see(now, time.dm, time.pt! - there, time.fresh)
    time.drawn()
  }
}

describe('keeping step with a pace that changes', () => {
  // quick, slow, quick: at once, and over half a second as the server means to
  const sudden = (t: number) => (t < 3.02 || t > 7 ? 24 : 2)
  const eased = (t: number) => 2 + 22 / (1 + Math.exp(-(Math.abs(t - 5) - 2) * 8))

  for (const [name, rate] of [['at once', sudden], ['smoothly', eased]] as const) {
    it(`never runs backwards, stops or jumps when it changes ${name}`, () => {
      let least = Infinity
      let jumps = 0
      watch(10, rate, (now, dm, _, fresh) => {
        if (now < 0.5) return
        least = Math.min(least, dm)
        if (fresh) jumps++
      })
      expect(least).toBeGreaterThan(0)
      expect(jumps).toBe(0)
    })

    it(`is level again soon after it changes ${name}`, () => {
      let off = 0
      watch(10, rate, (now, _, gap) => {
        if (now > 5 && now < 6.9) off = Math.max(off, Math.abs(gap))
      })
      expect(off).toBeLessThan(0.5) // match seconds, two real ones after the pace dropped
    })
  }

  it('stays where it is when the match is paused, and goes on from there', () => {
    let least = Infinity
    let moved = 0
    watch(6, () => 24, (now, dm) => {
      if (now < 0.5) return
      least = Math.min(least, dm)
      if (now > 2.3 && now < 3.9) moved += dm
    }, (t) => t < 2 || t > 4)
    expect(least).toBeGreaterThanOrEqual(0)
    expect(moved).toBeLessThan(0.05)
  })
})
