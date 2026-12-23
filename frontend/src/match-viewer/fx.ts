// What the picture says and throws about: words over a moment (SAVED, YELLOW CARD, GOAL!), bits of turf
// off a hard kick or a slide, and confetti for a home goal. A fixed number of bits, so nothing is made
// while the match is drawn; a word is written once, when it's wanted.

import type { Pop } from './cues'
import { lightness, mix } from './rig/kit'
import { clamp, smooth } from './rig/pose'

const BITS = 90
const PAPER = 150
const FONT = "'Barlow Condensed', 'Arial Narrow', Arial, sans-serif"

interface Shown {
  pop: Pop
  canvas: HTMLCanvasElement
  w: number
  h: number
  age: number
}

/** Where a place on the pitch is in the picture: x, y and pixels a metre there. */
export type Place = (x: number, y: number, z: number, out: Float64Array) => void

export class Fx {
  // turf: x, y, z, vx, vy, vz, life, kind
  private readonly bits = new Float64Array(BITS * 8)
  private nextBit = 0
  // confetti, in the picture: x, y, vx, vy, turn, spin, life, colour
  private readonly paper = new Float64Array(PAPER * 8)
  private papers = 0
  private colours: string[] = []
  private shown: Shown[] = []
  private readonly spot = new Float64Array(3)
  private seed = 1

  private random(): number {
    this.seed = (this.seed * 16807) % 2147483647
    return this.seed / 2147483647
  }

  /** Throw up ``n`` bits of turf at (``x``, ``y``). */
  turf(x: number, y: number, n: number) {
    for (let i = 0; i < n; i++) {
      const b = this.nextBit * 8
      this.nextBit = (this.nextBit + 1) % BITS
      const a = this.random() * Math.PI * 2
      const v = 0.8 + 2.2 * this.random()
      const { bits } = this
      bits[b] = x + Math.cos(a) * 0.15
      bits[b + 1] = y + Math.sin(a) * 0.15
      bits[b + 2] = 0.05
      bits[b + 3] = Math.cos(a) * v
      bits[b + 4] = Math.sin(a) * v
      bits[b + 5] = 1.6 + 2.6 * this.random()
      bits[b + 6] = 0.55 + 0.35 * this.random()
      bits[b + 7] = i % 3
    }
  }

  /** Confetti over a picture ``w`` wide. */
  confetti(w: number, h: number, colours: string[]) {
    this.colours = colours
    this.papers = PAPER
    const { paper } = this
    for (let i = 0; i < PAPER; i++) {
      const b = i * 8
      paper[b] = this.random() * w
      paper[b + 1] = -10 - this.random() * h * 0.7
      paper[b + 2] = (this.random() - 0.5) * 40
      paper[b + 3] = 70 + 80 * this.random()
      paper[b + 4] = this.random() * 6
      paper[b + 5] = (this.random() - 0.5) * 9
      paper[b + 6] = 4.6
      paper[b + 7] = i % colours.length
    }
  }

  /** Show ``pop`` in ``colour``; ``name``: whose it is. ``w``: the picture's width. */
  say(pop: Pop, colour: string, name: string, w: number, h: number, dpr: number) {
    if (pop.size !== 'small') this.shown = this.shown.filter((s) => s.pop.size === 'small' && s.pop !== pop)
    else if (this.shown.filter((s) => s.pop.size === 'small').length > 2) this.shown.splice(this.shown.findIndex((s) => s.pop.size === 'small'), 1)
    this.shown.push({ pop, ...write(pop, colour, name, w, h, dpr), age: -pop.late })
  }

  /** Clear everything: the picture has gone somewhere else. */
  clear() {
    this.shown = []
    this.papers = 0
    this.bits.fill(0)
  }

