// The ground around the pitch, sized by the club's: a rail and a few people in a park, a covered stand
// with open terraces for a small league club, tiers all round for a big one. The far side is seen
// from the front and the two ends from the side. Rows of people are stretches of Crowd laid along the
// steps; everything else is a few flat shapes, so it's drawn afresh as the camera moves and always
// lines up with the grass.

import { TALL } from '../bodies'
import { BOARDS_X, BOARDS_Y, PITCH_LENGTH, PITCH_WIDTH } from '../pitch'
import type { Kit, Venue } from '../protocol'
import { lightness, mix } from '../rig/kit'
import { chance } from '../rig/look'
import { clamp, lerp } from '../rig/pose'
import { DUGOUT } from './bench'
import type { Camera } from './camera'
import { Crowd, JUMP, RISER, ROW_HIGH, SCARF, SIT, SLICE, sliceHigh, SLICES, STRETCH, TREAD, VERSIONS } from './crowd'
import type { Light } from './ground'

const FRONT_Y = -9.2 // where the far stand starts, and the two ends (from the goal lines)
const FRONT_X = 9
const BOARD_Y = -BOARDS_Y
const BOARD = 6 // a board's length and height (metres)
const BOARD_HIGH = 0.95

/** One bank of seats or terrace: rows going back and up from its front. */
interface Tier {
  from: number // how far back its front is from the stand's
  up: number // how high its front row is
  rows: number
}

interface Plan {
  far: Tier[]
  wings: Tier[] // open terraces either side of it, at a small ground
  farFrom: number // along the pitch
  farTo: number
  ends: Tier[]
  roof: number // how far back the roof's front edge is, 0 for none
  seats: boolean
  fill: number
}

/** What a ground of this size looks like. */
function plan(size: number): Plan {
  if (size < 0.1) return { far: [], wings: [], farFrom: 0, farTo: 0, ends: [], roof: 0, seats: false, fill: 0.3 }
  if (size < 0.4) {
    const rows = Math.round(lerp(7, 13, (size - 0.1) / 0.3))
    const half = lerp(20, 40, (size - 0.1) / 0.3)
    return { far: [{ from: 0, up: 1.1, rows }], wings: [{ from: 0, up: 0.4, rows: Math.round(lerp(2, 6, (size - 0.1) / 0.3)) }], farFrom: 52.5 - half, farTo: 52.5 + half, ends: [{ from: 0, up: 0.4, rows: Math.round(lerp(3, 9, (size - 0.1) / 0.3)) }], roof: rows * TREAD * 0.62, seats: true, fill: lerp(0.6, 0.82, (size - 0.1) / 0.3) }
  }
  if (size < 0.65) {
    const rows = Math.round(lerp(16, 24, (size - 0.4) / 0.25))
    return { far: [{ from: 0, up: 1.1, rows }], wings: [], farFrom: -4, farTo: 109, ends: [{ from: 0, up: 1.1, rows: rows - 5 }], roof: rows * TREAD * 0.7, seats: true, fill: 0.88 }
  }
  const low = Math.round(lerp(15, 20, (size - 0.65) / 0.35))
  const high = Math.round(lerp(13, 20, (size - 0.65) / 0.35))
  const far: Tier[] = [{ from: 0, up: 1.1, rows: low }]
  far.push({ from: low * TREAD - 2.4, up: 1.1 + low * RISER + 2.4, rows: high })
  if (size > 0.88) far.push({ from: (low + high) * TREAD - 4.6, up: 1.1 + (low + high) * RISER + 5.2, rows: 12 })
  const last = far[far.length - 1]
  return { far, wings: [], farFrom: -26, farTo: 131, ends: far.slice(0, 2), roof: last.from + last.rows * TREAD * 0.62, seats: true, fill: 0.94 }
}

const ADS: readonly (readonly [string, string, string])[] = [
  ['MIDDLING MOTORS', '#12305e', '#ffffff'],
  ['Oakwhistle Tea', '#0f5b43', '#f6e7b8'],
  ['SNODBURY PAINTS', '#d7352b', '#ffffff'],
  ['Puddle & Sons Boots', '#f4d13a', '#23262d'],
  ['GANTRY PIES', '#6d2a12', '#ffd99a'],
  ['Larkbeck Windows', '#e9eef2', '#1f4f7a'],
  ['THRUMLEY COACHES', '#26262b', '#f2b632'],
  ['Dunnock Ales', '#7a1f3a', '#f5e9d6'],
  ['BRACKENSIDE RADIO', '#4b2b86', '#ffffff'],
  ['Wick & Tallow Candles', '#f1ece2', '#7a4a1c'],
]

function boards(night: boolean): HTMLCanvasElement[] {
  return ADS.map(([text, back, ink]) => {
    const canvas = document.createElement('canvas')
    canvas.width = 288
    canvas.height = 46
    const ctx = canvas.getContext('2d')!
    ctx.fillStyle = night ? back : mix(back, '#ffffff', 0.04)
    ctx.fillRect(0, 0, 288, 46)
    ctx.fillStyle = 'rgba(255,255,255,0.16)'
    ctx.fillRect(0, 0, 288, 4)
    ctx.fillStyle = ink
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    let font = 33
    do ctx.font = `800 ${font}px 'Barlow Condensed', 'Arial Narrow', Arial, sans-serif`
    while (ctx.measureText(text).width > 262 && font-- > 12)
    ctx.fillText(text, 144, 25)
    return canvas
  })
}

