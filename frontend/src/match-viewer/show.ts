// The live picture: what the page puts in its canvas. It keeps time, moves the men, and draws them as
// television would or from above. It knows nothing of React or of the server, so it can also be
// stepped by hand (a replay, a test).

import { sideOf } from './acts'
import { Cast, type Scene } from './bodies'
import { Broadcast, type Look } from './broadcast/broadcast'
import { cueOf, missOf, type Cue } from './cues'
import { debugAt, drawDebug } from './debug'
import { Fx } from './fx'
import type { PlayerInfo } from './pitch'
import type { Action, DebugSnapshot, Kit, Venue } from './protocol'
import { chance } from './rig/look'
import { clamp, smooth } from './rig/pose'
import { Tactical } from './tactical'
import { Timeline, type Going, type Sync } from './timeline'
import { contact, type Tape } from './track'

const KEEP = 60 // match seconds of tape kept behind the picture

/** What the page knows that the picture needs. */
export interface Match extends Going {
  lineup: PlayerInfo[]
  kits: [Kit, Kit]
  venue: Venue
  stopped: boolean // paused by the player: nothing moves
  mine: number // the side the player manages
}

export type View = 'broadcast' | 'tactical'

export class Show {
  readonly time = new Timeline()
  readonly cast: Cast
  readonly tv: Broadcast
  readonly board: Tactical
  view: View = 'broadcast'
  /** The engine's debug snapshots, when the overlay is on (tactical view only). */
  debug: DebugSnapshot[] | null = null
  readonly look: Look = { names: false, radar: true, selected: null, calm: false }
  private readonly scene: Scene = { pt: 0, dm: 0, dt: 0, rate: 9, still: false, held: 0, size: 1.3, fresh: true, goal: null, holding: false }
  private readonly tape: Tape
  private now = 0
  readonly fx = new Fx()
  /** Told of each moment as it's seen: the page plays its sounds. ``loud`` (0-1): quieter when the
   * match is racing by. */
  onCue: ((cue: Cue, loud: number) => void) | null = null
  /** How worked up the ground is (0-1). */
  roar = 0.2
  private hitT = -1
  private told = -Infinity // what's happened up to here has had its say
  private shot: (Action & { k: 'shot' }) | null = null
  private readonly joy = [0, 0] // seconds each side's supporters have left of a goal
  private last = 0 // the side that had the ball last
  private w = 800
  private h = 450
  private dpr = 1
  private lineup: PlayerInfo[] = []

  /** ``id``: the fixture's, which decides the light and the wear on the pitch. */
  constructor(tape: Tape, id: number) {
    this.tape = tape
    this.cast = new Cast(tape)
    this.tv = new Broadcast(id, chance(id, 41) < 0.5)
    this.board = new Tactical(this.tv.ground, this.tv.light, this.tv.labels)
  }

  /** ``upright``: a phone held upright, where the pitch from above stands on end. */
  resize(w: number, h: number, dpr: number, upright: boolean) {
    this.w = w
    this.h = h
    this.dpr = dpr
    if (this.view === 'broadcast') this.tv.resize(w, h, dpr)
    else this.board.resize(w, h, dpr, upright)
  }

  /** On to ``now`` (milliseconds), ``dt`` seconds after the last picture. */
  step(now: number, dt: number, sync: Sync | null, match: Match) {
    const { time, cast, scene: s, tv } = this
    cast.dress(match.lineup, match.kits)
    tv.build(match.venue, match.kits)
    if (!this.tape.frames.length) {
      // nothing from the match yet: the ground, waiting
      this.now += dt
      tv.step(cast, dt, 9, false, true, this.look)
      return
    }
    time.step(now, dt, this.tape, sync, match)
    s.pt = time.pt ?? 0
    s.dm = time.dm
    s.dt = dt
    s.rate = time.rate
    s.still = match.stopped && !time.holding && Math.abs(time.dm) < 1e-4
    s.held = time.holding && time.dm < 1e-4 ? dt : 0
    s.size = tv.size
    s.fresh = time.fresh
    s.goal = time.goal
    s.holding = time.holding && (match.holding !== null || (sync?.holdAt ?? null) !== null)
    cast.step(s)
    if (!s.still) this.now += dt
    const moved = s.still ? 0 : dt
    // into the net
    const g = time.goal
    if (g && g.u >= g.approach && this.hitT !== g.t) {
      this.hitT = g.t
      tv.goals.hit(g.line > 50 ? 1 : 0, g.cross[1], g.cross[2], 18)
      const scored = this.tape.actions.find((a) => a.k === 'goal' && Math.abs(a.t - g.t) < 0.06)
      if (scored) this.cue(cueOf(scored, this.shot, match.mine), 1, scored)
    }
    this.hear(s.pt, match.mine)
    this.fx.step(moved, this.h)
    this.crowd(moved)
    tv.step(cast, moved, time.rate, time.holding, time.fresh, this.look)
    this.board.step(cast, s.still ? 0 : dt, time.fresh)
    this.lineup = match.lineup
    time.drawn()
  }