  step(dt: number, h: number) {
    const { bits, paper } = this
    for (let b = 0; b < bits.length; b += 8) {
      if (bits[b + 6] <= 0) continue
      bits[b + 6] -= dt
      bits[b + 5] -= 12 * dt
      bits[b] += bits[b + 3] * dt
      bits[b + 1] += bits[b + 4] * dt
      bits[b + 2] = Math.max(0, bits[b + 2] + bits[b + 5] * dt)
      if (bits[b + 2] === 0) bits[b + 3] = bits[b + 4] = 0
    }
    if (this.papers) {
      let left = 0
      for (let b = 0; b < paper.length; b += 8) {
        if (paper[b + 6] <= 0) continue
        paper[b + 6] -= dt
        paper[b + 4] += paper[b + 5] * dt
        paper[b] += (paper[b + 2] + Math.sin(paper[b + 4] * 1.3 + b) * 34) * dt
        paper[b + 1] += paper[b + 3] * dt
        if (paper[b + 1] < h + 12) left++
        else paper[b + 6] = 0
      }
      if (!left) this.papers = 0
    }
    let keep = 0
    for (const s of this.shown) {
      s.age += dt
      if (s.age < length(s.pop)) this.shown[keep++] = s
    }
    this.shown.length = keep
  }

  /** The turf, among the men. */
  drawTurf(ctx: CanvasRenderingContext2D, place: Place) {
    const { bits, spot } = this
    for (let b = 0; b < bits.length; b += 8) {
      const life = bits[b + 6]
      if (life <= 0) continue
      place(bits[b], bits[b + 1], bits[b + 2], spot)
      ctx.globalAlpha = clamp(life * 4, 0, 1)
      ctx.fillStyle = bits[b + 7] === 0 ? '#6b4d2c' : bits[b + 7] === 1 ? '#2f6b30' : '#74b85c'
      const s = Math.max(1.2, 0.09 * spot[2])
      ctx.fillRect(spot[0] - s / 2, spot[1] - s / 2, s, s)
    }
    ctx.globalAlpha = 1
  }

  /** The words and the confetti, over everything. ``calm``: nothing moves about. */
  draw(ctx: CanvasRenderingContext2D, w: number, h: number, place: Place, calm: boolean) {
    const { paper, spot } = this
    if (this.papers && !calm) {
      for (let b = 0; b < paper.length; b += 8) {
        if (paper[b + 6] <= 0) continue
        ctx.globalAlpha = clamp(paper[b + 6], 0, 1)
        ctx.fillStyle = this.colours[paper[b + 7]]
        // turning over as it falls: its width comes and goes
        const wide = 7 * Math.abs(Math.cos(paper[b + 4])) + 1.4
        ctx.fillRect(paper[b] - wide / 2, paper[b + 1], wide, 4.5 + 3 * Math.abs(Math.sin(paper[b + 4])))
      }
      ctx.globalAlpha = 1
    }
    for (const s of this.shown) {
      if (s.age < 0) continue
      const total = length(s.pop)
      const out = clamp((total - s.age) / 0.25, 0, 1)
      ctx.globalAlpha = out * (calm ? smooth(s.age / 0.2) : clamp(s.age / 0.07, 0, 1))
      if (s.pop.size === 'small') {
        place(s.pop.x, s.pop.y, 0, spot)
        const k = calm ? 1 : spring(s.age / 0.24, 0.55)
        const x = clamp(spot[0], s.w / 2 + 6, w - s.w / 2 - 6)
        const y = clamp(spot[1] - 3.1 * spot[2] - s.h / 2 - (calm ? 0 : 9 * smooth(s.age / total)), s.h, h - s.h)
        ctx.drawImage(s.canvas, x - (s.w * k) / 2, y - (s.h * k) / 2, s.w * k, s.h * k)
      } else if (s.pop.size === 'big') {
        const slide = calm ? 0 : (1 - easeOut(s.age / 0.26)) * -0.6 * w + (1 - out) * (1 - out) * 0.25 * w
        ctx.drawImage(s.canvas, (w - s.w) / 2 + slide, h * 0.24 - s.h / 2, s.w, s.h)
      } else {
        const k = calm ? 1 : 2.1 - 1.1 * spring(s.age / 0.34, 0.2)
        // up out of the way: the scorer is in the middle of the picture
        ctx.drawImage(s.canvas, w / 2 - (s.w * k) / 2, Math.max(h * 0.2, s.h / 2 + 3) - (s.h * k) / 2, s.w * k, s.h * k)
      }
    }
    ctx.globalAlpha = 1
  }
}

function length(pop: Pop): number {
  return pop.size === 'small' ? 1.25 : pop.size === 'big' ? 2.1 : 1.9
}

const easeOut = (u: number) => 1 - (1 - clamp(u, 0, 1)) ** 3

/** From ``from`` to 1 with a little overshoot. */
function spring(u: number, from: number): number {
  if (u >= 1) return 1
  const c = clamp(u, 0, 1)
  return from + (1 - from) * (1 + 2.6 * (c - 1) ** 3 + 1.6 * (c - 1) ** 2)
}