/** What's on the skyline beyond a small ground: trees and rooftops. */
function skyline(seed: number, night: boolean): HTMLCanvasElement {
  const canvas = document.createElement('canvas')
  canvas.width = 1600
  canvas.height = 150
  const ctx = canvas.getContext('2d')!
  const tint = (c: string) => (night ? mix(c, '#0a1222', 0.68) : c)
  // houses
  for (let i = 0, x = -20; x < 1620; i++) {
    const w = 46 + 40 * chance(seed + i, 51)
    const h = 34 + 30 * chance(seed + i, 52)
    if (chance(seed + i, 53) < 0.62) {
      ctx.fillStyle = tint(['#8d6e5c', '#9c8b7a', '#a7a29a', '#7b5a4a'][i % 4])
      ctx.fillRect(x, 150 - h, w, h)
      ctx.fillStyle = tint(['#5a4a45', '#4b4f57', '#6a4a40'][i % 3])
      ctx.beginPath()
      ctx.moveTo(x - 4, 150 - h)
      ctx.lineTo(x + w * 0.5, 150 - h - 20)
      ctx.lineTo(x + w + 4, 150 - h)
      ctx.fill()
      ctx.fillStyle = night ? 'rgba(255,214,130,0.75)' : 'rgba(210,228,238,0.8)'
      for (let q = 0; q < 3; q++) if (!night || chance(seed + i * 5 + q, 54) < 0.5) ctx.fillRect(x + 8 + q * (w / 3.4), 150 - h + 10, 7, 9)
    }
    x += w + 8
  }
  // trees in front
  for (let i = 0; i < 64; i++) {
    const x = i * 26 + 18 * chance(seed + i, 55)
    const r = 13 + 17 * chance(seed + i, 56)
    const y = 150 - r * 1.15
    ctx.fillStyle = tint(['#3f6b3c', '#355f36', '#4a7543', '#2f5433'][i % 4])
    for (let q = 0; q < 6; q++) {
      const a = chance(seed + i * 7 + q, 57) * Math.PI * 2
      ctx.beginPath()
      ctx.arc(x + Math.cos(a) * r * 0.55, y + Math.sin(a) * r * 0.5, r * (0.5 + 0.25 * chance(seed + i * 7 + q, 58)), 0, Math.PI * 2)
      ctx.fill()
    }
    ctx.fillRect(x - 2, y, 4, 150 - y)
  }
  return canvas
}

// Floodlight pylons, by where they stand along the pitch.
const PYLONS = [-7, 112]

/** The gradients the ground is shaded with, each a unit long: made once and stretched to fit
 * (``across``, ``down``), so nothing is made while drawing. */
function shades(light: Light, seat: string) {
  const ctx = document.createElement('canvas').getContext('2d')!
  const { night } = light
  const fill = (g: CanvasGradient, stops: [number, string][]) => {
    for (const [at, colour] of stops) g.addColorStop(at, colour)
    return g
  }
  const down = (...stops: [number, string][]) => fill(ctx.createLinearGradient(0, 0, 0, 1), stops)
  const bare = night ? '#38424d' : '#a9aea9'
  return {
    sky: down([0, light.sky[0]], [1, light.sky[1]]),
    // the seats, and the bare steps of a terrace: darker toward the back
    seats: down([0, mix(seat, '#000000', night ? 0.5 : 0.42)], [1, seat]),
    steps: down([0, mix(bare, '#000000', 0.16)], [1, bare]),
    // over the people, under a roof
    roof: down([0, night ? 'rgba(4,8,18,0.55)' : 'rgba(10,16,28,0.42)'], [0.75, 'rgba(8,14,26,0.05)'], [1, 'rgba(8,14,26,0)']),
    lamps: down([0, 'rgba(200,225,255,0)'], [0.4, 'rgba(210,232,255,0.22)'], [1, 'rgba(200,225,255,0)']),
    end: fill(ctx.createLinearGradient(0, 0, 1, 0), [[0, 'rgba(8,14,26,0)'], [1, night ? 'rgba(4,8,18,0.5)' : 'rgba(10,16,28,0.34)']]),
    glow: fill(ctx.createRadialGradient(0, 0, 0, 0, 0, 1), [[0, 'rgba(225,240,255,0.6)'], [0.3, 'rgba(200,225,255,0.18)'], [1, 'rgba(200,225,255,0)']]),
  }
}

export class Stadium {
  /** How worked up each end of the crowd is (0-1): the home side's, and the visitors'. */
  readonly noise = [0, 0]
  /** Scarves held up: 1 just after a goal, fading. */
  scarves = [0, 0]
  private readonly plan: Plan
  private readonly home: Crowd
  private readonly away: Crowd
  private readonly boards: HTMLCanvasElement[]
  private readonly far: HTMLCanvasElement
  private readonly seat: string
  private readonly side: string // the end of a bank
  private readonly trim: string
  private readonly rims: [string, string] // each side's colour on its dugout
  private readonly shade: ReturnType<typeof shades>
  private readonly light: Light
  private readonly seed: number
  private readonly size: number
  private t = 0
  // how the corners of a shape are placed, when it's filled with a gradient
  private ux = 0
  private uw = 1

