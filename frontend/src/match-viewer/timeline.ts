// The match time on screen. The server says what should be showing, and how fast the match goes from
// there (Sync); this carries the picture along with it smoothly, through pauses, changes of speed and
// of pace, and stops it on a goal until the server moves it on. It also keeps the goal being shown
// (goal.ts), and says when the ball has been seen to go in: the banner, the score and the commentary
// wait for that.

import { findRelease, inNetAt, restAt, startGoal, type GoalMoment } from './goal'
import type { Pace } from './pace'
import type { GoalInfo } from './protocol'
import { clamp } from './rig/pose'
import type { Tape } from './track'

// The server's word on what should be on screen: match time ``shown`` at ``wall``
// (performance.now()), going on from there at the match's pace, ``speed`` times over, unless stopped.
export interface Sync {
  shown: number
  wall: number
  speed: number
  pace: Pace
  moving: boolean
  holdAt: number | null // the picture stops here (a goal) until the server moves it on
}

// What the picture is showing of a goal, for the banner and the scoreboard: the goal whose
// ball is in the net (the banner's), and the goal on its way that must not be counted yet.
export interface GoalView {
  banner: GoalInfo | null
  unseenT: number | null
}

const STEER = 4 // per second: how quickly the picture closes a gap to where the server has it
const LEAST = 0.3 // of its proper speed: as slow as it goes while the server catches up with it
const MOST = 2.5 // ...and as fast, catching up with the server
const FAR = 2 // real seconds: further than this from where it should be, it goes straight there
const SOON = 0.55 // real seconds ahead that the camera goes by

export class Timeline {
  /** The match time on screen, or null before there's anything to show. */
  pt: number | null = null
  dm = 0 // match seconds since the last picture
  rate = 9 // match seconds a real second
  /** How fast it will be going in a moment: the camera has moved in or out by the time it is. */
  soon = 9
  fresh = true // it has jumped: nothing carries over
  goal: GoalMoment | null = null
  holding = false // on the goal now
  banner: GoalInfo | null = null
  unseenT: number | null = null
  private speed = 1 // the player's, taken up over a moment for what's drawn by it
  private lastGoalT = -1 // the goal last started, so one is never shown twice
  private cut = -1
  private readonly infos = new Map<number, GoalInfo>()

  /** Move on to ``now`` (milliseconds), ``dt`` seconds after the last picture. ``holding``: the goal the
   * server has stopped on. */
  step(now: number, dt: number, tape: Tape, sync: Sync, holding: GoalInfo | null) {
    const { frames } = tape
    if (!frames.length) return
    const { pace, speed, holdAt } = sync
    const first = this.pt === null
    // the tape has been changed for another: straight to where it starts
    const cut = tape.cut !== this.cut
    const was = cut || this.pt === null ? (tape.start ?? frames[0].t) : this.pt
    // Where it should be by now: the server's timeline carries on from what's on screen through pauses
    // and changes of speed, so the picture moves on smoothly and never skips ahead. It stops on a goal
    // rather than running past it before the server says to hold.
    let target = sync.moving ? pace.after(sync.shown, ((now - sync.wall) / 1000) * speed) : sync.shown
    if (holdAt !== null) target = Math.min(target, holdAt)
    const behind = pace.seconds(was, target) / speed // real seconds
    const far = Math.abs(behind) > FAR // a highlight, or a tab that was hidden
    let pt = target
    if (!far) {
      // Real seconds of the match to go on by. Moving, it's as long as the picture took and a little
      // more or less to close the gap, but never backwards when it's ahead of a server that has just
      // stopped or slowed down. Stopped a little way ahead of us, it runs on to there and no further.
      const on = sync.moving ? clamp(dt + (behind - dt) * Math.min(1, dt * STEER), dt * LEAST, dt * MOST) : clamp(behind, 0, dt)
      pt = pace.after(was, on * speed)
      if (holdAt !== null) pt = Math.max(was, Math.min(pt, holdAt))
    }
    pt = clamp(pt, frames[0].t, frames[frames.length - 1].t)
    this.dm = first ? 0 : pt - was
    this.fresh = this.fresh || first || cut || (far && Math.abs(this.dm) > 0.5)
    this.cut = tape.cut
    if (this.fresh) this.dm = 0
    this.pt = pt
    this.speed += (speed - this.speed) * (first ? 1 : Math.min(1, dt * 5))
    this.rate = pace.at(pt) * this.speed
    this.soon = pace.at(pace.after(pt, SOON * this.speed)) * this.speed
    this.watchGoal(pt, dt, tape, sync, holding)
  }

  /** The picture has been drawn: the next one carries on from it. */
  drawn() {
    this.fresh = false
  }

  /** A goal: when the picture reaches it, the ball is carried over the line into the net and held
   * there until the restart is shown. The banner waits for the ball. */
  private watchGoal(pt: number, dt: number, tape: Tape, sync: Sync, holding: GoalInfo | null) {
    if (holding) this.infos.set(holding.t, holding)
    const upcoming = sync.holdAt ?? holding?.t ?? null
    let { goal } = this
    if (goal && (pt < goal.t - 0.5 || (goal.releaseT !== null && pt >= goal.releaseT && goal.u >= restAt(goal)))) goal = null // over, or gone back before it
    if (upcoming !== null && Math.abs(upcoming - this.lastGoalT) > 0.05 && pt >= upcoming - 0.02) {
      goal = startGoal(tape.frames, upcoming)
      this.lastGoalT = upcoming
    } else if (goal) goal.u += dt
    if (goal && goal.releaseT === null) goal.releaseT = findRelease(goal, tape.frames)
    this.goal = goal
    this.holding = goal !== null && pt >= goal.t - 0.02 && (goal.releaseT === null || pt < goal.releaseT)
    this.banner = null
    this.unseenT = null
    if (goal && goal.u < inNetAt(goal)) this.unseenT = goal.t
    else if (!goal && upcoming !== null && Math.abs(upcoming - this.lastGoalT) > 0.05) this.unseenT = upcoming
    if (goal && this.holding && goal.u >= inNetAt(goal) && pt <= goal.t + 0.25) this.banner = this.infos.get(goal.t) ?? null
  }
}
