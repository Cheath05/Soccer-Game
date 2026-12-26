// Who does what, and when: the engine's record of what players did (protocol.ts Action), turned into
// movements for the bodies. The engine says that number 7 crossed at 1804.3; this says that number 7
// swings his right foot from half a second before that, facing the way the ball will go, and that the
// man he beat is still getting up. Pictures only: nothing here is a football decision.

import type { Action } from './protocol'
import { clamp, climb, type KickStyle } from './rig/pose'
import { contact, type Tape, type Track } from './track'

export type ActKind =
  | KickStyle
  | 'throw'
  | 'bowl'
  | 'roll'
  | 'control'
  | 'gather' // into a keeper's hands, on his feet
  | 'dive'
  | 'tip'
  | 'header'
  | 'tackle'
  | 'slide'
  | 'stumble'
  | 'fall' // brought down, and up again later
  | 'block'
  | 'feint' // round the ball with one foot, and away

/** One thing one man does. ``t`` is the match time it's all about: when he meets the ball. */
export class Act {
  readonly kind: ActKind
  readonly p: number
  readonly t: number
  /** What shows of it, in seconds either side of ``t``, at a natural speed. */
  from: number
  to: number
  /** Where he meets the ball. */
  x: number
  y: number
  z = 0
  /** The way he faces then (null: as he was). */
  face: number | null = null
  side = 1 // the foot he uses, or the side he goes to: 1 right, -1 left
  high = 0 // how far he jumps (metres)
  far = 1 // how stretched a dive is
  lie = 0 // how long he stays down (seconds)
  reach = 0 // the farthest the picture may move him to meet the ball (metres)
  /** How far it has to move him, once worked out. */
  ox = 0
  oy = 0
  /** Where he's drawn when he meets it. */
  hx = 0
  hy = 0
  set = false // worked out for good
  known = false // ...or at least for now
  /** How far into it he is (seconds from its moment), kept by the bodies: it only ever goes on. */
  a = -Infinity
  /** How much quicker than usual he goes about it, if he was late to know (his leg still gets there). */
  haste = 1
  hands = false // the ball is in his hands after it
  beaten = false // he goes for the ball and doesn't get there: it goes by untouched
  own = false // a kick from a restart

  /** Go on from ``half``, which was this same act when it was still only coming. */
  takesOver(half: Act) {
    this.a = half.a
    this.haste = half.haste
    this.face = half.face
    this.ox = half.ox
    this.oy = half.oy
    this.hx = half.hx
    this.hy = half.hy
    this.known = half.known
    this.set = half.set && half.t === this.t && half.x === this.x && half.y === this.y
  }

  constructor(kind: ActKind, p: number, t: number, from: number, to: number, x: number, y: number) {
    this.kind = kind
    this.p = p
    this.t = t
    this.from = from
    this.to = to
    this.x = x
    this.y = y
  }
}

const KICKS: ReadonlySet<ActKind> = new Set<ActKind>(['pass', 'drive', 'shot', 'cross', 'throw', 'bowl', 'roll'])
export const isKick = (act: Act) => KICKS.has(act.kind)

/** A man brought down is up again no sooner than this, however short a time he lies there (seconds). */
const LEAST_DOWN = 1.2 + 0.85
// How each kind of act starts and ends around its moment (seconds): the lengths of the rig's clips.
const SPANS: Record<ActKind, [number, number]> = {
  pass: [-0.36, 0.52],
  drive: [-0.46, 0.6],
  shot: [-0.5, 0.64],
  cross: [-0.46, 0.6],
  throw: [-1.1, 0.46],
  bowl: [-0.6, 0.5],
  roll: [-0.55, 0.5],
  control: [-0.32, 0.4],
  gather: [-0.34, 0.6],
  dive: [-0.5, 1.5],
  tip: [-0.42, 0.6],
  header: [-0.42, 0.42],
  tackle: [-0.32, 0.5],
  slide: [-0.42, 1.3],
  stumble: [-0.06, 0.75],
  fall: [-0.04, 2.05],
  block: [-0.3, 0.45],
  feint: [-0.18, 0.5],
}