  constructor(venue: Venue, kits: [Kit, Kit], light: Light, seed: number) {
    this.light = light
    this.seed = seed
    this.size = clamp(venue.size, 0, 1)
    this.plan = plan(this.size)
    const keen = lerp(0.35, 0.62, this.size)
    const [h, a] = kits
    const main = loud(h)
    this.seat = mix(main, light.night ? '#0b111d' : '#2a2f38', light.night ? 0.62 : 0.45)
    this.side = mix(this.seat, '#000000', light.night ? 0.32 : 0.16)
    this.trim = main
    this.rims = [main, loud(a)]
    this.shade = shades(light, this.seat)
    this.home = new Crowd(loud(h), trimOf(h), this.seat, this.plan.fill, keen, seed, light.night)
    this.away = new Crowd(loud(a), trimOf(a), this.seat, Math.max(0.55, this.plan.fill - 0.05), 0.78, seed + 5000, light.night)
    this.boards = boards(light.night)
    this.far = skyline(seed, light.night)
  }

  /** ``calm``: nobody and nothing moves about, for someone who has asked for less of that. */
  step(dt: number, calm: boolean) {
    if (!calm) this.t += dt
    for (let i = 0; i < 2; i++) {
      this.scarves[i] = Math.max(0, this.scarves[i] - dt / 5)
    }
  }

  /** The visitors' part of the far stand, by the corner on the right (a small ground puts them on the
   * open terrace beyond it). */
  private isAway(x: number): boolean {
    return !this.plan.wings.length && x > this.plan.farTo - lerp(24, 34, this.size)
  }

  /** Everything beyond the grass: the sky, the skyline, the far stand. */
  behind(ctx: CanvasRenderingContext2D, cam: Camera) {
    const { light, plan: p } = this
    // --- the sky
    const base = cam.sy(-26, 0, cam.k(-26))
    if (base > -10) {
      const high = Math.min(0, base - cam.h * 0.4)
      this.down(ctx, this.shade.sky, 0, cam.w, high, 0, cam.w, Math.max(1, base) + 2)
      // beyond the ground, far off, moving less than the pitch does
      const s = cam.zoom / 15
      const w = 1600 * s
      const h = 150 * s
      const x = -((((cam.x * cam.zoom * 0.42) % w) + w) % w)
      for (let q = x; q < cam.w; q += w) ctx.drawImage(this.far, q, base - h * 0.94, w, h)
    }
    const y0 = cam.sy(-26, 0, cam.k(-26))
    ctx.fillStyle = light.night ? '#1a2027' : '#7d857f'
    ctx.fillRect(0, y0, cam.w, Math.max(0, cam.sy(-5, 0, cam.k(-5)) - y0) + 2)
    if (!p.far.length) {
      this.park(ctx, cam)
      return
    }
    this.pylons(ctx, cam)
    this.farStand(ctx, cam)
    // the way round the pitch, between the stand and the boards
    ctx.fillStyle = light.night ? '#2c3a36' : '#6d8a63'
    const a = cam.sy(FRONT_Y, 0, cam.k(FRONT_Y))
    const b = cam.sy(-5.3, 0, cam.k(-5.3))
    ctx.fillRect(0, a, cam.w, Math.max(0, b - a) + 1)
  }

  /** The two ends, and what stands on the grass's edge: drawn over it, under the men. */
  around(ctx: CanvasRenderingContext2D, cam: Camera) {
    const { plan: p } = this
    if (p.ends.length) {
      this.end(ctx, cam, 0)
      this.end(ctx, cam, 1)
    }
    if (this.size >= 0.1) this.hoardings(ctx, cam)
    else this.rail(ctx, cam)
  }

  // --- the far side ---------------------------------------------------------------------------

  /** How the rows move: the version each shows, and how far they're off their seats. */
  private mood(who: number, row: number, part: number): { mood: number; hop: number } {
    const n = clamp(this.noise[who], 0, 1)
    const id = row * 41 + part * 7
    const beat = Math.floor(this.t * (0.6 + 0.5 * chance(id, 61)) + chance(id, 62) * 9)
    const second = beat & 1
    if (this.scarves[who] > 0.05 && chance(id, 63) < 0.5 + 0.5 * this.scarves[who]) {
      return at(SCARF + (Math.floor(this.t * 2.4 + chance(id, 64) * 3) & 1), 0.05 * Math.sin(this.t * 5 + id))
    }
    if (n > 0.42 + 0.35 * chance(id, 65)) {
      return at(JUMP + (Math.floor(this.t * 5 + chance(id, 66) * 4) & 1), 0.24 * n * Math.abs(Math.sin(this.t * 7.5 + chance(id, 67) * 6)))
    }
    return at(SIT + second, 0)
  }

