// The live picture: what the page puts in its canvas. It keeps time, moves the men, and draws them as
// television would or from above. It knows nothing of React or of the server, so it can also be
// stepped by hand (a replay, a test).

import { Broadcast, type Look } from './broadcast/broadcast'
import { Cast, type Scene } from './bodies'
import { debugAt, drawDebug } from './debug'
import type { PlayerInfo } from './pitch'
import type { DebugSnapshot, Kit, Venue } from './protocol'
import { chance } from './rig/look'
import { Tactical } from './tactical'
import { Timeline, type Going, type Sync } from './timeline'
import type { Tape } from './track'

const KEEP = 60 // match seconds of tape kept behind the picture

/** What the page knows that the picture needs. */
export interface Match extends Going {
  lineup: PlayerInfo[]
  kits: [Kit, Kit]
  venue: Venue
  stopped: boolean // paused by the player: nothing moves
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
  private hitT = -1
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
    if (this.view === 'broadcast') this.tv.resize(w, h, dpr)
    else this.board.resize(w, h, dpr, upright)
  }

  /** On to ``now`` (milliseconds), ``dt`` seconds after the last picture. */
  step(now: number, dt: number, sync: Sync | null, match: Match) {
    const { time, cast, scene: s, tv } = this
    if (!this.tape.frames.length) return
    time.step(now, dt, this.tape, sync, match)
    cast.dress(match.lineup, match.kits)
    tv.build(match.venue, match.kits)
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
    // into the net
    const g = time.goal
    if (g && g.u >= g.approach && this.hitT !== g.t) {
      this.hitT = g.t
      tv.goals.hit(g.line > 50 ? 1 : 0, g.cross[1], g.cross[2], 18)
    }
    tv.step(cast, s.still ? 0 : dt, time.rate, time.fresh, this.look)
    this.board.step(cast, s.still ? 0 : dt, time.fresh)
    this.lineup = match.lineup
    time.drawn()
  }

  draw(ctx: CanvasRenderingContext2D) {
    if (this.view === 'broadcast') {
      this.tv.draw(ctx, this.cast, this.now, this.look)
      return
    }
    this.board.draw(ctx, this.cast, this.look.names, this.look.selected)
    const dbg = this.debug && debugAt(this.debug, this.time.pt ?? 0)
    if (dbg) drawDebug(ctx, this.board, this.cast, dbg, this.lineup)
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
