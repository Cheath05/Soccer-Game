// After a goal, while the picture holds on it: the scorer goes off toward the corner, his team-mates
// after him, the rest of his side throw their arms up and the other side's heads go down. The match is
// stopped meanwhile, so all of it is moved here and eased back to where the engine has everyone once
// play goes on. Pictures only.

import { sideOf } from './acts'
import { Do, PLAYERS, type Cast, type Man, type Scene } from './bodies'

const NONE = 0
const HERO = 1
const JOINS = 2
const CHEERS = 3
const DOWN = 4

export class Party {
  /** Real seconds since the ball was in the net, or -1 when there's nothing on. */
  u = -1
  private t = -1
  private hero = -1
  private style = 0
  private over = 0 // real seconds since play went on
  private readonly role = new Int8Array(PLAYERS)
  private readonly wait = new Float64Array(PLAYERS)
  private readonly tx = new Float64Array(PLAYERS)
  private readonly ty = new Float64Array(PLAYERS)

  get on(): boolean {
    return this.u >= 0
  }

  /** The man they're all after, or -1. */
  get star(): number {
    return this.u >= 0 ? this.hero : -1
  }

  /** The ball's in the net: ``team`` has scored, through ``scorer`` (-1, or the other side's man, for
   * an own goal), at the goal on x = ``line``. */
  begin(cast: Cast, t: number, team: number, scorer: number, line: number) {
    if (this.t === t) return
    this.t = t
    this.u = 0
    this.over = 0
    const { men } = cast
    const own = scorer < 0 || sideOf(scorer) !== team
    let hero = own ? -1 : scorer
    if (hero < 0) {
      // an own goal: whoever is nearest makes the most of it
      let best = Infinity
      for (let i = team * 11; i < team * 11 + 11; i++) {
        const d = Math.hypot(men[i].x - line, men[i].y - 34)
        if (men[i].on && !men[i].keeper && d < best) {
          best = d
          hero = i
        }
      }
    }
    this.hero = hero
    const lead = hero >= 0 ? men[hero] : null
    this.style = lead ? lead.look.habit % 4 : 0
    this.role.fill(NONE)
    for (let i = 0; i < PLAYERS; i++) this.role[i] = sideOf(i) === team ? CHEERS : DOWN
    if (!lead) return
    // off toward the corner on his side
    const cx = line > 52 ? line - 4 : 4
    const cy = lead.y > 31 ? 63 : 5
    const far = Math.hypot(cx - lead.x, cy - lead.y)
    const run = Math.min(far, own ? 3 : 9.5)
    this.role[hero] = HERO
    this.tx[hero] = lead.x + ((cx - lead.x) / Math.max(0.1, far)) * run
    this.ty[hero] = lead.y + ((cy - lead.y) / Math.max(0.1, far)) * run
    this.wait[hero] = 0.1
    // the nearest four go after him
    for (let n = 0; n < 4; n++) {
      let best = -1
      let near = 34
      for (let i = team * 11; i < team * 11 + 11; i++) {
        if (this.role[i] !== CHEERS || !men[i].on || men[i].keeper) continue
        const d = Math.hypot(men[i].x - this.tx[hero], men[i].y - this.ty[hero])
        if (d < near) {
          near = d
          best = i
        }
      }
      if (best < 0) break
      this.role[best] = JOINS
      const round = -0.5 + n * 1.35
      this.tx[best] = this.tx[hero] + Math.cos(round) * 1.35
      this.ty[best] = this.ty[hero] + Math.sin(round) * 1.35
      this.wait[best] = 0.2 + 0.12 * n
    }
    for (let i = 0; i < PLAYERS; i++) {
      if (this.role[i] === CHEERS || this.role[i] === DOWN) {
        this.wait[i] = 0.15 + ((i * 7) % 5) * 0.11
        const toward = this.role[i] === CHEERS && !men[i].keeper ? 4 : 1.2 + (i % 3)
        const a = this.role[i] === CHEERS ? Math.atan2(this.ty[hero] - men[i].y, this.tx[hero] - men[i].x) : men[i].face + 2.4
        this.tx[i] = men[i].x + Math.cos(a) * toward
        this.ty[i] = men[i].y + Math.sin(a) * toward
      }
    }
  }