  private farStand(ctx: CanvasRenderingContext2D, cam: Camera) {
    const { plan: p, light } = this
    const { night } = light
    const xa = p.farFrom
    const xb = p.farTo
    const last = p.far[p.far.length - 1]
    const backY = FRONT_Y - last.from - last.rows * TREAD
    const top = last.up + last.rows * RISER
    if (p.wings.length) {
      this.bank(ctx, cam, p.wings, -7, xa - 1, 1)
      this.bank(ctx, cam, p.wings, xb + 1, 112, 2)
    }
    const roofZ = top + 4.2
    const frontY = FRONT_Y - p.roof
    // the back wall, then everybody, then the roof over the back rows
    this.wall(ctx, cam, xa, xb, backY, top - 1, roofZ - 0.4, night ? '#10151d' : '#565d66')
    this.bank(ctx, cam, p.far, xa, xb, 0)
    if (this.size < 0.65) {
      // the side of the stand we can see, and the posts holding the roof up
      const x = cam.x < xa ? xa : cam.x > xb ? xb : null
      if (x !== null) {
        ctx.fillStyle = night ? '#232c38' : '#aab2b8'
        ctx.beginPath()
        for (const [y, z] of [[FRONT_Y, 0], [FRONT_Y, 1.1], [frontY, roofZ], [backY, roofZ], [backY, 0]] as const) {
          const k = cam.k(y, z)
          ctx.lineTo(cam.sx(x, k), cam.sy(y, z, k))
        }
        ctx.fill()
      }
      ctx.fillStyle = night ? '#39424f' : '#8a929b'
      const n = Math.max(2, Math.round((xb - xa) / 15))
      const foot = p.far[0].up + (p.roof / TREAD) * RISER
      const k = cam.k(frontY, 4)
      const sy = cam.sy(frontY, roofZ, cam.k(frontY, roofZ))
      const sf = cam.sy(frontY, foot, cam.k(frontY, foot))
      for (let i = 0; i <= n; i++) ctx.fillRect(cam.sx(xa + 1 + ((xb - xa - 2) * i) / n, k) - 0.11 * k, sy, 0.22 * k, sf - sy)
    }
    // the roof's top, seen from above, its ribs, and its front edge
    const kf = cam.k(frontY, roofZ)
    const kb = cam.k(backY - 2, roofZ - 0.8)
    const sf = cam.sy(frontY, roofZ, kf)
    if (sf < -2) return
    const sb = cam.sy(backY - 2, roofZ - 0.8, kb)
    ctx.fillStyle = night ? '#1d2530' : '#9aa3ab'
    ctx.beginPath()
    ctx.moveTo(cam.sx(xa - 1, kf), sf)
    ctx.lineTo(cam.sx(xb + 1, kf), sf)
    ctx.lineTo(cam.sx(xb + 1, kb), sb)
    ctx.lineTo(cam.sx(xa - 1, kb), sb)
    ctx.fill()
    ctx.strokeStyle = night ? 'rgba(255,255,255,0.05)' : 'rgba(40,50,60,0.16)'
    ctx.lineWidth = 1
    ctx.beginPath()
    for (let x = xa + 3; x < xb; x += 4) {
      ctx.moveTo(cam.sx(x, kf), sf)
      ctx.lineTo(cam.sx(x, kb), sb)
    }
    ctx.stroke()
    this.wall(ctx, cam, xa - 1, xb + 1, frontY, roofZ - 1.15, roofZ, night ? '#2a3442' : '#dfe4e8')
    this.wall(ctx, cam, xa - 1, xb + 1, frontY, roofZ - 0.85, roofZ - 0.35, this.trim)
    if (night && this.size >= 0.65) this.lamps(ctx, cam, xa, xb, frontY, roofZ)
  }

  /** The steps of a bank along the far side with everybody on them, from ``xa`` to ``xb``. ``part``:
   * 0 the main stand, 1 and 2 the open terraces to its left and right. */
  private bank(ctx: CanvasRenderingContext2D, cam: Camera, tiers: Tier[], xa: number, xb: number, part: number) {
    const { light } = this
    const { night } = light
    for (let q = tiers.length - 1; q >= 0; q--) {
      const tier = tiers[q]
      const y0 = FRONT_Y - tier.from
      const y1 = y0 - tier.rows * TREAD
      const z1 = tier.up + tier.rows * RISER
      const ka = cam.k(y0, tier.up)
      const kb = cam.k(y1, z1)
      const sa = cam.sy(y0, tier.up, ka)
      const sb = cam.sy(y1, z1, kb)
      const ax = cam.sx(xa, ka)
      const bx = cam.sx(xb, ka)
      if (sa > -40 && bx > 0 && ax < cam.w) {
        // the seats (or bare steps), darker toward the back
        this.down(ctx, part ? this.shade.steps : this.shade.seats, cam.sx(xa, kb), cam.sx(xb, kb), sb, ax, bx, sa)
        // the gangways
        ctx.fillStyle = night ? 'rgba(130,140,155,0.35)' : 'rgba(205,208,205,0.55)'
        ctx.beginPath()
        for (let x = Math.ceil(xa / STRETCH) * STRETCH; x <= xb; x += STRETCH) {
          ctx.moveTo(cam.sx(x - 0.45, ka), sa)
          ctx.lineTo(cam.sx(x + 0.45, ka), sa)
          ctx.lineTo(cam.sx(x + 0.45, kb), sb)
          ctx.lineTo(cam.sx(x - 0.45, kb), sb)
        }
        ctx.fill()
        for (let r = tier.rows - 1; r >= 0; r--) {
          const y = y0 - (r + 0.5) * TREAD
          const z = tier.up + r * RISER
          const k = cam.k(y, z)
          const foot = cam.sy(y, z, k)
          const high = ROW_HIGH * k * cam.cos * TALL
          if (foot < -2 || foot - high > cam.h) continue
          const left = Math.max(xa, cam.x - cam.cx / k)
          const right = Math.min(xb, cam.x + (cam.w - cam.cx) / k)
          for (let n = Math.floor(left / STRETCH); n * STRETCH < right; n++) {
            const x0 = Math.max(left, n * STRETCH)
            const x1 = Math.min(right, (n + 1) * STRETCH)
            if (x1 - x0 < 0.05) continue
            const who = part === 2 || (part === 0 && this.isAway(n * STRETCH + 6)) ? 1 : 0
            // nobody much on the open side of a small ground
            if (part && chance(this.seed + r * 7 + n * 53, 78) > (who ? 0.85 : 0.6)) continue
            const { mood, hop } = this.mood(who, r + q * 40 + part * 90, n)
            const v = Math.floor(chance(this.seed + r * 13 + n * 101 + q * 7 + part, 71) * VERSIONS)
            ;(who ? this.away : this.home).row(ctx, v, mood, x0 - n * STRETCH, x1 - n * STRETCH, cam.sx(x0, k), foot - high - hop * k, (x1 - x0) * k + 0.4, high)
          }
        }
        // light falling off toward the back
        if (sb < cam.h && !part) this.down(ctx, this.shade.roof, cam.sx(xa, kb), cam.sx(xb, kb), sb - 1.2 * kb, ax, bx, sa)
      }
      // the wall in front of it, with a band in the club's colours
      this.wall(ctx, cam, xa, xb, y0, q ? tier.up - 1.5 : 0, tier.up, q ? (night ? '#1b222d' : '#d9dee2') : night ? '#39434f' : '#c9cdcf')
      if (q) this.wall(ctx, cam, xa, xb, y0, tier.up - 1.1, tier.up - 0.45, this.trim)
      else if (!part) this.wall(ctx, cam, xa, xb, y0, tier.up - 0.22, tier.up, this.trim)
      else this.crush(ctx, cam, xa, xb, y0, tier.up)
    }
  }

