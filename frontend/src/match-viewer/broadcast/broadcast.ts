// The match as television shows it: the pitch from the side, the men drawn front to back with their
// shadows, the ball, the goals, and the name of the man on the ball.

import { MEN, PLAYERS, REFEREE, TALL, type Cast } from '../bodies'
import { PITCH_LENGTH, PITCH_WIDTH } from '../draw'
import type { Kit, Venue } from '../protocol'
import { PANELLED } from '../rig/figure'
import { M, tones, TONES, type Paint, rgb } from '../rig/kit'
import { clamp, lerp } from '../rig/pose'
import { Raster } from '../rig/raster'
import { Camera } from './camera'
import { Goals } from './goals'
import { DAY, Ground, NIGHT, type Light } from './ground'
import { Labels } from './labels'
import { FLOODS, Sprites, SUN } from './sprites'
import { Stadium } from './stadium'

export interface Look {
  names: boolean
  selected: number | null
  calm: boolean // reduced motion
}

const BALL = 0.118 // the ball's radius (metres, at the men's size)
const BALL_CELL = 40

/** A ball's own colours. */
const BALL_PAINT: Paint = (() => {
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

export class Broadcast {
  readonly cam = new Camera()
  readonly goals = new Goals()
  readonly sprites = new Sprites()
  readonly labels = new Labels()
  readonly light: Light
  private readonly ground: Ground
  private readonly ballCell = document.createElement('canvas')
  private readonly ballCtx = this.ballCell.getContext('2d')!
  private readonly ballRaster = new Raster(BALL_CELL, BALL_CELL, 3)
  private readonly axes = new Float64Array(9)
  // what's drawn, back to front: men by number, then the ball
  private readonly order = Int16Array.from({ length: MEN + 1 }, (_, i) => i)
  private readonly depth = new Float64Array(MEN + 1)
  // where each man is in the picture, for a tap
  private readonly px = new Float64Array(MEN)
  private readonly py = new Float64Array(MEN)
  private dpr = 2
  /** How much larger than life the men are drawn. */
  size = 1.3

  stadium: Stadium | null = null
  private readonly seed: number
  private built = '' // what the stadium was built for

  constructor(seed: number, night: boolean) {
    this.seed = seed
    this.light = night ? NIGHT : DAY
    this.ground = new Ground(seed)
    this.sprites.lights = night ? FLOODS : SUN
    this.ballCell.width = this.ballCell.height = BALL_CELL
  }

  /** Build the ground for the club at home (and its visitors), once. */
  build(venue: Venue, kits: [Kit, Kit]) {
    const key = `${venue.size}|${kits[0].shirt}${kits[0].second}|${kits[1].shirt}${kits[1].second}`
    if (key === this.built) return
    this.built = key
    this.stadium = new Stadium(venue, kits, this.light, this.seed)
  }

  resize(w: number, h: number, dpr: number) {
    this.cam.resize(w, h)
    this.dpr = dpr
  }

  /** Move the camera on. */
  step(cast: Cast, dt: number, rate: number, fresh: boolean, look: Look) {
    const { ball } = cast
    const end = Math.min(ball.x, PITCH_LENGTH - ball.x)
    const near = clamp((26 - end) / 12, 0, 1) * clamp(1 - Math.abs(ball.y - 34) / 34 + 0.35, 0, 1)
    this.cam.step(dt, rate, ball.x, ball.y, this.vx(cast, dt), this.vy(cast, dt), near, fresh, look.calm)
    this.size = clamp(1.3 + (16 - this.cam.zoom) * 0.055, 1.3, 1.95)
    this.goals.step(dt)
    this.stadium?.step(dt)
  }

  private bx = 0
  private by = 0
  private sx = 0
  private sy = 0
  private vx(cast: Cast, dt: number): number {
    if (dt > 0) this.sx += (clamp((cast.ball.x - this.bx) / dt, -60, 60) - this.sx) * Math.min(1, dt * 4)
    this.bx = cast.ball.x
    return this.sx
  }
  private vy(cast: Cast, dt: number): number {
    if (dt > 0) this.sy += (clamp((cast.ball.y - this.by) / dt, -40, 40) - this.sy) * Math.min(1, dt * 4)
    this.by = cast.ball.y
    return this.sy
  }

  draw(ctx: CanvasRenderingContext2D, cast: Cast, now: number, look: Look) {
    const { cam, dpr, light, order, depth, sprites, size } = this
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.imageSmoothingEnabled = true
    const { stadium } = this
    if (stadium) stadium.behind(ctx, cam)
    this.ground.draw(ctx, cam, light, dpr)
    if (stadium) {
      stadium.around(ctx, cam)
      for (const x of CORNERS) stadium.flag(ctx, cam, x, 0)
    }

    // --- who's where in the picture, back to front
    const { men, ball } = cast
    sprites.begin()
    for (let i = 0; i < MEN; i++) {
      const man = men[i]
      depth[i] = man.y
      const k = cam.k(man.y)
      this.px[i] = man.on ? cam.sx(man.x, k) : -1e4
      this.py[i] = cam.sy(man.y, 0, k)
      const x = this.px[i]
      if (x > -70 && x < cam.w + 70) sprites.ready(man, k * size * dpr, cam.pitch, now)
    }
    depth[MEN] = ball.y + (ball.man >= 0 ? 0.02 : 0)
    for (let i = 1; i <= MEN; i++) {
      const d = order[i]
      let j = i - 1
      while (j >= 0 && depth[order[j]] > depth[d]) {
        order[j + 1] = order[j]
        j--
      }
      order[j + 1] = d
    }

    // --- shadows, under everybody
    ctx.globalAlpha = light.night ? 0.5 : 0.36
    for (let i = 0; i < MEN; i++) {
      const x = this.px[i]
      if (x < -90 || x > cam.w + 90) continue
      sprites.drawShadow(ctx, men[i], x, this.py[i], cam.k(men[i].y) * size * dpr, dpr, cam.sin)
    }
    if (ball.on && !ball.hands) this.ballShadow(ctx, cast)
    ctx.globalAlpha = 1

    this.selection(ctx, cast, look)
    // --- the men, the ball and the goals, front to back of the stand
    let next = 0
    for (const at of GOAL_LINES) {
      while (next <= MEN && depth[order[next]] < at) this.one(ctx, cast, order[next++], dpr)
      for (let end = 0; end < 2; end++) {
        if (at === GOAL_LINES[0]) this.goals.behind(ctx, cam, end)
        else this.goals.front(ctx, cam, end)
      }
    }
    while (next <= MEN) this.one(ctx, cast, order[next++], dpr)
    if (stadium) for (const x of CORNERS) stadium.flag(ctx, cam, x, PITCH_WIDTH)
    this.names(ctx, cast, look)
  }

  private one(ctx: CanvasRenderingContext2D, cast: Cast, i: number, dpr: number) {
    if (i === MEN) {
      if (cast.ball.on && !cast.ball.hands) this.drawBall(ctx, cast)
      return
    }
    const x = this.px[i]
    if (x < -70 || x > this.cam.w + 70) return
    const man = cast.men[i]
    const k = this.cam.k(man.y) * this.size
    this.sprites.draw(ctx, man, x, this.py[i] - man.up * k * this.cam.cos, k * dpr, dpr)
  }

  private ballShadow(ctx: CanvasRenderingContext2D, cast: Cast) {
    const { ball } = cast
    const { cam } = this
    const k = cam.k(ball.y)
    const r = BALL * this.size * k * (1 + Math.min(0.8, ball.z * 0.08))
    const [lx, ly] = this.light.night ? [0, 0] : SUN[0]
    ctx.fillStyle = '#000'
    ctx.beginPath()
    ctx.ellipse(cam.sx(ball.x + ball.z * lx, k), cam.sy(ball.y + ball.z * ly, 0, k), r * 1.15, r * 1.15 * cam.sin + 0.3, 0, 0, Math.PI * 2)
    ctx.fill()
  }

  private drawBall(ctx: CanvasRenderingContext2D, cast: Cast) {
    const { ball } = cast
    const { cam, axes, dpr } = this
    const lift = (BALL * this.size) / TALL
    const k = cam.k(ball.y, ball.z)
    const x = cam.sx(ball.x, k)
    const y = cam.sy(ball.y, ball.z + lift, k)
    const r = Math.max(BALL * this.size * k, 1.7)
    if (x < -20 || x > cam.w + 20 || y < -20) return
    ctx.globalAlpha = ball.show
    // rolling: the panels go over the way it's going
    const c = Math.cos(ball.roll)
    const s = Math.sin(ball.roll)
    const dx = Math.cos(ball.way)
    const dy = Math.sin(ball.way)
    this.axis(0, dx * c, dy * c, -s)
    this.axis(3, -dy, dx, 0)
    this.axis(6, dx * s, dy * s, c)
    const px = Math.min(r * dpr, BALL_CELL / 2 - 2)
    const raster = this.ballRaster
    raster.begin(px, BALL_CELL / 2, BALL_CELL / 2)
    raster.ellipsoid(0, 0, 0, axes, 1, 1, 1, M.white, 1, PANELLED)
    raster.end(BALL_PAINT, 0.9)
    this.ballCtx.putImageData(raster.image(), 0, 0)
    const w = (BALL_CELL * r) / px
    ctx.drawImage(this.ballCell, x - w / 2, y - w / 2, w, w)
    ctx.globalAlpha = 1
  }

  /** One of the ball's axes, from the pitch to the painter's right, down and toward us. */
  private axis(i: number, x: number, y: number, z: number) {
    const { cam, axes } = this
    axes[i] = x
    axes[i + 1] = y * cam.sin - z * cam.cos
    axes[i + 2] = y * cam.cos + z * cam.sin
  }

  /** A ring on the grass round the man whose card is open. */
  private selection(ctx: CanvasRenderingContext2D, cast: Cast, look: Look) {
    if (look.selected === null || !cast.men[look.selected]?.on) return
    const man = cast.men[look.selected]
    const k = this.cam.k(man.y) * this.size
    ctx.strokeStyle = 'rgba(255,255,255,0.95)'
    ctx.lineWidth = Math.max(1.5, 0.07 * k)
    ctx.beginPath()
    ctx.ellipse(this.px[man.i], this.py[man.i], 0.62 * k, 0.62 * k * this.cam.sin, 0, 0, Math.PI * 2)
    ctx.stroke()
  }

  /** The name of the man on the ball with a marker over him, and everyone's if they're wanted. */
  private names(ctx: CanvasRenderingContext2D, cast: Cast, look: Look) {
    const { cam } = this
    const small = cam.w < 560 ? 11 : 12
    for (let n = 0; n <= MEN; n++) {
      const i = this.order[n]
      if (i >= PLAYERS || i === cast.ball.man) continue
      if (!look.names && i !== look.selected) continue
      this.name(ctx, cast, i, small, false)
    }
    const on = cast.ball.man
    if (on < 0 || !cast.men[on].on) return
    const man = cast.men[on]
    const top = this.name(ctx, cast, on, small + 2, true)
    // the marker, in the shirt's colour, over the name
    const x = this.px[on]
    const s = lerp(4.5, 3.6, cam.out)
    ctx.fillStyle = cast.colour(man.team)
    ctx.strokeStyle = 'rgba(8,14,12,0.8)'
    ctx.lineWidth = 1.2
    ctx.beginPath()
    ctx.moveTo(x - s, top - s * 1.5)
    ctx.lineTo(x + s, top - s * 1.5)
    ctx.lineTo(x, top)
    ctx.closePath()
    ctx.stroke()
    ctx.fill()
  }

  /** ``i``'s name over his head; returns the top of it. */
  private name(ctx: CanvasRenderingContext2D, cast: Cast, i: number, font: number, strong: boolean): number {
    const x = this.px[i]
    const man = cast.men[i]
    if (x < -40 || x > this.cam.w + 40) return this.py[i]
    const k = this.cam.k(man.y) * this.size
    const y = this.py[i] - Math.max(1.55, 1.95 + man.up) * k * this.cam.cos - 1
    this.labels.draw(ctx, man, x, y, font, strong, this.dpr)
    return y - font * 1.3
  }

  /** The man under a tap at (``x``, ``y``) in the picture, or null. */
  hit(cast: Cast, x: number, y: number): number | null {
    let best: number | null = null
    let near = 1
    for (let i = 0; i < REFEREE; i++) {
      if (!cast.men[i].on) continue
      const k = this.cam.k(cast.men[i].y) * this.size
      const reach = Math.max(24, 1.1 * k)
      const d = Math.hypot(x - this.px[i], (y - (this.py[i] - 0.85 * k * this.cam.cos)) * 0.8) / reach
      if (d < near) {
        near = d
        best = i
      }
    }
    return best
  }
}

const CORNERS = [0, PITCH_LENGTH]
/** Where the goals come in the order, back to front: their far posts and their near ones. */
const GOAL_LINES = [30.3, 37.75]
