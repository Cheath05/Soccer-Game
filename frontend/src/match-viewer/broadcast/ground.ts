// The pitch as the camera sees it: mown stripes, wear in the goalmouths, and every line to the laws'
// sizes. Drawn afresh for each picture (a few dozen shapes), with one small texture for the wear.

import { PITCH_LENGTH, PITCH_WIDTH } from '../pitch'
import { chance } from '../rig/look'
import type { Camera } from './camera'

/** The grass goes on past the lines this far (metres). */
export const GRASS_X = 11
export const GRASS_Y = 5.4
const LINE = 0.12
const BANDS = 18 // mown stripes from one goal line to the other

const TEX = 5 // the wear texture's pixels a metre
const TW = Math.round((PITCH_LENGTH + 2 * GRASS_X) * TEX)
const TH = Math.round((PITCH_WIDTH + 2 * GRASS_Y) * TEX)

export interface Light {
  grass: [string, string] // the two mown shades
  beyond: string // the grass or track past the lines
  line: string
  sky: [string, string]
  night: boolean
}

export const DAY: Light = { grass: ['#4c9a4a', '#438c42'], beyond: '#3f843f', line: 'rgba(250,253,248,0.92)', sky: ['#8fbfe0', '#d5e6ee'], night: false }
export const NIGHT: Light = { grass: ['#46994c', '#3b8842'], beyond: '#2f7038', line: 'rgba(250,255,250,0.95)', sky: ['#0b1220', '#1b2a44'], night: true }

/** Patches of paler and darker grass, blades, and the mud where keepers and strikers stand. */
function wear(seed: number): HTMLCanvasElement {
  const canvas = document.createElement('canvas')
  canvas.width = TW
  canvas.height = TH
  const ctx = canvas.getContext('2d')!
  const img = ctx.createImageData(TW, TH)
  const d = img.data
  // smooth noise at three sizes
  const noise = (x: number, y: number, size: number, salt: number) => {
    const gx = x / size
    const gy = y / size
    const ix = Math.floor(gx)
    const iy = Math.floor(gy)
    const fx = gx - ix
    const fy = gy - iy
    const u = fx * fx * (3 - 2 * fx)
    const v = fy * fy * (3 - 2 * fy)
    const at = (a: number, b: number) => chance(a * 733 + b * 1931 + seed, salt)
    return (at(ix, iy) * (1 - u) + at(ix + 1, iy) * u) * (1 - v) + (at(ix, iy + 1) * (1 - u) + at(ix + 1, iy + 1) * u) * v
  }
  for (let y = 0; y < TH; y++) {
    for (let x = 0; x < TW; x++) {
      const px = x / TEX - GRASS_X
      const py = y / TEX - GRASS_Y
      const patch = noise(x, y, 46, 1) * 0.55 + noise(x, y, 15, 2) * 0.3 + noise(x, y, 5, 3) * 0.15
      const blade = chance(x * 7919 + y * 104729 + seed, 4)
      // worn: the goalmouths, the penalty spots, the middle, and along the linesmen's run
      const end = Math.min(px, PITCH_LENGTH - px)
      const mid = py - PITCH_WIDTH / 2
      let mud = Math.exp(-((end - 1.6) * (end - 1.6)) / 9 - (mid * mid) / 13) * 0.95
      mud += Math.exp(-((end - 11) * (end - 11)) / 3 - (mid * mid) / 3) * 0.55
      mud += Math.exp(-((px - PITCH_LENGTH / 2) * (px - PITCH_LENGTH / 2)) / 8 - (mid * mid) / 8) * 0.4
      mud += Math.exp(-((py + 1.2) * (py + 1.2)) / 0.5) * 0.28 + Math.exp(-((py - PITCH_WIDTH - 1.2) * (py - PITCH_WIDTH - 1.2)) / 0.5) * 0.28
      mud *= 0.35 + 0.95 * noise(x, y, 9, 5)
      const i = (y * TW + x) * 4
      const shade = (patch - 0.5) * 0.36 + (blade - 0.5) * 0.17
      if (mud > 0.16) {
        const m = Math.min(1, (mud - 0.16) * 1.5)
        d[i] = 128
        d[i + 1] = 108
        d[i + 2] = 66
        d[i + 3] = 255 * Math.min(0.5, m * (0.4 + 0.4 * blade))
      } else {
        const v = shade > 0 ? 255 : 0
        d[i] = v
        d[i + 1] = v
        d[i + 2] = shade > 0 ? 120 : 0
        d[i + 3] = 255 * Math.min(0.2, Math.abs(shade) * 0.8)
      }
    }
  }
  ctx.putImageData(img, 0, 0)
  return canvas
}

export class Ground {
  private readonly tex: HTMLCanvasElement

  constructor(seed: number) {
    this.tex = wear(seed)
  }

  /** The wear seen from straight above, drawn into a picture in metres. */
  overhead(ctx: CanvasRenderingContext2D) {
    ctx.drawImage(this.tex, -GRASS_X, -GRASS_Y, TW / TEX, TH / TEX)
  }