  /** Fill the shape between two level edges with a gradient that runs from the top one to the bottom. */
  private down(ctx: CanvasRenderingContext2D, fill: CanvasGradient, xa: number, xb: number, top: number, xc: number, xd: number, foot: number) {
    if (foot - top < 0.5) return
    ctx.save()
    ctx.translate(0, top)
    ctx.scale(1, foot - top)
    ctx.fillStyle = fill
    ctx.beginPath()
    ctx.moveTo(xa, 0)
    ctx.lineTo(xb, 0)
    ctx.lineTo(xd, 1)
    ctx.lineTo(xc, 1)
    ctx.fill()
    ctx.restore()
  }

  /** Begin (``move``) or go on with a shape at a place in the ground. */
  private point(ctx: CanvasRenderingContext2D, cam: Camera, x: number, y: number, z: number, move: boolean) {
    const k = cam.k(y, z)
    const px = (cam.sx(x, k) - this.ux) / this.uw
    if (move) {
      ctx.beginPath()
      ctx.moveTo(px, cam.sy(y, z, k))
    } else ctx.lineTo(px, cam.sy(y, z, k))
  }

  /** The rail along the front of an open terrace. */
  private crush(ctx: CanvasRenderingContext2D, cam: Camera, xa: number, xb: number, y: number, z: number) {
    this.wall(ctx, cam, xa, xb, y, z + 0.92, z + 1, this.light.night ? '#76828e' : '#f0f2f1')
    this.wall(ctx, cam, xa, xb, y, z + 0.45, z + 0.51, this.light.night ? '#5b6671' : '#d5dad8')
  }

  /** An upright band along the pitch at depth ``y``, from height ``z0`` to ``z1``. */
  private wall(ctx: CanvasRenderingContext2D, cam: Camera, xa: number, xb: number, y: number, z0: number, z1: number, colour: string) {
    const ka = cam.k(y, z0)
    const kb = cam.k(y, z1)
    const sa = cam.sy(y, z0, ka)
    const sb = cam.sy(y, z1, kb)
    if (sa < 0 || sb > cam.h) return
    const left = Math.max(-10, cam.sx(xa, ka))
    const right = Math.min(cam.w + 10, cam.sx(xb, ka))
    if (right <= left) return
    ctx.fillStyle = colour
    ctx.fillRect(left, sb, right - left, sa - sb + 0.6)
  }

  /** Floodlights along a big ground's roof. */
  private lamps(ctx: CanvasRenderingContext2D, cam: Camera, xa: number, xb: number, y: number, z: number) {
    const k = cam.k(y, z)
    const sy = cam.sy(y, z - 0.3, k)
    if (sy < -20) return
    ctx.fillStyle = 'rgba(235,245,255,0.95)'
    for (let x = xa + 6; x < xb; x += 3.2) ctx.fillRect(cam.sx(x, k) - 0.5 * k, sy - 0.1 * k, k, 0.42 * k)
    const a = cam.sx(xa, k)
    const b = cam.sx(xb, k)
    this.down(ctx, this.shade.lamps, a, b, sy - 3 * k, a, b, sy + 5 * k)
  }

