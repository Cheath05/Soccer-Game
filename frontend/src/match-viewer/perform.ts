// An act on a body: the pose for so many seconds from its moment, and where in that pose the ball is
// met, so the picture can put his boot, his head or his gloves on it.

import type { Act } from './acts'
import * as pose from './rig/pose'
import { clamp, type Pose } from './rig/pose'
import { J, Skeleton } from './rig/skeleton'

/** The ball's place at a kick, from the hips' ground: forward and to the side of the foot he uses. */
export const KICK_F = 0.46
export const KICK_S = 0.1

const TUMBLE = 1.2 // seconds until he's lying still

/** ``act`` over the pose ``p``, ``a`` seconds from its moment. ``vf``: how fast he's going on over the
 * planted foot (metres a second of the act). ``beat``: his own clock. */
export function perform(p: Pose, act: Act, a: number, vf: number, beat: number) {
  const w = pose.window(a, act.from, act.to)
  const left = act.side < 0
  if (left) pose.mirror(p)
  switch (act.kind) {
    case 'pass':
    case 'drive':
    case 'shot':
    case 'cross':
      pose.kick(p, a, act.kind, KICK_F, KICK_S, act.z || 0.11, vf, w)
      break
    case 'throw':
      pose.throwIn(p, a, w)
      break
    case 'bowl':
      pose.bowl(p, a, w)
      break
    case 'roll':
      pose.rollOut(p, a, w)
      break
    case 'control':
      pose.control(p, a, 0.48, 0.1, Math.max(0.11, act.z), w)
      break
    case 'gather':
      pose.take(p, a, act.z > 1.5 ? 0.24 : 0.42, 0, handsAt(act), act.high, w)
      break
    case 'dive':
      pose.dive(p, a, act.high, act.far, w)
      break
    case 'tip':
      pose.tipOver(p, a, act.high, w)
      break
    case 'header':
      pose.header(p, a, act.high, w)
      break
    case 'tackle':
      pose.tackle(p, a, 0.72, 0.08, w)
      break
    case 'slide':
      pose.slide(p, a, w)
      break
    case 'stumble':
      pose.stumble(p, a, w)
      break
    case 'fall':
      if (a < TUMBLE) pose.tumble(p, Math.max(0, a), w)
      else if (a < TUMBLE + act.lie) pose.hurt(p, beat)
      else {
        const up = a - TUMBLE - act.lie
        pose.rise(p, up, pose.smooth((act.to - a) / 0.2))
        // off his back first
        if (up < ROLLS) pose.blend(p, pose.hurt(down, beat), 1 - pose.smooth(up / ROLLS), p)
      }
      p[pose.P.free] = 0 // his legs aren't running under him
      break
    case 'block':
      pose.block(p, a, w)
      break
    case 'feint':
      pose.stepOver(p, a, w)
      break
  }
  if (left) pose.mirror(p)
}

/** How high his hands go for a ball he takes standing. */
const handsAt = (act: Act) => clamp(act.z, 0.14, 1.95) + act.high

const ROLLS = 0.35 // seconds from lying there to his hands and knees
const down = pose.newPose()
const body = pose.newPose()
const bones = new Skeleton()

/** Where in the pose at its moment ``act`` meets the ball: forward, right and up from his feet (life
 * size), into ``out``. */
export function meets(act: Act, out: Float64Array) {
  pose.blank(body)
  perform(body, act, 0, 0, 0)
  bones.solve(body)
  const { at } = bones
  const from = act.side < 0 ? J.toeL : J.toeR
  switch (act.kind) {
    case 'header':
      for (let i = 0; i < 3; i++) out[i] = at[J.head * 3 + i] + bones.head[i] * 0.16 + bones.head[6 + i] * 0.08
      break
    case 'gather':
    case 'dive':
    case 'tip':
    case 'throw':
    case 'bowl':
    case 'roll':
      for (let i = 0; i < 3; i++) out[i] = (at[J.handL * 3 + i] + at[J.handR * 3 + i]) / 2
      if (act.kind === 'tip' || act.kind === 'bowl' || act.kind === 'roll') {
        const hand = act.side < 0 ? J.handL : J.handR
        for (let i = 0; i < 3; i++) out[i] = at[hand * 3 + i]
      }
      break
    case 'control':
      out[0] = 0.48
      out[1] = 0.1 * act.side
      out[2] = act.z
      break
    case 'pass':
    case 'drive':
    case 'shot':
    case 'cross':
      out[0] = KICK_F + 0.05
      out[1] = KICK_S * act.side
      out[2] = act.z
      break
    default:
      for (let i = 0; i < 3; i++) out[i] = at[from * 3 + i]
  }
}
