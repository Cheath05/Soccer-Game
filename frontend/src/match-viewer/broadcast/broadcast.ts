// The match as television shows it: the pitch from the side, the men drawn front to back with their
// shadows, the ball, the goals, and the name of the man on the ball.

import { sideOf } from '../acts'
import { BallPicture } from '../ball'
import { MEN, PLAYERS, REFEREE, TALL, type Cast } from '../bodies'
import { PITCH_LENGTH, PITCH_WIDTH } from '../pitch'
import type { AimInfo, Kit, Venue } from '../protocol'
import { Labels } from '../labels'
import { clamp, lerp, smooth } from '../rig/pose'
import { Aim } from './aim'
import { Bench, BENCHES } from './bench'
import { Camera } from './camera'
import { Goals } from './goals'
import { DAY, Ground, NIGHT, type Light } from './ground'
import { Radar } from './radar'
import { FLOODS, Sprites, SUN } from './sprites'
import { Stadium } from './stadium'

export interface Look {
  names: boolean
  radar: boolean
  selected: number | null
  me: number | null // the man somebody's playing
  calm: boolean // reduced motion
  aim: AimInfo | null // where his pass or shot would go...
  power: number | null // ...and how full the bar is, while he's winding one up
}

/** The mark of the man somebody's playing. */
const MINE = '#e8ff3c'
const BALL = 0.118 // the ball's radius (metres, at the men's size)

export class Broadcast {
  readonly cam = new Camera()
  readonly goals = new Goals()
  readonly sprites = new Sprites(MEN + BENCHES)
  readonly labels = new Labels()
  private readonly radar = new Radar()
  private readonly aim = new Aim()
  readonly light: Light
  readonly ground: Ground
  private readonly ballPicture = new BallPicture()
  // what's drawn, back to front: men by number, then the ball
  private readonly order = Int16Array.from({ length: MEN + 1 }, (_, i) => i)
  private readonly depth = new Float64Array(MEN + 1)
  // where each man is in the picture, for a tap
  private readonly px = new Float64Array(MEN)
  private readonly py = new Float64Array(MEN)
  private dpr = 2
  /** The man whose name shows: he's on the ball, or was a moment ago. */
  private star = -1
  private goes = 1 // which way the side on the ball is going
  private starFor = 0
  private opens = 0 // seconds that it still shows a kick-off with the whole pitch
  /** How much larger than life the men are drawn. */
  size = 1.3

  stadium: Stadium | null = null
  bench: Bench | null = null
  private readonly seed: number
  private built = '' // what the stadium was built for

  constructor(seed: number, night: boolean) {
    this.seed = seed
    this.light = night ? NIGHT : DAY
    this.ground = new Ground(seed)
    this.sprites.lights = night ? FLOODS : SUN
  }

  /** Build the ground for the club at home (and its visitors), once. */
  build(venue: Venue, kits: [Kit, Kit]) {
    const key = `${venue.size}|${kits[0].shirt}${kits[0].second}|${kits[1].shirt}${kits[1].second}`
    if (key === this.built) return
    this.built = key
    this.stadium = new Stadium(venue, kits, this.light, this.seed)
    this.bench = venue.size >= 0.1 ? new Bench(this.seed, kits) : null
    this.sprites.reset()
  }

  resize(w: number, h: number, dpr: number) {
    this.cam.resize(w, h)
    this.dpr = dpr
  }

  /** Shake the picture: 1 for a goal. */
  shake(amount: number) {
    this.quake = Math.max(this.quake, amount)
  }

  /** Where a place on the pitch is in the picture (fx.ts Place). */
  readonly place = (x: number, y: number, z: number, out: Float64Array) => {
    const k = this.cam.k(y, z)
    out[0] = this.cam.sx(x, k)
    out[1] = this.cam.sy(y, z, k)
    out[2] = k * this.size
  }