  /** Floodlight pylons behind the corners of a smaller ground. */
  private pylons(ctx: CanvasRenderingContext2D, cam: Camera) {
    if (this.size >= 0.65) return
    const y = -19
    const high = lerp(17, 25, this.size)
    for (const x of PYLONS) {
      const k0 = cam.k(y)
      const k1 = cam.k(y, high)
      const x0 = cam.sx(x, k0)
      const x1 = cam.sx(x, k1)
      if (x1 < -80 || x1 > cam.w + 80) continue
      const foot = cam.sy(y, 0, k0)
      const head = cam.sy(y, high, k1)
      ctx.strokeStyle = this.light.night ? '#46515f' : '#8b949c'
      ctx.lineWidth = Math.max(1, 0.16 * k0)
      ctx.beginPath()
      ctx.moveTo(x0 - 0.8 * k0, foot)
      ctx.lineTo(x1 - 0.35 * k1, head)
      ctx.moveTo(x0 + 0.8 * k0, foot)
      ctx.lineTo(x1 + 0.35 * k1, head)
      for (let i = 0; i < 7; i++) {
        const a = i / 7
        const b = (i + 1) / 7
        const s = i & 1 ? 1 : -1
        ctx.moveTo(lerp(x0, x1, a) + s * lerp(0.8, 0.35, a) * k0, lerp(foot, head, a))
        ctx.lineTo(lerp(x0, x1, b) - s * lerp(0.8, 0.35, b) * k0, lerp(foot, head, b))
      }
      ctx.stroke()
      ctx.fillStyle = this.light.night ? '#f4fbff' : '#d5dadd'
      ctx.fillRect(x1 - 1.9 * k1, head - 1.7 * k1, 3.8 * k1, 1.9 * k1)
      ctx.fillStyle = this.light.night ? '#aebccc' : '#7a838b'
      for (let i = 1; i < 4; i++) ctx.fillRect(x1 - 1.9 * k1 + i * 0.95 * k1 - 0.05 * k1, head - 1.7 * k1, 0.1 * k1, 1.9 * k1)
      if (this.light.night) {
        ctx.save()
        ctx.translate(x1, head - 0.8 * k1)
        ctx.scale(9 * k1, 9 * k1)
        ctx.fillStyle = this.shade.glow
        ctx.fillRect(-1, -1, 2, 2)
        ctx.restore()
      }
    }
  }

  // --- the ends -------------------------------------------------------------------------------

  /** The bank behind a goal, seen from the side: each row runs away from the camera. */
  private end(ctx: CanvasRenderingContext2D, cam: Camera, end: number) {
    const { plan: p, light } = this
    const o = end ? 1 : -1
    const x0 = end ? PITCH_LENGTH + FRONT_X : -FRONT_X
    // is any of it in the picture
    const kFar = cam.k(-7)
    const edge = cam.sx(x0, kFar)
    if (end ? edge > cam.w + 4 : edge < -4) return
    const from = -7
    const to = PITCH_WIDTH + 9
    // the ground it stands on
    ctx.fillStyle = light.night ? '#26302f' : '#7f8a80'
    this.point(ctx, cam, x0 - o * 2.2, from - 3, 0, true)
    this.point(ctx, cam, x0 + o * 60, from - 3, 0, false)
    this.point(ctx, cam, x0 + o * 60, to + 20, 0, false)
    this.point(ctx, cam, x0 - o * 2.2, to + 20, 0, false)
    ctx.fill()
    for (let q = p.ends.length - 1; q >= 0; q--) {
      const tier = p.ends[q]
      const front = x0 + o * tier.from
      const back = front + o * tier.rows * TREAD
      const top = tier.up + tier.rows * RISER
      // the far side wall, then the slope itself
      ctx.fillStyle = this.side
      this.point(ctx, cam, front, from, tier.up, true)
      this.point(ctx, cam, back, from, top, false)
      this.point(ctx, cam, back, to, top, false)
      this.point(ctx, cam, front, to, tier.up, false)
      ctx.fill()
      // cut across into slices, the furthest first: each hides the one behind, as people do
      const wide = tier.rows * TREAD
      const high = sliceHigh(tier.rows)
      const n = Math.ceil((to - from) / SLICE)
      for (let i = 0; i < n; i++) {
        const y = from + (i + 0.5) * SLICE
        const k = cam.k(y, tier.up)
        const sx = cam.sx(front, k)
        const w = wide * k
        if (end ? sx > cam.w : sx < 0) continue
        const h = high * k * cam.cos * TALL
        const foot = cam.sy(y, tier.up, k) + 0.62 * k * cam.cos * TALL
        if (foot < 0 || foot - h > cam.h) continue
        const part = Math.floor(i / 10)
        const who = end === 1 && this.size >= 0.1 && this.size < 0.65 && part < 2 ? 1 : 0
        const { mood, hop } = this.mood(who, i + q * 60 + 300 * (end + 1), part)
        const aisle = i % 10 === 9
        const v = aisle ? SLICES : Math.floor(chance(this.seed + i * 17 + q * 11 + end * 5, 72) * SLICES)
        const crowd = who ? this.away : this.home
        const top = foot - h - (aisle ? 0 : hop * k * 0.5)
        if (end) crowd.slice(ctx, tier.rows, v, mood & 3, sx, top, w, h)
        else {
          // the left end rises the other way
          ctx.save()
          ctx.translate(sx, 0)
          ctx.scale(-1, 1)
          crowd.slice(ctx, tier.rows, v, mood & 3, 0, top, w, h)
          ctx.restore()
        }
      }
      // the light goes toward the back
      const kMid = cam.k(20)
      this.ux = cam.sx(front, kMid)
      this.uw = cam.sx(back, kMid) - this.ux
      ctx.save()
      ctx.translate(this.ux, 0)
      ctx.scale(this.uw, 1)
      ctx.fillStyle = this.shade.end
      this.point(ctx, cam, front, from, tier.up, true)
      this.point(ctx, cam, back, from, top + 1, false)
      this.point(ctx, cam, back, to, top + 1, false)
      this.point(ctx, cam, front, to, tier.up, false)
      ctx.fill()
      ctx.restore()
      this.ux = 0
      this.uw = 1
      // the wall in front
      ctx.fillStyle = light.night ? '#333d49' : '#bfc5c7'
      this.point(ctx, cam, front, from, q ? tier.up - 1.5 : 0, true)
      this.point(ctx, cam, front, from, tier.up, false)
      this.point(ctx, cam, front, to, tier.up, false)
      this.point(ctx, cam, front, to, q ? tier.up - 1.5 : 0, false)
      ctx.fill()
      ctx.fillStyle = this.trim
      this.point(ctx, cam, front, from, tier.up - (q ? 1 : 0.25), true)
      this.point(ctx, cam, front, from, tier.up, false)
      this.point(ctx, cam, front, to, tier.up, false)
      this.point(ctx, cam, front, to, tier.up - (q ? 1 : 0.25), false)
      ctx.fill()
    }
  }