  /** Everything recorded since the last picture, as it's seen: its sounds, words and turf. */
  private hear(pt: number, mine: number) {
    const { actions } = this.tape
    if (this.time.fresh) {
      this.told = pt
      this.fx.clear()
      return
    }
    if (pt <= this.told) return
    // racing by: only what matters is heard, and more quietly
    const { rate } = this.time
    const loud = clamp(1.25 - rate / 34, 0.45, 1)
    let i = actions.length
    while (i > 0 && actions[i - 1].t > this.told - 0.3) i--
    for (; i < actions.length; i++) {
      const a = actions[i]
      const t = contact(a)
      if (t <= this.told || t > pt) continue
      if (a.k === 'shot') this.shot = a
      if (a.k === 'goal' && Math.abs(this.hitT - a.t) < 0.06) continue
      if (rate > 13 && (a.k === 'pass' || a.k === 'header' || a.k === 'claim' || a.k === 'duel')) continue
      this.cue(cueOf(a, this.shot, mine), loud, a)
    }
    // a shot gone past the goal
    const { calls } = this.cast.script
    for (let c = calls.length - 1; c >= 0 && calls[c].t > this.told; c--) {
      if (calls[c].kind === 'miss' && calls[c].t <= pt && this.shot?.outcome === 'off') this.cue(missOf(this.shot), loud, this.shot)
    }
    this.told = pt
  }

  private cue(cue: Cue | null, loud: number, a: Action) {
    if (!cue) return
    const { tv, fx, cast } = this
    this.onCue?.(cue, loud)
    if (cue.turf) fx.turf(cue.x, cue.y, cue.turf)
    if (cue.shake) tv.shake(cue.shake)
    if (cue.pop) fx.say(cue.pop, cast.colour(cue.pop.team), cue.pop.who >= 0 ? (cast.men[cue.pop.who]?.name ?? '') : '', this.w, this.dpr)
    if (a.k !== 'goal') return
    this.joy[a.team] = 7
    this.joy[1 - a.team] = 0
    tv.bench?.goal(a.team)
    if (tv.stadium) tv.stadium.scarves[a.team] = 1
    const kit = cast.kit(a.team)
    if (a.team === 0 && kit && !this.look.calm) fx.confetti(this.w, this.h, [kit.shirt, kit.second, '#ffffff', kit.shirt])
  }

  /** How worked up both sets of supporters are: with their own side's attack, and for a goal. */
  private crowd(dt: number) {
    const { cast, tv, joy } = this
    const { ball } = cast
    if (ball.man >= 0) this.last = sideOf(ball.man)
    const side = this.last
    const gone = side === cast.right ? ball.x : 105 - ball.x
    let danger = smooth((gone - 60) / 36) * (1 - 0.35 * smooth((Math.abs(ball.y - 34) - 14) / 18))
    const { dead } = cast
    if (dead && dead.team === side && (dead.kind === 'corner' || dead.kind === 'penalty')) danger = Math.max(danger, 0.75)
    if (cast.script.flight(this.time.pt ?? 0)?.shot) danger = 1
    let most = 0
    for (let t = 0; t < 2; t++) {
      joy[t] = Math.max(0, joy[t] - dt)
      const want = joy[t] > 0 ? 1 : joy[1 - t] > 0 ? 0.03 : t === side ? 0.1 + 0.5 * danger : 0.1 + 0.16 * danger
      if (tv.stadium) tv.stadium.noise[t] += (want - tv.stadium.noise[t]) * Math.min(1, dt * (want > tv.stadium.noise[t] ? 2.6 : 0.8))
      most = Math.max(most, joy[t] > 0 ? (t ? 0.55 : 1) : (t === side ? danger : 0) * (t ? 0.55 : 0.8))
    }
    const roar = 0.2 + 0.7 * most
    this.roar += (roar - this.roar) * Math.min(1, dt * (roar > this.roar ? 2.2 : 0.7))
  }

  draw(ctx: CanvasRenderingContext2D) {
    const { fx, look } = this
    if (this.view === 'broadcast') {
      this.tv.draw(ctx, this.cast, this.now, look)
      fx.drawTurf(ctx, this.tv.place)
      fx.draw(ctx, this.w, this.h, this.tv.place, look.calm)
      return
    }
    this.board.draw(ctx, this.cast, look.names, look.selected)
    const dbg = this.debug && debugAt(this.debug, this.time.pt ?? 0)
    if (dbg) drawDebug(ctx, this.board, this.cast, dbg, this.lineup)
    fx.draw(ctx, this.w, this.h, this.board.place, look.calm)
  }

  /** The page's fonts have arrived: write the names and numbers again. */
  fonts() {
    this.tv.labels.reset()
    this.board.reset()
  }

  /** Let go of what's long gone. The last stretch is kept, for a replay. */
  forget() {
    const t = (this.time.pt ?? 0) - KEEP
    this.tape.forget(t)
    this.cast.script.forget(t)
  }

  /** The player under a tap. */
  hit(x: number, y: number): number | null {
    return this.view === 'broadcast' ? this.tv.hit(this.cast, x, y) : this.board.hit(this.cast, x, y)
  }
}
