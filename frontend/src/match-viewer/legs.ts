// The man somebody's playing, moved by the picture itself: sixty times a second, from the stick as it is
// now. The match thinks ten times a second and is a message away, and a man steered through that feels
// as if he were on ice. So it's told where he has got to (play/hands.ts, `me`) and follows him
// (match/engine/own_man.py, `follows`). When he isn't free to go where he likes (a kick-off, on the grass
// after a slide) he's where the match has him, and goes over from the one to the other without a jump.

import type { LegsInfo, OwnInfo } from './protocol'
import { clamp } from './rig/pose'

/** What the stick and the buttons say now. */
export interface Steering {
  x: number // pitch metres' way, at most 1 long
  y: number
  sprint: boolean
  slow: boolean // jockeying or shielding
}

/** Where the match has a man at a moment, into ``out``. */
export type Where = (i: number, t: number, out: Float64Array) => void

const STILL: Steering = { x: 0, y: 0, sprint: false, slow: false }
const KEPT = 96 // pictures' worth of where he has been
const AHEAD = 0.35 // match seconds that he's expected to keep on as he is
const LOST = 4 // metres from where the match has him: something has gone wrong, and he goes over to it
const OUT = 1.6 // metres outside the lines he can run
const POSTS = 4.3 // metres either side of the middle that the goal takes up...
const SHORT = 0.4 // ...and how far short of its line he pulls up
const at = new Float64Array(2)

export class Legs {
  /** His index (-1: nobody's played), and whether he's moved here rather than by the match. */
  i = -1
  on = false
  x = 0
  y = 0
  vx = 0 // metres a match second
  vy = 0
  t = 0
  stick: Steering = STILL
  private known = false // he has been somewhere
  private readonly ts = new Float64Array(KEPT)
  private readonly xs = new Float64Array(KEPT)
  private readonly ys = new Float64Array(KEPT)
  private n = 0
  // how far from where the match has him he's still drawn, going over to it
  private ox = 0
  private oy = 0

  take(stick: Steering) {
    this.stick = stick
  }

  /** On to match time ``pt``, ``dm`` match seconds after the last picture. */
  step(pt: number, dm: number, fresh: boolean, own: OwnInfo | null, where: Where) {
    if (!own) {
      this.i = -1
      this.on = this.known = false
      return
    }
    if (own.player !== this.i || fresh || !this.known) {
      this.i = own.player
      this.on = false
      this.known = true
      this.n = 0
      this.ox = this.oy = 0
      where(this.i, pt, at)
      this.x = at[0]
      this.y = at[1]
      this.vx = this.vy = 0
    }
    this.t = pt
    where(this.i, pt, at)
    const [rx, ry] = at
    if (own.free && own.legs && rx > -5) {
      if (!this.on) {
        // off from where he's drawn, as he was going
        where(this.i, pt - 0.1, at)
        this.vx = clamp((rx - at[0]) * 10, -10, 10)
        this.vy = clamp((ry - at[1]) * 10, -10, 10)
        this.on = true
      }
      let left = Math.min(dm, 0.3)
      while (left > 1e-6) {
        const dt = Math.min(left, 0.025)
        this.run(own.legs, own, dt)
        left -= dt
      }
      const [gx, gy] = [rx - this.x, ry - this.y]
      if (Math.hypot(gx, gy) > LOST) {
        const k = 1 - Math.exp(-dm * 5)
        this.x += gx * k
        this.y += gy * k
      }
    } else {
      if (this.on) {
        this.on = false
        this.ox = this.x - rx
        this.oy = this.y - ry
      }
      const k = Math.exp(-dm * 7)
      this.ox *= k
      this.oy *= k
      this.x = rx + this.ox
      this.y = ry + this.oy
      this.vx = this.vy = 0
    }
    const k = this.n++ % KEPT
    this.ts[k] = pt
    this.xs[k] = this.x
    this.ys[k] = this.y
  }