  // --- at the edge of the grass ---------------------------------------------------------------

  /** The advertising boards along the far touchline and behind the goals. */
  private hoardings(ctx: CanvasRenderingContext2D, cam: Camera) {
    const k = cam.k(BOARD_Y)
    const kt = cam.k(BOARD_Y, BOARD_HIGH)
    const foot = cam.sy(BOARD_Y, 0, k)
    const top = cam.sy(BOARD_Y, BOARD_HIGH, kt)
    // a big ground's boards change together now and then
    const turn = this.size > 0.6 ? Math.floor(this.t / 14) : 0
    if (foot > 0) {
      for (let i = 0; i < 18; i++) {
        const x = -1.5 + i * BOARD
        // left open in front of the dugouts
        if (i === 6 || i === 7 || i === 10 || i === 11) continue
        const sx = cam.sx(x, k)
        if (sx > cam.w || sx + BOARD * k < 0) continue
        ctx.drawImage(this.pick(i, turn), sx, top, BOARD * k - 0.6, foot - top)
      }
      ctx.fillStyle = 'rgba(0,0,0,0.22)'
      ctx.fillRect(Math.max(0, cam.sx(-1.5, k)), foot, Math.min(cam.w, cam.sx(106.5, k)) - Math.max(0, cam.sx(-1.5, k)), Math.max(1, 0.12 * k))
    }
    for (let end = 0; end < 2; end++) {
      const x = end ? PITCH_LENGTH + BOARDS_X : -BOARDS_X
      for (let i = 0; i < 12; i++) {
        const ya = -2 + i * BOARD
        const yb = ya + BOARD
        const ka = cam.k(ya)
        const kb = cam.k(yb)
        const ax = cam.sx(x, ka)
        const bx = cam.sx(x, kb)
        if ((ax < -20 && bx < -20) || (ax > cam.w + 20 && bx > cam.w + 20)) continue
        const ay = cam.sy(ya, 0, ka)
        const by = cam.sy(yb, 0, kb)
        if (by < 0 || ay > cam.h + 30) continue
        const high = BOARD_HIGH * ((ka + kb) / 2) * cam.cos * TALL
        const img = this.pick(i + 20 + end * 7, turn)
        ctx.save()
        // read from the pitch: from the far end on the right, from the near end on the left
        if (end) ctx.transform((bx - ax) / img.width, (by - ay) / img.width, 0, 1, ax, ay)
        else ctx.transform((ax - bx) / img.width, (ay - by) / img.width, 0, 1, bx, by)
        ctx.drawImage(img, 0, -high, img.width, high)
        ctx.restore()
      }
    }
  }

  /** What's on board ``i``: never the same as the one beside it. */
  private pick(i: number, turn: number): HTMLCanvasElement {
    return this.boards[(i * 3 + turn * 4 + this.seed) % this.boards.length]
  }

  /** A park: a rail round the pitch, a hut, and whoever has turned up. */
  private park(ctx: CanvasRenderingContext2D, cam: Camera) {
    const night = this.light.night
    // the field goes on past the rail
    const y0 = cam.sy(-26, 0, cam.k(-26))
    const y1 = cam.sy(-5, 0, cam.k(-5))
    ctx.fillStyle = night ? '#1f3a26' : '#5f9455'
    ctx.fillRect(0, y0, cam.w, y1 - y0 + 2)
    const k = cam.k(-15)
    const x = cam.sx(61, k)
    const foot = cam.sy(-15, 0, k)
    ctx.fillStyle = night ? '#3a3f45' : '#c7b9a0'
    ctx.fillRect(x, foot - 3.2 * k, 17 * k, 3.2 * k)
    ctx.fillStyle = night ? '#22272e' : '#6e5146'
    ctx.beginPath()
    ctx.moveTo(x - 0.7 * k, foot - 3.1 * k)
    ctx.lineTo(x + 1.6 * k, foot - 5 * k)
    ctx.lineTo(x + 15.4 * k, foot - 5 * k)
    ctx.lineTo(x + 17.7 * k, foot - 3.1 * k)
    ctx.fill()
    ctx.fillStyle = night ? '#ffd98a' : '#5b7f99'
    for (let i = 0; i < 4; i++) ctx.fillRect(x + (1.6 + i * 3.9) * k, foot - 2.3 * k, 1.9 * k, 1.1 * k)
  }

