// The men on the pitch as bodies. The engine says where each player is ten times a second and what
// he did; this gives him a body for the moment on screen: which way he faces, how fast his legs go,
// what he's doing with the ball, and what he does when nothing is asked of him. He's drawn where the
// engine has him, but for the odd step to put his boot, his head or his gloves on the ball.
// Nothing is made in ``step``: it runs for every picture.

import { sideOf, Script, tempo, isKick, type Act, type Call, type Dead, type Flight, type Roles } from './acts'
import { Party } from './celebrate'
import { onGrass, sideColors } from './colors'
import { BOARDS_X, BOARDS_Y, PITCH_LENGTH, type PlayerInfo } from './pitch'
import { goalBall, inNetAt, type GoalMoment } from './goal'
import { KICK_F, KICK_S, meets, perform } from './perform'
import type { Kit } from './protocol'
import { suitFor, type Prop, type Suit } from './rig/figure'
import { distance, paintFor, type Paint } from './rig/kit'
import { chance, lookOf, type Look } from './rig/look'
import * as pose from './rig/pose'
import { P, TWO_PI, clamp, smooth, type Motion, type Pose } from './rig/pose'
import { J, Skeleton } from './rig/skeleton'
import { Officials } from './officials'
import { Stage, Taking, kickTempo } from './setpiece'
import { Track, type Tape } from './track'

export const PLAYERS = 22
export const REFEREE = 22
export const MEN = 25 // the players, a referee and two assistants
/** Heights are drawn a little larger than life, as the men are: a jump, the ball, the goal. */
export const TALL = 1.2

const HASTE = 2 // times as quick as usual, at the most, that a man goes about something he has only just heard of
const MIX = 0.16 // seconds from one thing to the next
const TURN = 9 // the fastest a man turns, radians a second
const FRONT = 1.15 // how far round to the side of him the ball gets at his feet (radians)
const DIVE = 0.55 // how far round from straight up the pitch a keeper faces as he dives (radians)
const ROOM = 0.74 // metres between two men, as large as they're drawn
const BEHIND = 0.32 // metres outside the touchline that a throw-in is taken from
const CLEAR = 2.4 // metres everybody keeps from a ball waiting to be kicked
const MILLS = 0.6 // metres either way a man moves about his place while he waits for a dead ball...
const WAITING = 0.3 // ...once he's going no faster than this (metres a match second)
const CADENCE = 2.6 // the most strides his legs go through in a second

/** What a man's body is doing when no act has hold of it. */
export const Do = {
  free: 0,
  dribble: 1,
  jockey: 2,
  keeper: 3,
  hold: 4, // the ball in his hands
  wall: 5,
  wings: 6,
  knees: 7,
  leap: 8,
  arms: 9,
  hug: 10,
  down: 11, // head down
  set: 12, // putting the ball down for a kick
} as const
export type Doing = (typeof Do)[keyof typeof Do]

/** The moment being drawn. */
export interface Scene {
  pt: number // match time on screen
  dm: number // match seconds since the last picture
  dt: number // real seconds since then
  rate: number // match seconds a real second
  still: boolean // paused: nothing moves
  held: number // real seconds gone by since the last picture with the match stopped on a goal
  size: number // how much larger than life the men are drawn
  fresh: boolean // the picture has jumped: nothing to carry over from the last one
  goal: GoalMoment | null // a goal being shown (goal.ts), and whether the picture holds on it
  holding: boolean
}

export const wrap = (a: number) => {
  let r = a
  while (r > Math.PI) r -= TWO_PI
  while (r < -Math.PI) r += TWO_PI
  return r
}

const NOBODY = lookOf(0)

export class Man {
  readonly i: number
  team = 0 // 0 home, 1 visitors, 2 an official
  keeper = false
  on = false // on the pitch
  id = -1 // the player he's dressed as
  name = ''
  number = 0
  look: Look = NOBODY
  suit: Suit = { pattern: 0, number: '', panel: 0, keeper: false }
  paint: Paint | null = null
  /** Goes up whenever he has to be painted afresh at once. */
  stamp = 0

  // on the pitch, as drawn (metres), and how fast (metres a real second)
  x = 0
  y = 0
  vx = 0
  vy = 0
  /** How fast he looks to be going, and how fast he is by the match's clock (metres a second). */
  pace = 0
  speed = 0
  face = 0 // the way his body faces: 0 toward +x, a quarter turn toward the near touchline
  up = 0 // how far off the ground he is (metres)
  // where the engine has him
  ex = 0
  ey = 0
  /** Moved by a celebration (metres), and how fast. */
  mx = 0
  my = 0
  mvx = 0
  mvy = 0
  /** Off the ball he's going to kick from a restart, and running up to it (setpiece.ts). */
  sx = 0
  sy = 0
  /** Moved over a little to have room of his own (metres), and where to. */
  nx = 0
  ny = 0
  tx = 0
  ty = 0
  /** How much he's moving about while he waits for the ball to come back into play (0-1). */
  mills = 0
  /** Keeping square to the ball as he moves, and not facing the way he goes. */
  square = false
  /** The free kick he's in the wall for: when it's taken (-1: he isn't), and how far up he's jumped (0-1). */
  walled = -1
  hop = 0
  /** Sent off: real seconds since, and the match time it was. -1: he's playing. */
  offFor = -1
  offAt = 0

  doing: Doing = Do.free
  since = 0 // seconds he's been doing it
  act: Act | null = null
  a = 0 // how far into it he is
  alert = 0 // how ready he is for the ball: 0 standing about, 1 on his toes
  prop: Prop = 'none'
  beat = 0 // his own clock (seconds)
  phase = 0
  gaze = 0
  nod = 0
  leanF = 0
  leanS = 0
  private wx = 0
  private wy = 0
  /** Something he does with an arm: 1 pointing, 2 clapping, 3 appealing, 4 "what did I do?", 5 hands
   * on his head, 6 the whistle, 7 a card, 8 the flag up; for how long, and how far in. */
  gesture = 0
  gestureFor = 0
  gestureAt = 0
  side = 1

  readonly pose: Pose = pose.newPose()
  /** His pose when he went over to what he's doing now, and how far he has got from it. */
  readonly from: Pose = pose.newPose()
  mix = 1
  key = -1
  // the way he's going against the way he faces, as his legs have it: they take a moment to come round
  goF = 1
  goS = 0
  low = 0 // how far down and ready a keeper is (0-1)
  readonly bones = new Skeleton()

  constructor(i: number) {
    this.i = i
    this.beat = i * 1.37
    this.phase = i * 0.9
  }

  /** Do ``g`` with an arm for ``time`` seconds. */
  sign(g: number, time: number, side = 1) {
    if (this.gesture) this.key = -1 // from the one to the other
    this.gesture = g
    this.gestureFor = time
    this.gestureAt = 0
    this.side = side
  }

  /** Move his velocity on from where he was: smoothed, so the engine's ten steps a second don't show. */
  moved(px: number, py: number, dt: number, rate: number, size: number, soft = 0.085) {
    if (dt <= 0) return
    const k = 1 - Math.exp(-dt / soft)
    const ux = (this.x - px) / dt
    const uy = (this.y - py) / dt
    this.vx += (ux - this.vx) * k
    this.vy += (uy - this.vy) * k
    const v = Math.hypot(this.vx, this.vy)
    const r = Math.max(1, rate)
    this.speed = v / r
    this.pace = Math.min(8.4, v / Math.sqrt(r * size))
    // speeding up, slowing down and turning, leaning into each
    const s = 1 / Math.sqrt(r * size)
    const q = 1 - Math.exp(-dt / 0.14)
    const ax = clamp(((this.vx - this.wx) / Math.max(dt, 1e-3)) * s, -40, 40)
    const ay = clamp(((this.vy - this.wy) / Math.max(dt, 1e-3)) * s, -40, 40)
    this.wx = this.vx
    this.wy = this.vy
    const c = Math.cos(this.face)
    const n = Math.sin(this.face)
    this.leanF += (clamp((ax * c + ay * n) * 0.02, -0.24, 0.24) - this.leanF) * q
    this.leanS += (clamp((ay * c - ax * n) * 0.022, -0.3, 0.3) - this.leanS) * q
  }

  halt() {
    this.vx = this.vy = this.wx = this.wy = 0
    this.leanF = this.leanS = 0
    this.pace = this.speed = 0
  }
}

