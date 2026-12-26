// The men as little pictures. Each has his own canvas: he's painted into it about eighteen times a
// second (at once when he starts something new) at the size he's wanted, and copied from it for every
// picture in between. His shadow is painted at the same time.

import type { Man } from '../bodies'
import { drawMan, type Eye } from '../rig/figure'
import { clamp } from '../rig/pose'
import { Raster } from '../rig/raster'
import { J } from '../rig/skeleton'

const EVERY = 1 / 18 // seconds between two paintings of a man...
const BUDGET = 5 // ...but those near the ball are painted afresh for every picture, for this many milliseconds of it at most
/** A cell, in metres of a man of life size, and where his feet are in it. */
const WIDE = 3.2
const TALLEST = 3.2
const FEET_X = 1.6
const FEET_Y = 2.44
const MOST = 86 // pixels a metre: past this he's scaled up
const SHADE_W = 5.2 // a shadow's cell (metres), his feet in the middle
const SHADE_H = 3.2

/** Where a point a metre up throws its shadow: one sun, or four floodlights. */
export const SUN: readonly (readonly [number, number])[] = [[0.72, -0.42]]
export const FLOODS: readonly (readonly [number, number])[] = [[0.62, 0.34], [-0.62, 0.34], [0.55, -0.42], [-0.55, -0.42]]

class Cell {
  readonly canvas = document.createElement('canvas')
  readonly ctx = this.canvas.getContext('2d')!
  readonly shade = document.createElement('canvas')
  readonly dark = this.shade.getContext('2d')!
  size = 0 // the canvases' size, in steps
  ppm = 0
  due = 0
  stamp = -1
  early = true // his act's moment hasn't come yet
  x0 = 0
  y0 = 0
  x1 = 0
  y1 = 0
  sw = 0
  sh = 0
  sppm = 1
}

/** The limbs whose shadows show, by joint, with how thick each is. */
const LIMBS: readonly (readonly [number, number, number])[] = [
  [J.pelvis, J.top, 0.3],
  [J.hipL, J.kneeL, 0.16],
  [J.hipR, J.kneeR, 0.16],
  [J.kneeL, J.ankleL, 0.11],
  [J.kneeR, J.ankleR, 0.11],
  [J.shoulderL, J.elbowL, 0.11],
  [J.shoulderR, J.elbowR, 0.11],
  [J.elbowL, J.handL, 0.09],
  [J.elbowR, J.handR, 0.09],
  [J.neck, J.head, 0.22],
]

export class Sprites {
  private readonly raster = new Raster(Math.ceil(WIDE * MOST), Math.ceil(TALLEST * MOST))
  private readonly cells: Cell[]
  private readonly eye: Eye = { yaw: 0, pitch: 0.4 }
  /** How many were painted for the last picture. */
  painted = 0
  private room = 9 // how many may be, short of those who can't wait
  private seen = 0
  private spent = 0 // milliseconds of painting for this picture
  lights = SUN

  constructor(count: number) {
    this.cells = Array.from({ length: count }, () => new Cell())
  }

  /** Start a picture. */
  begin() {
    // a share of those in the picture each time, so the work never comes all at once
    this.room = Math.ceil(this.seen * 0.31) + 1
    this.painted = 0
    this.seen = 0
    this.spent = 0
  }

  /** Have man ``i`` ready at ``ppm`` device pixels a metre of his own size, seen from ``pitch``.
   * ``close``: he's where everybody's looking, and his boot and the ball have to go together. */
  ready(man: Man, ppm: number, pitch: number, now: number, close = false) {
    const cell = this.cells[man.i]
    this.seen++
    const want = Math.min(MOST, ppm)
    const crossed = man.act !== null && cell.early && man.a >= 0
    const first = cell.ppm === 0
    if (!first && !crossed && cell.stamp === man.stamp && want < cell.ppm * 1.25 && !(close && this.spent < BUDGET)) {
      if (now < cell.due || (this.painted >= this.room && now < cell.due + 2 * EVERY)) return
    }
    if (!man.paint) return
    // apart from each other, so they don't all fall on one picture
    cell.due = first ? now + (EVERY * (man.i % 9)) / 9 : now + EVERY * (now - cell.due > EVERY ? 0.6 + 0.4 * ((man.i % 5) / 5) : 1)
    cell.stamp = man.stamp
    cell.early = man.act === null || man.a < 0
    const from = performance.now()
    this.paint(man, cell, want, pitch)
    this.spent += performance.now() - from
  }

