// What the buttons say, for the server: the sticks and the buttons held as they stand, and what has
// been pressed and let go of since. A strike (a pass, a cross, a shot) is wound up while its button is
// down, and goes when it's let go. What each is for is the engine's to know (match/engine/own_man.py).

import { type Button, isDown, type Raw, REST } from './controller'

export type Strike = 'pass' | 'through' | 'lob' | 'shoot'
type Did = [what: Strike | 'skill', how: 'down' | 'up', held: number, l1: boolean, r1: boolean]

export interface PadMessage {
  type: 'pad'
  x: number
  y: number
  sprint: boolean
  l1: boolean
  l2: boolean
  r1: boolean
  did: Did[]
  /** Where the picture has him, and which way he's going (match-viewer/legs.ts): when, where, how fast. */
  me?: [t: number, x: number, y: number, vx: number, vy: number]
}

const STRIKES: [Button, Strike][] = [['cross', 'pass'], ['triangle', 'through'], ['square', 'lob'], ['circle', 'shoot']]
const SLACK = 0.14 // of a stick's way: it's never quite still in the middle...
const FULL = 0.94 // ...and doesn't always get to the end
const MOVED = 0.04 // less than this of a change isn't worth a message
const EVERY = 30 // milliseconds between two that say no more than where the stick is
const FLICK = 0.6 // the right stick this far over is a skill move...
const BACK = 0.3 // ...and has to come back this far for another

/** A stick with the slack taken out. */
export function stick(x: number, y: number): [number, number] {
  const far = Math.hypot(x, y)
  if (far < SLACK) return [0, 0]
  const to = Math.min(1, (far - SLACK) / (FULL - SLACK)) / far
  return [Math.round(x * to * 100) / 100, Math.round(y * to * 100) / 100]
}

export class Hands {
  /** Seconds of holding a button down that fill the bar. */
  fills = 0.9
  private was: Raw = REST
  private readonly winding = new Map<Strike, { at: number; l1: boolean; r1: boolean }>()
  private sent: PadMessage | null = null
  private sentAt = -Infinity
  private flicked = false

  /** Take in how it stands at ``now`` (milliseconds): what there is to tell the server, if anything.
   * ``runs``: he's on the move, and it has to be told where he is all the time. */
  feel(raw: Raw, now: number, runs = false): PadMessage | null {
    const [l1, r1] = [isDown(raw, 'l1'), isDown(raw, 'r1')]
    const did: Did[] = []
    for (const [button, what] of STRIKES) {
      const wound = this.winding.get(what)
      if (wound) {
        // held at any time while he winds it up
        wound.l1 ||= l1
        wound.r1 ||= r1
      }
      if (isDown(raw, button) === isDown(this.was, button)) continue
      if (isDown(raw, button)) {
        this.winding.set(what, { at: now, l1, r1 })
        did.push([what, 'down', 0, l1, r1])
      } else if (wound) {
        did.push([what, 'up', this.share(wound.at, now), wound.l1, wound.r1])
        this.winding.delete(what)
      }
    }
    const over = Math.hypot(raw.rx, raw.ry)
    if (over > FLICK && !this.flicked) did.push(['skill', 'down', 0, l1, r1])
    this.flicked = over > (this.flicked ? BACK : FLICK)
    this.was = raw
    const [x, y] = stick(raw.x, raw.y)
    const message: PadMessage = { type: 'pad', x, y, sprint: isDown(raw, 'r2'), l1, l2: isDown(raw, 'l2'), r1, did }
    const { sent } = this
    const pressed = did.length > 0 || !sent || sent.sprint !== message.sprint || sent.l1 !== l1 || sent.l2 !== message.l2 || sent.r1 !== r1
    const moved = !sent || Math.hypot(sent.x - x, sent.y - y) > MOVED || (x === 0 && y === 0 && (sent.x !== 0 || sent.y !== 0))
    if (!pressed && !((moved || runs) && now - this.sentAt >= EVERY)) return null
    this.sent = message
    this.sentAt = now
    return message
  }

  /** Nobody was listening: what's held now is told again, and a button that's down has to be pressed
   * afresh. */
  again(raw: Raw) {
    this.sent = null
    this.was = raw
    this.flicked = Math.hypot(raw.rx, raw.ry) > BACK
    this.winding.clear()
  }

  /** The strike he's winding up, and how full the bar is. */
  power(now: number): { what: Strike; share: number } | null {
    let last: { what: Strike; at: number } | null = null
    for (const [what, { at }] of this.winding) if (!last || at > last.at) last = { what, at }
    return last && { what: last.what, share: this.share(last.at, now) }
  }

  private share(at: number, now: number): number {
    return Math.round(Math.min(1, (now - at) / 1000 / this.fills) * 1000) / 1000
  }
}