/** The ball as it's drawn: at the foot of the man who has it, in the hands of one who's holding it,
 * and otherwise where the engine has it. */
export class Ball {
  x = 52.5
  y = 34
  z = 0
  on = true
  /** Who has it at his feet or in his hands, or -1. */
  man = -1
  hands = false
  /** The way it's rolling and how far round it's got (for its panels). */
  roll = 0
  way = 0
  speed = 0 // metres a match second
  show = 1 // 0 when it's just been put down somewhere else, coming up to 1
  hop = 0 // metres it has just been moved by hand, to where play starts again
  /** Where it will be in a moment, from what has already come: the camera moves with it, not after it. */
  nx = 52.5
  ny = 34
  // how far the picture has it from where it should be, and how that wears off
  dx = 0
  dy = 0
  dz = 0
  t0 = 0
  round = 0 // how far round from the way he faces it is at a man's feet (radians)
  straight = false // a header at goal: from his head to where it's going, and not up and over
  over = 0 // match seconds it takes to wear off in the air; 0: quickly, by the clock on the wall
  /** Out of play and still going: the engine has it lying where it went out. */
  loose = false
  lt = -1 // the dead ball it belongs to
  readonly lp = new Float64Array(3)
  readonly lv = new Float64Array(3)
  lx = 0
  ly = 0
  /** Where the engine had it in the last picture. */
  ex = 52.5
  ey = 34
}

const at = new Float64Array(2)
const b3 = new Float64Array(3)
const c3 = new Float64Array(3)
const spot = new Float64Array(3)
const fell = new Float64Array(2)
const other = pose.newPose()
const m: Motion & { dt: number } = { dt: 0, phase: 0, speed: 0, mf: 1, ms: 0, leanF: 0, leanS: 0, beat: 0 }

const TUNNEL_Y = -3.4 // where a man sent off goes out of the picture, half way along the far side

/** A referee's shirt that neither side is wearing. */
const REFS = ['#17191f', '#f3e14a', '#4fd1c5', '#e35fa0', '#f28c28']

export class Cast implements Roles {
  readonly men: Man[] = Array.from({ length: MEN }, (_, i) => new Man(i))
  readonly ball = new Ball()
  readonly track: Track
  private readonly ahead: Track // a second place in the tape, a moment further on
  readonly script: Script
  dead: Dead | null = null
  /** Everybody has been put somewhere else at once: a new half, or the kick-off after a goal. */
  reset = false
  /** The side attacking the goal at x = 105. */
  right = 0
  private readonly keepers = [0, 11]
  private lineup: PlayerInfo[] | null = null
  private kits: [Kit, Kit] | null = null
  private refKit: Kit | null = null
  /** Each player's colour as a dot: his side's, or a keeper's own shirt. */
  readonly dots: string[] = Array.from({ length: PLAYERS }, () => '#ffffff')
  private colours: [string, string] = ['#ffffff', '#ffffff']
  readonly party = new Party()
  readonly officials = new Officials()
  private taker = -1
  readonly taking = new Taking()
  private sent: Flight | null = null // the ball last sent on its way, as it is on screen
  private lastContact = -1
  private heard = -Infinity // the calls up to here have been acted on
  private clock = 0 // real seconds the picture has been moving

  constructor(tape: Tape) {
    this.track = new Track(tape)
    this.ahead = new Track(tape)
    this.script = new Script(tape, this.track, this)
    for (let i = 0; i < MEN; i++) this.men[i].team = i >= PLAYERS ? 2 : sideOf(i)
  }

  keeper(team: number): number {
    return this.keepers[team]
  }

  lefty(p: number): boolean {
    return this.men[p].look.left
  }

  /** Dress everyone as the team sheet says. Cheap when nothing has changed. */
  dress(lineup: PlayerInfo[], kits: [Kit, Kit]) {
    if (lineup === this.lineup && kits === this.kits) return
    const again = kits !== this.kits
    this.lineup = lineup
    this.kits = kits
    if (again) this.colours = sideColors(kits, onGrass)
    this.keepers[0] = this.keepers[1] = -1
    for (const p of lineup) {
      const man = this.men[p.index]
      const keeper = p.position === 'GK'
      if (keeper && p.active) this.keepers[p.team] = p.index
      if (man.id === p.player_id && man.keeper === keeper && !again) continue
      const kit = kits[p.team]
      man.id = p.player_id
      man.keeper = keeper
      man.name = p.name
      man.number = p.number
      man.look = lookOf(p.player_id, p.position)
      if (p.foot) man.look = { ...man.look, left: p.foot === 'left' }
      man.suit = suitFor(kit, keeper, p.number)
      man.paint = paintFor(kit, keeper, man.look)
      man.beat = chance(p.player_id, 20) * 40
      man.stamp++
      this.dots[p.index] = keeper ? kit.keeper.shirt : this.colour(p.team)
    }
    if (this.keepers[0] < 0) this.keepers[0] = 0
    if (this.keepers[1] < 0) this.keepers[1] = 11
    if (again || this.men[REFEREE].id < 0) {
      const shirt = REFS.reduce((best, c) => (clear(c, kits) > clear(best, kits) + 0.02 ? c : best))
      const dark = shirt === REFS[0]
      const kit: Kit = { pattern: 'plain', shirt, second: dark ? '#f3e14a' : '#17191f', shorts: '#17191f', socks: '#17191f', number: shirt, keeper: { shirt, number: shirt } }
      this.refKit = kit
      for (let i = REFEREE; i < MEN; i++) {
        const man = this.men[i]
        man.id = lineup.length ? lineup[0].player_id * 31 + i : i
        man.look = { ...lookOf(man.id), sleeves: false, tall: 0.99 + 0.02 * (i % 3), beard: 0, boots: '#15171c' }
        man.suit = suitFor(kit, false, null)
        man.paint = paintFor(kit, false, man.look)
        man.stamp++
      }
    }
  }

  /** What a side wears. */
  kit(team: number): Kit | null {
    return this.kits?.[team as 0 | 1] ?? null
  }

  /** The colour a side goes by on the pitch. */
  colour(team: number): string {
    return this.colours[team as 0 | 1]
  }

  /** Everyone to the moment ``s``. */
  step(s: Scene) {
    const { track, script, men, ball } = this
    if (!track.tape.frames.length) return
    script.catchUp()
    ball.hop = 0
    if (s.still && !s.fresh) return
    this.clock += s.dt
    const k = tempo(s.rate)
    this.dead = script.dead(s.pt)
    this.right = this.attackingRight(s.pt)
    const owner = track.owner(s.pt)
    const flight = script.flight(s.pt)
    this.sent = script.sent(s.pt)
    this.hear(s)
    const g = s.goal
    if (g && s.holding && g.u >= inNetAt(g) && !this.party.on) {
      const c = script.calls.find((q) => q.kind === 'goal' && Math.abs(q.t - g.t) < 0.11)
      if (c) this.party.begin(this, g.t, c.team, c.p, g.line)
    }
    const over = this.party.on && !s.holding
    if (s.fresh || over) this.party.stop(this)
    this.party.step(this, s)
    track.ball(s.pt, b3)
    this.findTaker(s.pt)
    if (this.taker < 0) this.taking.step(this, s, -1, k)

    let moved = 0
    for (let i = 0; i < PLAYERS; i++) {
      const man = men[i]
      track.man(i, s.pt, at)
      const was = man.on
      if (at[0] > -5) man.offFor = -1
      else if (was && !s.fresh) this.walkOff(man, s)
      man.on = at[0] > -5
      if (!man.on) continue
      const jump = s.fresh || over || !was || Math.abs(at[0] - man.ex) + Math.abs(at[1] - man.ey) > 3 + 16 * Math.max(0, s.dm)
      if (this.party.on) {
        // the match has moved on under the celebrations: he hasn't
        man.mx -= at[0] - man.ex
        man.my -= at[1] - man.ey
      }
      const strays = Math.hypot(at[0] - man.ex, at[1] - man.ey) > WAITING * s.dm + 1e-3
      const waits = this.dead !== null && !strays && !man.keeper && i !== this.taker && !this.inWall(man, s)
      man.mills = jump ? 0 : man.mills + ((waits ? 1 : 0) - man.mills) * (1 - Math.exp(-s.dt * 4))
      man.ex = at[0]
      man.ey = at[1]
      if (jump) {
        man.mx = man.my = man.mvx = man.mvy = man.sx = man.sy = man.nx = man.ny = 0
        man.walled = -1
        man.gesture = 0
      }
      this.pickAct(man, s, k, jump)
      if (i === this.taker) this.taking.step(this, s, i, k)
      const px = man.x
      const py = man.y
      this.place(man, s, k)
      if (jump) moved++
      if (jump) man.halt()
      else man.moved(px, py, s.dt, s.rate, s.size, this.his(i) ? 0.03 : undefined)
    }
    this.reset = moved > 11
    this.spread(s)
    this.holdBall(s, owner)
    for (let i = 0; i < PLAYERS; i++) {
      const man = men[i]
      if (!man.on) continue
      let want = NaN
      if (man.offFor >= 0) {
        this.doing(man, Do.down)
        want = man.speed > 0.6 ? Math.atan2(man.vy, man.vx) : man.face
      } else if (this.party.on) want = this.party.job(this, man)
      else if (script.won && s.pt >= script.won.t) want = this.afterwards(man, script.won.team)
      this.turn(man, Number.isNaN(want) ? this.job(man, s, flight !== null && flight.to === i) : want, s, k)
      this.live(man, s, k)
    }
    this.moveBall(s)
    this.officials.step(this, s)
    ball.show = Math.min(1, ball.show + s.dt * 5)
    this.ahead.ball(s.goal ? s.pt : Math.max(s.pt, Math.min(s.pt + 0.3 * s.rate, this.ahead.newest)), b3)
    ball.nx = b3[0]
    ball.ny = b3[1]
  }

