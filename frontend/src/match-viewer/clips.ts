// Stretches of the match kept to be seen again (replay.ts plays them): the last goal and the last big
// chance, cut from the frames the picture already has. The server knows nothing of it.

import { Pace } from './pace'
import type { PlayerInfo, Snapshot } from './pitch'
import type { Action, FeedItem, GoalInfo, Kit, Venue } from './protocol'
import type { Tape } from './track'

const LEAD = 8 // match seconds before the shot
const AFTER = 3.6 // and after a chance
const BEFORE = 45 // actions from longer ago: who's waiting over a dead ball
const BIG = 0.15 // the xG that makes a chance a big one

export interface Clip {
  kind: 'goal' | 'chance'
  t: number // when it went in, or when it was hit
  shot: number // when it was hit
  who: string
  how: string // how a chance ended: "saved", "wide", "blocked"
  team: number
  from: number
  to: number
  frames: Snapshot[]
  actions: Action[]
  goal: GoalInfo | null
  // the men and the ground as they were
  lineup: PlayerInfo[]
  kits: [Kit, Kit]
  venue: Venue
  mine: number
}

/** Who's playing where, for the names and the shirts. */
type Sides = Pick<Clip, 'lineup' | 'kits' | 'venue' | 'mine'>
type Shot = Action & { k: 'shot' }

function cut(tape: Tape, from: number, to: number): Pick<Clip, 'frames' | 'actions' | 'from' | 'to'> {
  const frames = tape.frames.filter((f) => f.t >= from && f.t <= to)
  return {
    frames,
    actions: tape.actions.filter((a) => a.t >= from - BEFORE && a.t <= to),
    from: frames.length ? Math.max(from, frames[0].t) : from,
    to: frames.length ? Math.min(to, frames[frames.length - 1].t) : to,
  }
}

const sides = (m: Sides): Sides => ({ lineup: m.lineup, kits: m.kits, venue: m.venue, mine: m.mine })
const name = (m: Sides, i: number) => m.lineup.find((p) => p.index === i)?.name ?? ''

/** A goal at ``t``, as it's seen going in. */
export function goalClip(tape: Tape, t: number, info: GoalInfo | null, m: Sides): Clip | null {
  const shot = [...tape.actions].reverse().find((a): a is Shot => a.k === 'shot' && a.t <= t + 0.05 && a.t > t - 6)
  const scored = tape.actions.find((a) => a.k === 'goal' && Math.abs(a.t - t) < 0.06)
  const hit = shot?.t ?? t - 1
  const clip = cut(tape, hit - LEAD, t + 1.5)
  if (clip.frames.length < 4) return null
  const team = scored?.k === 'goal' ? scored.team : 0
  return { kind: 'goal', t, shot: hit, who: info?.scorer ?? (scored ? name(m, scored.p) : ''), how: '', team, goal: info, ...clip, to: t, ...sides(m) }
}

/** A chance worth seeing again, or null for any other shot. */
export function chanceClip(tape: Tape, shot: Shot, m: Sides): Clip | null {
  if (shot.xg < BIG || shot.outcome === 'goal') return null
  const clip = cut(tape, shot.t - LEAD, shot.t + AFTER)
  if (clip.frames.length < 4) return null
  const how = shot.outcome === 'saved' ? 'saved' : shot.outcome === 'blocked' ? 'blocked' : shot.aim[1] > 2.44 ? 'over' : 'wide'
  return { kind: 'chance', t: shot.t, shot: shot.t, who: name(m, shot.p), how, team: shot.p < 11 ? 0 : 1, goal: null, ...clip, ...sides(m) }
}

/** How fast it's shown again: near enough real time as it builds, slow from just before the ball's hit. */
export function replayPace(clip: Pick<Clip, 'shot'>): Pace {
  return new Pace([[clip.shot - 1.2, 1.35], [clip.shot - 0.7, 0.42]])
}

/** The last goal and the last big chance there's been, to watch again. */
export interface Clips {
  goal: Clip | null
  chance: Clip | null
}

/** "Morgan's goal, 78'" or "Drinan's chance, 81' (saved)". */
export function clipText(clip: Clip, feed: FeedItem[]): string {
  // the commentary has it by the football clock
  const said = feed.find((f) => f.clock && Math.abs(f.t - clip.t) < 0.35)?.clock ?? ''
  const what = clip.goal?.own_goal ? `${clip.who}, own goal` : clip.kind === 'goal' ? `${clip.who}'s goal` : `${clip.who}'s chance`
  return `${what}${said ? `, ${said}` : ''}${clip.how ? ` (${clip.how})` : ''}`
}
