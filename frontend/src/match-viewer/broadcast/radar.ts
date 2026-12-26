// The radar: the whole pitch, small, in the bottom corner away from the play. With the camera close,
// it's how a manager still sees the shape of both sides.

import type { Cast } from '../bodies'
import { PLAYERS } from '../bodies'
import { PITCH_LENGTH, PITCH_WIDTH } from '../pitch'
import type { Camera } from './camera'

const HOME = PLAYERS / 2
const INK = 'rgba(6,12,10,0.85)'
const spot = new Float64Array(2)

export class Radar {
  private readonly base = document.createElement('canvas')
  private key = ''
  private w = 0
  private h = 0
  private right = false // the corner it's in
  private seen = 0 // how far in it is (0-1)
  private near = true // the camera's close enough to need it
  private under = 0 // seconds the ball has been under it

  /** Get it ready for a picture ``width`` across (CSS pixels). */
  private fit(width: number, dpr: number) {
    const w = Math.round(Math.min(184, Math.max(98, width * 0.16)))
    const h = Math.round((w * PITCH_WIDTH) / PITCH_LENGTH)
    const key = `${w}|${dpr}`
    if (key !== this.key) {
      this.key = key
      this.w = w
      this.h = h
      this.paint(dpr)
    }
  }

  private paint(dpr: number) {
    const { base, w, h } = this
    const pad = 5
    base.width = Math.ceil((w + pad * 2) * dpr)
    base.height = Math.ceil((h + pad * 2) * dpr)
    const ctx = base.getContext('2d')!
    ctx.scale(dpr, dpr)
    ctx.fillStyle = 'rgba(9,20,16,0.62)'
    ctx.beginPath()
    ctx.roundRect(0, 0, w + pad * 2, h + pad * 2, 7)
    ctx.fill()
    ctx.translate(pad, pad)
    ctx.fillStyle = 'rgba(62,140,74,0.5)'
    ctx.fillRect(0, 0, w, h)
    const s = w / PITCH_LENGTH
    ctx.strokeStyle = 'rgba(255,255,255,0.5)'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.rect(0.5, 0.5, w - 1, h - 1)
    ctx.moveTo(w / 2, 0)
    ctx.lineTo(w / 2, h)
    ctx.moveTo(w / 2 + 9.15 * s, h / 2)
    ctx.arc(w / 2, h / 2, 9.15 * s, 0, Math.PI * 2)
    ctx.rect(0.5, h / 2 - 20.16 * s, 16.5 * s, 40.32 * s)
    ctx.rect(w - 16.5 * s - 0.5, h / 2 - 20.16 * s, 16.5 * s, 40.32 * s)
    ctx.stroke()
  }

  /** ``wanted``: there's a reason to show it. It goes when the camera has the whole pitch in view, and
   * changes corners when play has come under it and stays there. */
  step(dt: number, cam: Camera, wanted: boolean, ball: { x: number; y: number }) {
    const k = cam.k(ball.y)
    const sx = cam.sx(ball.x, k)
    const under = cam.sy(ball.y, 0, k) > cam.h - this.h - 74 && (this.right ? sx > cam.w - this.w - 60 : sx < this.w + 60)
    this.under = under ? Math.min(0.9, this.under + dt) : Math.max(0, this.under - dt * 0.7)
    const move = this.under > 0.45
    if (move && this.seen <= 0.02) {
      this.right = !this.right
      this.under = 0
    }
    // all of it or none: half faded, it would look like a fault
    this.near = cam.out < (this.near ? 0.9 : 0.78)
    const want = wanted && !move && this.near ? 1 : 0
    this.seen += Math.max(-dt * 5, Math.min(dt * 4, want - this.seen))
  }

  /** ``mine``: the colour of the man who's selected, if he's somebody's to play. */
  draw(ctx: CanvasRenderingContext2D, cam: Camera, cast: Cast, selected: number | null, dpr: number, mine: string | null = null) {
    if (this.seen <= 0) return
    this.fit(cam.w, dpr)
    const x = this.right ? cam.w - this.w - 14 : 14
    const y = cam.h - this.h - 14
    const s = this.w / PITCH_LENGTH
    ctx.globalAlpha = this.seen * 0.92
    ctx.drawImage(this.base, x - 5, y - 5, this.w + 10, this.h + 10)
    // what the camera sees
    ctx.save()
    ctx.beginPath()
    ctx.rect(x, y, this.w, this.h)
    ctx.clip()
    ctx.strokeStyle = 'rgba(255,255,255,0.75)'
    ctx.lineWidth = 1
    ctx.beginPath()
    for (let i = 0; i < 4; i++) {
      cam.ground(i === 0 || i === 3 ? 0 : cam.w, i < 2 ? Math.max(0, cam.sy(-6, 0, cam.k(-6))) : cam.h, spot)
      ctx.lineTo(x + spot[0] * s, y + spot[1] * s)
    }
    ctx.closePath()
    ctx.stroke()
    ctx.restore()
    const r = Math.max(2, this.w / 74)
    for (let i = 0; i < PLAYERS; i++) {
      const man = cast.men[i]
      if (!man.on) continue
      // the visitors' have a white rim, for anyone who can't tell the two colours apart
      ctx.lineWidth = i < HOME ? 0.8 : 1.2
      ctx.strokeStyle = i < HOME ? INK : '#ffffff'
      ctx.fillStyle = (i === selected && mine) || cast.dots[i]
      ctx.beginPath()
      ctx.arc(x + man.x * s, y + man.y * s, i === selected ? r * 1.6 : r, 0, Math.PI * 2)
      ctx.fill()
      ctx.stroke()
    }
    const { ball } = cast
    if (!ball.on) {
      ctx.globalAlpha = 1
      return
    }
    ctx.lineWidth = 0.8
    ctx.strokeStyle = INK
    ctx.fillStyle = '#ffffff'
    ctx.beginPath()
    ctx.arc(x + ball.x * s, y + ball.y * s, r * 0.8, 0, Math.PI * 2)
    ctx.fill()
    ctx.stroke()
    ctx.globalAlpha = 1
  }
}