  /** Is ``i`` moved by the picture, for somebody who's playing him? */
  private his(i: number): boolean {
    return this.track.own?.i === i
  }

  /** What he does once a shootout has been won: the engine runs the winners together. */
  private afterwards(man: Man, team: number): number {
    if (man.act) return NaN // still on the grass, or following his kick through
    const going = Math.atan2(man.vy, man.vx)
    const runs = man.speed > 1.2
    if (man.team !== team) this.doing(man, Do.down)
    else if (runs) this.doing(man, man.i % 2 ? Do.arms : Do.free)
    else this.doing(man, man.look.habit % 3 === 0 ? Do.arms : Do.leap)
    return runs ? going : man.face
  }

  /** A man sent off, whom the engine has taken off at once: he waits for the card, then goes off between
   * the dugouts. Puts where he is into ``at``. */
  private walkOff(man: Man, s: Scene) {
    if (man.offFor < 0) {
      man.offFor = 0
      man.offAt = s.pt
    }
    man.offFor += s.dt
    const waits = man.offFor < 2 && s.pt < man.offAt + 9
    const dx = PITCH_LENGTH / 2 - man.ex
    const dy = TUNNEL_Y - man.ey
    const far = Math.hypot(dx, dy)
    const go = waits ? 0 : Math.min(far, 2.4 * s.dm)
    at[0] = far - go < 0.3 ? -10 : man.ex + (dx / far) * go
    at[1] = man.ey + (dy / Math.max(far, 0.1)) * go
  }

  /** What has just been seen: the officials act on it, and so do the men it happened to. */
  private hear(s: Scene) {
    const { calls } = this.script
    if (s.fresh) this.heard = s.pt
    let n = calls.length
    while (n > 0 && calls[n - 1].t > this.heard) n--
    for (; n < calls.length && calls[n].t <= s.pt; n++) {
      this.officials.call(this, calls[n])
      this.react(calls[n])
    }
    this.heard = Math.max(this.heard, s.pt)
  }

  private react(c: Call) {
    const { men } = this
    const man = c.p >= 0 ? men[c.p] : null
    switch (c.kind) {
      case 'foul':
      case 'penalty':
        man?.sign(4, 1.5)
        this.nearest(c.team, c.x, c.y, c.p)?.sign(3, 1.3)
        break
      case 'offside':
        man?.sign(4, 1.3)
        this.nearest(c.team, c.x, c.y, c.p)?.sign(3, 1.5)
        break
      case 'miss':
        man?.sign(5, 1.7)
        break
      case 'wants':
        man?.sign(3, 0.9, man.look.left ? -1 : 1)
        break
      default:
        break
    }
  }

  /** The man of side ``team`` nearest a place, other than ``but``. */
  private nearest(team: number, x: number, y: number, but: number): Man | null {
    let best: Man | null = null
    let near = 25
    for (let i = team * 11; i < team * 11 + 11; i++) {
      const man = this.men[i]
      const far = Math.hypot(man.x - x, man.y - y)
      if (!man.on || man.keeper || i === but || (man.act && man.act.kind === 'fall') || far >= near) continue
      near = far
      best = man
    }
    return best
  }

  /** Put a card of this colour in the referee's hand. */
  card(ref: Man, colour: string) {
    if (ref.look.card === colour || !this.refKit) return
    ref.look = { ...ref.look, card: colour }
    ref.paint = paintFor(this.refKit, false, ref.look)
    ref.stamp++
  }

  /** An official's body for this moment, facing ``want``. */
  stand(man: Man, want: number, s: Scene) {
    const k = tempo(s.rate)
    man.act = null
    this.turn(man, want, s, k)
    this.live(man, s, k)
  }

  /** Which side is attacking the goal on the right: the one whose keeper is on the left. With one of
   * them sent off and nobody in his place, the other says it by the half he's in. */
  private attackingRight(t: number): number {
    // in a shootout both keepers are at the same end, and each side in turn attacks it
    const { turns } = this.script
    for (let i = turns.length - 1; i >= 0; i--) if (turns[i].t <= t) return turns[i].right
    this.track.man(this.keepers[0], t, at)
    const home = at[0]
    this.track.man(this.keepers[1], t, at)
    const away = at[0]
    if (home < -5 && away < -5) return this.right
    if (home < -5) return away > 52.5 ? 0 : 1
    if (away < -5) return home < 52.5 ? 0 : 1
    return home < away ? 0 : 1
  }

  /** Who's standing over a dead ball. */
  private findTaker(t: number) {
    const d = this.dead
    if (!d) {
      this.taker = -1
      return
    }
    // known already: the man who takes it is on the tape
    for (let i = d.team * 11; i < d.team * 11 + 11; i++) {
      for (const act of this.script.acts[i]) {
        if (act.own && act.t >= t - 1e-3 && Math.abs(act.t - d.until) < 0.15) {
          this.taker = i
          return
        }
      }
    }
    if (Math.hypot(b3[0] - d.x, b3[1] - d.y) > 0.7) {
      this.taker = -1
      return
    }
    let best = 0.7
    this.taker = -1
    for (let i = d.team * 11; i < d.team * 11 + 11; i++) {
      this.track.man(i, t, at)
      const far = Math.hypot(at[0] - d.x, at[1] - d.y)
      if (far < best) {
        best = far
        this.taker = i
      }
    }
  }

  /** Move his acts on, and pick the one that shows. */
  private pickAct(man: Man, s: Scene, tempo: number, jump: boolean) {
    const list = this.script.acts[man.i]
    let best: Act | null = null
    let near = 1.0001
    for (let n = 0; n < list.length; n++) {
      const act = list[n]
      const k = act.own && isKick(act) && act.kind !== 'throw' ? kickTempo(tempo, s.rate) : tempo
      let to = (s.pt - act.t) * k
      if (act.a === -Infinity && to > act.from && to < 0 && !jump) act.haste = Math.min(HASTE, act.from / to)
      if (to < 0) to *= act.haste
      if (jump || act.a === -Infinity) act.a = to
      else if (s.held > 0 && act.t < s.pt + 0.4) act.a += s.held // stopped on a goal: what was under way goes on
      else if (act.a >= 0) act.a += Math.max(0, s.dm) * k
      else if (act.t > s.pt) act.a = Math.min(-1e-4, Math.max(act.a, to))
      else act.a = to
      if (act.a < act.from || act.a > act.to) continue
      if (!act.set) this.workOut(act, man, s)
      const far = act.a < 0 ? act.a / act.from : act.a / act.to
      if (far < near) {
        near = far
        best = act
      }
    }
    man.act = best
    man.a = best ? best.a : 0
  }

