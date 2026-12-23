// The match from above: all twenty-two at once, for a manager reading the shape. Each player is a
// token in his kit with a notch that shows which way he faces; sprinters leave a trail, and the ball
// rises off its shadow. On a phone held upright the pitch stands on end, the home side attacking up
// it in the first half.

import { BallPicture } from './ball'
import { PLAYERS, type Cast, type Man } from './bodies'
import type { Light } from './broadcast/ground'
import { GRASS_X, type Ground } from './broadcast/ground'
import { PITCH_LENGTH, PITCH_WIDTH } from './pitch'
import { Labels } from './labels'
import type { Kit } from './protocol'
import { lightness, mix } from './rig/kit'
import { clamp } from './rig/pose'

const L = PITCH_LENGTH
const W = PITCH_WIDTH
/** Grass past the lines: behind the goals (room for the nets) and at the sides (metres). */
const BEHIND = 3.6
const BESIDE = 2.6
const PAST = 26 // places the ball has just been
const EVERY = 1 / 60 // seconds between two of them

interface Token {
  canvas: HTMLCanvasElement
  key: string
}

export class Tactical {
  /** Pixels a metre, and where the pitch's corner (0, 0) is in the picture. */
  scale = 8
  private ox = 0
  private oy = 0
  private w = 0
  private h = 0
  private dpr = 1
  private turned = false
  private layer: HTMLCanvasElement | null = null
  private readonly ground: Ground
  private readonly light: Light
  private readonly labels: Labels
  private readonly ballPicture = new BallPicture()
  private readonly tokens: (Token | null)[] = Array.from({ length: PLAYERS }, () => null)
  private readonly comet = comet()
  // where the ball has been, newest at ``head``
  private readonly past = new Float64Array(PAST * 3)
  private head = 0
  private since = 0

  constructor(ground: Ground, light: Light, labels: Labels) {
    this.ground = ground
    this.light = light
    this.labels = labels
  }

  /** The height a picture ``width`` wide wants, up to ``most``. */
  static height(width: number, most: number, turned: boolean): number {
    const across = turned ? W + 2 * BESIDE : L + 2 * BEHIND
    const along = turned ? L + 2 * BEHIND : W + 2 * BESIDE
    return Math.min(most, (width * along) / across)
  }

  /** ``turned``: stand the pitch on end. */
  resize(w: number, h: number, dpr: number, turned: boolean) {
    if (w === this.w && h === this.h && dpr === this.dpr && turned === this.turned) return
    this.w = w
    this.h = h
    this.dpr = dpr
    this.turned = turned
    const across = turned ? W + 2 * BESIDE : L + 2 * BEHIND
    const along = turned ? L + 2 * BEHIND : W + 2 * BESIDE
    this.scale = Math.min(w / across, h / along)
    this.ox = (w - (turned ? W : L) * this.scale) / 2
    this.oy = (h - (turned ? L : W) * this.scale) / 2
    this.layer = null
    this.tokens.fill(null)
  }

  /** A place on the pitch in the picture. */
  sx(x: number, y: number): number {
    return this.ox + (this.turned ? y : x) * this.scale
  }

  sy(x: number, y: number): number {
    return this.oy + (this.turned ? L - x : y) * this.scale
  }

  /** The same, as fx.ts wants it. */
  readonly place = (x: number, y: number, z: number, out: Float64Array) => {
    out[0] = this.sx(x, y)
    out[1] = this.sy(x, y) - z * this.scale * 0.4
    out[2] = this.scale
  }

  private pitch(): HTMLCanvasElement {
    const { w, h, dpr, scale: s, light } = this
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(w * dpr)
    canvas.height = Math.round(h * dpr)
    const ctx = canvas.getContext('2d')!
    // drawn in metres, the pitch lying along the picture or standing on end
    if (this.turned) ctx.setTransform(0, -s * dpr, s * dpr, 0, this.ox * dpr, (this.oy + L * s) * dpr)
    else ctx.setTransform(s * dpr, 0, 0, s * dpr, this.ox * dpr, this.oy * dpr)
    ctx.fillStyle = light.beyond
    ctx.fillRect(-60, -60, L + 120, W + 120)
    const bands = 18
    for (let i = -1; i <= bands; i++) {
      ctx.fillStyle = light.grass[i & 1]
      const a = i < 0 ? -BEHIND : (i * L) / bands
      const b = i === bands ? L + BEHIND : ((i + 1) * L) / bands
      ctx.fillRect(a, -BESIDE, b - a + 0.03, W + 2 * BESIDE)
    }
    // mown across as well, faintly
    ctx.fillStyle = 'rgba(255,255,255,0.028)'
    for (let i = 0; i < 12; i += 2) ctx.fillRect(-BEHIND, (i * W) / 12, L + 2 * BEHIND, W / 12)
    ctx.save()
    ctx.beginPath()
    ctx.rect(-Math.min(GRASS_X, BEHIND), -BESIDE, L + 2 * BEHIND, W + 2 * BESIDE)
    ctx.clip()
    this.ground.overhead(ctx)
    ctx.restore()
    this.lines(ctx)
    for (let end = 0; end < 2; end++) this.net(ctx, end, true)
    return canvas
  }