  /** Where he is at ``t``, into ``out``: where he has been, or will be if he keeps on. False if it's the
   * match that says. */
  where(t: number, out: Float64Array): boolean {
    if (!this.known || (!this.on && Math.abs(this.ox) + Math.abs(this.oy) < 0.01)) return false
    if (!this.on && t > this.t) return false
    if (t >= this.t - 1e-6) {
      const on = Math.min(AHEAD, t - this.t)
      out[0] = this.x + this.vx * on
      out[1] = this.y + this.vy * on
      return true
    }
    // back through where he has been
    for (let n = this.n - 1; n > Math.max(0, this.n - KEPT + 1); n--) {
      const [a, b] = [(n - 1) % KEPT, n % KEPT]
      if (this.ts[a] > t) continue
      const span = this.ts[b] - this.ts[a]
      const s = span > 1e-6 ? clamp((t - this.ts[a]) / span, 0, 1) : 1
      out[0] = this.xs[a] + (this.xs[b] - this.xs[a]) * s
      out[1] = this.ys[a] + (this.ys[b] - this.ys[a]) * s
      return true
    }
    return false
  }

  /** For the match: when, where, and which way he's going. Nothing if it moves him itself. */
  report(): [number, number, number, number, number] | null {
    if (!this.on) return null
    const r = (v: number) => Math.round(v * 1000) / 1000
    return [r(this.t), r(this.x), r(this.y), r(this.vx), r(this.vy)]
  }

  /** The way he wants to be going (metres a second), into ``at``. */
  private wants(legs: LegsInfo, own: OwnInfo) {
    const { stick } = this
    const far = Math.hypot(stick.x, stick.y)
    const top = legs.top * (own.has_it ? legs.carries : 1)
    const go = own.goto
    if (go) {
      // to the ball that's coming to him, or goal-side of his man: unless the stick says otherwise
      const [dx, dy] = [go.x - this.x, go.y - this.y]
      const away = Math.hypot(dx, dy)
      const with_ = far === 0 || go.held || away < 1 || (dx * stick.x + dy * stick.y) / (away * far) > Math.cos((legs.helps * Math.PI) / 180)
      if (with_) {
        // and to a stop there
        const pace = away < 0.12 ? 0 : Math.min(go.fast || stick.sprint ? top : top * legs.jogs, Math.sqrt(legs.brakes * away), away * 9)
        at[0] = away > 1e-6 ? (dx / away) * pace : 0
        at[1] = away > 1e-6 ? (dy / away) * pace : 0
        return
      }
    }
    if (far === 0) {
      at[0] = at[1] = 0
      return
    }
    const pace = top * (stick.sprint ? 1 : (stick.slow ? legs.jockeys : legs.jogs) * Math.min(1, far))
    at[0] = (stick.x / far) * pace
    at[1] = (stick.y / far) * pace
  }

  private run(legs: LegsInfo, own: OwnInfo, dt: number) {
    this.wants(legs, own)
    const [wx, wy] = at
    const v = Math.hypot(this.vx, this.vy)
    const quick = clamp(v / legs.top, 0, 1)
    const ball = own.has_it ? legs.ball : 1
    // along the way he's going, and across it
    const [ux, uy] = v > 0.3 ? [this.vx / v, this.vy / v] : unit(wx, wy)
    const [dx, dy] = [wx - this.vx, wy - this.vy]
    const along = dx * ux + dy * uy
    const side = -dx * uy + dy * ux
    const launch = legs.launch * ball * (1 - (1 - legs.fades) * quick) * dt
    const brakes = legs.brakes * ball * dt
    const grip = legs.grip * ball * (1 - (1 - legs.fast) * quick) * dt
    const a = clamp(along, -brakes, launch)
    const s = clamp(side, -grip, grip)
    this.vx += a * ux - s * uy
    this.vy += a * uy + s * ux
    this.y = clamp(this.y + this.vy * dt, -OUT, 68 + OUT)
    // the goals are in his way
    const out = Math.abs(this.y - 34) < POSTS ? -SHORT : OUT
    const x = this.x + this.vx * dt
    this.x = clamp(x, -out, 105 + out)
    if (this.x !== x) this.vx = 0
  }
}

const unit = (x: number, y: number): [number, number] => {
  const far = Math.hypot(x, y)
  return far > 1e-6 ? [x / far, y / far] : [1, 0]
}
