// The live picture: what the page puts in its canvas. It keeps time, moves the men, and draws them as
// television would or from above. It knows nothing of React or of the server, so it can also be
// stepped by hand (a replay, a test).

import { sideOf } from './acts'
import { Cast, type Scene } from './bodies'
import { Broadcast, type Look } from './broadcast/broadcast'
import { chanceClip, goalClip, type Clip } from './clips'
import { cueOf, feelOf, missOf, type Cue } from './cues'
import { debugAt, drawDebug } from './debug'
import { Fx } from './fx'
import type { PlayerInfo, Snapshot } from './pitch'
import { Legs } from './legs'
import type { Action, DebugSnapshot, GoalInfo, Kit, OwnInfo, Venue } from './protocol'
import { chance } from './rig/look'
import { clamp, smooth } from './rig/pose'
import type { ViewChoice } from './settings'
import { Tactical } from './tactical'
import { Timeline, type Sync } from './timeline'
import { contact, Tape } from './track'

const KEEP = 60 // match seconds of tape kept behind the picture

/** What the page knows that the picture needs. */
export interface Match {
  holding: GoalInfo | null // the goal the server has stopped on
  lineup: PlayerInfo[]
  kits: [Kit, Kit]
  venue: Venue
  stopped: boolean // paused by the player: nothing moves
  over: boolean // the final whistle, or an instant result: nothing more is coming
  mine: number // the side the player manages
  own?: OwnInfo | null // the man somebody's playing
}

export class Show {
  readonly time = new Timeline()
  readonly cast: Cast
  readonly tv: Broadcast
  readonly board: Tactical
  view: ViewChoice = 'broadcast'
  /** The engine's debug snapshots, when the overlay is on (tactical view only). */
  debug: DebugSnapshot[] | null = null
  readonly look: Look = { names: false, radar: true, selected: null, me: null, calm: false, aim: null, power: null }
  /** The legs of the man somebody's playing (legs.ts), and how full his bar is (null: it isn't up). */
  legs: Legs | null = null
  power: number | null = null
  guides = true
  private veil = 0 // how dark it still is after a cut to a set piece
  private readonly scene: Scene = { pt: 0, dm: 0, dt: 0, rate: 9, still: false, held: 0, size: 1.3, fresh: true, goal: null, holding: false }
  private readonly tape: Tape
  private now = 0
  readonly fx: Fx
  /** Told of each moment as it's seen: the page plays its sounds. ``loud`` (0-1): quieter when the
   * match is racing by. */
  onCue: ((cue: Cue, loud: number) => void) | null = null
  /** Given each goal and big chance once it's over, to be seen again. */
  onClip: ((clip: Clip) => void) | null = null
  /** How worked up the ground is (0-1). */
  roar = 0.2
  private readonly replay: boolean // seen before: no words, no cheering
  private readonly id: number
  private returned = false // from a replay, which has had the camera
  private due: { t: number; shot: (Action & { k: 'shot' }) | null; cut: number; clip: Clip | null } | null = null
  private hitT = -1
  private told = -Infinity // what's happened up to here has had its say
  private shot: (Action & { k: 'shot' }) | null = null
  private readonly joy = [0, 0] // seconds each side's supporters have left of a goal
  private last = 0 // the side that had the ball last
  private w = 800
  private h = 450
  private dpr = 1
  private lineup: PlayerInfo[] = []

  /** ``id``: the fixture's, which decides the light and the wear on the pitch. ``live``: for a replay,
   * the match it comes from, in whose ground it's shown. */
  constructor(tape: Tape, id: number, live: Show | null = null) {
    this.tape = tape
    this.id = id
    this.replay = live !== null
    this.cast = new Cast(tape)
    this.tv = live?.tv ?? new Broadcast(id, chance(id, 41) < 0.5)
    this.board = live?.board ?? new Tactical(this.tv.ground, this.tv.light, this.tv.labels)
    this.fx = live?.fx ?? new Fx()
  }

  /** A picture of these frames in the same ground, from ``start``. */
  again(frames: Snapshot[], actions: Action[], start: number): Show {
    const tape = new Tape()
    tape.restart(frames, actions, start)
    this.change()
    return new Show(tape, this.id, this)
  }

  /** Nothing in it moved in the last picture. */
  get still(): boolean {
    return this.scene.still
  }

  /** The replay's over: carry on from where this was. */
  back() {
    this.change()
    this.returned = true
  }