/** How a man is known to the script: which side he's on, and whether he's the keeper. */
export interface Roles {
  keeper(team: number): number // the index of a side's keeper, or -1
  lefty(p: number): boolean
}
export const sideOf = (p: number) => (p < 11 ? 0 : 1)

/** The ball dead and waiting for a restart. */
export interface Dead {
  t: number
  until: number // when it's taken (Infinity until that's known)
  kind: string
  variant: string
  team: number
  x: number
  y: number
}

/** The ball on its way from one man to another. */
export interface Flight {
  from: number
  to: number // -1: nobody in particular
  t: number
  until: number // when somebody meets it (Infinity until that's known)
  shot: boolean
  aim: number // y it's going for, for a shot
}

/** A moment the officials act on. */
export interface Call {
  t: number
  kind: 'foul' | 'yellow' | 'red' | 'offside' | 'goal' | 'half' | 'penalty' | 'miss' | 'wants'
  p: number
  team: number // the side it goes to
  x: number
  y: number
}

/** The script as it stood at some moment. */
interface Standing {
  read: number
  acts: Act[][]
  falls: [act: Act, lie: number, to: number][]
  deads: Dead[]
  flights: Flight[]
  calls: Call[]
  turns: { t: number; right: number }[]
  dead: number // when the last dead ball was taken, and the last flight over: the rest of them don't change
  flight: number
  shot: Script['shot']
  won: Script['won']
}

/** Match seconds: a man told again to do what he was told before, within this of it, is still at it. */
const SAME = 0.31

/** What takes a man to do it. */
const BY_A_MAN = new Set<Action['k']>(['pass', 'receive', 'touch', 'header', 'claim', 'clear', 'duel', 'foul', 'shot', 'save', 'block', 'taken', 'lunge', 'skill', 'call'])

/** The script of a match so far, read from the tape as it comes in. */
export class Script {
  /** Each man's acts, in time order. */
  readonly acts: Act[][] = Array.from({ length: 22 }, () => [])
  readonly deads: Dead[] = []
  readonly flights: Flight[] = []
  readonly calls: Call[] = []
  private read = 0
  /** How it stood before what's only coming was read, and what that came to: read again, a man who has
   * started on something goes on with it. */
  private before: Standing | null = null
  private told = 0
  private readonly half: Act[][] = Array.from({ length: 22 }, () => [])
  private cut = 0
  shot: { t: number; p: number; from: [number, number]; y: number; z: number; act: Act | null; header: boolean } | null = null

  /** A shootout has been won: when, and by whom. */
  won: { t: number; team: number } | null = null
  /** A shootout's kicks: from when it's whose turn, and which side attacks the goal on the right. */
  readonly turns: { t: number; right: number }[] = []

  private readonly tape: Tape
  private readonly track: Track
  private readonly roles: Roles

  constructor(tape: Tape, track: Track, roles: Roles) {
    this.tape = tape
    this.track = track
    this.roles = roles
  }

  /** Read what's new on the tape. */
  catchUp() {
    const { actions, gone, cut, told, sure } = this.tape
    if (cut !== this.cut) {
      // another part of the match (a highlight): nothing that was going on still is
      this.cut = cut
      for (const list of [...this.acts, this.deads, this.flights, this.calls]) list.length = 0
      this.shot = null
      this.won = null
      this.turns.length = 0
      this.before = null
    }
    if (told !== this.told) {
      this.told = told
      if (this.before) this.takeBack(this.before)
      this.before = null
    }
    if (this.read < gone) this.read = gone
    while (this.read - gone < actions.length) {
      if (this.read === sure) this.before = this.standing()
      // counted as read first: one it can't make sense of isn't tried again for every picture
      const a = actions[this.read++ - gone]
      this.take(a)
    }
  }

  private standing(): Standing {
    const { deads, flights, calls, turns } = this
    return {
      read: this.read,
      acts: this.acts.map((list) => list.slice()),
      falls: this.acts.flatMap((list) => list.filter((act) => act.kind === 'fall').map((act): [Act, number, number] => [act, act.lie, act.to])),
      deads: deads.slice(),
      flights: flights.slice(),
      calls: calls.slice(),
      turns: turns.slice(),
      dead: deads.at(-1)?.until ?? 0,
      flight: flights.at(-1)?.until ?? 0,
      shot: this.shot,
      won: this.won,
    }
  }

