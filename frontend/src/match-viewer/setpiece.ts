// Taking a kick from a dead ball: a corner, a free kick, a goal kick, a penalty, a kick-off. The engine
// walks the taker onto the ball's spot and has him strike it from there. This gives him what he does
// about it: he bends to set the ball down, backs away to his mark, waits, and runs up round to the
// side of his standing foot, so that his boot gets to the ball at the moment the engine kicks it.
// Where he is meanwhile is worked out round the ball, so he never walks through it.

import { type Act, type Dead } from './acts'
import type { Cast, Man, Scene } from './bodies'
import { PITCH_LENGTH, PITCH_WIDTH } from './pitch'
import * as pose from './rig/pose'
import { TWO_PI, clamp, smooth } from './rig/pose'

export const Stage = {
  come: 0, // on his way, where the engine has him
  set: 1, // bending to put the ball down
  back: 2, // walking back to his mark
  wait: 3,
  run: 4,
} as const
type Stages = (typeof Stage)[keyof typeof Stage]

/** How far off the ball he stands (metres, as drawn), and how far round to the side of his standing
 * foot (radians): a few paces, at the 30 to 45 degrees that players come in at. */
interface Mark {
  off: number
  round: number
}
const MARKS: Record<string, Mark> = {
  corner: { off: 3.6, round: 0.6 },
  penalty: { off: 4.8, round: 0.45 },
  goal_kick: { off: 3.9, round: 0.55 },
  kickoff: { off: 1.3, round: 0.2 },
  dangerous_free_kick: { off: 4.4, round: 0.6 },
  quick_free_kick: { off: 1.1, round: 0.3 },
  free_kick: { off: 2.7, round: 0.45 },
}

const CLOSE = 0.64 // metres from the ball he stops at to put it down
const PLACING = 0.85 // seconds that takes him
const WALK = 2.1 // metres a second back to his mark
const RUN = 3.9 // metres a second, on average, up to a ball he's going to hit...
const STEP = 2.7 // ...and to one he'll only pass
const START = 0.25 // seconds to get going
const LAST = 1.55 // how much quicker he is at the ball than on average
const FLAG = 0.75 // radians to either side of a corner flag that he keeps clear of
const QUICK = 8 // match seconds a real second: any faster, and there's no time for a full run-up

/** How far he has got with his run-up, ``x`` of its time gone: from a standstill to his quickest. */
const along = (x: number) => x * x * (3 - LAST + (LAST - 2) * x)

const spot = new Float64Array(3)

export class Taking {
  /** Who's at it (-1: nobody). */
  who = -1
  stage: Stages = Stage.come
  /** The way he'd face now. */
  face = 0
  /** Where the kick is going, as far as he knows. */
  way = 0
  act: Act | null = null
  /** How far on his run-up is (0-1). */
  going = 0
  private t = -1 // the dead ball it belongs to
  private since = 0 // seconds at this stage
  private x = 0 // the ball
  private y = 0
  // where he is from the ball: how far, and which way round
  private r = 0
  private a = 0
  // where he set off from, for the part under way
  private r0 = 0
  private a0 = 0
  private past = 0 // the side of a corner flag he comes by: 1 or -1 (0: not near it)
  private r1 = 0 // his mark, on the way back to it
  private a1 = 0
  private over = false // whether that's on the other side of the flag
  private go = 0 // the match time he starts his run-up
  private end = 0 // seconds the walk back takes

  /** Whether ``man`` is about to kick, or on his way back to his mark for it. */
  busy(man: Man): boolean {
    return this.who === man.i && this.stage !== Stage.come
  }

  /** How much of putting the ball down he has done (0-1). */
  get done(): number {
    return clamp(this.since / PLACING, 0, 1)
  }