  private lines(ctx: CanvasRenderingContext2D) {
    ctx.strokeStyle = this.light.line
    ctx.fillStyle = this.light.line
    ctx.lineWidth = Math.max(0.12, 1.4 / this.scale)
    ctx.lineJoin = 'miter'
    ctx.strokeRect(0, 0, L, W)
    ctx.beginPath()
    ctx.moveTo(L / 2, 0)
    ctx.lineTo(L / 2, W)
    ctx.moveTo(L / 2 + 9.15, W / 2)
    ctx.arc(L / 2, W / 2, 9.15, 0, Math.PI * 2)
    for (let end = 0; end < 2; end++) {
      const x = end ? L : 0
      const d = end ? -1 : 1
      ctx.rect(x, W / 2 - 20.16, d * 16.5, 40.32)
      ctx.rect(x, W / 2 - 9.16, d * 5.5, 18.32)
      const a = Math.acos(5.5 / 9.15)
      const mid = end ? Math.PI : 0
      ctx.moveTo(x + d * 11 + 9.15 * Math.cos(mid - a), W / 2 + 9.15 * Math.sin(mid - a))
      ctx.arc(x + d * 11, W / 2, 9.15, mid - a, mid + a)
      for (const y of [0, W]) {
        const from = end ? (y ? Math.PI : Math.PI / 2) : y ? -Math.PI / 2 : 0
        ctx.moveTo(x + Math.cos(from), y + Math.sin(from))
        ctx.arc(x, y, 1, from, from + Math.PI / 2)
      }
    }
    ctx.stroke()
    ctx.beginPath()
    for (const x of [11, L / 2, L - 11]) {
      ctx.moveTo(x + 0.3, W / 2)
      ctx.arc(x, W / 2, Math.max(0.22, 1.6 / this.scale), 0, Math.PI * 2)
    }
    ctx.fill()
  }

  /** The net behind a goal, in metres; with its frame, or (over a ball in it) without. */
  private net(ctx: CanvasRenderingContext2D, end: number, frame: boolean) {
    const x = end ? L : 0
    const d = end ? 1 : -1
    const a = W / 2 - 3.66
    const b = W / 2 + 3.66
    const deep = 2.2
    if (frame) {
      ctx.fillStyle = 'rgba(10,30,18,0.28)'
      ctx.fillRect(x, a, d * deep, b - a)
    }
    ctx.strokeStyle = 'rgba(255,255,255,0.42)'
    ctx.lineWidth = 0.07
    ctx.beginPath()
    for (let y = a; y <= b + 0.01; y += 0.61) {
      ctx.moveTo(x, y)
      ctx.lineTo(x + d * deep, y)
    }
    for (let q = 0.55; q <= deep + 0.01; q += 0.55) {
      ctx.moveTo(x + d * q, a)
      ctx.lineTo(x + d * q, b)
    }
    ctx.stroke()
    ctx.strokeStyle = '#ffffff'
    ctx.lineWidth = Math.max(0.24, 2.4 / this.scale)
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.moveTo(x, a)
    ctx.lineTo(x, b)
    ctx.stroke()
    ctx.lineCap = 'butt'
  }

  /** Move on by ``dt`` real seconds. */
  step(cast: Cast, dt: number, fresh: boolean) {
    const { past } = this
    const { ball } = cast
    if (fresh) for (let i = 0; i < PAST; i++) past.set([ball.x, ball.y, ball.z], i * 3)
    this.since += dt
    if (this.since < EVERY) return
    this.since = 0
    this.head = (this.head + PAST - 1) % PAST
    past[this.head * 3] = ball.x
    past[this.head * 3 + 1] = ball.y
    past[this.head * 3 + 2] = ball.z
  }

  /** The size of a token. */
  private get r(): number {
    return clamp(this.scale * 1.32, 8.5, 17)
  }