  /** Move the camera on, ``dt`` seconds: none when the match is paused, though the radar can still come
   * and go (``real``). ``rate``: match seconds a real second, in a moment; ``held``: the match is stopped
   * on a goal, so it comes in on the men celebrating. */
  step(cast: Cast, dt: number, real: number, rate: number, held: boolean, fresh: boolean, look: Look) {
    const { ball, party } = cast
    this.quake *= Math.exp(-dt * 4.2)
    this.t += dt
    const most = look.calm || this.quake < 0.02 ? 0 : this.quake * (3.5 + this.cam.w / 240)
    this.cam.shakeX = Math.sin(this.t * 53) * most
    this.cam.shakeY = Math.cos(this.t * 61) * most * 0.7
    const end = Math.min(ball.x, PITCH_LENGTH - ball.x)
    const near = clamp((26 - end) / 12, 0, 1) * clamp(1 - Math.abs(ball.y - 34) / 34 + 0.35, 0, 1)
    const star = held && party.u > 0.75 && party.star >= 0 ? cast.men[party.star] : null
    // an attack's last third: the goal is in the picture as well as the ball
    const side = ball.man >= 0 ? sideOf(ball.man) : cast.dead ? cast.dead.team : -1
    if (side >= 0) this.goes = side === cast.right ? 1 : -1
    const left = Math.max(0, this.goes > 0 ? PITCH_LENGTH - ball.x : ball.x)
    const ahead = this.goes * left * 0.36 * smooth((40 - left) / 14)
    // the ball's back on the centre spot after a goal: cut to it, as television does
    const cut = fresh || ball.hop > 35
    const { dead } = cast
    this.opens = dead?.kind === 'kickoff' ? 2.5 : Math.max(0, this.opens - dt)
    let pace = rate
    // a corner or a free kick near goal: it stays for that, however quickly they run to their places
    if (dead && (dead.kind === 'corner' || dead.kind === 'penalty' || dead.variant === 'dangerous_free_kick')) pace = Math.min(rate, 6)
    // everyone's off to his place for a kick-off, or there: the whole pitch
    if (this.opens > 0) pace = Math.max(rate, 13)
    const me = look.me !== null && cast.men[look.me]?.on ? cast.men[look.me] : null
    // somebody's playing him: no further out than has them both in it, and nearer on a screen with room
    // above and below (a tablet), where he'd be small
    this.cam.sees = me && !star ? 16 + 1.32 * Math.abs(me.x - ball.x) : 0
    if (look.me !== null) this.cam.tight = lerp(1, 0.78, clamp((this.cam.h / this.cam.w - 0.5) / 0.2, 0, 1))
    if (me && !star && !held) {
      // him and the ball, from as near as has room for both: it isn't for the pace to say
      const [x, y] = [ball.x * 0.45 + me.x * 0.55, ball.y * 0.45 + me.y * 0.55]
      this.cam.step(dt, 1, x, y, x + (ball.nx - ball.x) / 2, y + (ball.ny - ball.y) / 2, 0, ahead * 0.5, cut, look.calm)
    } else if (star) this.cam.step(dt, 1.5, star.x, star.y - 1, star.x, star.y - 1, 1, 0, fresh, look.calm)
    else this.cam.step(dt, held ? 1.5 : pace, ball.x, ball.y, ball.nx, ball.ny, near, ahead, cut, look.calm)
    // out of the way of a goal's words, and of a shootout's board: there's nothing on it then
    this.radar.step(real, this.cam, look.radar && !held && !cast.script.turns.length, ball)
    // drawn bigger than life, and more so the further off they are: on a phone with the whole pitch in
    // the picture they'd be specks
    this.size = clamp(1.3 + (16 - this.cam.zoom) * 0.055, 1.3, 1.95) + clamp((5.6 - this.cam.zoom) * 0.13, 0, 0.35)
    this.starFor -= dt
    if (ball.man >= 0) {
      this.star = ball.man
      this.starFor = 0.8
    } else if (this.starFor <= 0) this.star = -1
    this.aim.step(dt, look.aim, look.power !== null, cast)
    this.goals.step(dt)
    this.stadium?.step(dt, look.calm)
    this.bench?.step(dt, cast)
  }

  private quake = 0
  private t = 0

