// Adapted from CFB Coach's rig/skeleton.ts. From a pose to a body's joints: knees and elbows by
// two-bone reach, the whole body tipped over about the hips for a fall or a dive, and then set down so
// that his lowest part is on the ground (or ``lift`` above it): feet never float or sink. The painter
// (figure.ts) and the shadows are drawn from the joints. Everything here writes into arrays made once.

import { P, type Pose } from './pose'

const THIGH = 0.45
const SHIN = 0.43
const ANKLE = 0.075 // the ankle's height over the sole
const FOOT = 0.165 // the ankle to the toes
const HIPS = 0.088 // the middle to a hip
export const TRUNK = 0.5 // the hips to the shoulders
const SHOULDER = 0.185 // the neck to a shoulder
const UPPER_ARM = 0.285
const FOREARM = 0.25
const HAND = 0.085

export const J = {
  pelvis: 0,
  hipL: 1,
  hipR: 2,
  kneeL: 3,
  kneeR: 4,
  ankleL: 5,
  ankleR: 6,
  toeL: 7,
  toeR: 8,
  top: 9, // between the shoulders
  neck: 10,
  head: 11,
  shoulderL: 12,
  shoulderR: 13,
  elbowL: 14,
  elbowR: 15,
  wristL: 16,
  wristR: 17,
  handL: 18,
  handR: 19,
} as const
export const JOINTS = 20

// How far each joint's flesh reaches below it: what touches the ground first.
const REACH = new Float64Array(JOINTS)
REACH[J.pelvis] = 0.12
REACH[J.hipL] = REACH[J.hipR] = 0.1
REACH[J.kneeL] = REACH[J.kneeR] = 0.055
REACH[J.ankleL] = REACH[J.ankleR] = ANKLE
REACH[J.toeL] = REACH[J.toeR] = 0.03
REACH[J.top] = 0.1
REACH[J.neck] = 0.05
REACH[J.head] = 0.11
REACH[J.shoulderL] = REACH[J.shoulderR] = 0.07

const mid = new Float64Array(3)
const end = new Float64Array(3)

/** A limb's middle joint (into ``mid``) and where its end really gets to (``end``): from (ax, ay, az)
 * toward (bx, by, bz) with bones ``l1`` and ``l2``, bending toward the pole (px, py, pz). */
function limb(ax: number, ay: number, az: number, bx: number, by: number, bz: number, l1: number, l2: number, px: number, py: number, pz: number) {
  let dx = bx - ax
  let dy = by - ay
  let dz = bz - az
  let d = Math.sqrt(dx * dx + dy * dy + dz * dz)
  if (d < 1e-4) {
    dx = 0
    dy = 0
    dz = -1
    d = 1e-4
  } else {
    dx /= d
    dy /= d
    dz /= d
  }
  const far = (l1 + l2) * 0.998
  const near = Math.abs(l1 - l2) + 0.05
  const r = d < near ? near : d > far ? far : d
  end[0] = ax + dx * r
  end[1] = ay + dy * r
  end[2] = az + dz * r
  const along = (l1 * l1 - l2 * l2 + r * r) / (2 * r)
  const off = Math.sqrt(Math.max(0, l1 * l1 - along * along))
  // the pole, square to the limb
  const k = px * dx + py * dy + pz * dz
  let qx = px - k * dx
  let qy = py - k * dy
  let qz = pz - k * dz
  const n = Math.sqrt(qx * qx + qy * qy + qz * qz) || 1
  qx /= n
  qy /= n
  qz /= n
  mid[0] = ax + dx * along + qx * off
  mid[1] = ay + dy * along + qy * off
  mid[2] = az + dz * along + qz * off
}

export class Skeleton {
  /** Every joint: forward, right and up from the ground under him (metres, life size). */
  readonly at = new Float64Array(JOINTS * 3)
  /** Three unit axes each, forward, right and up: the trunk, the hips and the head. */
  readonly trunk = new Float64Array(9)
  readonly hips = new Float64Array(9)
  readonly head = new Float64Array(9)

