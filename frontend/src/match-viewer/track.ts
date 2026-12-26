// What the picture has of the match: the engine's frames and what the players did, and how to read
// any moment between them. At high speed the server thins the frames out; what players did says where
// the ball was kicked and where it was met, so it still goes from boot to boot.

import type { Snapshot } from './pitch'
import type { Action } from './protocol'

const TICK = 0.1 // the engine's step (match seconds): the ball reaches a man in the step after the action
const FASTEST = 40 // metres a second: a ball that covers the ground quicker is being carried...
const FLIGHT = 4 // ...unless it was kicked in the last few seconds

/** The frames and actions to hand, oldest first. */
export class Tape {
  frames: Snapshot[] = []
  actions: Action[] = []
  /** How many actions have been let go of, so a reader can keep its place. */
  gone = 0
  /** Goes up when the picture starts again somewhere else, and where (null: at the first frame). */
  cut = 0
  start: number | null = null
  /** How much of it is only what's coming (a match somebody plays in): the last frames and actions, as
   * they'll be if he does no more than he's doing. */
  private guessed: [frames: number, actions: number] = [0, 0]
  /** Goes up when what was coming has been taken back, to be told again. */
  told = 0

  /** ``coming``: what's next, as far as anybody can say, in place of what was said before. */
  add(frames: Snapshot[], actions: Action[], coming?: { frames: Snapshot[]; actions: Action[] }) {
    const [f, a] = this.guessed
    if (f || a) {
      this.frames.length -= f
      this.actions.length -= a
      this.told++
    }
    for (const one of frames) this.frames.push(one)
    for (const one of actions) this.actions.push(one)
    this.guessed = [coming?.frames.length ?? 0, coming?.actions.length ?? 0]
    if (!coming) return
    for (const one of coming.frames) this.frames.push(one)
    for (const one of coming.actions) this.actions.push(one)
  }

  /** How many actions have happened, counting those let go of: any after them are only coming. */
  get sure(): number {
    return this.gone + this.actions.length - this.guessed[1]
  }

  /** Start again from here (a highlight, a jump), with ``start`` on screen. */
  restart(frames: Snapshot[], actions: Action[], start: number | null = null) {
    this.gone += this.actions.length
    this.guessed = [0, 0]
    this.cut++
    this.start = start
    this.frames = frames
    this.actions = actions
  }

  /** Let go of what's older than ``t``. */
  forget(t: number) {
    let n = 0
    while (n < this.frames.length - 2 && this.frames[n + 1].t < t) n++
    if (n) this.frames.splice(0, n)
    n = 0
    while (n < this.actions.length && this.actions[n].t < t) n++
    if (n) this.actions.splice(0, n)
    this.gone += n
  }
}

/** When action ``a`` is seen: a kick, a challenge and the final whistle at their own time, and a ball
 * that's met (a touch, a header, a save) a step later. */
export function contact(a: Action): number {
  const now = a.k === 'taken' || a.k === 'duel' || a.k === 'period' || (a.k === 'pass' && !a.headed) || (a.k === 'shot' && !a.header)
  return now ? a.t : a.t + TICK
}

/** Whether the ball is where action ``a`` happened, at its ``contact``. */
function onBall(a: Action): boolean {
  switch (a.k) {
    case 'pass':
    case 'receive':
    case 'touch':
    case 'header':
    case 'claim':
    case 'shot':
    case 'save':
    case 'block':
      return true
    default:
      return false
  }
}

const height = (a: Action) => (a.k === 'save' ? a.z : 0)

export class Track {
  readonly tape: Tape
  /** Somebody who's moved by the picture itself (legs.ts): his index, and where he is. */
  own: { i: number; where: (t: number, out: Float64Array) => boolean } | null = null
  private at = 0 // the frame last found: the next one asked for is nearly always close by

  constructor(tape: Tape) {
    this.tape = tape
  }

  /** The last frame at or before ``t`` (the first, if there's none). */
  index(t: number): number {
    const f = this.tape.frames
    let k = this.at
    if (k >= f.length) k = f.length - 1
    if (k < 0) k = 0
    if (f.length > k + 24 && f[k + 24].t < t) {
      let hi = f.length - 1
      while (k < hi) {
        const mid = (k + hi + 1) >> 1
        if (f[mid].t <= t) k = mid
        else hi = mid - 1
      }
    }
    while (k > 0 && f[k].t > t) k--
    while (k < f.length - 1 && f[k + 1].t <= t) k++
    this.at = k
    return k
  }

  /** The newest match time there is. */
  get newest(): number {
    const f = this.tape.frames
    return f.length ? f[f.length - 1].t : 0
  }