  draw(ctx: CanvasRenderingContext2D, cast: Cast, now: number, look: Look) {
    const { cam, dpr, light, order, depth, sprites, size } = this
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.imageSmoothingEnabled = true
    const { stadium } = this
    if (stadium) stadium.behind(ctx, cam)
    this.ground.draw(ctx, cam, light, dpr)
    sprites.begin()
    if (stadium) {
      this.bench?.draw(ctx, cam, stadium, sprites, size, dpr, now, false)
      stadium.around(ctx, cam)
      this.bench?.draw(ctx, cam, stadium, sprites, size, dpr, now, true)
      for (const x of CORNERS) stadium.flag(ctx, cam, x, 0)
    }

    // --- who's where in the picture, back to front
    const { men, ball } = cast
    for (let i = 0; i < MEN; i++) {
      const man = men[i]
      depth[i] = man.y
      const k = cam.k(man.y)
      this.px[i] = man.on ? cam.sx(man.x, k) : -1e4
      this.py[i] = cam.sy(man.y, 0, k)
      const x = this.px[i]
      if (x > -70 && x < cam.w + 70) sprites.ready(man, k * size * dpr, cam.pitch, now, i === look.me || Math.hypot(man.x - ball.x, man.y - ball.y) < CLOSE)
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
    if (look.me !== null) this.aim.draw(ctx, cam, cast.men[look.me], cast, size, MINE)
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
    this.radar.draw(ctx, cam, cast, look.me ?? look.selected, dpr, look.me === null ? null : MINE)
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
    const { cam } = this
    const k = cam.k(ball.y, ball.z)
    const x = cam.sx(ball.x, k)
    const y = cam.sy(ball.y, ball.z + (BALL * this.size) / TALL, k)
    if (x < -20 || x > cam.w + 20 || y < -20) return
    ctx.globalAlpha = ball.show
    this.ballPicture.draw(ctx, ball, x, y, Math.max(BALL * this.size * k, 1.7), this.dpr, cam.sin, cam.cos)
    ctx.globalAlpha = 1
  }

  /** A ring on the grass round the man whose card is open. */
  private selection(ctx: CanvasRenderingContext2D, cast: Cast, look: Look) {
    const i = look.me ?? look.selected
    if (i === null || !cast.men[i]?.on) return
    const man = cast.men[i]
    const k = this.cam.k(man.y) * this.size
    ctx.strokeStyle = i === look.me ? MINE : 'rgba(255,255,255,0.95)'
    ctx.lineWidth = Math.max(1.5, 0.07 * k)
    ctx.beginPath()
    ctx.ellipse(this.px[man.i], this.py[man.i], 0.62 * k, 0.62 * k * this.cam.sin, 0, 0, Math.PI * 2)
    ctx.stroke()
  }

  /** The name of the man on the ball with a marker over him, and everyone's if they're wanted. */
  private names(ctx: CanvasRenderingContext2D, cast: Cast, look: Look) {
    const { cam } = this
    const small = cam.w < 560 ? 11 : 12
    this.labels.begin()
    const on = this.star
    if (on >= 0 && cast.men[on].on) {
      const top = this.name(ctx, cast, on, small + 2, true)
      // the marker, in the shirt's colour, over the name
      if (on !== look.me) this.marker(ctx, this.px[on], top, lerp(4.5, 3.6, cam.out), cast.dots[on])
    }
    // the man somebody's playing always has one, bigger and in a colour of its own
    const { me } = look
    if (me !== null && cast.men[me]?.on) {
      const y = me === on ? this.over(cast, me) - (small + 2) * 1.3 : this.over(cast, me)
      this.marker(ctx, this.px[me], y, 7.5, MINE)
      if (look.power !== null) this.bar(ctx, this.px[me], y - 24, look.power)
    }
    // the nearest to us first: a name that would lie over another is left out
    for (let n = MEN; n >= 0; n--) {
      const i = this.order[n]
      if (i >= PLAYERS || i === on || !cast.men[i].on) continue
      if (look.names || i === look.selected) this.name(ctx, cast, i, small, false)
    }
  }

  /** How full the bar is, over his head where he's being looked at. */
  private bar(ctx: CanvasRenderingContext2D, x: number, y: number, full: number) {
    ctx.fillStyle = 'rgba(8,14,12,0.82)'
    ctx.beginPath()
    ctx.roundRect(x - 31, y - 4.5, 62, 9, 4.5)
    ctx.fill()
    ctx.fillStyle = full > 0.9 ? '#ff5d4a' : full > 0.6 ? '#ffc93c' : '#35d07f'
    ctx.beginPath()
    ctx.roundRect(x - 29, y - 2.5, Math.max(5, 58 * full), 5, 2.5)
    ctx.fill()
  }

  /** An arrow pointing down at (``x``, ``y``), ``s`` half as wide as it is. */
  private marker(ctx: CanvasRenderingContext2D, x: number, y: number, s: number, colour: string) {
    ctx.fillStyle = colour
    ctx.strokeStyle = 'rgba(8,14,12,0.8)'
    ctx.lineWidth = 1.2
    ctx.beginPath()
    ctx.moveTo(x - s, y - s * 1.5)
    ctx.lineTo(x + s, y - s * 1.5)
    ctx.lineTo(x, y)
    ctx.closePath()
    ctx.stroke()
    ctx.fill()
  }

  /** Just over ``i``'s head, in the picture. */
  private over(cast: Cast, i: number): number {
    const man = cast.men[i]
    const k = this.cam.k(man.y) * this.size
    return this.py[i] - Math.max(1.55, 1.95 + man.up) * k * this.cam.cos - 1
  }

  /** ``i``'s name over his head; returns the top of it. */
  private name(ctx: CanvasRenderingContext2D, cast: Cast, i: number, font: number, strong: boolean): number {
    const x = this.px[i]
    const man = cast.men[i]
    const y = this.over(cast, i)
    const top = y - font * 1.3
    if (x < -40 || x > this.cam.w + 40) return top
    this.labels.put(ctx, man, x, y, font, strong, this.dpr)
    return top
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

const CLOSE = 4 // metres from the ball: whoever's this near it is painted for every picture
const CORNERS = [0, PITCH_LENGTH]
/** Where the goals come in the order, back to front: their far posts and their near ones. */
const GOAL_LINES = [30.3, 37.75]