  /** On to the moment ``s``. ``who``: the man standing over the ball. ``k``: how fast men's movements
   * go against the match's clock. */
  step(cast: Cast, s: Scene, who: number, k: number) {
    const d = cast.dead
    if (!d || d.kind === 'throw_in' || who < 0) {
      this.who = -1
      this.act = null
      return
    }
    const man = cast.men[who]
    if (who !== this.who || d.t !== this.t || s.fresh) {
      this.who = who
      this.t = d.t
      this.stage = Stage.come
      this.since = 0
      this.a = NaN
      this.past = 0
    }
    this.x = d.x
    this.y = d.y
    cast.track.ball(s.pt, spot)
    const down = Math.hypot(spot[0] - d.x, spot[1] - d.y) < 0.7
    if (down) {
      this.x = spot[0]
      this.y = spot[1]
    }
    const act = (this.act = cast.kickOf(who, s.pt))
    if (act) {
      // the ball's exact place: the engine's record of the kick rounds it off
      if (down) {
        act.x = this.x
        act.y = this.y
      }
      if (!act.set) cast.workOut(act, man, s)
      if (act.face !== null) this.way = act.face
    } else this.way = aim(d, cast.right === d.team)

    const ex = man.ex - this.x
    const ey = man.ey - this.y
    const far = Math.hypot(ex, ey)
    this.since += Math.max(0, s.dm) * k
    const mark = MARKS[d.variant] ?? MARKS[d.kind] ?? MARKS.free_kick
    const brisk = d.kind === 'kickoff' ? 1 : lerpTo(1, 0.6, (s.rate - QUICK) / 14)
    const off = Math.max(1, act && act.kind === 'pass' ? Math.min(mark.off, 2.4) : mark.off) * brisk
    const round = this.side(d, man, mark.round)

    if (Number.isNaN(this.a)) {
      this.a = far > 0.3 ? Math.atan2(ey, ex) : round
      this.r = far
      if (s.fresh && far < CLOSE) {
        // the picture starts here: he's been ready for a while
        this.a = round
        this.r = off
        this.stage = Stage.wait
      }
    }
    const hurt = man.act?.kind === 'fall' // he's still on the grass himself
    const flag = d.kind === 'corner' ? this.flag(d) : NaN
    let bent = false
    if (this.stage === Stage.come && !hurt) {
      if (far > 0.3) this.a = Math.atan2(ey, ex)
      const by = turn(this.a - flag)
      if (far < 2.4 && Math.abs(by) < FLAG) {
        // the flag's in his way: he comes round it
        const x = far > 0.3 ? smooth((2.4 - far) / 1.2) : 1
        this.past ||= Math.sign(by) || 1
        this.a += (this.past * FLAG - by) * x
        bent = true
      }
      // on the spot before the ball was: a step back from it
      this.r = Math.max(far, Math.min(CLOSE, this.r + WALK * Math.max(0, s.dm) * k))
      if (far < CLOSE && down && this.r >= CLOSE) {
        const quick = d.kind === 'kickoff' || d.variant === 'quick_free_kick'
        this.next(quick ? Stage.back : Stage.set)
      }
    }
    if (this.stage === Stage.set && this.since > PLACING) this.next(Stage.back)
    if (this.stage === Stage.back) {
      if (this.end === 0) {
        // that's his mark, even if it's to be another kick than he looked like taking
        this.r1 = off
        this.a1 = this.a0 + turn(round - this.a0)
        this.over = turn(this.a0 - flag) * turn(round - flag) < 0
        this.end = Math.max(0.3, (Math.abs(off - this.r0) + Math.abs(this.a1 - this.a0) * (off + this.r0) * 0.5) / WALK) * (this.over ? 1.4 : 1)
      }
      const x = clamp(this.since / this.end, 0, 1)
      this.r = this.r0 + (this.r1 - this.r0) * smooth(x)
      // past a corner flag only once he's far enough back to be clear of it
      this.a = this.a0 + (this.a1 - this.a0) * (this.over ? smooth((x - 0.35) / 0.65) : smooth(x * 1.15))
      if (x >= 1) {
        this.next(Stage.wait)
        // an arm up: it's coming
        if (d.kind === 'corner') man.sign(3, 1.1, man.look.left ? 1 : -1)
      }
    }
    if (act && this.stage !== Stage.run) this.start(man, act, s, k)
    if (act && this.stage === Stage.run) this.run(man, act, s, k)

    if (this.stage === Stage.come && far >= this.r && !bent) {
      this.face = NaN // he gets there as anybody would
      man.sx = man.sy = 0
      return
    }
    const c = Math.cos(this.a)
    const n = Math.sin(this.a)
    man.sx = this.x + c * this.r - man.ex
    man.sy = this.y + n * this.r - man.ey
    // he backs away from the ball, unless it's round to the other side of it
    const on = Math.atan2(man.vy, man.vx)
    const tb = this.a + Math.PI
    this.face = man.pace > 0.6 && (this.stage === Stage.run || Math.abs(turn(on - this.a)) > 1.1) ? on : tb
  }

  private next(stage: Stages) {
    this.stage = stage
    this.since = 0
    this.r0 = this.r
    this.a0 = this.a
    this.end = 0
  }