  /** Which way he faces when he meets the ball, and how far the picture has to move him to do it. */
  workOut(act: Act, man: Man, s: Scene) {
    const { track } = this
    const { newest } = track
    act.set = newest >= act.t + 0.2 && !(this.his(act.p) && act.t > s.pt) // (he can still turn away)
    act.known = true
    track.man(act.p, Math.min(act.t, newest), at)
    const rx = at[0]
    const ry = at[1]
    // where it came from, and where it goes
    track.ball(act.t - 0.25, c3)
    let inX = c3[0] - act.x
    let inY = c3[1] - act.y
    if (Math.hypot(inX, inY) < 0.4) {
      inX = act.x - rx
      inY = act.y - ry
    }
    const came = Math.atan2(inY, inX)
    let goes = came
    if (newest > act.t + 0.05) {
      track.ball(act.t + 0.12, c3)
      if (Math.hypot(c3[0] - act.x, c3[1] - act.y) > 0.15) goes = Math.atan2(c3[1] - act.y, c3[0] - act.x)
    } else {
      const f = this.script.sent(act.t + 0.05)
      if (f && f.from === act.p && f.to >= 0) {
        track.man(f.to, newest, at)
        goes = Math.atan2(at[1] - act.y, at[0] - act.x)
      }
    }
    switch (act.kind) {
      case 'pass':
        // the inside of the foot: he opens up to it rather than turning all the way
        act.face = goes + clamp(wrap(man.face - goes), -0.65, 0.65)
        break
      case 'drive':
      case 'cross':
      case 'shot':
      case 'throw':
      case 'bowl':
      case 'roll':
        act.face = goes
        break
      case 'control':
      case 'gather':
      case 'block':
        act.face = came
        break
      case 'header':
        // half round to where it's going
        act.face = came + clamp(wrap(goes - came) * 0.45, -1.1, 1.1)
        break
      case 'dive':
      case 'tip': {
        // he faces up the pitch, turned to the ball, and goes along his goal: one from beside him
        // doesn't send him diving out into the field
        const up = act.x > 52.5 ? Math.PI : 0
        const front = clamp(wrap(came - up), -DIVE, DIVE)
        act.side = (act.y - ry) * Math.cos(up) >= 0 ? 1 : -1
        // across the goal and out toward the ball, not straight along the line
        act.face = up + (act.kind === 'dive' ? clamp(front - act.side * 0.6 * act.far, -DIVE, DIVE) : front)
        break
      }
      case 'tackle':
      case 'slide':
        act.face = Math.hypot(act.x - rx, act.y - ry) > 0.3 ? Math.atan2(act.y - ry, act.x - rx) : null
        break
      default:
        act.face = null
    }
    act.ox = act.oy = 0
    act.hx = rx
    act.hy = ry
    if (act.reach <= 0 && !act.own) return
    // the part of him that meets the ball, from his feet, turned the way he faces
    const height = act.z
    if (act.kind === 'control' || act.kind === 'gather') act.z = Math.max(0.11, (height * TALL) / s.size)
    meets(act, spot)
    const f = act.face ?? man.face
    const c = Math.cos(f)
    const n = Math.sin(f)
    let ox = act.x - (c * spot[0] - n * spot[1]) * s.size - rx
    let oy = act.y - (n * spot[0] + c * spot[1]) * s.size - ry
    act.z = height
    const far = Math.hypot(ox, oy)
    const most = act.own ? 6 : act.reach
    if (far > most) {
      ox *= most / far
      oy *= most / far
    }
    act.ox = ox
    act.oy = oy
    act.hx = rx + ox
    act.hy = ry + oy
  }

  /** Put him on the pitch: where the engine has him, moved a step for the ball if need be. */
  private place(man: Man, s: Scene, k: number) {
    let ox = 0
    let oy = 0
    const list = this.script.acts[man.i]
    for (let n = 0; n < list.length; n++) {
      const act = list[n]
      if (!act.known || (act.ox === 0 && act.oy === 0)) continue
      if (act.own && act.a < 0 && this.taking.who === man.i) continue // he runs up to it
      const far = Math.hypot(act.ox, act.oy)
      let w: number
      if (act.a < 0) {
        const lead = act.own ? 0.5 : clamp(far / 4.4, 0.34, 1.1)
        w = smooth((act.a + lead) / lead)
      } else if (act.own && act.kind !== 'throw') {
        // on through the ball at the speed he came in at, and to a stop
        const x = clamp(1 - act.a / clamp(far / 1.3, 0.45, 1.2), 0, 1)
        w = x * x
      } else {
        const stay = act.kind === 'dive' ? 1.1 : act.kind === 'slide' ? 0.6 : 0.12
        w = 1 - smooth((act.a - stay) / clamp(far / 2.4, 0.5, 1.4))
      }
      ox += act.ox * w
      oy += act.oy * w
    }
    // off the ball to take a kick, and running up to it
    if (this.taking.who === man.i) {
      ox += man.sx
      oy += man.sy
    } else if (this.dead?.kind === 'throw_in' && this.taker === man.i) {
      // both feet behind the line: the engine has him on it
      man.sy += ((this.dead.y > 34 ? BEHIND : -BEHIND) - man.sy) * (1 - Math.exp(-s.dt * 6))
      oy += man.sy
    } else if (man.sx || man.sy) {
      if (this.kicked(man.i, s.pt)) man.sx = man.sy = 0
      else {
        // somebody else takes it after all
        const e = Math.exp(-s.dt * Math.max(3, 1.2 * s.rate * k + 2))
        man.sx *= e
        man.sy *= e
        if (Math.abs(man.sx) + Math.abs(man.sy) < 0.02) man.sx = man.sy = 0
        ox += man.sx
        oy += man.sy
      }
    }
    // over to where he has room, no quicker than he'd walk there
    const nx = man.tx - man.nx
    const ny = man.ty - man.ny
    const e = Math.min(1 - Math.exp(-s.dt * 7), ((1.4 + 0.9 * s.rate) * s.dt) / Math.max(1e-3, Math.hypot(nx, ny)))
    man.nx += nx * e
    man.ny += ny * e
    man.x = man.ex + ox + man.mx + man.nx
    man.y = man.ey + oy + man.my + man.ny
  }

  /** Waiting for a corner or a free kick nobody stands like a post: each moves about his place by the
   * clock on the wall, however quickly the match goes by, and a man goes with the one he's marking. */
  private mill() {
    const { men, clock } = this
    for (let i = 0; i < PLAYERS; i++) {
      const man = men[i]
      if (man.mills < 0.01) continue
      const most = MILLS * man.mills * this.gives(man)
      man.tx += most * Math.sin(clock * 1.5 + man.ex * 0.45 + man.ey * 0.3)
      man.ty += most * Math.sin(clock * 1.15 + man.ey * 0.4 - man.ex * 0.35)
    }
  }

  /** Room for everybody: to the engine a man is a point and two of them can stand in one place. Where
   * they'd be drawn through each other they move over, and a man who has something to do with the ball
   * least of all. Nobody stands in the way of a ball waiting to be kicked, either. */
  private spread(s: Scene) {
    const { men, taking } = this
    for (let i = 0; i < PLAYERS; i++) men[i].tx = men[i].ty = 0
    if (this.party.on) return
    for (let i = 0; i < PLAYERS; i++) {
      const a = men[i]
      if (!a.on || a.offFor >= 0) continue
      const ax = a.x - a.nx
      const ay = a.y - a.ny
      for (let j = i + 1; j < PLAYERS; j++) {
        const b = men[j]
        let dx = b.x - b.nx - ax
        if (dx > ROOM || dx < -ROOM || !b.on || b.offFor >= 0) continue
        let dy = b.y - b.ny - ay
        const far = Math.hypot(dx, dy)
        if (far >= ROOM) continue
        const wa = this.gives(a)
        const wb = this.gives(b)
        const w = wa + wb
        if (w < 0.02) continue
        if (far < 0.05) {
          dx = 0
          dy = 1
        } else {
          dx /= far
          dy /= far
        }
        const by = (ROOM - far) * Math.min(1, w)
        a.tx -= (dx * by * wa) / w
        a.ty -= (dy * by * wa) / w
        b.tx += (dx * by * wb) / w
        b.ty += (dy * by * wb) / w
      }
    }
    this.mill()
    const d = this.dead
    if (!d || taking.who < 0 || d.kind === 'kickoff' || s.rate > 12) return
    for (let i = 0; i < PLAYERS; i++) {
      const man = men[i]
      if (!man.on || i === taking.who || this.gives(man) === 0) continue
      const dx = man.x - man.nx - d.x
      const dy = man.y - man.ny - d.y
      const far = Math.hypot(dx, dy)
      if (far > 5) continue
      // out of the way of the kick and of the run-up to it, whichever side of that he's nearer
      let a = far > 0.05 ? Math.atan2(dy, dx) : taking.way + Math.PI / 2
      const off = wrap(a - taking.way)
      const side = off < 0 ? -1 : 1
      const most = Math.abs(off)
      if (most < 0.7) a = taking.way + side * 0.7
      else if (most > 2.2) a = taking.way + side * 2.2
      const to = Math.max(far, CLEAR)
      man.tx += Math.cos(a) * to - dx
      man.ty += Math.sin(a) * to - dy
    }
  }

