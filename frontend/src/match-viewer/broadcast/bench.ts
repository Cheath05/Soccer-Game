// The dugouts across the pitch: each side's coach in front of his, and four substitutes under the
// shelter. They're only for the picture (nobody here is one of the match's players), and they live
// the game: they follow the ball, and they're up for a goal.

import { Man, MEN, type Cast } from '../bodies'
import type { Kit } from '../protocol'
import { suitFor } from '../rig/figure'
import { lightness, mix, paintFor } from '../rig/kit'
import { lookOf } from '../rig/look'
import * as pose from '../rig/pose'
import type { Camera } from './camera'
import type { Sprites } from './sprites'
import type { Stadium } from './stadium'

const EACH = 5 // the coach and four more
export const BENCHES = EACH * 2
/** The middle of each dugout along the pitch, how far back its seats are, and where the coach stands. */
export const DUGOUT = [41.5, 63.5]
const SEATS_Y = -6.5
const COACH_Y = -2.7

export class Bench {
  readonly men = Array.from({ length: BENCHES }, (_, i) => new Man(MEN + i))
  private readonly motion: pose.Motion = { phase: 0, speed: 0, mf: 0, ms: 0, leanF: 0, leanS: 0, beat: 0 }
  /** Up for a goal, or down about one: seconds left. */
  private readonly joy = [0, 0]
  private readonly woe = [0, 0]
  private readonly spot = [0, 0] // where the coach is off to, from the middle of his area
  private readonly next = [0, 0]

  /** ``seed``: who they are. */
  constructor(seed: number, kits: [Kit, Kit]) {
    this.men.forEach((man, i) => {
      const side = i < EACH ? 0 : 1
      const kit = kits[side]
      const coach = i % EACH === 0
      const club = lightness(kit.shirt) > 0.82 ? kit.second : kit.shirt
      const coat = coach ? '#22262e' : mix(club, '#14171d', 0.35)
      const wear: Kit = { pattern: 'plain', shirt: coat, second: coach ? '#22262e' : club, shorts: '#1b1e25', socks: '#1b1e25', number: coat, keeper: kit.keeper }
      man.on = true
      man.team = side
      man.look = { ...lookOf(seed * 100 + i * 17 + 9000000, 'CM'), sleeves: true, boots: '#15171c', headband: false }
      man.suit = suitFor(wear, false, null)
      man.paint = paintFor(wear, false, man.look)
      man.face = Math.PI / 2
      man.x = DUGOUT[side]
      man.y = coach ? COACH_Y : SEATS_Y
    })
  }

  /** ``team`` has scored. */
  goal(team: number) {
    this.joy[team] = 4.5
    this.woe[1 - team] = 5
  }

  step(dt: number, cast: Cast) {
    const { motion: m } = this
    for (let i = 0; i < BENCHES; i++) {
      const man = this.men[i]
      const side = man.team
      const n = i % EACH
      man.beat += dt
      const to = Math.atan2(cast.ball.y - man.y, cast.ball.x - man.x)
      m.beat = man.beat
      m.speed = m.mf = m.ms = m.leanF = m.leanS = 0
      if (n === 0) {
        // the coach: about his area, his eyes on the ball
        this.next[side] -= dt
        if (this.next[side] <= 0) {
          this.next[side] = 5 + ((man.beat * 7.3) % 6)
          this.spot[side] = Math.sin(man.beat * 3.1 + side) * 2.6
        }
        const gap = DUGOUT[side] + this.spot[side] + (side ? -2 : 2) - man.x
        const v = Math.abs(gap) > 0.15 && this.woe[side] <= 0 ? Math.sign(gap) * 1.15 : 0
        man.x += v * dt
        man.phase += Math.abs(v) * dt * 4.2
        const face = v ? (v > 0 ? 0.25 : Math.PI - 0.25) : to
        man.face += Math.atan2(Math.sin(face - man.face), Math.cos(face - man.face)) * Math.min(1, dt * 5)
        m.phase = man.phase
        m.speed = Math.abs(v)
        m.mf = Math.abs(v)
        if (v) pose.moving(man.pose, m)
        else if (this.woe[side] > 0) {
          pose.standing(man.pose, m, 3)
          pose.anguish(man.pose, Math.min(1, this.woe[side]))
        } else if (this.joy[side] > 0) pose.armsUp(man.pose, m)
        else if (Math.sin(man.beat * 0.37 + side * 2) > 0.62) {
          pose.standing(man.pose, m, 1)
          pose.point(man.pose, side ? -1 : 1, 0.25, Math.min(1, (Math.sin(man.beat * 0.37 + side * 2) - 0.62) * 9))
        } else pose.folded(man.pose, m)
      } else {
        man.face += Math.atan2(Math.sin(to - man.face), Math.cos(to - man.face)) * Math.min(1, dt * 1.6)
        if (this.joy[side] > 0.2 * n) pose.armsUp(man.pose, m)
        else pose.seated(man.pose, m, i * 7)
      }
      man.bones.solve(man.pose)
    }
    for (let s = 0; s < 2; s++) {
      this.joy[s] = Math.max(0, this.joy[s] - dt)
      this.woe[s] = Math.max(0, this.woe[s] - dt)
    }
  }

  /** Draw the shelters with the substitutes in them, or (``coach``) the two coaches. ``size``: how
   * much larger than life men are drawn. */
  draw(ctx: CanvasRenderingContext2D, cam: Camera, stadium: Stadium, sprites: Sprites, size: number, dpr: number, now: number, coach: boolean) {
    for (let side = 0; side < 2; side++) {
      const k0 = cam.k(SEATS_Y)
      const x0 = cam.sx(DUGOUT[side], k0)
      if (x0 < -6 * k0 || x0 > cam.w + 6 * k0 || cam.sy(COACH_Y, 0, k0) < 0) continue
      if (!coach) stadium.shelter(ctx, cam, side, size, false)
      for (let n = coach ? 0 : 1; n < (coach ? 1 : EACH); n++) {
        const man = this.men[side * EACH + n]
        if (!coach) man.x = DUGOUT[side] + (n - 2.5) * 0.74 * size
        const ppm = cam.k(man.y) * size * dpr
        const x = cam.sx(man.x, ppm / size / dpr)
        const y = cam.sy(man.y, 0, ppm / size / dpr)
        sprites.ready(man, ppm, cam.pitch, now)
        if (coach) {
          ctx.globalAlpha = 0.34
          sprites.drawShadow(ctx, man, x, y, ppm, dpr, cam.sin)
          ctx.globalAlpha = 1
        }
        sprites.draw(ctx, man, x, y, ppm, dpr)
      }
      if (!coach) stadium.shelter(ctx, cam, side, size, true)
    }
  }
}
