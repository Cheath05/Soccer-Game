// The ball's own little picture: panels that roll the way it's going, painted afresh each time (it's
// tiny) and copied into the match.

import type { Ball } from './bodies'
import { PANELLED } from './rig/figure'
import { M, tones, TONES, type Paint, rgb } from './rig/kit'
import { Raster } from './rig/raster'

const CELL = 44

const PAINT: Paint = (() => {
  const n = (Math.max(M.white, M.black) + 1) * TONES
  const p: Paint = { r: new Uint8Array(n), g: new Uint8Array(n), b: new Uint8Array(n) }
  for (const [mat, colour] of [[M.white, '#fbfbf8'], [M.black, '#23262e']] as const) {
    const c = tones(colour, 0.2).map(rgb)
    for (let i = 0; i < TONES; i++) {
      const f = (i / (TONES - 1)) * 3
      const a = Math.min(2, Math.floor(f))
      p.r[mat * TONES + i] = c[a][0] + (c[a + 1][0] - c[a][0]) * (f - a)
      p.g[mat * TONES + i] = c[a][1] + (c[a + 1][1] - c[a][1]) * (f - a)
      p.b[mat * TONES + i] = c[a][2] + (c[a + 1][2] - c[a][2]) * (f - a)
    }
  }
  return p
})()

export class BallPicture {
  private readonly canvas = document.createElement('canvas')
  private readonly ctx = this.canvas.getContext('2d')!
  private readonly raster = new Raster(CELL, CELL, 3)
  private readonly axes = new Float64Array(9)

  constructor() {
    this.canvas.width = this.canvas.height = CELL
  }

  /** Draw it at (``x``, ``y``) with radius ``r`` (pixels of the picture), seen from a camera looking
   * down at an angle (``sin``, ``cos``). */
  draw(ctx: CanvasRenderingContext2D, ball: Ball, x: number, y: number, r: number, dpr: number, sin: number, cos: number) {
    const c = Math.cos(ball.roll)
    const s = Math.sin(ball.roll)
    const dx = Math.cos(ball.way)
    const dy = Math.sin(ball.way)
    this.axis(0, dx * c, dy * c, -s, sin, cos)
    this.axis(3, -dy, dx, 0, sin, cos)
    this.axis(6, dx * s, dy * s, c, sin, cos)
    const px = Math.min(r * dpr, CELL / 2 - 2)
    const { raster } = this
    raster.begin(px, CELL / 2, CELL / 2)
    raster.ellipsoid(0, 0, 0, this.axes, 1, 1, 1, M.white, 1, PANELLED)
    raster.end(PAINT, 0.9)
    this.ctx.putImageData(raster.image(), 0, 0)
    const w = (CELL * r) / px
    ctx.drawImage(this.canvas, x - w / 2, y - w / 2, w, w)
  }

  /** One of its axes, from the pitch to the painter's right, down and toward us. */
  private axis(i: number, x: number, y: number, z: number, sin: number, cos: number) {
    const { axes } = this
    axes[i] = x
    axes[i + 1] = y * sin - z * cos
    axes[i + 2] = y * cos + z * sin
  }
}