  /** How readily he moves over for somebody (0-1). */
  private gives(man: Man): number {
    if (this.taking.who === man.i) return 0
    const { act } = man
    if (act && (act.own || act.kind === 'fall')) return 0
    let w = this.ball.man === man.i ? 0.3 : man.keeper ? 0.5 : 1
    if (act && touches(act)) w *= smooth(Math.abs(man.a) / 0.5)
    return w
  }

  /** Whether he has just kicked it from a restart: he's on through the ball, and not going back. */
  private kicked(i: number, t: number): boolean {
    const list = this.script.acts[i]
    for (let n = list.length - 1; n >= 0; n--) if (list[n].own && isKick(list[n]) && list[n].t <= t) return list[n].kind !== 'throw' && t - list[n].t < 1
    return false
  }

  /** The kick he has coming, if it's from a restart. */
  kickOf(i: number, t: number): Act | null {
    const list = this.script.acts[i]
    for (let n = 0; n < list.length; n++) if (list[n].own && list[n].t >= t - 1e-3 && isKick(list[n])) return list[n]
    return null
  }

  /** Who has the ball, and whether it's in his hands. */
  private holdBall(s: Scene, owner: number) {
    const { ball, men } = this
    let man = owner
    let hands = false
    for (let team = 0; team < 2; team++) {
      const g = this.keepers[team]
      const act = this.caught(g, s.pt)
      if (act) {
        man = g
        hands = true
      }
    }
    const d = this.dead
    if (d && d.kind === 'throw_in' && this.taker >= 0) {
      man = this.taker
      hands = true
    }
    // he has kicked it: it's gone, whatever the frame says
    if (man >= 0 && !hands) {
      const list = this.script.acts[man]
      for (let n = 0; n < list.length; n++) if (isKick(list[n]) && s.pt >= list[n].t && s.pt < list[n].t + 0.11) man = -1
    }
    ball.man = man
    ball.hands = hands
    for (let i = 0; i < PLAYERS; i++) men[i].prop = hands && i === man ? 'ball' : 'none'
    if (hands && man >= 0) {
      // dropped onto his boot for a kick out of his hands
      const act = men[man].act
      if (act && act.kind === 'drive' && men[man].a > -0.2) {
        men[man].prop = 'none'
        ball.hands = false
      }
    }
  }

  /** The act that put the ball in keeper ``g``'s hands, if it's still there. */
  private caught(g: number, t: number): Act | null {
    const list = this.script.acts[g]
    let has: Act | null = null
    for (let n = 0; n < list.length && list[n].t <= t; n++) {
      if (list[n].hands) has = list[n]
      else if (isKick(list[n])) has = null
    }
    if (!has) return null
    // blown for something meanwhile, or somebody else has it
    const d = this.dead
    if (d && d.t > has.t - 0.05) return d.kind === 'goal_kick' || t - has.t > 1.5 ? null : has
    const o = this.track.owner(t)
    return o === g || (o < 0 && t - has.t < 0.3) ? has : null
  }

  /** What he's about when nothing has hold of him: sets ``doing`` and says which way he'd face. */
  private job(man: Man, s: Scene, waiting: boolean): number {
    const { ball, taking } = this
    const bx = ball.x - man.x
    const by = ball.y - man.y
    const far = Math.hypot(bx, by)
    const toBall = Math.atan2(by, bx)
    const fast = man.speed
    const going = Math.atan2(man.vy, man.vx)
    let doing: Doing = Do.free
    let want = toBall
    const play = this.dead === null
    if (taking.busy(man)) {
      this.doing(man, taking.stage === Stage.set ? Do.set : Do.free)
      man.alert += ((taking.act ? 0.7 : 0.1) - man.alert) * Math.min(1, s.dt * 4)
      return taking.face
    }
    man.alert += ((play ? clamp((34 - far) / 14, 0, 1) : man.team !== this.dead!.team && far < 30 ? 0.35 : 0) - man.alert) * Math.min(1, s.dt * 3)
    if (ball.man === man.i) {
      if (ball.hands) {
        doing = Do.hold
        want = this.dead ? Math.atan2(34 - man.y, (this.right === man.team ? 12 : -12)) : this.right === man.team ? 0 : Math.PI
      } else {
        doing = Do.dribble
        want = fast > 0.6 ? going : this.right === man.team ? 0 : Math.PI
        if (fast <= 0.6 && Math.abs(wrap(man.face - want)) < 1.3) want = man.face
        // about to kick it: he's turning to where it's going already
        const next = this.nextKick(man, s)
        if (next !== null) want = next
      }
    } else if (man.keeper) {
      doing = Do.keeper
      // out of his goal in a hurry, he runs like anyone else
      if (fast > 3.4 && Math.abs(wrap(going - toBall)) > 1.2) want = going
    } else if (fast > 4.3) {
      want = going
      if (waiting && Math.abs(wrap(going - toBall)) < 1.1) want = going + wrap(toBall - going) * 0.4
    } else if (fast > 0.5) {
      const off = wrap(toBall - going)
      const his = this.defending(man)
      // Square to the ball only giving ground to it or shuffling across: anybody going further than
      // that turns and runs, and watches it over his shoulder.
      const most = (his && far < 24 ? 2.7 : 1.1) * (man.square ? 1.15 : 0.9)
      man.square = Math.abs(off) > 0.9 && fast < most
      if (man.square) want = toBall
      else want = going + clamp(off * (waiting ? 0.9 : 0.5), waiting ? -1.1 : -0.55, waiting ? 1.1 : 0.55)
      if (his && play && far < 7 && ball.man >= 0) doing = Do.jockey
    } else {
      man.square = true
      if (this.inWall(man, s)) doing = Do.wall
      else want = toBall + 0.35 * Math.sin(man.beat * 0.23 + man.i)
    }
    this.doing(man, doing)
    return want
  }

  /** The way he'll face to kick the ball he has at his feet, if he's about to. */
  private nextKick(man: Man, s: Scene): number | null {
    const list = this.script.acts[man.i]
    for (let n = 0; n < list.length; n++) {
      const act = list[n]
      if (act.t <= s.pt || !isKick(act)) continue
      if (act.t - s.pt > 0.55 * s.rate) return null
      if (!act.set) this.workOut(act, man, s)
      return act.face
    }
    return null
  }

  doing(man: Man, what: Doing) {
    if (man.doing !== what) {
      man.doing = what
      man.since = 0
    }
  }

  /** Whether the other side has the ball. */
  private defending(man: Man): boolean {
    const { ball } = this
    if (ball.man >= 0) return sideOf(ball.man) !== man.team
    return this.sent !== null && this.sent.from >= 0 && sideOf(this.sent.from) !== man.team
  }

  /** Lined up between a dangerous free kick and his own goal: he stands there until it's taken, and
   * jumps if it's a shot. */
  private inWall(man: Man, s: Scene): boolean {
    const d = this.dead
    man.hop = 0
    if (!d) {
      if (man.walled < 0) return false
      const f = this.script.sent(s.pt)
      const a = (s.pt - man.walled) * tempo(s.rate)
      if (a > 0.62 || !f?.shot || Math.abs(f.t - man.walled) > 0.1) man.walled = -1
      else man.hop = Math.max(0, 1 - ((a - 0.3) / 0.26) ** 2)
      return man.walled >= 0
    }
    man.walled = -1
    if (d.variant !== 'dangerous_free_kick' || man.team === d.team) return false
    const far = Math.hypot(man.x - d.x, man.y - d.y)
    if (far < 7.8 || far > 10.6) return false
    const line = this.right === d.team ? 105 : 0
    if (Math.abs(wrap(Math.atan2(man.y - d.y, man.x - d.x) - Math.atan2(34 - d.y, line - d.x))) > 0.42) return false
    man.walled = d.until
    return true
  }

