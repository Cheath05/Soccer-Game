// The radar: the whole pitch, small, in a corner of the picture. With the camera close, it's how a
// manager still sees the shape of both sides.

import type { Cast } from '../bodies'
import { PLAYERS } from '../bodies'
import { PITCH_LENGTH, PITCH_WIDTH } from '../pitch'
import type { Camera } from './camera'

const spot = new Float64Array(2)

export class Radar {
  private readonly base = document.createElement('canvas')
  private key = ''
  private w = 0
  private h = 0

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

  draw(ctx: CanvasRenderingContext2D, cam: Camera, cast: Cast, selected: number | null, dpr: number) {
    // the camera shows the whole pitch when it's wide: no need for it then
    const show = Math.min(1, (0.72 - cam.out) * 5)
    if (show <= 0) return
    this.fit(cam.w, dpr)
    // along the bottom: in the middle, or in the corner of a narrow picture
    const x = cam.w < 560 ? 12 : Math.round((cam.w - this.w) / 2)
    const y = cam.h - this.h - 12
    const s = this.w / PITCH_LENGTH
    ctx.globalAlpha = show * 0.92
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
    ctx.lineWidth = 0.8
    ctx.strokeStyle = 'rgba(6,12,10,0.85)'
    for (let i = 0; i < PLAYERS; i++) {
      const man = cast.men[i]
      if (!man.on) continue
      ctx.fillStyle = cast.dots[i]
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
    ctx.fillStyle = '#ffffff'
    ctx.beginPath()
    ctx.arc(x + ball.x * s, y + ball.y * s, r * 0.8, 0, Math.PI * 2)
    ctx.fill()
    ctx.stroke()
    ctx.globalAlpha = 1
  }
}