  private paint(man: Man, cell: Cell, ppm: number, pitch: number) {
    const r = this.raster
    const size = Math.ceil((Math.max(WIDE, TALLEST) * ppm) / 24) * 24
    if (size !== cell.size) {
      cell.size = size
      cell.canvas.width = Math.min(size, r.w)
      cell.canvas.height = Math.min(size, r.h)
      cell.x1 = cell.x0
    } else if (cell.x1 > cell.x0) cell.ctx.clearRect(cell.x0, cell.y0, cell.x1 - cell.x0, cell.y1 - cell.y0)
    this.eye.yaw = man.face
    this.eye.pitch = pitch
    r.begin(ppm, FEET_X * ppm, FEET_Y * ppm)
    drawMan(r, man.bones, man.look, man.suit, this.eye, man.prop, clamp(66 / ppm, 1, 1.7))
    r.end(man.paint!, ppm < 34 ? 0.62 : 0.8)
    cell.x0 = r.x0
    cell.y0 = r.y0
    cell.x1 = r.x1
    cell.y1 = r.y1
    cell.ppm = ppm
    if (r.x1 > r.x0) cell.ctx.putImageData(r.image(), 0, 0, r.x0, r.y0, r.x1 - r.x0, r.y1 - r.y0)
    this.shadow(man, cell, ppm, pitch)
    this.painted++
  }

  private shadow(man: Man, cell: Cell, ppm: number, pitch: number) {
    const s = ppm * 0.5
    const w = Math.ceil((SHADE_W * s) / 16) * 16
    const flat = Math.sin(pitch)
    const h = Math.ceil((SHADE_H * s * flat) / 16) * 16
    const { dark, shade } = cell
    if (cell.sw !== w || cell.sh !== h) {
      cell.sw = shade.width = w
      cell.sh = shade.height = h
    } else dark.clearRect(0, 0, w, h)
    cell.sppm = s
    const { at } = man.bones
    const c = Math.cos(man.face)
    const n = Math.sin(man.face)
    dark.lineCap = 'round'
    const { lights } = this
    dark.strokeStyle = lights.length > 1 ? 'rgba(0,0,0,0.42)' : '#000'
    for (const [lx, ly] of lights) {
      for (let i = 0; i < LIMBS.length; i++) {
        // four faint ones: the trunk and legs are enough
        if (lights.length > 1 && i > 4) break
        const [a, b, thick] = LIMBS[i]
        const ha = at[a * 3 + 2]
        const hb = at[b * 3 + 2]
        const ax = c * at[a * 3] - n * at[a * 3 + 1] + ha * lx
        const ay = n * at[a * 3] + c * at[a * 3 + 1] + ha * ly
        const bx = c * at[b * 3] - n * at[b * 3 + 1] + hb * lx
        const by = n * at[b * 3] + c * at[b * 3 + 1] + hb * ly
        dark.lineWidth = thick * s
        dark.beginPath()
        dark.moveTo(w / 2 + ax * s, h / 2 + ay * flat * s)
        dark.lineTo(w / 2 + bx * s + 0.01, h / 2 + by * flat * s)
        dark.stroke()
      }
    }
  }

  /** Draw his shadow, his feet at (``x``, ``y``) in the picture. ``ppm``: device pixels a metre of his
   * size now; ``dpr``: device pixels to a pixel of the picture; ``up``: how far off the ground he is. */
  drawShadow(ctx: CanvasRenderingContext2D, man: Man, x: number, y: number, ppm: number, dpr: number, flat: number) {
    const cell = this.cells[man.i]
    if (!cell.ppm || !cell.sw) return
    const k = ppm / (cell.sppm * dpr)
    const lift = this.lights.length > 1 ? 0 : (man.up * ppm) / dpr
    const light = this.lights[0]
    ctx.drawImage(cell.shade, x - (cell.sw / 2) * k + lift * light[0], y - (cell.sh / 2) * k + lift * light[1] * flat, cell.sw * k, cell.sh * k)
  }

  /** Draw him, his feet at (``x``, ``y``). */
  draw(ctx: CanvasRenderingContext2D, man: Man, x: number, y: number, ppm: number, dpr: number) {
    const cell = this.cells[man.i]
    const w = cell.x1 - cell.x0
    const h = cell.y1 - cell.y0
    if (!cell.ppm || w <= 0) return
    let k = ppm / cell.ppm
    // pixel for pixel when it's as good as the right size: sharp, and it doesn't swim
    if (Math.abs(k - 1) < 0.035) k = 1
    const dx = Math.round(x * dpr - (FEET_X * cell.ppm - cell.x0) * k) / dpr
    const dy = Math.round(y * dpr - (FEET_Y * cell.ppm - cell.y0) * k) / dpr
    ctx.drawImage(cell.canvas, cell.x0, cell.y0, w, h, dx, dy, (w * k) / dpr, (h * k) / dpr)
  }

  /** Paint everyone afresh (the light has changed). */
  reset() {
    for (const c of this.cells) c.ppm = 0
  }
}