  /** Turn him toward ``want``, or the way his act has him: turning takes time. */
  private turn(man: Man, want: number, s: Scene, k: number) {
    const act = man.act
    const his = this.his(man.i)
    let most = TURN * (his ? 1.9 : man.pace > 5 ? 0.7 : 1)
    let to = want
    if (act && act.face !== null && man.a < (act.kind === 'dive' ? 1.1 : 0.3)) {
      to = act.face
      // round in time for the ball
      const left = man.a < 0 ? -man.a / Math.max(0.2, k * Math.max(1, s.rate)) : 0.05
      most = Math.max(TURN, Math.abs(wrap(to - man.face)) / Math.max(0.03, left * 0.8))
      // but a ball that hits a man, hits him however he's standing
      if (!isKick(act)) most = Math.min(most, act.kind === 'block' ? 11 : 18)
    } else if (act && (act.kind === 'fall' || act.kind === 'slide') && man.a < act.to - 0.4) to = man.face
    const gap = wrap(to - man.face)
    const by = s.fresh ? gap : clamp(gap * Math.min(1, s.dt * (his ? 24 : 13)), -most * s.dt, most * s.dt)
    man.face = wrap(man.face + by)
  }

  /** His body for this moment. */
  private live(man: Man, s: Scene, k: number) {
    const { ball } = this
    man.beat += s.dt
    man.since += s.dt
    const act = man.act
    const p = man.pose
    // his legs go round with the ground he covers, up to a point
    const going = Math.atan2(man.vy, man.vx)
    const rel = going - man.face
    const round = s.fresh ? 1 : 1 - Math.exp(-s.dt / 0.07)
    man.goF += ((man.pace > 0.05 ? Math.cos(rel) : 1) - man.goF) * round
    man.goS += ((man.pace > 0.05 ? Math.sin(rel) : 0) - man.goS) * round
    m.mf = man.goF
    m.ms = man.goS
    m.speed = man.pace
    m.beat = man.beat
    m.dt = s.dt
    m.leanF = man.leanF
    m.leanS = man.leanS
    const v = Math.hypot(man.vx, man.vy) / s.size
    const strides = Math.min(CADENCE, v / Math.max(0.3, pose.cycle(man.pace, m.mf, m.ms)))
    man.phase += strides * TWO_PI * s.dt
    if (man.phase > 1e4) man.phase -= TWO_PI * 1000
    m.phase = man.phase

    const key = man.doing * 1000 + (act ? 1 + (Math.round(act.t * 10) % 900) : 0)
    if (key !== man.key || s.fresh) {
      man.from.set(p)
      man.mix = s.fresh ? 1 : 0
      man.key = key
      man.stamp++
    }
    this.base(man, p)
    if (act) {
      const tempo = act.own && isKick(act) ? kickTempo(k, s.rate) : k
      const vf = Math.min(4, man.speed / Math.max(0.15, tempo) / s.size)
      const height = act.z
      if (act.kind === 'control' || act.kind === 'gather') act.z = Math.max(0.11, (height * TALL) / s.size)
      perform(p, act, man.a, vf, man.beat)
      act.z = height
    }
    this.signs(man, s, p)

    // his eyes on the ball
    const low = act !== null && (act.kind === 'fall' || act.kind === 'dive' || act.kind === 'throw')
    let look = 0
    let nod = 0
    if (!low) {
      const bx = ball.x - man.x
      const by = ball.y - man.y
      const far = Math.hypot(bx, by)
      look = clamp(wrap(Math.atan2(by, bx) - man.face), -1.15, 1.15)
      if (ball.man === man.i) look *= 0.3
      const rise = Math.atan2(ball.z * TALL - 1.6 * s.size, Math.max(0.7, far))
      nod = clamp(-rise, -0.75, 0.62) - Math.max(0, p[P.lean]) * 0.6
    }
    const e = 1 - Math.exp(-s.dt * 9)
    man.gaze += (look - man.gaze) * e
    man.nod += (nod - man.nod) * e
    if (!low) {
      p[P.look] = clamp(p[P.look] * 0.25 + man.gaze, -1.25, 1.25)
      p[P.nod] = p[P.nod] * 0.4 + man.nod * 0.8
    }

    if (man.mix < 1) {
      man.mix = Math.min(1, man.mix + s.dt / MIX)
      pose.blend(man.from, p, smooth(man.mix), p)
    }
    // his joints from the ground up: a jump moves the whole of him
    man.up = p[P.lift]
    p[P.lift] = 0
    man.bones.solve(p)
    p[P.lift] = man.up
  }

  /** How set a keeper is for a dead ball (0-1): down and ready as the taker comes up to a kick at goal. */
  private threat(man: Man): number {
    const d = this.dead!
    if (d.team === man.team || (d.kind !== 'penalty' && d.kind !== 'corner' && d.variant !== 'dangerous_free_kick')) return 0.15
    const { taking } = this
    if (taking.stage !== Stage.run) return 0.4
    return 0.4 + 0.6 * smooth(taking.going * 2)
  }

  /** What his body does with nothing in particular on. */
  base(man: Man, p: Pose) {
    const v = m.speed
    switch (man.doing) {
      case Do.dribble:
        pose.dribbling(p, m)
        break
      case Do.jockey:
        pose.jockey(p, m, man.look.left ? -1 : 1, this.dead ? 0 : clamp((2.6 - Math.hypot(this.ball.x - man.x, this.ball.y - man.y)) / 0.8, 0, 1))
        break
      case Do.keeper: {
        const want = this.dead ? this.threat(man) : clamp((46 - Math.hypot(this.ball.x - man.x, this.ball.y - man.y)) / 26, 0, 1)
        const near = (man.low += (want - man.low) * (man.mix === 0 ? 1 : Math.min(1, m.dt * 7)))
        const off = smooth((v - 2.4) / 1.6) // running for it, he's a man like any other
        if (off >= 1) {
          pose.moving(p, m)
          break
        }
        pose.keeperSet(p, m, near)
        const easy = (1 - near) * clamp(1 - v, 0, 1) * smooth((0.75 - near) / 0.3)
        if (easy > 0) pose.blend(p, pose.standing(other, m, man.look.habit), easy, p)
        if (off > 0) pose.blend(p, pose.moving(other, m), off, p)
        break
      }
      case Do.set:
        pose.setDown(p, m, smooth(this.taking.done * 5) * smooth((1 - this.taking.done) * 4))
        break
      case Do.hold:
        pose.holding(p, m)
        break
      case Do.wall:
        pose.wall(p, m, man.hop)
        break
      case Do.wings:
        pose.wings(p, m)
        break
      case Do.knees:
        pose.kneeSlide(p, man.since, man.beat)
        break
      case Do.leap:
        pose.leap(p, m)
        break
      case Do.arms:
        pose.armsUp(p, m)
        break
      case Do.hug:
        pose.hug(p, m)
        break
      case Do.down:
        pose.dejected(p, m, v > 1.8 ? 3 : man.look.habit)
        break
      default: {
        // standing, on his toes, or on the move, and everything in between
        const go = smooth((v - 0.12) / 0.4)
        if (go < 1) {
          pose.standing(p, m, man.look.habit)
          if (man.alert > 0.02) {
            pose.ready(other, m)
            pose.blend(p, other, smooth(man.alert), p)
          }
          if (go > 0) {
            pose.moving(other, m)
            pose.blend(p, other, go, p)
          }
        } else pose.moving(p, m)
      }
    }
  }