  /** Back to how it stood ``was``: what was read since is to be told again. */
  private takeBack(was: Standing) {
    const put = <T>(list: T[], old: T[]) => {
      list.length = 0
      for (const one of old) list.push(one)
    }
    this.acts.forEach((list, p) => {
      this.half[p] = list.filter((act) => !was.acts[p].includes(act))
      put(list, was.acts[p])
    })
    for (const [act, lie, to] of was.falls) {
      act.lie = lie
      act.to = to
    }
    put(this.deads, was.deads)
    put(this.flights, was.flights)
    put(this.calls, was.calls)
    put(this.turns, was.turns)
    const [dead, flight] = [this.deads.at(-1), this.flights.at(-1)]
    if (dead) dead.until = was.dead
    if (flight) flight.until = was.flight
    this.shot = was.shot
    this.won = was.won
    this.read = was.read
  }

  /** Let go of what was over well before ``t``. */
  forget(t: number) {
    for (const list of this.acts) while (list.length && list[0].t < t) list.shift()
    for (const list of [this.deads, this.flights, this.calls, this.turns]) while (list.length > 1 && list[0].t < t) list.shift()
  }

  /** The restart being waited for at ``t``. */
  dead(t: number): Dead | null {
    for (let i = this.deads.length - 1; i >= 0; i--) if (this.deads[i].t <= t) return t < this.deads[i].until ? this.deads[i] : null
    return null
  }

  /** The last time the ball was sent on its way, up to ``t``: the tape goes on past what's on screen. */
  sent(t: number): Flight | null {
    for (let i = this.flights.length - 1; i >= 0; i--) if (this.flights[i].t <= t) return this.flights[i]
    return null
  }

  /** The ball's flight at ``t``. */
  flight(t: number): Flight | null {
    const f = this.sent(t)
    return f && t < f.until ? f : null
  }

  private add(kind: ActKind, p: number, t: number, x: number, y: number): Act {
    const [from, to] = SPANS[kind]
    const act = new Act(kind, p, t, from, to, x, y)
    const half = this.half[p].find((one) => one.kind === kind && Math.abs(one.t - t) < SAME)
    if (half) act.takesOver(half)
    const list = this.acts[p]
    let i = list.length
    while (i > 0 && list[i - 1].t > t) i--
    list.splice(i, 0, act)
    return act
  }

  /** His last act before ``t`` (or at it). */
  private last(p: number, t: number): Act | null {
    const list = this.acts[p]
    for (let i = list.length - 1; i >= 0; i--) if (list[i].t <= t + 1e-6) return list[i]
    return null
  }

  private drop(p: number, act: Act) {
    const i = this.acts[p].indexOf(act)
    if (i >= 0) this.acts[p].splice(i, 1)
  }

  /** The ball has been met: whatever flight it was on is over. */
  private met(t: number) {
    const f = this.flights[this.flights.length - 1]
    if (f && f.until === Infinity) f.until = t
  }

  /** Calls in time order: a miss is known when the shot's hit, and seen when it has gone by. */
  private call(c: Call) {
    let i = this.calls.length
    while (i > 0 && this.calls[i - 1].t > c.t) i--
    this.calls.splice(i, 0, c)
  }

  private foot(act: Act) {
    act.side = this.roles.lefty(act.p) ? -1 : 1
  }

  private kick(a: Action & { k: 'pass' }) {
    if (a.headed) return // his header is what sent it
    const keeper = this.roles.keeper(sideOf(a.p)) === a.p
    const before = this.last(a.p, a.t)
    let long = 34
    if (a.to >= 0) {
      this.track.man(a.to, a.t, two)
      long = Math.hypot(two[0] - a.x, two[1] - a.y)
    }
    let kind: ActKind
    if (a.restart === 'throw_in') kind = 'throw'
    else if (keeper && !a.restart && before?.hands) kind = a.lofted && long > 28 ? 'drive' : long > 13 ? 'bowl' : 'roll'
    else if (a.kind === 'cross') kind = 'cross'
    else kind = a.lofted || long > 25 ? 'drive' : 'pass'
    // first time: no touch to take it down
    if (before && before.kind === 'control' && a.t - before.t < 0.25) this.drop(a.p, before)
    const act = this.add(kind, a.p, a.t, a.x, a.y)
    this.foot(act)
    act.own = a.restart !== null
    // brought down and up to take it himself: he doesn't lie there until he does
    if (act.own && before?.kind === 'fall') {
      before.lie = Math.min(before.lie, Math.max(0, (a.t - before.t) * 0.72 - 0.4 - LEAST_DOWN))
      before.to = LEAST_DOWN + before.lie
    }
  }