  /** Which way round from the ball his mark is: behind it, to the side of his standing foot, and clear
   * of the flag at a corner. */
  private side(d: Dead, man: Man, round: number): number {
    const back = this.way + Math.PI
    let a = back + (man.look.left ? -round : round)
    if (d.kind === 'corner') {
      const flag = this.flag(d)
      if (Math.abs(turn(a - flag)) < FLAG) a = flag + (turn(back - flag) >= 0 ? FLAG : -FLAG)
    }
    return a
  }

  /** Which way round from the ball the flag at that corner is. */
  private flag(d: Dead): number {
    return Math.atan2((d.y > 34 ? PITCH_WIDTH : 0) - this.y, (d.x > 52.5 ? PITCH_LENGTH : 0) - this.x)
  }

  /** Off he goes, if it's time: as long before the kick as the ground he has to cover takes him. */
  private start(man: Man, act: Act, s: Scene, k: number) {
    const ex = act.hx - this.x
    const ey = act.hy - this.y
    const goal = Math.hypot(ex, ey)
    const ground = Math.hypot(this.r - goal, turn(Math.atan2(ey, ex) - this.a) * (this.r + goal) * 0.4)
    const takes = (START + ground / (act.kind === 'pass' ? STEP : RUN)) * Math.max(1, s.rate)
    if (act.t - s.pt > takes) return
    this.next(Stage.run)
    // seen for the first time in the middle of it
    this.go = s.fresh ? act.t - takes : s.pt - Math.max(0, s.dm)
    // on the foot that brings him to the ball right
    man.phase = lands(act) - this.strides(act, s, k) * TWO_PI
  }

  /** How many strides there are left before he swings his leg. */
  private strides(act: Act, s: Scene, k: number): number {
    const time = act.t - this.go
    const x = clamp((s.pt - this.go) / time, 0, 1)
    const swing = clamp(1 + act.from / kickTempo(k, s.rate) / time, x, 1)
    const ground = (along(swing) - along(x)) * Math.max(0.2, this.r0 - CLOSE)
    const real = ((swing - x) * time) / Math.max(1, s.rate)
    if (real < 1e-3) return 0
    const pace = ground / real / Math.sqrt(Math.max(1, s.rate) * s.size)
    return Math.min(real * 2.5, ground / s.size / Math.max(0.3, pose.cycle(pace)))
  }

  /** Along his run-up: from his mark to where his boot meets the ball. */
  private run(man: Man, act: Act, s: Scene, k: number) {
    const x = clamp((s.pt - this.go) / Math.max(1e-3, act.t - this.go), 0, 1)
    const ex = act.hx - this.x
    const ey = act.hy - this.y
    this.going = x
    this.r = this.r0 + (Math.hypot(ex, ey) - this.r0) * along(x)
    // most of the bend is near the end
    this.a = this.a0 + turn(Math.atan2(ey, ex) - this.a0) * x * x * (1.6 - 0.6 * x)
    // his steps come out right
    const left = (act.t - s.pt) / Math.max(1, s.rate)
    const off = turn(lands(act) - this.strides(act, s, k) * TWO_PI - man.phase)
    man.phase += off * Math.min(1, s.dt / Math.max(0.12, left * 0.5))
  }
}

/** The part of his stride he's in as the kick takes over his legs: down on his kicking foot. */
const lands = (act: Act) => (act.side < 0 ? 0 : Math.PI)

/** How fast a kick from a dead ball goes against the match's clock: he has time to hit it properly, so
 * in slow play it goes at about its natural speed. */
export const kickTempo = (k: number, rate: number) => k * lerpTo(0.72, 1, (rate - 4) / 4)

const lerpTo = (a: number, b: number, x: number) => a + (b - a) * clamp(x, 0, 1)

/** ``a`` brought to half a turn either way. */
const turn = (a: number) => Math.atan2(Math.sin(a), Math.cos(a))

/** Where he'd be expected to kick it, before anyone knows. */
function aim(d: Dead, right: boolean): number {
  const goal = right ? PITCH_LENGTH : 0
  const up = right ? 1 : -1
  switch (d.kind) {
    case 'corner':
      return Math.atan2(34 - d.y, goal - up * 7 - d.x)
    case 'goal_kick':
      return right ? 0 : Math.PI
    case 'kickoff':
      return right ? Math.PI : 0 // back to his own side
    default:
      return Math.atan2(34 - d.y, goal - d.x)
  }
}