  /** Pointing, calling, clapping: what men do with their arms when the ball's somewhere else. */
  private signs(man: Man, s: Scene, p: Pose) {
    const { ball } = this
    if (!man.gesture) {
      if (man.act || man.doing !== Do.free || man.pace > 3.4 || ball.man === man.i || man.team > 1) return
      // about once in fifteen seconds each
      const turn = Math.floor(man.beat / 1.5)
      if (Math.floor((man.beat - s.dt) / 1.5) === turn || chance(man.id + turn, 31) > 0.1) return
      const what = chance(man.id + turn, 32)
      const to = wrap(Math.atan2(ball.y - man.y, ball.x - man.x) - man.face)
      man.sign(this.dead ? (what < 0.55 ? 2 : 1) : 1, 1.1 + 0.6 * what, to > 0 ? 1 : -1)
      return
    }
    man.gestureAt += s.dt
    const w = smooth(man.gestureAt / 0.18) * smooth((man.gestureFor - man.gestureAt) / 0.25)
    if (man.gestureAt >= man.gestureFor || (man.act && man.act.kind !== 'stumble' && man.a < 0.25)) {
      man.gesture = 0
      return
    }
    switch (man.gesture) {
      case 1:
        pose.point(p, man.side, 0.12 + 0.1 * Math.sin(man.beat * 5), w)
        break
      case 2:
        pose.clap(p, man.beat, w)
        break
      case 3:
        pose.point(p, man.side, 1, w)
        break
      case 4:
        pose.innocent(p, w)
        break
      case 5:
        pose.anguish(p, w)
        break
      case 6: {
        // he blows, then points the way it goes
        const blow = smooth((0.62 - man.gestureAt) / 0.15)
        pose.whistle(p, w * blow)
        if (blow < 1) pose.point(p, man.side, 0.18, w * (1 - blow))
        break
      }
      case 7:
      case 8:
        pose.point(p, 1, 1, w)
        break
    }
  }

  /** Where the ball's drawn. */
  private moveBall(s: Scene) {
    const { ball, men, track, script } = this
    track.ball(s.pt, b3)
    let tx = b3[0]
    let ty = b3[1]
    let tz = b3[2]
    const px = ball.x
    const py = ball.y
    const pz = ball.z
    let has = ball.man
    const g = s.goal
    if (g && s.pt >= g.t - 0.02 && (g.releaseT === null || s.pt < g.releaseT)) {
      const [gx, gy, gz] = goalBall(g)
      has = ball.man = -1
      ball.hands = false
      this.runOn(s, gx, gy, gz, px, py)
      return
    }
    if (this.outOfPlay(s)) {
      has = ball.man = -1
      ball.hands = false
      this.runOn(s, ball.lp[0], ball.lp[1], ball.lp[2], px, py)
      return
    }
    if (has >= 0) {
      const man = men[has]
      const act = man.act
      if (ball.hands || (act && act.kind === 'drive' && this.caught(has, s.pt))) {
        this.inHands(man, s, spot)
        tx = spot[0]
        ty = spot[1]
        tz = spot[2]
        if (!ball.hands && act) {
          // from his hands down to his boot
          const q = smooth((man.a + 0.2) / 0.2)
          tx += (man.x + (Math.cos(man.face) * KICK_F - Math.sin(man.face) * KICK_S * act.side) * s.size - tx) * q
          ty += (man.y + (Math.sin(man.face) * KICK_F + Math.cos(man.face) * KICK_S * act.side) * s.size - ty) * q
          tz *= 1 - 0.72 * q * q
        }
      } else {
        // at his feet: each stride he pushes it on and runs up to it again
        const u = man.phase / TWO_PI - Math.floor(man.phase / TWO_PI)
        let f = man.pace > 0.5 ? 0.42 + clamp(man.pace * 0.085, 0.06, 0.5) * Math.pow(4 * u * (1 - u), 0.8) : 0.42 + 0.03 * Math.sin(man.beat * 1.7)
        let side = 0.1 * (man.look.left ? -1 : 1)
        let way = man.pace > 0.8 ? Math.atan2(man.vy, man.vx) : man.face
        let q = 0
        if (act && isKick(act) && man.a < 0) {
          q = smooth((man.a + 0.34) / 0.24)
          f += (KICK_F - f) * q
          side += (KICK_S * act.side - side) * q
          way += wrap(man.face - way) * q
        }
        // however sharply he turns, it's never behind him
        const round = clamp(wrap(way - man.face), -FRONT, FRONT)
        ball.round = s.fresh || this.lastContact !== 1e6 + has ? round : ball.round + (round - ball.round) * Math.max(q * q, 1 - Math.exp(-s.dt * 14))
        way = man.face + ball.round
        tx = man.x + (Math.cos(way) * f - Math.sin(way) * side) * s.size
        ty = man.y + (Math.sin(way) * f + Math.cos(way) * side) * s.size
        tz = 0
      }
    }
    // how it was last met or kicked: from there it goes on along the engine's path
    const last = this.lastMet(s.pt)
    const ex = b3[0]
    const ey = b3[1]
    const key = has >= 0 ? 1e6 + has : last ? Math.round(last.t * 10) : 0
    const moved = Math.hypot(ex - ball.ex, ey - ball.ey) // by the engine: put down somewhere else?
    const jumped = moved > 1.5 + 45 * Math.max(0, s.dm)
    if (jumped) ball.hop = moved
    if (s.fresh || (jumped && has < 0)) {
      ball.dx = ball.dy = ball.dz = 0
      if (!s.fresh) ball.show = 0
      this.lastContact = key
    } else if (key !== this.lastContact) {
      this.lastContact = key
      if (has >= 0) {
        // it comes to him as it was going, not after him from where it was in the last picture
        ball.dx = clamp(px + ex - ball.ex - tx, -3, 3)
        ball.dy = clamp(py + ey - ball.ey - ty, -3, 3)
        ball.dz = pz - tz
        ball.over = 0
      } else if (last) {
        // it leaves the place he met it, which may be a step from where the engine has it
        this.offPath(last, s, spot)
        ball.dx = spot[0]
        ball.dy = spot[1]
        ball.dz = spot[2]
        const f = script.sent(last.t + 0.05)
        const time = f && f.until < Infinity && f.t >= last.t - 0.15 ? f.until - last.t : 0.9
        ball.t0 = last.t
        ball.straight = f !== null && f.shot && last.kind === 'header'
        ball.over = clamp(time * (ball.dz > 0.5 ? 0.9 : 0.55), 0.15, 1.2)
      }
    }
    let w: number
    if (ball.over > 0) {
      w = clamp((s.pt - ball.t0) / ball.over, 0, 1)
      const xy = 1 - smooth(w)
      tx += ball.dx * xy
      ty += ball.dy * xy
      tz += ball.dz * (ball.straight ? 1 - w : 1 - w * w)
    } else {
      w = Math.exp(-s.dt * 13)
      ball.dx *= w
      ball.dy *= w
      ball.dz *= w
      tx += ball.dx
      ty += ball.dy
      tz += ball.dz
    }
    if (has < 0) {
      // to the next man's head, his hands or his boot, which may not be quite where the engine has it
      const next = this.nextMet(s.pt)
      if (next && next.known && !next.own) {
        // from when he starts for it, so it bends to him and doesn't step
        const lead = Math.min(0.75, -next.from / tempo(s.rate), last ? next.t - last.t : 0.75)
        const q = lead > 0 ? smooth((s.pt - next.t + lead) / lead) : 1
        if (q > 0) {
          this.offPath(next, s, spot)
          const drop = this.snatched(next, s.pt)
          tz += drop[0]
          spot[2] -= drop[1]
          tx += spot[0] * q
          ty += spot[1] * q
          tz += spot[2] * q
          if (tz < 0) tz = 0
        }
      }
    }
    const run = Math.hypot(tx - px, ty - py)
    if (!s.fresh && !jumped && run > 1e-4) {
      ball.way = Math.atan2(ty - py, tx - px)
      ball.roll += Math.min(1.4, run / (0.11 * s.size))
    }
    ball.speed = s.dm > 0 ? run / s.dm : ball.speed
    ball.x = tx
    ball.y = ty
    ball.z = Math.max(0, tz)
    ball.ex = ex
    ball.ey = ey
  }

  /** How far the part of him that meets the ball in ``act`` is from where the engine has the ball then
   * (x, y and height), into ``out``. */
  private offPath(act: Act, s: Scene, out: Float64Array) {
    const man = this.men[act.p]
    const height = act.z
    if (act.kind === 'control' || act.kind === 'gather') act.z = Math.max(0.11, (height * TALL) / s.size)
    meets(act, out)
    act.z = height
    this.track.ball(act.t, c3)
    const yet = act.t > s.pt // he's still on his way to it
    const face = yet ? (act.face ?? man.face) : man.face
    const c = Math.cos(face)
    const n = Math.sin(face)
    const x = (yet ? act.hx : man.x) + (c * out[0] - n * out[1]) * s.size - c3[0]
    const y = (yet ? act.hy : man.y) + (n * out[0] + c * out[1]) * s.size - c3[1]
    out[0] = clamp(x, -2, 2)
    out[1] = clamp(y, -2, 2)
    // off the ground: a ball at his feet lies on it
    out[2] = isKick(act) && act.kind !== 'throw' && act.kind !== 'bowl' && act.kind !== 'roll' ? act.z : (out[2] * s.size) / TALL - c3[2]
  }