  private take(a: Action) {
    // something somebody did, with nobody to do it: there's nothing to draw
    if (BY_A_MAN.has(a.k) && !this.acts[a.p]) return
    const t = contact(a)
    const { roles } = this
    switch (a.k) {
      case 'pass':
        this.met(t)
        this.kick(a)
        this.flights.push({ from: a.p, to: a.to, t, until: Infinity, shot: false, aim: 0 })
        break
      case 'receive':
      case 'touch': {
        this.met(t)
        if (a.p < 0) break
        // he got his head to it: that's how he met it, and there's no touch as well
        const met = this.last(a.p, t)
        if (met && met.kind === 'header' && t - met.t < 0.05) break
        const keeper = roles.keeper(sideOf(a.p)) === a.p
        const by = this.flights[this.flights.length - 1]
        const theirs = by !== undefined && by.from >= 0 && sideOf(by.from) !== sideOf(a.p)
        const inBox = Math.min(a.x, 105 - a.x) < 16.5 && Math.abs(a.y - 34) < 20.1
        const act = this.add(keeper && theirs && inBox ? 'gather' : 'control', a.p, t, a.x, a.y)
        this.foot(act)
        const gathers = act.kind === 'gather'
        act.hands = gathers && a.k === 'receive' // or he drops it
        act.reach = 1.1
        this.track.ball(a.t, three)
        act.z = gathers ? three[2] : Math.min(three[2], 1.45)
        break
      }
      case 'claim': {
        this.met(t)
        const act = this.add('gather', a.p, t, a.x, a.y)
        act.hands = true
        act.high = 0.45
        act.reach = 3.4
        act.from = -0.42 - climb(act.high)
        break
      }
      case 'header': {
        this.met(t)
        const act = this.add('header', a.p, t, a.x, a.y)
        act.high = a.o === null ? 0.22 : 0.42
        act.reach = 2.2
        act.from -= climb(act.high)
        act.to += climb(act.high)
        if (a.o !== null && a.o >= 0) {
          // the man he beat to it goes up too, and doesn't get there
          const other = this.add('header', a.o, t + 0.05, a.x, a.y)
          other.beaten = true
          other.high = 0.26
          other.reach = 0.9
          other.from -= climb(0.26)
          other.to += climb(0.26)
        }
        break
      }
      case 'clear': {
        if (a.headed) break
        const before = this.last(a.p, a.t + 0.15)
        if (before && Math.abs(before.t - a.t) < 0.2 && isKick(before)) break
        this.foot(this.add('drive', a.p, a.t, a.x, a.y))
        break
      }
      case 'duel': {
        // a keeper goes down at his feet, hands first
        const act = this.add(a.smother ? 'dive' : a.slide ? 'slide' : 'tackle', a.p, a.t, a.x, a.y)
        if (a.smother) {
          act.hands = a.outcome === 'won'
          act.high = 0.03
          act.far = 0.7
          act.z = 0.1
          act.reach = 1.6
          act.beaten = a.outcome !== 'won'
        } else this.foot(act)
        act.reach = a.outcome === 'beaten' ? 0.4 : 1.1
        if (a.o < 0) break
        if (a.outcome === 'foul') this.fall(a.o, a.t, 0.9)
        else if (a.outcome === 'won') this.add('stumble', a.o, a.t + 0.05, a.x, a.y)
        else if (!a.slide) this.add('stumble', a.p, a.t + 0.25, a.x, a.y)
        break
      }
      case 'foul':
        if (a.o >= 0) this.fall(a.o, a.t, a.card === 'none' ? 0.9 : 2.6)
        this.call({ t: a.t, kind: a.penalty ? 'penalty' : 'foul', p: a.p, team: 1 - sideOf(Math.max(0, a.p)), x: a.x, y: a.y })
        if (a.card !== 'none') this.call({ t: a.t, kind: a.card === 'yellow' ? 'yellow' : 'red', p: a.p, team: 1 - sideOf(Math.max(0, a.p)), x: a.x, y: a.y })
        break
      case 'injury':
        if (a.p >= 0) this.fall(a.p, a.t, 6)
        break
      case 'shot': {
        this.met(a.t)
        this.flights.push({ from: a.p, to: -1, t: a.t, until: Infinity, shot: true, aim: a.aim[0] })
        const before = this.last(a.p, t + 0.05)
        if (a.header) {
          if (before && before.kind === 'header' && Math.abs(before.t - t) < 0.15) before.face = null
          else {
            const act = this.add('header', a.p, t, a.x, a.y)
            act.high = 0.34
            act.reach = 2.2
            act.from -= climb(act.high)
            act.to += climb(act.high)
          }
        } else {
          if (before && before.kind === 'control' && a.t - before.t < 0.25) this.drop(a.p, before)
          const act = this.add('shot', a.p, a.t, a.x, a.y)
          this.foot(act)
          // straight from a restart, whatever sort of shot it's counted as
          const d = this.deads[this.deads.length - 1]
          act.own = a.penalty || a.free_kick || (d !== undefined && Math.abs(d.until - a.t) < 0.05)
        }
        // the keeper sees it late, and goes the way it's going
        const line = a.x > 52.5 ? 105 : 0
        const keeper = roles.keeper(1 - sideOf(a.p))
        // for a penalty he has to guess, and half of those that go in he guesses wrong
        const fooled = a.penalty && a.outcome === 'goal' && Math.floor(a.t * 10) % 2 === 0
        this.shot = { t, p: a.p, from: [a.x, a.y], y: fooled ? 68 - a.aim[0] : a.aim[0], z: fooled ? 0.5 : a.aim[1], act: null, header: a.header }
        if (keeper < 0 || a.outcome === 'blocked') break
        const arrives = t + Math.max(0.2, Math.hypot(line - a.x, a.aim[0] - a.y) / 21)
        const wide = Math.abs(a.aim[0] - 34)
        if (a.outcome === 'off') this.call({ t: arrives + 0.1, kind: 'miss', p: a.p, team: sideOf(a.p), x: a.x, y: a.y })
        // well wide or over the top: he watches it
        if (a.outcome === 'off' && (wide > 4.8 || a.aim[1] > 3.3)) break
        // (if he does get to it, the save says so)
        this.shot.act = this.beaten(keeper, t, arrives, a.x, a.y, line, this.shot.y, this.shot.z)
        break
      }
      case 'save': {
        this.met(t)
        if (this.shot?.act) this.drop(a.p, this.shot.act)
        const act = this.save(a.p, t, a.x, a.y, a.z, 2.6)
        if (act) {
          act.hands = a.how === 'catch'
          if (this.shot && a.how !== 'tip') this.call({ t: t + 0.25, kind: 'miss', p: this.shot.p, team: sideOf(this.shot.p), x: a.x, y: a.y })
          if (a.how === 'tip' && act.kind === 'gather') this.retype(act, 'tip')
        }
        this.shot = null
        break
      }
      case 'block': {
        this.met(t)
        if (this.shot?.act) {
          const k = this.shot.act
          this.drop(k.p, k)
        }
        this.shot = null
        const act = this.add('block', a.p, t, a.x, a.y)
        act.reach = 1.6
        break
      }
      case 'goal': {
        this.met(t)
        // beaten: he gets there a moment late
        const s = this.shot
        if (s?.act) {
          const p = s.act.p
          this.drop(p, s.act)
          this.beaten(p, s.t, a.t + 0.16, s.from[0], s.from[1], a.x > 52.5 ? 105 : 0, s.y, s.z)
        }
        this.shot = null
        this.call({ t: a.t, kind: 'goal', p: a.p, team: a.team, x: a.x, y: a.y })
        break
      }
      case 'pen':
        this.met(t)
        this.shot = null
        if (a.winner >= 0) this.won = { t: a.t, team: a.winner }
        break
      case 'lunge': {
        const act = this.add(a.slide ? 'slide' : 'tackle', a.p, a.t, a.x, a.y)
        act.beaten = true
        this.foot(act)
        break
      }
      case 'skill':
        this.foot(this.add('feint', a.p, a.t + 0.2, a.x, a.y))
        break
      case 'call':
        this.call({ t: a.t, kind: 'wants', p: a.p, team: sideOf(a.p), x: a.x, y: a.y })
        break
      case 'offside':
        this.call({ t: a.t, kind: 'offside', p: a.p, team: 1 - sideOf(Math.max(0, a.p)), x: a.x, y: a.y })
        break
      case 'restart':
        this.met(a.t)
        this.shot = null
        this.deads.push({ t: a.t, until: Infinity, kind: a.kind, variant: a.variant, team: a.team, x: a.x, y: a.y })
        if (a.shootout) this.turns.push({ t: a.t, right: a.x > 52.5 ? a.team : 1 - a.team })
        break
      case 'taken': {
        const d = this.deads[this.deads.length - 1]
        if (d && d.until === Infinity) d.until = a.t
        break
      }
      case 'period':
        this.call({ t: a.t, kind: 'half', p: -1, team: -1, x: 52.5, y: 34 })
        break
      default:
        break
    }
  }