  private rail(ctx: CanvasRenderingContext2D, cam: Camera) {
    const y = -3.4
    const k = cam.k(y)
    const foot = cam.sy(y, 0, k)
    if (foot < -40) return
    // people along it, in knots
    const high = ROW_HIGH * 1.25 * k * cam.cos * TALL
    for (let i = 0; i < 9; i++) {
      const x = -2 + i * 12 + 5 * chance(this.seed + i, 74)
      if (chance(this.seed + i, 75) < 0.25) continue
      const from = 6 * chance(this.seed + i, 76)
      const len = 2 + 3.4 * chance(this.seed + i, 77)
      const who = i > 6 ? 1 : 0
      const { mood, hop } = this.mood(who, i, 3)
      ctx.fillStyle = 'rgba(0,0,0,0.25)'
      ctx.fillRect(cam.sx(x, k), foot - 0.05 * k, len * 1.2 * k, 0.16 * k)
      ;(who ? this.away : this.home).row(ctx, i % VERSIONS, mood, from, from + len, cam.sx(x, k), foot - high * 1.12 - hop * k, len * 1.2 * k, high)
    }
    ctx.fillStyle = this.light.night ? '#9aa5ad' : '#f1f3f2'
    const rail = foot - 1.02 * k * cam.cos * TALL
    ctx.fillRect(0, rail, cam.w, Math.max(1, 0.08 * k))
    for (let x = Math.ceil((cam.x - cam.cx / k) / 2.5) * 2.5; cam.sx(x, k) < cam.w; x += 2.5) ctx.fillRect(cam.sx(x, k) - 0.05 * k, rail, 0.1 * k, foot - rail)
  }

  /** A corner flag at (``x``, ``y``). */
  flag(ctx: CanvasRenderingContext2D, cam: Camera, x: number, y: number) {
    const k = cam.k(y)
    const sx = cam.sx(x, k)
    if (sx < -40 || sx > cam.w + 40) return
    const foot = cam.sy(y, 0, k)
    const top = cam.sy(y, 1.5, cam.k(y, 1.5))
    ctx.strokeStyle = '#f4f1dc'
    ctx.lineWidth = Math.max(1, 0.05 * k)
    ctx.beginPath()
    ctx.moveTo(sx, foot)
    ctx.lineTo(sx, top)
    ctx.stroke()
    ctx.fillStyle = this.trim
    ctx.beginPath()
    ctx.moveTo(sx, top)
    for (let i = 1; i <= 4; i++) ctx.lineTo(sx + (i / 4) * 0.55 * k, top + 0.03 * k * i + this.wave(x, i / 4) * k)
    for (let i = 4; i >= 0; i--) ctx.lineTo(sx + (i / 4) * 0.55 * k, top + 0.42 * k - 0.03 * k * i + this.wave(x, i / 4) * k)
    ctx.fill()
  }

  /** How far the flag at ``x`` is blown, ``u`` (0-1) of the way along it. */
  private wave(x: number, u: number): number {
    return Math.sin(this.t * 6 + x + u * 4) * 0.07 * u
  }

  /** The shelter over a bench of substitutes, its back or (``front``) its roof. */
  shelter(ctx: CanvasRenderingContext2D, cam: Camera, side: number, size: number, front: boolean) {
    const wide = 1.62 * size
    const xa = DUGOUT[side] - wide
    const xb = DUGOUT[side] + wide
    const high = 1.24 * size
    const y = front ? -5.6 : -7.4
    const k = cam.k(y)
    const foot = cam.sy(y, 0, k)
    const kt = cam.k(y, high)
    const top = cam.sy(y, high, kt)
    const night = this.light.night
    if (!front) {
      ctx.fillStyle = night ? '#3b4655' : '#9fb0bd'
      ctx.fillRect(cam.sx(xa, k), top, (xb - xa) * k, foot - top)
      ctx.fillStyle = 'rgba(0,0,0,0.35)'
      ctx.fillRect(cam.sx(xa, k), foot - 0.5 * size * k, (xb - xa) * k, 0.5 * size * k)
      return
    }
    // a clear roof, its front edge in the club's colour
    const back = cam.k(-7.4, high)
    const by = cam.sy(-7.4, high, back)
    ctx.fillStyle = night ? 'rgba(160,185,210,0.22)' : 'rgba(224,238,246,0.4)'
    ctx.beginPath()
    ctx.moveTo(cam.sx(xa, kt), top)
    ctx.lineTo(cam.sx(xb, kt), top)
    ctx.lineTo(cam.sx(xb, back), by)
    ctx.lineTo(cam.sx(xa, back), by)
    ctx.fill()
    ctx.fillStyle = this.rims[side]
    ctx.fillRect(cam.sx(xa, kt), top - 0.06 * k, (xb - xa) * kt, 0.2 * k)
    ctx.fillStyle = night ? '#6b7887' : '#e4eaee'
    ctx.fillRect(cam.sx(xa, k), top, 0.1 * k, foot - top)
    ctx.fillRect(cam.sx(xb, k) - 0.1 * k, top, 0.1 * k, foot - top)
  }
}

const result = { mood: 0, hop: 0 }
function at(mood: number, hop: number) {
  result.mood = mood
  result.hop = Math.max(0, hop)
  return result
}

/** The colour a side's supporters wear: its shirt, unless that's white or near it. */
function loud(kit: Kit): string {
  return lightness(kit.shirt) > 0.82 && lightness(kit.second) < 0.82 ? kit.second : kit.shirt
}

function trimOf(kit: Kit): string {
  return loud(kit) === kit.shirt ? kit.second : kit.shirt
}

