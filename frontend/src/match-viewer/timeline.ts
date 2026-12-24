// The match time on screen. The server says what should be showing and how fast it's going (Sync);
// this carries the picture there smoothly, through pauses, changes of speed and of pace, and stops it
// on a goal until the server moves it on. It also keeps the goal being shown (goal.ts), and says when
// the ball has been seen to go in: the banner, the score and the commentary wait for that.

import { findRelease, inNetAt, restAt, startGoal, type GoalMoment } from './goal'
import type { GoalInfo } from './protocol'
import type { Tape } from './track'

// The server's word on what should be on screen: match time ``shown`` at ``wall``
// (performance.now()), moving on at ``rate`` match seconds per real second unless stopped.
export interface Sync {
  shown: number
  wall: number
  rate: number
  moving: boolean
  holdAt: number | null // the picture stops here (a goal) until the server moves it on
}

// What the picture is showing of a goal, for the banner and the scoreboard: the goal whose
// ball is in the net (the banner's), and the goal on its way that must not be counted yet.
export interface GoalView {
  banner: GoalInfo | null
  unseenT: number | null
}

/** What the page knows of the match that the picture needs to keep time. */
export interface Going {
  holding: GoalInfo | null
  playRate: number
  highlights: boolean
  going: boolean // not stopped by the player
}

const STEER = 4 // per second: how quickly the picture closes a gap to the server's timeline
const LEAST = 0.3 // of the match's pace: as slow as it goes while the server catches up with it

export class Timeline {
  /** The match time on screen, or null before there's anything to show. */
  pt: number | null = null
  dm = 0 // match seconds since the last picture
  rate = 9 // match seconds a real second, smoothed
  fresh = true // it has jumped: nothing carries over
  goal: GoalMoment | null = null
  holding = false // on the goal now
  banner: GoalInfo | null = null
  unseenT: number | null = null
  private lastGoalT = -1 // the goal last started, so one is never shown twice
  private cut = -1
  private readonly infos = new Map<number, GoalInfo>()

  /** Go straight to ``t``. */
  jump(t: number | null) {
    this.pt = t
    this.fresh = true
  }

  /** Move on to ``now`` (milliseconds), ``dt`` seconds after the last picture. */
  step(now: number, dt: number, tape: Tape, sync: Sync | null, state: Going) {
    const { frames } = tape
    if (!frames.length) return
    const newest = frames[frames.length - 1].t
    // the tape has been changed for another: straight to where it starts
    if (tape.cut !== this.cut) this.pt = tape.start ?? frames[0].t
    let pt = this.pt ?? frames[0].t
    const was = pt
    const first = this.pt === null
    if (sync) {
      // Follow the server's timeline: it carries on from what's on screen through pauses and
      // speed changes, so the picture moves on smoothly and never skips ahead.
      let target = sync.shown + (sync.moving ? ((now - sync.wall) / 1000) * sync.rate : 0)
      // Stopped (a goal, a pause) a little ahead of us: run on to it at the match's rate
      // instead of easing in, which would take a second or more to cover the last bit.
      if (sync.moving) pt += dt * sync.rate
      else if (pt < target) pt = Math.min(pt + dt * sync.rate, target)
      if (sync.holdAt !== null) {
        // Stop on a goal rather than running past it before the server says to hold.
        target = Math.min(target, sync.holdAt)
        pt = Math.min(pt, sync.holdAt)
      }
      const gap = target - pt
      // Far out (a highlight, or a tab that was hidden): go straight there.
      if (gap > Math.max(3, 2 * sync.rate) || gap < -Math.max(8, 2 * sync.rate)) pt = target
      else {
        pt += gap * Math.min(1, dt * STEER)
        // Ahead of the server, which has slowed down or stopped since it last said: never backwards.
        const least = was + (sync.moving ? dt * sync.rate * LEAST : 0)
        if (pt < least) pt = sync.holdAt === null ? least : Math.max(was, Math.min(least, sync.holdAt))
      }
      this.rate += (sync.rate - this.rate) * (first ? 1 : Math.min(1, dt * 5))
    } else {
      // An older server: play on at the match's rate, staying a little behind the newest
      // frame and jumping ahead if we fall far behind.
      const rate = state.highlights ? Math.min(state.playRate, 18) : state.playRate
      if (state.going) pt += dt * rate
      const lag = 0.3 * rate
      if (!state.highlights && pt < newest - Math.max(3, 4 * lag)) pt = newest - lag
      this.rate = rate
    }
    pt = Math.min(Math.max(pt, frames[0].t), newest)
    this.dm = first ? 0 : pt - was
    // never a jump of more than the rate can explain
    this.fresh = this.fresh || first || tape.cut !== this.cut || this.dm < -0.5 || this.dm > 2 + 3 * this.rate * Math.max(dt, 0.05)
    this.cut = tape.cut
    if (this.fresh) this.dm = 0
    this.pt = pt
    this.watchGoal(pt, dt, tape, sync, state)
  }

  /** The picture has been drawn: the next one carries on from it. */
  drawn() {
    this.fresh = false
  }

  /** A goal: when the picture reaches it, the ball is carried over the line into the net and held
   * there until the restart is shown. The banner waits for the ball. */
  private watchGoal(pt: number, dt: number, tape: Tape, sync: Sync | null, state: Going) {
    if (state.holding) this.infos.set(state.holding.t, state.holding)
    const upcoming = sync?.holdAt ?? state.holding?.t ?? null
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