/** The words on their plate. */
function write(pop: Pop, colour: string, name: string, width: number, height: number, dpr: number): { canvas: HTMLCanvasElement; w: number; h: number } {
  const phone = width < 560
  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d')!
  if (pop.size === 'goal') {
    // big letters, white with the side's colour round them
    const size = Math.min(phone ? 84 : 132, width * 0.23, height * 0.27) * (pop.text.length > 6 ? 0.72 : 1)
    const font = `italic 800 ${size}px ${FONT}`
    ctx.font = font
    const w = ctx.measureText(pop.text).width + size * 0.6
    const h = size * 1.25
    canvas.width = Math.ceil(w * dpr)
    canvas.height = Math.ceil(h * dpr)
    ctx.scale(dpr, dpr)
    ctx.font = font
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.lineJoin = 'round'
    ctx.lineWidth = size * 0.24
    ctx.strokeStyle = 'rgba(6,12,18,0.85)'
    ctx.strokeText(pop.text, w / 2, h * 0.52)
    ctx.lineWidth = size * 0.13
    ctx.strokeStyle = colour
    ctx.strokeText(pop.text, w / 2, h * 0.52)
    ctx.fillStyle = lightness(colour) > 0.82 ? '#10161f' : '#ffffff'
    ctx.fillText(pop.text, w / 2, h * 0.52)
    return { canvas, w, h }
  }
  const size = pop.size === 'big' ? (phone ? 27 : 36) : phone ? 17 : 19
  const font = `italic 800 ${size}px ${FONT}`
  const small = `600 ${Math.round(size * 0.72)}px ${FONT}`
  ctx.font = font
  const words = ctx.measureText(pop.text).width
  ctx.font = small
  const label = pop.who >= 0 && name ? name : ''
  const second = label ? ctx.measureText(label).width + size * 0.9 : 0
  const pad = size * 0.62
  const card = pop.card ? size * 0.9 : 0
  const lean = size * 0.34
  const h = size * 1.5
  const w = words + pad * 2 + card + second + lean * 2 + 4
  canvas.width = Math.ceil(w * dpr)
  canvas.height = Math.ceil((h + 4) * dpr)
  ctx.scale(dpr, dpr)
  ctx.translate(2, 2)
  const plate = (x0: number, x1: number, fill: string) => {
    ctx.fillStyle = fill
    ctx.beginPath()
    ctx.moveTo(x0 + lean, 0)
    ctx.lineTo(x1 + lean, 0)
    ctx.lineTo(x1 - lean, h)
    ctx.lineTo(x0 - lean, h)
    ctx.closePath()
    ctx.fill()
  }
  const x0 = lean
  const x1 = x0 + words + pad * 2 + card
  if (second) plate(x0 + 4, x1 + second, 'rgba(8,14,22,0.88)')
  plate(x0, x1, colour)
  ctx.strokeStyle = 'rgba(6,12,18,0.6)'
  ctx.lineWidth = 1.2
  ctx.stroke()
  ctx.fillStyle = 'rgba(255,255,255,0.18)'
  ctx.fillRect(x0 + lean, 0, x1 - x0, Math.max(1.5, h * 0.07))
  if (pop.card) {
    ctx.save()
    ctx.translate(x0 + pad * 0.9 + card * 0.3, h / 2)
    ctx.rotate(0.16)
    ctx.fillStyle = pop.card === 'red' ? '#e0262c' : '#f7d417'
    ctx.strokeStyle = 'rgba(6,12,18,0.75)'
    ctx.beginPath()
    ctx.roundRect(-size * 0.26, -size * 0.38, size * 0.52, size * 0.76, 2)
    ctx.fill()
    ctx.stroke()
    ctx.restore()
  }
  const light = lightness(colour) > 0.62
  ctx.font = font
  ctx.textBaseline = 'middle'
  ctx.fillStyle = light ? mix(colour, '#0a0f16', 0.88) : '#ffffff'
  ctx.fillText(pop.text, x0 + pad + card, h * 0.54)
  if (label) {
    ctx.font = small
    ctx.fillStyle = '#ffffff'
    ctx.fillText(label, x1 + size * 0.32, h * 0.54)
  }
  return { canvas, w, h: h + 4 }
}
