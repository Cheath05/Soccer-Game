// The referee and his two assistants. They aren't in the match's data: they're put on the pitch here
// from what it says. The referee keeps up with play a few metres off the ball, and out of the crowd in
// front of goal; he blows, points and shows cards. Each assistant stays level with the last defender
// but one in his half, and flags.

import { PLAYERS, REFEREE, type Cast, type Man, type Scene } from './bodies'
import { sideOf, type Call } from './acts'
import { PITCH_LENGTH } from './pitch'
import { clamp } from './rig/pose'

const ROUND = 5 // metres the referee keeps from the ball on his way past it
const ASIDE = 2 // metres from a player at which he starts to give way
const at = new Float64Array(2)

export class Officials {
  private wantX = 45
  private wantY = 40
  private goes = 1 // the way the side on the ball is playing: 1 to the right
  /** Showing a card, or blowing up: he goes to the man, for so many real seconds. */
  private busy = 0
  private card = 0 // seconds until the card comes out
  private bx = 0
  private by = 0

  /** Something they act on has just been seen. */
  call(cast: Cast, c: Call) {
    const ref = cast.men[REFEREE]
    const flagman = cast.men[c.x > 52.5 ? REFEREE + 1 : REFEREE + 2]
    switch (c.kind) {
      case 'foul':
      case 'penalty':
        ref.sign(6, c.kind === 'penalty' ? 1.9 : 1.2)
        this.go(c.x, c.y, 1.4)
        break
      case 'yellow':
      case 'red':
        // the whistle first, then out with the card
        cast.card(ref, c.kind === 'red' ? '#e0262c' : '#f7d417')
        this.card = 0.75
        this.go(cast.men[c.p]?.x ?? c.x, cast.men[c.p]?.y ?? c.y, 2.9)
        break
      case 'offside':
        ref.sign(6, 1)
        flagman.sign(8, 1.8)
        break
      case 'goal':
      case 'half':
        ref.sign(6, 1.2)
        break
      default:
        break
    }
  }

  private go(x: number, y: number, time: number) {
    this.busy = time
    this.bx = x
    this.by = y
  }