  solve(p: Pose): this {
    const { at, trunk, hips, head } = this
    // --- the hips and the trunk
    const lean = p[P.lean]
    const side = p[P.side]
    const hf = p[P.hipF]
    const hs = p[P.hipS]
    const hh = p[P.hipH]
    frame(hips, lean * 0.35, side * 0.4, p[P.turn])
    frame(trunk, lean, side, p[P.turn] * 0.4 + p[P.twist])
    put(at, J.pelvis, hf, hs, hh)
    for (let k = 0; k < 2; k++) {
      const s = k ? HIPS : -HIPS
      put(at, J.hipL + k, hf + hips[3] * s, hs + hips[4] * s, hh + hips[5] * s - 0.03)
    }
    const tf = hf + trunk[6] * TRUNK
    const ts = hs + trunk[7] * TRUNK
    const th = hh + trunk[8] * TRUNK
    put(at, J.top, tf, ts, th)
    for (let k = 0; k < 2; k++) {
      const s = k ? SHOULDER : -SHOULDER
      put(at, J.shoulderL + k, tf + trunk[3] * s - trunk[6] * 0.045, ts + trunk[4] * s - trunk[7] * 0.045, th + trunk[5] * s - trunk[8] * 0.045)
    }
    // --- the head: level with the ground unless he nods
    const nod = lean + p[P.nod]
    const look = p[P.look]
    const cn = Math.cos(nod)
    const sn = Math.sin(nod)
    head[0] = Math.cos(look) * cn
    head[1] = Math.sin(look) * cn
    head[2] = -sn
    head[3] = -Math.sin(look)
    head[4] = Math.cos(look)
    head[5] = 0
    head[6] = Math.cos(look) * sn
    head[7] = Math.sin(look) * sn
    head[8] = cn
    put(at, J.neck, tf + trunk[6] * 0.05, ts + trunk[7] * 0.05, th + trunk[8] * 0.05)
    for (let i = 0; i < 3; i++) at[J.head * 3 + i] = at[J.neck * 3 + i] + head[6 + i] * 0.14 + head[i] * 0.025
    // --- the legs
    for (let k = 0; k < 2; k++) {
      const foot = k ? P.footR : P.footL
      const s = k ? 1 : -1
      const h = J.hipL + k
      const out = p[P.turn] + s * p[k ? P.outR : P.outL]
      const knee = p[P.turn] + s * (0.08 + 0.55 * p[k ? P.outR : P.outL])
      const splay = s * p[k ? P.kneeR : P.kneeL]
      const kf = Math.cos(knee) - Math.sin(p[P.turn]) * splay
      const ks = Math.sin(knee) + Math.cos(p[P.turn]) * splay
      limb(at[h * 3], at[h * 3 + 1], at[h * 3 + 2], p[foot], p[foot + 1], p[foot + 2] + ANKLE, THIGH, SHIN, kf, ks, 0.06)
      put(at, J.kneeL + k, mid[0], mid[1], mid[2])
      put(at, J.ankleL + k, end[0], end[1], end[2])
      // the foot: flat (or tipped by ``toe``) on the ground, square to the shin off it
      const tip = p[k ? P.toeR : P.toeL]
      const cx = Math.cos(out)
      const cy = Math.sin(out)
      const ct = Math.cos(tip)
      const st = Math.sin(tip)
      let sx = end[0] - mid[0]
      let sy = end[1] - mid[1]
      let sz = end[2] - mid[2]
      const n = Math.sqrt(sx * sx + sy * sy + sz * sz) || 1
      sx /= n
      sy /= n
      sz /= n
      const fwd = sx * cx + sy * cy
      let air = p[foot + 2] / 0.14
      air = air <= 0 ? 0 : air >= 1 ? 1 : air * air * (3 - 2 * air)
      let dx = cx * ct * (1 - air) + (-sz * cx * ct + sx * st) * air
      let dy = cy * ct * (1 - air) + (-sz * cy * ct + sy * st) * air
      let dz = -st * (1 - air) + (fwd * ct + sz * st) * air
      const m = Math.sqrt(dx * dx + dy * dy + dz * dz) || 1
      dx /= m
      dy /= m
      dz /= m
      put(at, J.toeL + k, end[0] + dx * FOOT, end[1] + dy * FOOT, end[2] - 0.045 * (1 - 0.5 * air) + dz * FOOT)
    }
    // --- tipped over
    const spin = p[P.spin]
    const roll = p[P.roll]
    const fall = p[P.fall]
    if (spin !== 0 || roll !== 0 || fall !== 0) {
      for (let j = 0; j <= J.shoulderR; j++) turn(at, j * 3, spin, roll, fall, hf, hs, hh)
      for (let i = 0; i < 9; i += 3) {
        turn(trunk, i, spin, roll, fall, 0, 0, 0)
        turn(hips, i, spin, roll, fall, 0, 0, 0)
        turn(head, i, spin, roll, fall, 0, 0, 0)
      }
    }
    // --- set down
    let low = Infinity
    for (let j = 0; j <= J.shoulderR; j++) {
      const h = at[j * 3 + 2] - REACH[j]
      if (h < low) low = h
    }
    // in a stride's flight he's where his hips are, and only kept from sinking
    const up = low < p[P.lift] ? p[P.lift] - low : (p[P.lift] - low) * (1 - p[P.free])
    for (let j = 0; j <= J.shoulderR; j++) at[j * 3 + 2] += up
    // --- the arms, from where the shoulders have got to
    const grab = p[P.grab]
    for (let k = 0; k < 2; k++) {
      const sh = J.shoulderL + k
      const a = at[sh * 3]
      const b = at[sh * 3 + 1]
      const c = at[sh * 3 + 2]
      const hand = k ? P.handR : P.handL
      const s = k ? 1 : -1
      const f = p[hand]
      const r = p[hand + 1]
      const u = p[hand + 2]
      let x = a + trunk[0] * f + trunk[3] * r + trunk[6] * u
      let y = b + trunk[1] * f + trunk[4] * r + trunk[7] * u
      let z = c + trunk[2] * f + trunk[5] * r + trunk[8] * u
      if (grab > 0) {
        // either side of the ball
        x += (p[P.grabF] + trunk[3] * s * 0.1 - x) * grab
        y += (p[P.grabS] + trunk[4] * s * 0.1 - y) * grab
        z += (p[P.grabH] + trunk[5] * s * 0.1 - z) * grab
      }
      if (z < 0.04) z = 0.04
      const pf = -0.62
      const pr = s * 0.55
      const pu = -0.42
      limb(a, b, c, x, y, z, UPPER_ARM, FOREARM, trunk[0] * pf + trunk[3] * pr + trunk[6] * pu, trunk[1] * pf + trunk[4] * pr + trunk[7] * pu, trunk[2] * pf + trunk[5] * pr + trunk[8] * pu)
      put(at, J.elbowL + k, mid[0], mid[1], mid[2])
      put(at, J.wristL + k, end[0], end[1], end[2])
      // the hand carries on along the forearm
      const q = HAND / FOREARM
      put(at, J.handL + k, end[0] + (end[0] - mid[0]) * q, end[1] + (end[1] - mid[1]) * q, Math.max(0.03, end[2] + (end[2] - mid[2]) * q))
    }
    return this
  }
}