  draw(ctx: CanvasRenderingContext2D, cast: Cast, names: boolean, selected: number | null) {
    const { dpr, scale, r } = this
    this.layer ??= this.pitch()
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.drawImage(this.layer, 0, 0)
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    const { ball, men } = cast

    // --- trails first, then shadows, then the men
    for (let i = 0; i < PLAYERS; i++) {
      const man = men[i]
      if (!man.on || man.speed < 5.2 || man.pace < 2) continue
      this.trail(ctx, man)
    }
    ctx.fillStyle = 'rgba(4,14,8,0.32)'
    ctx.beginPath()
    for (let i = 0; i < PLAYERS; i++) {
      const man = men[i]
      if (!man.on) continue
      const x = this.sx(man.x, man.y) + r * (0.16 + 0.5 * man.up)
      const y = this.sy(man.x, man.y) + r * (0.24 + 0.6 * man.up)
      ctx.moveTo(x + r, y)
      ctx.arc(x, y, r, 0, Math.PI * 2)
    }
    ctx.fill()
    this.way(ctx, cast)
    for (let i = 0; i < PLAYERS; i++) if (men[i].on) this.man(ctx, cast, men[i], i === selected)
    if (ball.on) this.drawBall(ctx, cast)
    // a ball in the net is under it
    if (ball.on && (ball.x < -0.2 || ball.x > L + 0.2) && Math.abs(ball.y - W / 2) < 3.8) {
      ctx.save()
      const s = scale
      if (this.turned) ctx.transform(0, -s, s, 0, this.ox, this.oy + L * s)
      else ctx.transform(s, 0, 0, s, this.ox, this.oy)
      this.net(ctx, ball.x > 50 ? 1 : 0, false)
      ctx.restore()
    }

    // --- names
    this.labels.begin()
    const size = clamp(Math.round(scale * 1.35), 10, 14)
    const on = ball.man
    if (on >= 0 && men[on].on) this.name(ctx, men[on], size + 1, true)
    for (let i = 0; i < PLAYERS; i++) if (i !== on && men[i].on && (names || i === selected)) this.name(ctx, men[i], size, false)
  }

  private name(ctx: CanvasRenderingContext2D, man: Man, size: number, strong: boolean) {
    this.labels.put(ctx, man, this.sx(man.x, man.y), this.sy(man.x, man.y) + this.r + size * 1.5, size, strong, this.dpr)
  }

  /** Which way ``face`` (on the pitch) points in the picture. */
  private heading(face: number): number {
    return this.turned ? face - Math.PI / 2 : face
  }

  private man(ctx: CanvasRenderingContext2D, cast: Cast, man: Man, selected: boolean) {
    const { dpr } = this
    const r = this.r * (1 + 0.22 * man.up)
    const x = this.sx(man.x, man.y)
    const y = this.sy(man.x, man.y) - man.up * this.r * 0.5
    const a = this.heading(man.face)
    const on = cast.ball.man === man.i
    if (on || selected) {
      ctx.strokeStyle = selected ? '#ffffff' : 'rgba(255,255,255,0.75)'
      ctx.lineWidth = selected ? 2 : 1.4
      ctx.beginPath()
      ctx.arc(x, y, r + 4.5, 0, Math.PI * 2)
      ctx.stroke()
    }
    // the notch: where he's facing
    ctx.fillStyle = '#ffffff'
    ctx.strokeStyle = 'rgba(8,16,12,0.8)'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(x + Math.cos(a) * r * 1.5, y + Math.sin(a) * r * 1.5)
    ctx.lineTo(x + Math.cos(a - 0.5) * r * 0.98, y + Math.sin(a - 0.5) * r * 0.98)
    ctx.lineTo(x + Math.cos(a + 0.5) * r * 0.98, y + Math.sin(a + 0.5) * r * 0.98)
    ctx.closePath()
    ctx.stroke()
    ctx.fill()
    const token = this.token(cast, man)
    if (!token) return
    const k = r / this.r
    const w = (token.canvas.width / dpr) * k
    const left = x - w / 2
    const top = y - w / 2
    if (k === 1) ctx.drawImage(token.canvas, Math.round(left * dpr) / dpr, Math.round(top * dpr) / dpr, w, w)
    else ctx.drawImage(token.canvas, left, top, w, w)
  }