  draw(ctx: CanvasRenderingContext2D, cam: Camera, light: Light, dpr: number) {
    // everything past the lines, to the edges of the picture
    const y0 = -GRASS_Y
    const y1 = PITCH_WIDTH + GRASS_Y
    const top = cam.sy(y0, 0, cam.k(y0))
    ctx.fillStyle = light.beyond
    ctx.fillRect(0, top, cam.w, Math.max(0, cam.h - top))
    // the mown stripes
    const wide = PITCH_LENGTH / BANDS
    for (let i = -2; i < BANDS + 2; i++) {
      const a = Math.max(-GRASS_X, i * wide)
      const b = Math.min(PITCH_LENGTH + GRASS_X, (i + 1) * wide)
      if (b <= a) continue
      ctx.fillStyle = light.grass[i & 1]
      this.quad(ctx, cam, a, y0, b, y1, 0.4)
    }
    // the wear, a strip of the texture at a time: along the pitch it's only ever stretched
    const strips = 30
    let edge = Math.round(cam.sy(y0, 0, cam.k(y0)) * dpr) / dpr
    for (let i = 0; i < strips; i++) {
      const v0 = (TH * i) / strips
      const v1 = (TH * (i + 1)) / strips
      const ya = v0 / TEX - GRASS_Y
      const yb = v1 / TEX - GRASS_Y
      const k = cam.k((ya + yb) / 2)
      // on whole pixels, each starting where the last one ended: no seams
      const sa = edge
      const sb = (edge = Math.round(cam.sy(yb, 0, cam.k(yb)) * dpr) / dpr)
      if (sb < 0 || sa > cam.h || sb <= sa) continue
      // only the part of it in the picture
      const left = Math.max(0, (cam.x - cam.cx / k + GRASS_X) * TEX)
      const right = Math.min(TW, (cam.x + (cam.w - cam.cx) / k + GRASS_X) * TEX)
      if (right - left < 1) continue
      ctx.drawImage(this.tex, left, v0, right - left, v1 - v0, cam.sx(left / TEX - GRASS_X, k), sa, ((right - left) / TEX) * k, sb - sa)
    }
    this.lines(ctx, cam, light)
  }

  /** A patch of grass between two places. ``over``: a little wider, so no gap shows between two. */
  private quad(ctx: CanvasRenderingContext2D, cam: Camera, xa: number, ya: number, xb: number, yb: number, over = 0) {
    const ka = cam.k(ya)
    const kb = cam.k(yb)
    const sa = cam.sy(ya, 0, ka)
    const sb = cam.sy(yb, 0, kb)
    ctx.beginPath()
    ctx.moveTo(cam.sx(xa, ka), sa)
    ctx.lineTo(cam.sx(xb, ka) + over, sa)
    ctx.lineTo(cam.sx(xb, kb) + over, sb)
    ctx.lineTo(cam.sx(xa, kb), sb)
    ctx.closePath()
    ctx.fill()
  }

  private lines(ctx: CanvasRenderingContext2D, cam: Camera, light: Light) {
    ctx.fillStyle = light.line
    const L = PITCH_LENGTH
    const W = PITCH_WIDTH
    const h = LINE / 2
    // never thinner than a line you can see
    const t = Math.max(h, 0.55 / cam.k(W / 2))
    const u = Math.max(h, 0.5 / (cam.k(W / 2) * cam.sin))
    const along = (x0: number, x1: number, y: number) => this.quad(ctx, cam, x0 - t, y - u, x1 + t, y + u)
    const over = (x: number, y0: number, y1: number) => this.quad(ctx, cam, x - t, y0 - u, x + t, y1 + u)
    along(0, L, 0)
    along(0, L, W)
    over(0, 0, W)
    over(L, 0, W)
    over(L / 2, 0, W)
    this.ring(ctx, cam, L / 2, W / 2, 9.15, 0, Math.PI * 2, t, u)
    this.spot(ctx, cam, L / 2, W / 2)
    for (let end = 0; end < 2; end++) {
      const x = end ? L : 0
      const d = end ? -1 : 1
      for (let box = 0; box < 2; box++) {
        const deep = box ? 5.5 : 16.5
        const half = box ? 9.16 : 20.16
        const xa = Math.min(x, x + d * deep)
        const xb = Math.max(x, x + d * deep)
        along(xa, xb, W / 2 - half)
        along(xa, xb, W / 2 + half)
        over(x + d * deep, W / 2 - half, W / 2 + half)
      }
      this.spot(ctx, cam, x + d * 11, W / 2)
      // the D: the part of its circle outside the area
      const a = Math.acos(5.5 / 9.15)
      this.ring(ctx, cam, x + d * 11, W / 2, 9.15, end ? Math.PI - a : -a, end ? Math.PI + a : a, t, u)
      for (let side = 0; side < 2; side++) {
        const y = side ? W : 0
        const from = end ? (side ? Math.PI : Math.PI / 2) : side ? -Math.PI / 2 : 0
        this.ring(ctx, cam, x, y, 1, from, from + Math.PI / 2, t, u)
      }
    }
  }

  private spot(ctx: CanvasRenderingContext2D, cam: Camera, x: number, y: number) {
    const k = cam.k(y)
    ctx.beginPath()
    ctx.ellipse(cam.sx(x, k), cam.sy(y, 0, k), Math.max(1, 0.15 * k), Math.max(0.6, 0.15 * k * cam.sin), 0, 0, Math.PI * 2)
    ctx.fill()
  }

  private ring(ctx: CanvasRenderingContext2D, cam: Camera, x: number, y: number, r: number, from: number, to: number, t: number, u: number) {
    const n = Math.max(6, Math.ceil(((to - from) * r) / 0.9))
    ctx.beginPath()
    for (let pass = 0; pass < 2; pass++) {
      for (let i = 0; i <= n; i++) {
        const a = from + ((to - from) * (pass ? n - i : i)) / n
        const o = pass ? -1 : 1
        const px = x + Math.cos(a) * (r + o * t)
        const py = y + Math.sin(a) * (r + o * u)
        const k = cam.k(py)
        if (i === 0 && pass === 0) ctx.moveTo(cam.sx(px, k), cam.sy(py, 0, k))
        else ctx.lineTo(cam.sx(px, k), cam.sy(py, 0, k))
      }
    }
    ctx.closePath()
    ctx.fill()
  }
}
