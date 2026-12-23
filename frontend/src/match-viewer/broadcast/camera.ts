// The television camera: up in the stand on the near side, level with play, looking across the pitch.
// It moves along the touchline with the ball and never turns, so everything the same distance away
// is the same size, and every line along the pitch stays level. It comes in close when the match runs
// slowly, and pulls out to the whole pitch when it runs fast: a quick stretch reads as a time-lapse,
// not as a camera being thrown about.

import { PITCH_LENGTH, PITCH_WIDTH } from '../pitch'
import { TALL } from '../bodies'
import { clamp, lerp, smooth } from '../rig/pose'

const FAR = 128 // metres from the camera to the middle of the picture

/** How near the camera comes for a picture ``w`` by ``h``: metres across, close and wide. */
function across(w: number, h: number): { close: number; wide: number } {
  if (w < 560) return { close: clamp(w / 15.5, 20, 36), wide: clamp(w / 4.9, 66, 100) } // a phone upright
  const wide = Math.max(PITCH_LENGTH + 9, ((PITCH_LENGTH - 8) * w) / Math.max(w, h * 1.7))
  // a wide, low picture (a phone on its side) stays back far enough to see play across the pitch
  return { close: clamp(Math.max(w / 25, (18 * w) / h), 36, 56), wide }
}

/** A value drawn toward a target smoothly, its speed never jumping. */
class Eased {
  v = 0
  private s = 0

  set(v: number) {
    this.v = v
    this.s = 0
  }

  /** ``time``: about how long it takes (seconds); ``top``: the fastest it goes. */
  to(target: number, time: number, top: number, dt: number) {
    const w = 2 / Math.max(0.05, time)
    const x = w * dt
    const e = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x)
    const most = top * time
    const gap = clamp(this.v - target, -most, most)
    const t = (this.s + w * gap) * dt
    this.s = (this.s - w * t) * e
    this.v = this.v - gap + (gap + t) * e
  }
}

export class Camera {
  // the picture (CSS pixels)
  w = 800
  h = 450
  /** The point looked at, on the grass; pixels a metre there; how steeply it looks down. */
  x = PITCH_LENGTH / 2
  y = PITCH_WIDTH / 2
  zoom = 12
  pitch = 0.45
  sin = Math.sin(0.45)
  cos = Math.cos(0.45)
  /** Where the point looked at is in the picture. */
  cx = 400
  cy = 240
  /** How far out it is: 0 close, 1 wide. */
  out = 1
  /** Nearer still, for a replay (a share of the width). */
  tight = 1
  shakeX = 0
  shakeY = 0
  private readonly ex = new Eased()
  private readonly ey = new Eased()
  private readonly eo = new Eased()
  private readonly ez = new Eased()
  private placed = false

  resize(w: number, h: number) {
    if (w === this.w && h === this.h) return
    this.w = w
    this.h = h
    this.placed = false
  }