  /** Where the ball is at ``t``, into ``out`` (x, y, z). */
  ball(t: number, out: Float64Array) {
    const f = this.tape.frames
    const k = this.index(t)
    const a = f[k]
    const b = f[Math.min(k + 1, f.length - 1)]
    let t0 = a.t
    let x0 = a.ball[0]
    let y0 = a.ball[1]
    let z0 = a.ball[2]
    let t1 = b.t
    let x1 = b.ball[0]
    let y1 = b.ball[1]
    let z1 = b.ball[2]
    const list = this.tape.actions
    if (b.t - a.t > TICK * 1.1) {
      for (let i = this.since(a.t - TICK); i < list.length && list[i].t < b.t; i++) {
        const act = list[i]
        if (!onBall(act)) continue
        const when = contact(act)
        if (when > t0 && when <= t) {
          t0 = when
          x0 = act.x
          y0 = act.y
          z0 = height(act)
        } else if (when > t && when < t1) {
          t1 = when
          x1 = act.x
          y1 = act.y
          z1 = height(act)
        }
      }
    } else {
      // A save is made between two of the engine's steps, and the second has the ball on its way off
      // his gloves: it goes up to them first.
      for (let i = this.since(a.t - TICK * 1.6); i < list.length && list[i].t < b.t; i++) {
        const act = list[i]
        if (act.k !== 'save') continue
        const when = contact(act)
        if (Math.abs(when - a.t) < TICK / 2) {
          x0 = act.x
          y0 = act.y
          z0 = act.z
        } else if (Math.abs(when - b.t) < TICK / 2) {
          x1 = act.x
          y1 = act.y
          z1 = act.z
        }
      }
    }
    let s = t1 > t0 ? Math.min(1, Math.max(0, (t - t0) / (t1 - t0))) : 1
    // carried to where play starts again: it's put down there, and doesn't slide across the pitch
    if (s < 1 && Math.hypot(x1 - x0, y1 - y0) > 1.5 + FASTEST * (t1 - t0) && !this.kicked(b.t)) s = 0
    out[0] = x0 + (x1 - x0) * s
    out[1] = y0 + (y1 - y0) * s
    out[2] = z0 + (z1 - z0) * s
  }

  /** Whether the last thing done with the ball before ``t`` was to kick it, a moment ago. */
  private kicked(t: number): boolean {
    const list = this.tape.actions
    for (let i = this.since(t) - 1; i >= 0 && list[i].t > t - FLIGHT; i--) {
      if (list[i].k === 'restart' && list[i].t < t - TICK * 1.5) return false // out, and not only just
      if (onBall(list[i])) return list[i].k === 'pass' || list[i].k === 'shot'
    }
    return false
  }

  /** The first action at or after ``t``. */
  since(t: number): number {
    const list = this.tape.actions
    let lo = 0
    let hi = list.length
    while (lo < hi) {
      const mid = (lo + hi) >> 1
      if (list[mid].t < t) lo = mid + 1
      else hi = mid
    }
    return lo
  }

  /** Who has the ball at ``t`` (-1: nobody, it's on its way). */
  owner(t: number): number {
    const f = this.tape.frames
    const k = this.index(t)
    const a = f[k]
    const b = f[Math.min(k + 1, f.length - 1)]
    if (a.owner === b.owner) return a.owner
    if (b.t - a.t <= TICK * 1.1) return t <= a.t + 1e-3 ? a.owner : -1
    let has = a.owner
    const list = this.tape.actions
    for (let i = this.since(a.t - TICK); i < list.length && list[i].t < b.t; i++) {
      const act = list[i]
      if (!onBall(act) || contact(act) > t) continue
      if (act.k === 'pass' || act.k === 'shot') has = -1
      else if (act.k === 'receive' || act.k === 'claim') has = act.p
    }
    return has
  }

  /** Where player ``i`` is at ``t``, into ``out`` (x, y). He's put straight there after a jump (a
   * restart, a substitution) instead of sliding across the pitch. */
  man(i: number, t: number, out: Float64Array) {
    const { own } = this
    if (own && own.i === i && own.where(t, out)) return
    this.engine(i, t, out)
  }

  /** Where the engine has him, whoever moves him. */
  engine(i: number, t: number, out: Float64Array) {
    const f = this.tape.frames
    const k = this.index(t)
    const a = f[k]
    const b = f[Math.min(k + 1, f.length - 1)]
    const span = b.t - a.t
    const s = span > 0 ? Math.min(1, Math.max(0, (t - a.t) / span)) : 1
    const x0 = a.players[i * 2]
    const y0 = a.players[i * 2 + 1]
    const x1 = b.players[i * 2]
    const y1 = b.players[i * 2 + 1]
    // nobody runs faster than about 10 metres a second
    const far = Math.max(3, span * 11)
    const jump = Math.abs(x1 - x0) > far || Math.abs(y1 - y0) > far
    out[0] = jump ? x1 : x0 + (x1 - x0) * s
    out[1] = jump ? y1 : y0 + (y1 - y0) * s
  }
}
