import { describe, expect, it } from 'vitest'

import { Legs, type Steering } from './legs'
import type { LegsInfo, OwnInfo } from './protocol'

const LEGS: LegsInfo = { top: 8.6, jogs: 0.72, jockeys: 0.5, helps: 60, grip: 31, brakes: 33, launch: 23, fast: 0.62, fades: 0.3, ball: 0.86, carries: 0.93 }
const OWN = { player: 9, free: true, has_it: false, legs: LEGS, goto: null } as unknown as OwnInfo
const RIGHT: Steering = { x: 1, y: 0, sprint: true, slow: false }
const DM = 1.35 / 60 // a picture, at the usual speed

/** The match has him standing at (50, 30), unless it's said otherwise. */
const stands = (_: number, __: number, out: Float64Array) => {
  out[0] = 50
  out[1] = 30
}

function run(legs: Legs, seconds: number, own = OWN, each?: (t: number) => void) {
  const from = legs.t
  for (let t = from; t < from + seconds; t += DM) {
    legs.step(t + DM, DM, false, own, stands)
    each?.(t - from)
  }
}

const ready = () => {
  const legs = new Legs()
  legs.step(100, 0, true, OWN, stands)
  return legs
}

describe('his legs', () => {
  it('go the moment the stick does, and are flat out in under a second', () => {
    const legs = ready()
    legs.take(RIGHT)
    legs.step(100 + DM, DM, false, OWN, stands)
    expect(legs.vx).toBeGreaterThan(0.4) // in the very next picture
    run(legs, 0.7)
    expect(legs.vx).toBeGreaterThan(0.9 * LEGS.top)
  })

  it('stop within a stride or two when it is let go of', () => {
    const legs = ready()
    legs.x = 40
    legs.take(RIGHT)
    run(legs, 0.9)
    const x = legs.x
    legs.take({ ...RIGHT, x: 0 })
    run(legs, 0.35)
    expect(Math.hypot(legs.vx, legs.vy)).toBeLessThan(0.1)
    expect(legs.x - x).toBeLessThan(1.4)
  })

  it('turn a right angle at a sprint in well under half a second, and do not slide on', () => {
    const legs = ready()
    legs.x = 46
    legs.take(RIGHT)
    run(legs, 0.9)
    const x = legs.x
    legs.take({ ...RIGHT, x: 0, y: 1 })
    let there = 9
    run(legs, 0.7, OWN, (t) => {
      if (there === 9 && Math.atan2(legs.vy, legs.vx) > 1.3) there = t
    })
    expect(there).toBeLessThan(0.4)
    expect(legs.x - x).toBeLessThan(1.4)
  })

  it('jog without R2, and are slower with the ball', () => {
    const pace = (own: OwnInfo, stick: Steering) => {
      const legs = ready()
      legs.x = 47
      legs.take(stick)
      run(legs, 0.75, own)
      return legs.vx
    }
    const sprint = pace(OWN, RIGHT)
    expect(pace(OWN, { ...RIGHT, sprint: false })).toBeCloseTo(LEGS.top * LEGS.jogs, 1)
    expect(pace({ ...OWN, has_it: true }, RIGHT)).toBeLessThan(sprint)
  })

  it('take him to a ball that is coming, unless the stick says to go away from it', () => {
    const own = { ...OWN, goto: { x: 53, y: 30, fast: true, held: false } }
    const legs = ready()
    run(legs, 1, own)
    expect(legs.x).toBeCloseTo(53, 0)
    const away = ready()
    away.take({ ...RIGHT, x: -1 })
    run(away, 0.5, own)
    expect(away.x).toBeLessThan(49)
  })

  it('pull up at the goal rather than run through the net', () => {
    const at = (y: number) => {
      const legs = ready()
      legs.x = 100
      legs.y = y
      legs.take(RIGHT)
      legs.step(legs.t + DM, 0, false, OWN, (_, __, out) => {
        out[0] = 100
        out[1] = y
      })
      legs.x = 100
      legs.y = y
      for (let i = 0; i < 60; i++) legs.step(legs.t + DM, DM, false, OWN, (_, __, out) => {
        out[0] = legs.x
        out[1] = legs.y
      })
      return legs.x
    }
    expect(at(34)).toBeLessThan(105)
    expect(at(50)).toBeGreaterThan(105)
  })

  it("leave him where the match has him when he isn't free, without a jump either way", () => {
    const legs = ready()
    legs.take(RIGHT)
    run(legs, 0.35)
    const x = legs.x
    const held = { ...OWN, free: false }
    legs.step(legs.t + DM, DM, false, held, stands)
    expect(Math.abs(legs.x - x)).toBeLessThan(0.4)
    expect(legs.report()).toBeNull()
    run(legs, 1.5, held)
    expect(legs.x).toBeCloseTo(50, 1)
  })

  it('say where he is, has been, and is going', () => {
    const legs = ready()
    legs.take(RIGHT)
    run(legs, 0.4)
    const [t, x, , vx] = legs.report()!
    const out = new Float64Array(2)
    expect(legs.where(t + 0.1, out)).toBe(true)
    expect(out[0]).toBeCloseTo(x + 0.1 * vx, 2)
    expect(legs.where(t - 0.2, out)).toBe(true)
    expect(out[0]).toBeLessThan(x - 0.5)
  })
})
