// The people in the stands. They're painted once: a stretch of a row seen from the front, twelve
// metres long with a gangway at its end, and a slice of a whole bank seen from the side, two people
// deep, each in several versions and several moods. The stands are built from those, so a full ground
// costs very little to draw and still moves.

import { mix } from '../rig/kit'
import { chance } from '../rig/look'

export const STRETCH = 12 // metres
const PPM = 26 // the pictures' pixels a metre: from the front, and from the side
const SIDE_PPM = 20
export const ROW_HIGH = 1.5 // metres of picture a stretch needs, arms and all
export const VERSIONS = 8 // different people
export const SLICES = 4
/** What they're up to: two of sitting, two of jumping with their arms up, two with scarves. */
export const SIT = 0
export const JUMP = 2
export const SCARF = 4
const MOODS = 6
const SEAT = 0.6 // metres from one to the next
const AISLE = 1.1
export const SLICE = 2 * SEAT // how much of a bank a slice covers

/** A bank's steps (metres): how deep, how high. */
export const TREAD = 0.82
export const RISER = 0.46

const COATS = ['#23262d', '#2f343d', '#3b4252', '#4a3b35', '#5a5f66', '#1d2a3f', '#6b5b4a', '#7d828a', '#33413a', '#8b2f2f', '#c9ccd1', '#2b2b2b']
const SKIN = ['#f0c6a4', '#e2b08a', '#c9956b', '#a06d47', '#6f4a30']
const HAIR = ['#1c1512', '#3a271a', '#6b4a2b', '#a57f49', '#8d8b87', '#c4c2be', '#5b2d18']

type Tint = (colour: string) => string

/** Someone in the crowd: what he has on. */
interface Fan {
  coat: string
  skin: string
  hair: string
  hat: boolean
  scarf: string | null // round his neck
  big: number
}

function fan(id: number, main: string, other: string, keen: number, tint: Tint): Fan {
  const keenOne = chance(id, 2) < keen
  const coat = keenOne ? (chance(id, 3) < 0.72 ? main : other) : COATS[Math.floor(chance(id, 4) * COATS.length)]
  const hat = chance(id, 6) < 0.2
  return {
    coat: tint(coat),
    skin: tint(SKIN[Math.floor(Math.pow(chance(id, 5), 1.6) * SKIN.length)]),
    hair: tint(hat ? (chance(id, 7) < 0.5 ? main : COATS[Math.floor(chance(id, 8) * COATS.length)]) : HAIR[Math.floor(chance(id, 9) * HAIR.length)]),
    hat,
    scarf: chance(id, 23) < 0.36 ? tint(coat === main ? other : main) : null,
    big: 0.9 + 0.2 * chance(id, 16),
  }
}

/** One of a pair of pictures: how high he's jumping, and which way he leans. */
function stir(id: number, mood: number): { lean: number; lift: number } {
  const second = (mood & 1) === 1
  const lift = mood >= JUMP ? (second ? 0.16 : 0.02) + 0.12 * chance(id, 13) : (chance(id, second ? 15 : 14) - 0.5) * 0.04
  return { lean: (chance(id, second ? 11 : 10) - 0.5) * 0.09, lift }
}