  private change() {
    this.tv.sprites.reset()
    this.tv.goals.reset()
    this.board.reset()
    this.fx.clear()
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
  step(now: number, dt: number, sync: Sync, match: Match) {
    const { time, cast, scene: s, tv } = this
    cast.dress(match.lineup, match.kits)
    tv.build(match.venue, match.kits)
    time.step(now, dt, this.tape, sync, match.holding)
    s.pt = time.pt ?? 0
    s.dm = time.dm
    s.dt = dt
    s.rate = time.rate
    s.still = match.stopped && !time.holding && Math.abs(time.dm) < 1e-4
    s.held = time.holding && time.dm < 1e-4 ? dt : 0
    s.size = tv.size
    s.fresh = time.fresh
    s.goal = time.goal
    s.holding = time.holding
    const { legs } = this
    cast.track.own = legs && match.own ? legs : null
    if (legs && time.pt !== null) legs.step(s.pt, s.dm, s.fresh, match.own ?? null, this.engineHas)
    if (legs && s.fresh) this.veil = 1
    this.veil = Math.max(0, this.veil - dt * 4.5)
    this.look.aim = legs && this.guides && !s.still && !s.held ? (match.own?.aim ?? null) : null
    this.look.power = this.power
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
      if (!this.replay) this.due = { t: g.t, shot: null, cut: this.tape.cut, clip: goalClip(this.tape, g.t, match.holding, match) }
    }
    this.hear(s.pt, match)
    this.keep(s.pt, match)
    this.fx.step(moved, this.h)
    this.crowd(moved)
    tv.cam.tight = this.replay ? 0.82 : 1
    tv.step(cast, moved, dt, time.soon, time.holding, time.fresh || this.returned, this.look)
    this.returned = false
    this.board.step(cast, s.still ? 0 : dt, time.fresh)
    this.lineup = match.lineup
    time.drawn()
  }

  private readonly engineHas = (i: number, t: number, out: Float64Array) => this.cast.track.engine(i, t, out)

  /** Everything recorded since the last picture, as it's seen: its sounds, words and turf. */
  private hear(pt: number, match: Match) {
    const { mine } = match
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
      if (a.k === 'shot') {
        this.shot = a
        // what comes after it isn't on the tape yet, but the tape may be changed for another
        const clip = this.replay || a.shootout ? null : chanceClip(this.tape, a, match)
        if (clip) this.due = { t: a.t + 4, shot: a, cut: this.tape.cut, clip }
      }
      if (a.k === 'pen' && a.scored && this.shot) this.tv.goals.hit(a.x > 52.5 ? 1 : 0, this.shot.aim[0], this.shot.aim[1], 18)
      if (a.k === 'goal' && Math.abs(this.hitT - a.t) < 0.06) continue
      if (rate > 13 && (a.k === 'pass' || a.k === 'header' || a.k === 'claim' || a.k === 'duel')) continue
      const cue = cueOf(a, this.shot, mine)
      const { me } = this.look
      if (me === null) this.cue(cue, loud, a)
      else {
        // it's his own part in it that's felt
        const feel = feelOf(a, cue?.haptic ?? null, me)
        if (cue) this.cue({ ...cue, haptic: feel }, loud, a)
        else if (feel) this.onCue?.({ sounds: [], pop: null, shake: 0, haptic: feel, turf: 0, x: a.x, y: a.y }, loud)
      }
    }
    // a shot gone past the goal
    const { calls } = this.cast.script
    for (let c = calls.length - 1; c >= 0 && calls[c].t > this.told; c--) {
      if (calls[c].kind === 'miss' && calls[c].t <= pt && this.shot?.outcome === 'off') this.cue(missOf(this.shot), loud, this.shot)
    }
    this.told = pt
  }

  /** A goal or a big chance is over: hand it on, to be watched again. */
  private keep(pt: number, match: Match) {
    const { due, tape, time } = this
    if (!due || (tape.cut === due.cut && !match.over && (pt < due.t || time.holding))) return
    this.due = null
    const clip = (due.shot && tape.cut === due.cut && chanceClip(tape, due.shot, match)) || due.clip
    if (clip) this.onClip?.(clip)
  }

  private cue(cue: Cue | null, loud: number, a: Action) {
    if (!cue) return
    const { tv, fx, cast } = this
    if (cue.turf) fx.turf(cue.x, cue.y, cue.turf)
    if (this.replay) {
      cue.sounds = cue.sounds.filter((n) => n.sound === 'kick' || n.sound === 'thud' || n.sound === 'net')
      cue.haptic = null
      this.onCue?.(cue, loud * 0.8)
      return
    }
    this.onCue?.(cue, loud)
    if (cue.shake) tv.shake(cue.shake)
    if (cue.pop) fx.say(cue.pop, cast.colour(cue.pop.team), cue.pop.who >= 0 ? (cast.men[cue.pop.who]?.name ?? '') : '', this.w, this.h, this.dpr)
    if (a.k === 'pen' && a.scored && a.winner < 0) this.joy[sideOf(a.p)] = 2
    const team = a.k === 'goal' ? a.team : a.k === 'pen' ? a.winner : -1
    if (team < 0) return
    this.joy[team] = 7
    this.joy[1 - team] = 0
    tv.bench?.goal(team)
    if (tv.stadium) tv.stadium.scarves[team] = 1
    const kit = cast.kit(team)
    if (team === 0 && kit && !this.look.calm) fx.confetti(this.w, this.h, [kit.shirt, kit.second, '#ffffff', kit.shirt])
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
      if (this.veil > 0.01) {
        ctx.fillStyle = `rgba(4,7,10,${(0.9 * smooth(this.veil)).toFixed(3)})`
        ctx.fillRect(0, 0, this.w, this.h)
      }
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