  stop(cast: Cast) {
    if (this.u < 0) return
    this.u = -1
    for (let i = 0; i < PLAYERS; i++) cast.men[i].mx = cast.men[i].my = cast.men[i].mvx = cast.men[i].mvy = 0
  }

  /** Move everyone on. ``held``: the picture is still holding on the goal. */
  step(cast: Cast, s: Scene, held: boolean) {
    if (this.u < 0) return
    this.u += s.dt
    if (!held) this.over += s.dt
    for (let i = 0; i < PLAYERS; i++) {
      const man = cast.men[i]
      if (!man.on) continue
      if (held) this.go(man, i, s.dt)
      else {
        // back to where the match has him
        const k = Math.exp(-s.dt * 2.6)
        man.mx *= k
        man.my *= k
        man.mvx = man.mvy = 0
      }
    }
    if (this.over > 2.2) this.stop(cast)
  }

  private go(man: Man, i: number, dt: number) {
    const late = this.u - this.wait[i]
    if (late < 0) return
    const dx = this.tx[i] - man.ex - man.mx
    const dy = this.ty[i] - man.ey - man.my
    const far = Math.hypot(dx, dy)
    const role = this.role[i]
    const top = role === HERO ? 6.4 : role === JOINS ? 6.8 : role === CHEERS ? 2.4 : 1.1
    const brake = role === HERO && this.style === 0 ? 3.2 : 7
    const v = far < 0.05 ? 0 : Math.min(top, Math.sqrt(2 * brake * far))
    const wx = far > 0 ? (dx / far) * v : 0
    const wy = far > 0 ? (dy / far) * v : 0
    const most = 13 * dt
    const ax = wx - man.mvx
    const ay = wy - man.mvy
    const a = Math.hypot(ax, ay)
    const k = a > most ? most / a : 1
    man.mvx += ax * k
    man.mvy += ay * k
    man.mx += man.mvx * dt
    man.my += man.mvy * dt
  }

  /** What man ``i`` is doing for it, and which way he'd face (NaN: nothing, he's left to his job). */
  job(cast: Cast, man: Man): number {
    const i = man.i
    if (this.u < this.wait[i] || i >= PLAYERS) return NaN
    const role = this.role[i]
    const hero = this.hero >= 0 ? cast.men[this.hero] : null
    const left = Math.hypot(this.tx[i] - man.x, this.ty[i] - man.y)
    const going = Math.atan2(man.vy, man.vx)
    if (this.over > 0.9 && role !== DOWN) return NaN
    if (role === HERO) {
      if (this.over === 0 && this.style === 0 && (man.doing === Do.knees || (left < 2.6 && this.u > 0.5))) {
        cast.doing(man, Do.knees)
        return man.face
      }
      const there = left < 0.5 || this.over > 0
      cast.doing(man, there ? (this.style === 2 ? Do.leap : Do.arms) : this.style === 2 ? Do.free : Do.wings)
      // he turns to the camera's stand when he gets there
      return there ? Math.PI * 0.5 : going
    }
    if (role === JOINS && hero) {
      const there = left < 0.6 || this.over > 0
      cast.doing(man, there ? (i % 3 === 0 ? Do.leap : Do.hug) : i % 2 ? Do.arms : Do.free)
      return there ? Math.atan2(hero.y - man.y, hero.x - man.x) : going
    }
    if (role === CHEERS) {
      cast.doing(man, man.look.habit % 3 === 0 ? Do.leap : Do.arms)
      return hero ? Math.atan2(hero.y - man.y, hero.x - man.x) : man.face
    }
    if (role === DOWN) {
      if (this.over > 1.6) return NaN
      cast.doing(man, Do.down)
      return man.pace > 0.6 ? going : man.face
    }
    return NaN
  }
}