  step(cast: Cast, s: Scene) {
    const { ball, men, dead } = cast
    // --- the referee: behind play and to one side of it, out of its way, or on ahead of it when it
    // starts at the back: well ahead of a keeper with the ball in his hands
    const ref = men[REFEREE]
    this.busy = Math.max(0, this.busy - s.dt)
    if (this.card > 0 && (this.card -= s.dt) <= 0) ref.sign(7, 2)
    if (ball.man >= 0) this.goes = sideOf(ball.man) === cast.right ? 1 : -1
    const up = this.goes > 0 ? ball.x : PITCH_LENGTH - ball.x
    const ahead = ball.hands && !dead ? 26 : 13 - 20 * clamp((up - 18) / 24, 0, 1)
    let tx = clamp(ball.x + this.goes * ahead, 17.5, PITCH_LENGTH - 17.5)
    let ty = ball.y + (ball.y > 36 ? -9 : 8.5)
    if (this.busy > 0) {
      const a = Math.atan2(ref.y - this.by, ref.x - this.bx)
      tx = this.bx + Math.cos(a) * 2.6
      ty = this.by + Math.sin(a) * 2.6
    } else if (cast.party.on) {
      // back toward the middle, out of the celebrations
      tx = 52.5 + (ball.x > 52.5 ? 9 : -9)
      ty = 40
    } else if (dead) {
      if (dead.kind === 'corner') {
        tx = dead.x > 52 ? 87.5 : 17.5
        ty = dead.y > 34 ? 27 : 41
      } else if (dead.kind === 'goal_kick' || dead.kind === 'kickoff') {
        tx = 52.5 + (dead.x > 52.5 ? 4 : -4)
        ty = 45
      } else if (dead.kind === 'penalty') {
        tx = dead.x > 52 ? 90 : 15
        ty = 45
      }
    }
    const e = cast.reset ? 1 : Math.min(1, Math.max(s.dm * 0.7, s.dt))
    this.wantX += (clamp(tx, 6, 99) - this.wantX) * e
    this.wantY += (clamp(ty, 5, 63) - this.wantY) * e
    tx = this.wantX
    ty = this.wantY
    if (this.busy <= 0) {
      // round the ball and the man with it, not over them
      const it = dead ?? ball
      const dx = tx - ref.x
      const dy = ty - ref.y
      const far = Math.hypot(dx, dy)
      const past = ((it.x - ref.x) * dx + (it.y - ref.y) * dy) / Math.max(1e-3, far)
      const off = ((it.x - ref.x) * dy - (it.y - ref.y) * dx) / Math.max(1e-3, far)
      if (past > 0 && past < far + ROUND && Math.abs(off) < ROUND) {
        const side = off < 0 ? 1 : -1
        tx = it.x + (side * dy * ROUND * 1.2) / far
        ty = it.y - (side * dx * ROUND * 1.2) / far
      }
    }
    // and out of the way of anybody he'd run into
    for (let i = 0; i < PLAYERS; i++) {
      const man = men[i]
      const dx = ref.x - man.x
      const dy = ref.y - man.y
      const far = Math.hypot(dx, dy)
      if (!man.on || far > ASIDE || far < 1e-3) continue
      tx += (dx / far) * (ASIDE - far) * 5
      ty += (dy / far) * (ASIDE - far) * 5
    }
    this.glide(ref, tx, ty, 6.4, s, cast.reset)
    ref.on = true
    let want = Math.atan2(ball.y - ref.y, ball.x - ref.x)
    if (this.busy > 0) want = Math.atan2(this.by - ref.y, this.bx - ref.x)
    else if (ref.speed > 3.4) want = Math.atan2(ref.vy, ref.vx)
    cast.stand(ref, want, s)

    // --- the assistants
    for (let side = 0; side < 2; side++) {
      const man = men[REFEREE + 1 + side]
      const right = side === 0
      const line = this.lastButOne(cast, right, s.pt)
      const deep = right ? Math.max(52.5, line, Math.min(105, ball.x)) : Math.min(52.5, line, Math.max(0, ball.x))
      // at a corner by his flag he steps back behind the line, out of the taker's way
      const corner = dead?.kind === 'corner' && dead.x > 52.5 === right && dead.y > 34 !== right
      this.glide(man, corner ? (right ? PITCH_LENGTH + 2.8 : -2.8) : clamp(deep, 0.5, PITCH_LENGTH - 0.5), right ? -1.5 : 69.5, 7.4, s, cast.reset)
      man.on = true
      const inward = right ? Math.PI / 2 : -Math.PI / 2
      cast.stand(man, man.speed > 3 ? Math.atan2(man.vy, man.vx) : inward, s)
      man.prop = 'flag'
    }
    ref.prop = ref.gesture === 7 ? 'card' : 'none'
  }

  /** x of the last defender but one at that end (the keeper is usually the last). */
  private lastButOne(cast: Cast, right: boolean, t: number): number {
    const team = right ? 1 - cast.right : cast.right
    let first = right ? -Infinity : Infinity
    let second = first
    for (let i = team * 11; i < team * 11 + 11; i++) {
      cast.track.man(i, t, at)
      if (at[0] < -5) continue
      const x = at[0]
      if (right ? x > first : x < first) {
        second = first
        first = x
      } else if (right ? x > second : x < second) second = x
    }
    return Number.isFinite(second) ? second : 52.5
  }

  /** Move him toward a place at up to ``top`` metres a match second, or straight there with everybody
   * else (``atOnce``). */
  private glide(man: Man, tx: number, ty: number, top: number, s: Scene, atOnce: boolean) {
    const px = man.x
    const py = man.y
    const dx = tx - man.x
    const dy = ty - man.y
    const far = Math.hypot(dx, dy)
    if (s.fresh || atOnce || far > 45) {
      man.x = tx
      man.y = ty
      man.halt()
      return
    }
    // on the match's clock, but he isn't stuck to the spot while it's stopped
    const time = Math.max(s.dm, this.busy > 0 ? s.dt * 0.9 : s.dt * 0.5)
    const v = far < 0.25 ? 0 : Math.min(top, far * 0.9)
    if (far > 1e-3) {
      man.x += (dx / far) * v * time
      man.y += (dy / far) * v * time
    }
    man.moved(px, py, s.dt, s.rate, s.size)
  }
}