/** Seen from the front, his seat at (``x``, ``y``); ``u`` pixels to a metre of him. */
function front(ctx: CanvasRenderingContext2D, f: Fan, id: number, mood: number, x: number, y: number, u: number, main: string, other: string, tint: Tint) {
  // arms first, behind the head
  if (mood >= SCARF || (mood >= JUMP && chance(id, 17) < 0.82)) {
    const second = (mood & 1) === 1
    const wide = mood >= SCARF ? 0.27 : 0.17 + 0.16 * chance(id, second ? 19 : 18)
    const high = mood >= SCARF ? 1.12 : 1.02 + 0.2 * chance(id, second ? 21 : 20)
    ctx.strokeStyle = f.coat
    ctx.lineWidth = 0.12 * u
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.moveTo(x - 0.2 * u, y - 0.56 * u)
    ctx.lineTo(x - wide * u, y - high * u)
    ctx.moveTo(x + 0.2 * u, y - 0.56 * u)
    ctx.lineTo(x + wide * u, y - high * u)
    ctx.stroke()
    if (mood >= SCARF && chance(id, 22) < 0.7) {
      // a scarf stretched between the hands, in quarters
      for (let q = 0; q < 4; q++) {
        ctx.fillStyle = tint(q & 1 ? other : main)
        ctx.fillRect(x + (q * 0.15 - 0.3) * u, y - (high + 0.09) * u, 0.155 * u, 0.14 * u)
      }
    }
  }
  // shoulders and chest
  ctx.fillStyle = f.coat
  ctx.beginPath()
  ctx.roundRect(x - 0.25 * u, y - 0.62 * u, 0.5 * u, 0.68 * u, 0.15 * u)
  ctx.fill()
  ctx.fillStyle = 'rgba(0,0,0,0.2)'
  ctx.fillRect(x + 0.1 * u, y - 0.54 * u, 0.15 * u, 0.58 * u)
  if (f.scarf && mood < JUMP) {
    ctx.fillStyle = f.scarf
    ctx.fillRect(x - 0.14 * u, y - 0.65 * u, 0.28 * u, 0.1 * u)
  }
  // the head
  const hy = y - 0.79 * u
  ctx.fillStyle = f.skin
  ctx.beginPath()
  ctx.ellipse(x, hy, 0.12 * u, 0.145 * u, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = f.hair
  ctx.beginPath()
  ctx.ellipse(x, hy - 0.035 * u, 0.13 * u, (f.hat ? 0.15 : 0.125) * u, 0, Math.PI * 1.02, Math.PI * 1.98)
  ctx.fill()
}

/** Seen from the side, facing left. */
function profile(ctx: CanvasRenderingContext2D, f: Fan, id: number, mood: number, x: number, y: number, u: number) {
  // the thighs, and the chest leaning over them
  ctx.fillStyle = f.coat
  if (mood < JUMP) {
    ctx.fillStyle = '#20242c'
    ctx.fillRect(x - 0.42 * u, y - 0.14 * u, 0.42 * u, 0.16 * u)
    ctx.fillStyle = f.coat
  }
  ctx.beginPath()
  ctx.roundRect(x - 0.17 * u, y - 0.62 * u, 0.33 * u, 0.68 * u, 0.13 * u)
  ctx.fill()
  if (mood >= JUMP && chance(id, 17) < 0.85) {
    const second = (mood & 1) === 1
    const high = 0.98 + 0.24 * chance(id, second ? 21 : 20)
    const ahead = 0.12 + 0.2 * chance(id, second ? 19 : 18)
    ctx.strokeStyle = f.coat
    ctx.lineWidth = 0.12 * u
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.moveTo(x - 0.02 * u, y - 0.54 * u)
    ctx.lineTo(x - ahead * u, y - high * u)
    ctx.stroke()
  } else if (f.scarf) {
    ctx.fillStyle = f.scarf
    ctx.fillRect(x - 0.14 * u, y - 0.65 * u, 0.26 * u, 0.1 * u)
  }
  const hx = x - 0.05 * u
  const hy = y - 0.79 * u
  ctx.fillStyle = f.skin
  ctx.beginPath()
  ctx.ellipse(hx, hy, 0.125 * u, 0.145 * u, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = f.hair
  ctx.beginPath()
  ctx.ellipse(hx + 0.035 * u, hy - 0.02 * u, 0.115 * u, (f.hat ? 0.155 : 0.135) * u, 0, -Math.PI * 0.86, Math.PI * 0.5)
  ctx.fill()
}

export class Crowd {
  private readonly rows = document.createElement('canvas')
  private readonly banks = new Map<number, HTMLCanvasElement>()
  private readonly high = Math.ceil(ROW_HIGH * PPM)
  private readonly main: string
  private readonly other: string
  private readonly full: number
  private readonly keen: number
  private readonly seed: number
  private readonly night: boolean
  private readonly seat: string

  /** Supporters in ``main`` and ``other``; ``full`` (0-1): how many of the seats are taken;
   * ``keen`` (0-1): how many wear their colours; ``seat``: what they sit on. */
  constructor(main: string, other: string, seat: string, full: number, keen: number, seed: number, night: boolean) {
    this.main = main
    this.other = other
    this.seat = seat
    this.full = full
    this.keen = keen
    this.seed = seed
    this.night = night
    this.rows.width = STRETCH * PPM
    this.rows.height = this.high * VERSIONS * MOODS
    const ctx = this.rows.getContext('2d')!
    const seats = Math.floor((STRETCH - AISLE) / SEAT)
    for (let v = 0; v < VERSIONS; v++) {
      for (let i = 0; i < seats; i++) {
        const id = seed + v * 977 + i * 31
        if (chance(id, 1) > full) continue
        const f = fan(id, main, other, keen, this.tint)
        for (let mood = 0; mood < MOODS; mood++) {
          const { lean, lift } = stir(id, mood)
          const x = (AISLE / 2 + SEAT * (i + 0.5) + (chance(id, 12) - 0.5) * 0.1 + lean) * PPM
          front(ctx, f, id, mood, x, (v * MOODS + mood + 1) * this.high - lift * PPM, f.big * PPM, main, other, this.tint)
        }
      }
    }
  }

  private readonly tint = (c: string) => (this.night ? mix(c, '#0c1424', 0.3) : c)

  /** Draw part of a stretch: version ``v`` in ``mood``, from ``a`` to ``b`` metres along it, into the
   * box (``x``, ``y``, ``w``, ``h``). */
  row(ctx: CanvasRenderingContext2D, v: number, mood: number, a: number, b: number, x: number, y: number, w: number, h: number) {
    ctx.drawImage(this.rows, a * PPM, (v * MOODS + mood) * this.high, (b - a) * PPM, this.high, x, y, w, h)
  }

  /** The slices of a bank of ``rows`` rows, rising to the right. */
  private bank(rows: number): HTMLCanvasElement {
    let canvas = this.banks.get(rows)
    if (canvas) return canvas
    canvas = document.createElement('canvas')
    const w = Math.ceil(rows * TREAD * SIDE_PPM)
    const h = Math.ceil(sliceHigh(rows) * SIDE_PPM)
    canvas.width = w * (SLICES + 1)
    canvas.height = h * 4
    const ctx = canvas.getContext('2d')!
    const u = SIDE_PPM
    const step = mix(this.seat, '#000000', 0.12)
    const nose = mix(this.seat, '#ffffff', this.night ? 0.12 : 0.22)
    for (let v = 0; v <= SLICES; v++) {
      const aisle = v === SLICES
      for (let mood = 0; mood < 4; mood++) {
        ctx.save()
        ctx.translate(v * w, (mood + 1) * h)
        ctx.beginPath()
        ctx.rect(0, -h, w, h)
        ctx.clip()
        for (let deep = 0; deep < 2; deep++) {
          // the second of the two, nearer: lower in the picture
          const down = -0.62 * u + deep * 0.26 * u
          for (let r = rows - 1; r >= 0; r--) {
            const x = r * TREAD * u
            const y = down - r * RISER * u
            ctx.fillStyle = aisle ? (this.night ? '#4a5361' : '#c3c6c2') : step
            ctx.fillRect(x, y, TREAD * u + 1, 0.95 * u)
            ctx.fillStyle = aisle ? (this.night ? '#39414d' : '#a4a8a4') : nose
            ctx.fillRect(x, y, 0.1 * u, 0.5 * u)
            if (aisle) continue
            const id = this.seed + 40000 + v * 701 + deep * 97 + r * 13
            // the back of his seat
            ctx.fillStyle = this.seat
            ctx.fillRect(x + 0.66 * u, y - 0.34 * u, 0.09 * u, 0.36 * u)
            if (chance(id, 1) > this.full) continue
            const { lean, lift } = stir(id, mood)
            const f = fan(id, this.main, this.other, this.keen, this.tint)
            profile(ctx, f, id, mood, x + (0.5 + lean) * u, y - (lift - 0.02) * u, f.big * u)
          }
        }
        ctx.restore()
      }
    }
    this.banks.set(rows, canvas)
    return canvas
  }

  /** Draw a slice of a bank, version ``v`` (``SLICES``: a gangway) in ``mood`` (0-3), into the box. */
  slice(ctx: CanvasRenderingContext2D, rows: number, v: number, mood: number, x: number, y: number, w: number, h: number) {
    const canvas = this.bank(rows)
    const sw = canvas.width / (SLICES + 1)
    const sh = canvas.height / 4
    ctx.drawImage(canvas, v * sw, mood * sh, sw, sh, x, y, w, h)
  }
}

/** How tall a slice's picture is (metres): the steps, the people on the top one and what shows of the
 * side of it below. */
export function sliceHigh(rows: number): number {
  return (rows - 1) * RISER + 1.5 + 0.7
}
