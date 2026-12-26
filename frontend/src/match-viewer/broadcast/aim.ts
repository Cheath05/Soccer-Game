// Where his pass or shot would go, drawn on the grass before he plays it: a ring round the man it's for, a
// line to where it will get to, and a mark there or in the goal. The match works it out (own_man.py,
// `aims`), so what's shown is what's played.

import type { Cast, Man } from '../bodies'
import type { AimInfo } from '../protocol'
import { clamp } from '../rig/pose'
import type { Camera } from './camera'

const SHOWS = 0.45 // how strong it is while no button's down...
const BAR = 2.44 // metres up
const OVER = '#ff6a55' // a shot that's going over

export class Aim {
  private aim: AimInfo | null = null
  private x = 0
  private y = 0
  private z = 0
  private seen = 0 // how far it has come up (0-1)
  private wound = 0 // ...and how strongly it's drawn
  private beat = 0

  step(dt: number, aim: AimInfo | null, winding: boolean, cast: Cast) {
    this.beat += dt
    const was = this.aim
    if (aim) {
      // on to the next man at once, and smoothly while it's the same one: it's told of twenty times a second
      const k = !was || was.to !== aim.to || this.seen < 0.05 ? 1 : 1 - Math.exp(-dt * 16)
      this.x += (aim.at[0] - this.x) * k
      this.y += (aim.at[1] - this.y) * k
      this.z += (aim.z - this.z) * k
      this.aim = aim
    }
    const on = aim && !(aim.to >= 0 && !cast.men[aim.to].on) ? 1 : 0
    this.seen += (on - this.seen) * (1 - Math.exp(-dt * (on ? 18 : 14)))
    this.wound += ((winding ? 1 : 0) - this.wound) * (1 - Math.exp(-dt * 16))
  }

  draw(ctx: CanvasRenderingContext2D, cam: Camera, him: Man, cast: Cast, size: number, colour: string) {
    const { aim, seen } = this
    if (!aim || seen < 0.03 || !him.on) return
    const strong = seen * (SHOWS + (1 - SHOWS) * this.wound)
    const shot = aim.kind === 'shot'
    const over = shot && this.z > BAR
    const paint = over ? OVER : colour
    ctx.save()
    ctx.lineCap = 'round'
    ctx.strokeStyle = ctx.fillStyle = paint
    // the way it goes: from a step in front of him
    const [dx, dy] = [this.x - him.x, this.y - him.y]
    const far = Math.max(0.1, Math.hypot(dx, dy))
    const from = Math.min(1.1 / far, 0.6)
    const k0 = cam.k(him.y + dy * from)
    const k1 = cam.k(this.y)
    const [x0, y0] = [cam.sx(him.x + dx * from, k0), cam.sy(him.y + dy * from, 0, k0)]
    const [x1, y1] = [cam.sx(this.x, k1), cam.sy(this.y, 0, k1)]
    ctx.globalAlpha = strong * 0.75
    ctx.lineWidth = clamp(0.11 * k0, 2, 5)
    ctx.setLineDash([clamp(0.7 * k0, 7, 16), clamp(0.55 * k0, 6, 13)])
    ctx.lineDashOffset = -this.beat * 34
    ctx.beginPath()
    ctx.moveTo(x0, y0)
    // up and over, for one in the air
    if (aim.high) ctx.quadraticCurveTo((x0 + x1) / 2, (y0 + y1) / 2 - clamp(far * 0.16, 1.4, 6) * k1 * cam.cos, x1, y1)
    else ctx.lineTo(x1, y1)
    ctx.stroke()
    ctx.setLineDash([])
    ctx.globalAlpha = strong
    if (shot) {
      // where it's to cross the line
      const kz = cam.k(this.y, this.z)
      const [x, y] = [cam.sx(this.x, kz), cam.sy(this.y, this.z, kz)]
      const r = clamp(0.3 * kz, 5, 11)
      ctx.lineWidth = 2.5
      ctx.beginPath()
      ctx.arc(x, y, r, 0, Math.PI * 2)
      ctx.stroke()
      ctx.beginPath()
      ctx.arc(x, y, 2.2, 0, Math.PI * 2)
      ctx.fill()
    } else {
      const man = cast.men[aim.to]
      const k = cam.k(man.y) * size
      const r = 0.72 * k * (1 + 0.05 * Math.sin(this.beat * 7))
      ctx.lineWidth = clamp(0.1 * k, 2, 4)
      ctx.strokeStyle = '#ffffff'
      ctx.beginPath()
      ctx.ellipse(cam.sx(man.x, cam.k(man.y)), cam.sy(man.y, 0, cam.k(man.y)), r, r * cam.sin, 0, 0, Math.PI * 2)
      ctx.stroke()
      // where it comes down, or he runs on to it
      if (Math.hypot(this.x - man.x, this.y - man.y) > 1.6) {
        const w = 0.5 * k1 * size
        ctx.strokeStyle = paint
        ctx.beginPath()
        ctx.ellipse(x1, y1, w, w * cam.sin, 0, 0, Math.PI * 2)
        ctx.stroke()
        ctx.globalAlpha = strong * 0.35
        ctx.fill()
      }
    }
    ctx.restore()
  }
}