function put(at: Float64Array, j: number, f: number, s: number, h: number) {
  at[j * 3] = f
  at[j * 3 + 1] = s
  at[j * 3 + 2] = h
}

/** Forward, right and up for a part leaning ``lean`` forward and ``side`` to his right, turned ``yaw``
 * to his right about its own length. */
function frame(out: Float64Array, lean: number, side: number, yaw: number) {
  let ux = Math.sin(lean)
  let uy = Math.sin(side) * Math.cos(lean)
  let uz = Math.cos(lean) * Math.cos(side)
  const n = Math.sqrt(ux * ux + uy * uy + uz * uz) || 1
  ux /= n
  uy /= n
  uz /= n
  // his right, square to it
  let rx = -uy * ux
  let ry = 1 - uy * uy
  let rz = -uy * uz
  const m = Math.sqrt(rx * rx + ry * ry + rz * rz) || 1
  rx /= m
  ry /= m
  rz /= m
  const fx = ry * uz - rz * uy
  const fy = rz * ux - rx * uz
  const fz = rx * uy - ry * ux
  const c = Math.cos(yaw)
  const s = Math.sin(yaw)
  out[0] = fx * c + rx * s
  out[1] = fy * c + ry * s
  out[2] = fz * c + rz * s
  out[3] = rx * c - fx * s
  out[4] = ry * c - fy * s
  out[5] = rz * c - fz * s
  out[6] = ux
  out[7] = uy
  out[8] = uz
}

/** Turn the point (or direction) at ``i`` about (of, os, oh): about his own length, over to his
 * right, then forward. */
function turn(at: Float64Array, i: number, spin: number, roll: number, fall: number, of: number, os: number, oh: number) {
  let f = at[i] - of
  let s = at[i + 1] - os
  let h = at[i + 2] - oh
  if (spin !== 0) {
    const c = Math.cos(spin)
    const n = Math.sin(spin)
    const k = f * c - s * n
    s = f * n + s * c
    f = k
  }
  if (roll !== 0) {
    const c = Math.cos(roll)
    const n = Math.sin(roll)
    const k = s * c + h * n
    h = h * c - s * n
    s = k
  }
  if (fall !== 0) {
    const c = Math.cos(fall)
    const n = Math.sin(fall)
    const k = f * c + h * n
    h = h * c - f * n
    f = k
  }
  at[i] = f + of
  at[i + 1] = s + os
  at[i + 2] = h + oh
}