  /** Follow the ball at (``bx``, ``by``), going (``vx``, ``vy``) metres a real second, while the match
   * runs at ``rate``. ``near``: come in on the penalty area. ``ahead``: metres to look past the ball,
   * toward the goal it's going to. ``calm``: no sweeping about. */
  step(dt: number, rate: number, bx: number, by: number, vx: number, vy: number, near: number, ahead: number, fresh: boolean, calm: boolean) {
    const { close, wide } = across(this.w, this.h)
    const now = fresh || !this.placed
    let out = smooth((rate - 3.4) / 9)
    if (calm) out = Math.max(0.55, out)
    // Play can be a long way off when a quick stretch ends: no closer than still has the ball in it.
    const nearer = this.k(by) / this.zoom // things by the near touchline are bigger, and less of it is seen
    if (!now) out = Math.max(out, clamp((2 * Math.abs(bx - this.x) * nearer - 0.75 * close) / (wide - close), 0, 1))
    if (now) this.eo.set(out)
    else this.eo.to(out, out > this.eo.v ? 0.9 : 0.75, 3, dt)
    this.out = clamp(this.eo.v, 0, 1)
    const o = this.out
    if (now) this.ez.set(near)
    else this.ez.to(near, 1.1, 2, dt)
    const span = lerp(close * this.tight * (1 - 0.15 * this.ez.v), wide, o)
    this.zoom = this.w / span
    this.pitch = lerp(0.36, 0.56, o)
    this.sin = Math.sin(this.pitch)
    this.cos = Math.cos(this.pitch)

    // leading the ball a little, and leaving it be while it's near the middle of the picture
    const lead = lerp(0.45, 0.1, o)
    const fx = bx + clamp(vx * lead, -7, 7) + ahead * (1 - o)
    const fy = by + clamp(vy * lead * 0.6, -4, 4)
    const slackX = span * lerp(0.1, 0.16, o)
    const slackY = lerp(5, 14, o)
    const half = span / 2
    const spare = this.w < 560 ? 5 : 9 // how far past the goal line the picture may show
    const whole = half * 2 > PITCH_LENGTH + 2 * spare
    let wantX = whole ? PITCH_LENGTH / 2 : clamp(now ? fx : fx - clamp(fx - this.x, -slackX, slackX), half - spare, PITCH_LENGTH - half + spare)
    // whatever else, the ball's in it: into the corners, if that's where it is
    const reach = Math.max(4, half / nearer - Math.max(2, span * 0.05))
    wantX = clamp(wantX, bx - reach, bx + reach)
    const wantY = this.reachY(fy - clamp(fy - this.y, -slackY, slackY))
    if (now) {
      this.ex.set(wantX)
      this.ey.set(this.reachY(fy))
    } else {
      // quicker about it when the ball has got away
      const lost = smooth(((Math.abs(bx - this.x) * nearer) / half - 0.75) / 0.4)
      const time = lerp(0.5, 1.5, o) * (calm ? 1.7 : 1)
      this.ex.to(wantX, lerp(time, 0.42, lost), lerp(lerp(52, 34, o), 74, lost), dt)
      this.ey.to(wantY, time * 1.15, 24, dt)
    }
    this.x = this.ex.v
    this.y = this.ey.v
    this.cx = this.w / 2 + this.shakeX
    this.cy = this.h * 0.56 + this.shakeY
    this.placed = true
  }

  /** The look point across the pitch, kept so the picture is full of pitch: no lower than the grass
   * by the near touchline, and with some of the far side always in it. */
  private reachY(y: number): number {
    // metres shown this side of the point, which come closer together the nearer they are
    const down = (this.h * 0.44 * FAR) / (this.sin * this.zoom * FAR + this.h * 0.44 * this.cos)
    const up = (this.h * 0.56) / (this.zoom * this.sin)
    const low = PITCH_WIDTH + 2.8 - down
    const high = Math.min(low, up * 1.2 - 16)
    return low < high ? (low + high) / 2 : clamp(y, high, low)
  }

  /** Pixels a metre at depth ``y`` and height ``z`` (metres, as drawn). */
  k(y: number, z = 0): number {
    return (this.zoom * FAR) / (FAR - (y - this.y) * this.cos - z * TALL * this.sin)
  }

  sx(x: number, k: number): number {
    return this.cx + (x - this.x) * k
  }

  sy(y: number, z: number, k: number): number {
    return this.cy + ((y - this.y) * this.sin - z * TALL * this.cos) * k
  }

  /** The place on the grass at a point of the picture, into ``out``. */
  ground(px: number, py: number, out: Float64Array) {
    // sy = cy + dy·sin·zoom·FAR / (FAR − dy·cos): solved for dy
    const v = (py - this.cy) / (this.zoom * FAR)
    const dy = (v * FAR) / (this.sin + v * this.cos)
    out[1] = this.y + dy
    out[0] = this.x + (px - this.cx) / this.k(out[1])
  }
}