  /** Down he goes, and stays down for ``lie`` seconds. */
  private fall(p: number, t: number, lie: number) {
    const before = this.last(p, t + 0.05)
    const act = before && before.kind === 'fall' && Math.abs(before.t - t) < 0.3 ? before : this.add('fall', p, t, 0, 0)
    act.lie = Math.max(act.lie, lie)
    act.to = LEAST_DOWN + act.lie
  }

  /** How keeper ``p`` goes for a ball at (``x``, ``y``, ``z``) that gets there at ``t``: into his hands
   * if it's near him, otherwise a dive. */
  private save(p: number, t: number, x: number, y: number, z: number, reach: number): Act | null {
    if (p < 0) return null
    this.track.man(p, Math.min(t, this.track.newest), two)
    const off = Math.abs(y - two[1])
    const act = this.add(off < 0.75 && z < 2.6 ? 'gather' : 'dive', p, t, x, y)
    act.z = z
    act.reach = reach
    if (act.kind === 'dive') {
      act.far = clamp(off / 1.9, 0.45, 1)
      act.high = clamp(z * 0.9 - 0.45, 0.03, 1.15)
    } else act.high = z > 2 ? 0.35 : 0
    return act
  }

  /** How he goes for one that he doesn't reach, struck at ``t`` from (``x``, ``y``) and over ``line``
   * at ``arrives``: as it passes him, if it passes near enough to be worth a dive. Not when it was
   * struck from behind him, or goes by well out of his reach: he can only watch it, or run back. */
  private beaten(p: number, t: number, arrives: number, x: number, y: number, line: number, aimY: number, aimZ: number): Act | null {
    this.track.man(p, Math.min(arrives, this.track.newest), two)
    if (Math.abs(line - two[0]) < 4) return this.late(this.save(p, arrives, line, aimY, aimZ, 0.9)) // he's in his goal
    const share = clamp((two[0] - x) / (line - x || 1), -1, 1)
    if (share <= 0) return null
    const by = y + (aimY - y) * share
    if (Math.abs(by - two[1]) > 4.5) return null
    return this.late(this.save(p, t + (arrives - t) * share, two[0], by, aimZ * share, 0.9))
  }

  private late(act: Act | null): Act | null {
    if (act) act.beaten = true
    return act
  }

  private retype(act: Act, kind: ActKind) {
    const [from, to] = SPANS[kind]
    const other = this.add(kind, act.p, act.t, act.x, act.y)
    other.from = from
    other.to = to
    other.z = act.z
    other.high = 0.5
    other.reach = act.reach
    this.drop(act.p, act)
  }
}

const two = new Float64Array(2)
const three = new Float64Array(3)

/** How fast a man's movements go against the match's clock at ``rate`` match seconds a real second:
 * at a natural speed near real time, and never faster than a few times that, however fast the match
 * is going. */
export function tempo(rate: number): number {
  return rate <= 0 ? 1 : Math.min(1, (1.6 + 0.12 * rate) / rate)
}