  /** His disc: the shirt's pattern, a rim and his number. */
  private token(cast: Cast, man: Man): Token | null {
    const kit = cast.kit(man.team)
    if (!kit) return null
    const key = `${man.id}|${man.number}|${man.keeper ? 1 : 0}|${kit.shirt}${kit.second}`
    const had = this.tokens[man.i]
    if (had && had.key === key) return had
    const canvas = document.createElement('canvas')
    const { r, dpr } = this
    const side = Math.ceil((r + 2) * 2 * dpr)
    canvas.width = canvas.height = side
    const ctx = canvas.getContext('2d')!
    ctx.setTransform(dpr, 0, 0, dpr, side / 2, side / 2)
    const inner = r - 1
    ctx.save()
    ctx.beginPath()
    ctx.arc(0, 0, inner, 0, Math.PI * 2)
    ctx.clip()
    const shirt = man.keeper ? kit.keeper.shirt : kit.shirt
    ctx.fillStyle = shirt
    ctx.fillRect(-r, -r, r * 2, r * 2)
    if (!man.keeper) weave(ctx, kit, inner)
    // rounded off a little
    const g = ctx.createRadialGradient(-r * 0.35, -r * 0.45, r * 0.1, 0, 0, r * 1.05)
    g.addColorStop(0, 'rgba(255,255,255,0.24)')
    g.addColorStop(0.55, 'rgba(255,255,255,0)')
    g.addColorStop(1, 'rgba(0,0,0,0.28)')
    ctx.fillStyle = g
    ctx.fillRect(-r, -r, r * 2, r * 2)
    ctx.restore()
    ctx.lineWidth = 1.7
    ctx.strokeStyle = lightness(shirt) > 0.75 ? mix(shirt, '#0c1512', 0.72) : '#ffffff'
    ctx.beginPath()
    ctx.arc(0, 0, inner, 0, Math.PI * 2)
    ctx.stroke()
    ctx.lineWidth = 0.8
    ctx.strokeStyle = 'rgba(6,14,10,0.7)'
    ctx.beginPath()
    ctx.arc(0, 0, inner + 1.2, 0, Math.PI * 2)
    ctx.stroke()
    const ink = man.keeper ? kit.keeper.number : kit.number
    ctx.font = `700 ${Math.round(r * 1.18)}px 'Barlow Condensed', 'Arial Narrow', Arial, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.lineJoin = 'round'
    ctx.lineWidth = Math.max(2, r * 0.24)
    ctx.strokeStyle = lightness(ink) > 0.5 ? 'rgba(10,14,20,0.82)' : 'rgba(255,255,255,0.9)'
    ctx.strokeText(String(man.number), 0, r * 0.06)
    ctx.fillStyle = ink
    ctx.fillText(String(man.number), 0, r * 0.06)
    return (this.tokens[man.i] = { canvas, key })
  }

  /** A soft streak behind a man at a sprint. */
  private trail(ctx: CanvasRenderingContext2D, man: Man) {
    const hard = clamp((man.speed - 5.2) / 3, 0, 1)
    const long = this.r * (1.6 + 2.6 * hard)
    const a = this.heading(Math.atan2(man.vy, man.vx))
    const c = Math.cos(a)
    const s = Math.sin(a)
    ctx.save()
    ctx.transform(c, s, -s, c, this.sx(man.x, man.y), this.sy(man.x, man.y))
    ctx.globalAlpha = 0.16 + 0.4 * hard
    ctx.drawImage(this.comet, -long - this.r * 0.4, -this.r * 0.85, long + this.r * 0.4, this.r * 1.7)
    ctx.restore()
  }

  /** Where the ball has just come from: a line that fades. */
  private way(ctx: CanvasRenderingContext2D, cast: Cast) {
    if (!cast.ball.on || cast.ball.man >= 0) return
    const { past, head } = this
    ctx.strokeStyle = '#ffffff'
    ctx.lineCap = 'round'
    for (let n = 0; n < PAST - 1; n++) {
      const a = ((head + n) % PAST) * 3
      const b = ((head + n + 1) % PAST) * 3
      const xa = this.sx(past[a], past[a + 1])
      const ya = this.sy(past[a], past[a + 1]) - past[a + 2] * this.scale * 0.4
      const xb = this.sx(past[b], past[b + 1])
      const yb = this.sy(past[b], past[b + 1]) - past[b + 2] * this.scale * 0.4
      const d = Math.abs(xa - xb) + Math.abs(ya - yb)
      if (d < 0.4 || d > 90) continue
      const fade = 1 - n / PAST
      ctx.globalAlpha = 0.42 * fade * fade
      ctx.lineWidth = Math.max(1, this.scale * 0.34 * fade)
      ctx.beginPath()
      ctx.moveTo(xa, ya)
      ctx.lineTo(xb, yb)
      ctx.stroke()
    }
    ctx.globalAlpha = 1
    ctx.lineCap = 'butt'
  }

  private drawBall(ctx: CanvasRenderingContext2D, cast: Cast) {
    const { ball } = cast
    const { scale } = this
    const r = clamp(scale * 0.5, 3.6, 7)
    let x = this.sx(ball.x, ball.y)
    let y = this.sy(ball.x, ball.y)
    const z = Math.max(0, ball.z)
    if (ball.man >= 0) {
      // somebody's: at the edge of his token, on the side it's on, not hidden under him
      const man = cast.men[ball.man]
      const mx = this.sx(man.x, man.y)
      const my = this.sy(man.x, man.y)
      const far = Math.hypot(x - mx, y - my)
      const a = far > scale * 0.3 ? Math.atan2(y - my, x - mx) : this.heading(man.face)
      const out = Math.max(far, this.r + r * 0.35)
      x = mx + Math.cos(a) * out
      y = my + Math.sin(a) * out
    }
    ctx.globalAlpha = ball.show * 0.4
    ctx.fillStyle = '#04100a'
    ctx.beginPath()
    ctx.arc(x + z * scale * 0.18, y + r * 0.3 + z * scale * 0.12, r * (0.95 + 0.04 * z), 0, Math.PI * 2)
    ctx.fill()
    ctx.globalAlpha = ball.show
    this.ballPicture.draw(ctx, ball, x, y - z * scale * 0.4, r * (1 + Math.min(0.9, z * 0.07)), this.dpr, 1, 0)
    ctx.globalAlpha = 1
  }

  /** The player under a tap at (``x``, ``y``) in the picture, or null. */
  hit(cast: Cast, x: number, y: number): number | null {
    let best: number | null = null
    let near = Math.max(24, 3 * this.scale)
    for (let i = 0; i < PLAYERS; i++) {
      const man = cast.men[i]
      if (!man.on) continue
      const d = Math.hypot(this.sx(man.x, man.y) - x, this.sy(man.x, man.y) - y)
      if (d < near) {
        near = d
        best = i
      }
    }
    return best
  }

  /** The font has arrived: write the numbers again. */
  reset() {
    this.tokens.fill(null)
  }
}

/** A shirt's pattern on a disc of radius ``r``. */
function weave(ctx: CanvasRenderingContext2D, kit: Kit, r: number) {
  ctx.fillStyle = kit.second
  switch (kit.pattern) {
    case 'stripes':
      for (let i = -2; i <= 2; i += 2) ctx.fillRect((i - 0.5) * r * 0.4, -r, r * 0.4, 2 * r)
      break
    case 'pinstripes':
      for (let i = -3; i <= 3; i++) ctx.fillRect(i * r * 0.29 - 0.4, -r, 0.9, 2 * r)
      break
    case 'hoops':
      for (let i = -2; i <= 2; i += 2) ctx.fillRect(-r, (i - 0.5) * r * 0.4, 2 * r, r * 0.4)
      break
    case 'halves':
      ctx.fillRect(0, -r, r, 2 * r)
      break
    case 'sleeves':
      ctx.fillRect(-r, -r, r * 0.42, 2 * r)
      ctx.fillRect(r * 0.58, -r, r * 0.42, 2 * r)
      break
    case 'sash':
      ctx.save()
      ctx.rotate(Math.PI / 4)
      ctx.fillRect(-r * 0.27, -r * 1.5, r * 0.54, r * 3)
      ctx.restore()
      break
    case 'band':
      ctx.fillRect(-r, -r * 0.34, 2 * r, r * 0.68)
      break
    default:
      break
  }
}

/** A streak that fades out to the left. */
function comet(): HTMLCanvasElement {
  const canvas = document.createElement('canvas')
  canvas.width = 96
  canvas.height = 32
  const ctx = canvas.getContext('2d')!
  const g = ctx.createLinearGradient(0, 0, 96, 0)
  g.addColorStop(0, 'rgba(255,255,255,0)')
  g.addColorStop(1, 'rgba(255,255,255,0.9)')
  ctx.fillStyle = g
  ctx.beginPath()
  ctx.moveTo(0, 16)
  ctx.quadraticCurveTo(60, 4, 96, 1)
  ctx.lineTo(96, 31)
  ctx.quadraticCurveTo(60, 28, 0, 16)
  ctx.fill()
  return canvas
}