  /** A ball in the air is on the ground in the engine's next step once somebody has it, from however
   * high: it's seen to come on down as it was falling instead. How much higher than the engine has it
   * that is now, and as he meets it. */
  private snatched(act: Act, t: number): Float64Array {
    const { track } = this
    fell[0] = fell[1] = 0
    track.ball(act.t - 0.1, c3)
    const z = c3[2]
    if (z < 0.8) return fell
    track.ball(act.t, c3)
    const end = c3[2]
    if (z - end < 0.8) return fell
    track.ball(act.t - 0.2, c3)
    const falls = clamp(c3[2] - z, -0.6, 1.4) // in a step
    if (z - end < falls + 0.4) return fell
    const on = Math.max(end, z - falls) // where it would be
    fell[1] = on - end
    fell[0] = fell[1] * clamp((t - act.t + 0.1) / 0.1, 0, 1)
    return fell
  }

  /** Put the ball straight at (``x``, ``y``, ``z``). */
  private runOn(s: Scene, x: number, y: number, z: number, px: number, py: number) {
    const { ball } = this
    const run = Math.hypot(x - px, y - py)
    if (run > 1e-4 && run < 6) {
      ball.way = Math.atan2(y - py, x - px)
      ball.roll += Math.min(1.4, run / (0.11 * s.size))
    }
    ball.x = x
    ball.y = y
    ball.z = Math.max(0, z)
    ball.dx = ball.dy = ball.dz = 0
    ball.ex = x
    ball.ey = y
    this.lastContact = -2
  }

  /** Whether the ball has gone out and is still running: the engine leaves it on the line until it's
   * put down for the restart, and a shot over the bar that stops dead at the goal line looks silly. */
  private outOfPlay(s: Scene): boolean {
    const { ball, dead: d, track } = this
    if (!d || (d.kind !== 'goal_kick' && d.kind !== 'corner' && d.kind !== 'throw_in') || ball.hands) {
      ball.loose = false
      return false
    }
    const { lp, lv } = ball
    if (ball.lt !== d.t) {
      const last = this.lastMet(d.t + 0.15)
      if (last && last.t > s.pt && !s.fresh) return false // it's on its way to the man it goes out off
      ball.lt = d.t
      ball.loose = false
      if (s.fresh || s.pt > d.t + 1.2) return false
      track.ball(d.t, b3)
      track.ball(d.t - 0.1, c3)
      let vx = (b3[0] - c3[0]) / 0.1
      let vy = (b3[1] - c3[1]) / 0.1
      let vz = (b3[2] - c3[2]) / 0.1
      if (last && d.t - last.t < 0.35 && (last.kind === 'tip' || last.kind === 'dive' || last.kind === 'block' || last.kind === 'gather')) {
        // turned round the post, over the bar or off a man: it goes on slower, and up
        track.ball(last.t - 0.05, b3)
        track.ball(last.t - 0.15, c3)
        const line = d.x > 52.5 ? 1 : -1
        // enough to be over the line from where it was met
        const left = Math.max(0, line > 0 ? 105 - last.x : last.x)
        vx = line * Math.max(4.5 + left * 0.85, Math.abs(b3[0] - c3[0]) * 3.5)
        vy = (b3[1] - c3[1]) * 3 + (last.y > 34 ? 3.4 : -3.4)
        vz = last.kind === 'block' ? 3.5 : 5.2
        if (d.kind === 'throw_in') {
          // off him and out to the side, where it'll be thrown in from
          const far = Math.max(0.5, Math.hypot(d.x - last.x, d.y - last.y))
          const v = 7 + far * 0.5
          vx = ((d.x - last.x) / far) * v
          vy = ((d.y - last.y) / far) * v
          vz = 2.6
        }
        b3[0] = last.x
        b3[1] = last.y
        b3[2] = Math.max(last.z, 0.3)
      }
      const v = Math.hypot(vx, vy)
      if (v < 0.5) return false
      const slow = Math.min(1, 26 / v)
      lp[0] = b3[0]
      lp[1] = b3[1]
      lp[2] = b3[2]
      lv[0] = vx * slow
      lv[1] = vy * slow
      lv[2] = clamp(vz, -12, 9)
      track.ball(d.t + 0.12, c3)
      ball.lx = c3[0]
      ball.ly = c3[1]
      ball.loose = true
    }
    if (!ball.loose) return false
    track.ball(s.pt, b3)
    if (s.pt > d.t + 0.15 && Math.hypot(b3[0] - ball.lx, b3[1] - ball.ly) > 0.3) {
      ball.loose = false
      ball.show = 0
      return false
    }
    let left = Math.min(1.5, Math.max(0, s.dm))
    while (left > 1e-4) {
      const h = Math.min(0.03, left)
      left -= h
      lv[2] -= 9.81 * h
      for (let i = 0; i < 3; i++) lp[i] += lv[i] * h
      if (lp[2] <= 0) {
        lp[2] = 0
        lv[2] = lv[2] < -1.2 ? -lv[2] * 0.52 : 0
        const v = Math.hypot(lv[0], lv[1])
        const rub = v > 0 ? Math.max(0, 1 - (3.4 * h) / v) : 0
        lv[0] *= rub
        lv[1] *= rub
      }
      // the boards, and the people behind them
      const x = lp[0] < -BOARDS_X ? -1 : lp[0] > 105 + BOARDS_X ? 1 : 0
      const y = lp[1] < -BOARDS_Y ? -1 : lp[1] > 68 + BOARDS_Y ? 1 : 0
      if (x && lv[0] * x > 0 && (lp[2] < 1 || lp[0] * x > (x > 0 ? 105 : 0) + BOARDS_X + 5)) lv[0] *= -0.22
      if (y && lv[1] * y > 0 && (lp[2] < 1 || lp[1] * y > (y > 0 ? 68 : 0) + BOARDS_Y + 4)) lv[1] *= -0.22
    }
    return true
  }

  /** Between his hands, on the pitch: x, y and height. */
  private inHands(man: Man, s: Scene, out: Float64Array) {
    const { at: j } = man.bones
    const f = (j[J.handL * 3] + j[J.handR * 3]) / 2
    const r = (j[J.handL * 3 + 1] + j[J.handR * 3 + 1]) / 2
    const h = (j[J.handL * 3 + 2] + j[J.handR * 3 + 2]) / 2 + man.up
    const c = Math.cos(man.face)
    const n = Math.sin(man.face)
    out[0] = man.x + (c * f - n * r) * s.size
    out[1] = man.y + (n * f + c * r) * s.size
    out[2] = (h * s.size) / TALL
  }

  /** The last act in which somebody met or kicked the ball, up to ``t``. */
  private lastMet(t: number): Act | null {
    let best: Act | null = null
    for (let i = 0; i < PLAYERS; i++) {
      const list = this.script.acts[i]
      for (let n = list.length - 1; n >= 0; n--) {
        const act = list[n]
        if (act.t > t || !touches(act)) continue
        if (!best || act.t > best.t) best = act
        break
      }
    }
    return best && t - best.t < 6 ? best : null
  }

  /** The next man to meet it, within a second. */
  private nextMet(t: number): Act | null {
    let best: Act | null = null
    for (let i = 0; i < PLAYERS; i++) {
      const list = this.script.acts[i]
      for (let n = 0; n < list.length; n++) {
        const act = list[n]
        if (act.t <= t || !touches(act)) continue
        if (act.t < t + 1 && (!best || act.t < best.t)) best = act
        break
      }
    }
    return best
  }
}

/** Whether the ball is met in ``act`` (and not just gone for). */
const touches = (act: Act) => !act.beaten && act.kind !== 'stumble' && act.kind !== 'fall' && act.kind !== 'tackle' && act.kind !== 'slide' && act.kind !== 'feint'

/** How far a colour is from both sides' shirts. */
const clear = (c: string, kits: [Kit, Kit]) => Math.min(distance(c, kits[0].shirt), distance(c, kits[1].shirt), distance(c, kits[0].keeper.shirt) + 0.08, distance(c, kits[1].keeper.shirt) + 0.08)
