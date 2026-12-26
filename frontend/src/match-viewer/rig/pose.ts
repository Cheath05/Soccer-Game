// Adapted from CFB Coach's rig/pose.ts. A player's pose: where the hips, feet and hands are and how
// the trunk leans; the knees and elbows follow (skeleton.ts). It's worked out in the body's own
// frame: f forward (the way he faces), s to his right, h up, in metres for a man of 1.80 m. Pure
// maths, and no allocation: every function writes into the pose it's given.
//
// The movement cycles come from how fast he's going and which way, against the way he faces. The
// actions are small tables of keys around the moment that matters (the kick, the header, the catch),
// written for the right side and mirrored for the left.

/** A pose's numbers, in one flat array so two poses can be blended. */
export const P = {
  hipF: 0,
  hipS: 1,
  hipH: 2, // how high the hips are over the feet's ground (how bent the knees are)
  lean: 3, // the trunk tipped forward (radians)
  side: 4, // ...and to his right
  twist: 5, // the shoulders turned against the hips, to his right
  turn: 6, // the hips turned against the way he faces, to his right
  nod: 7, // the head tipped down
  look: 8, // the head turned, to his right
  spin: 9, // the whole body turned about its own length...
  roll: 10, // ...rolled over to his right...
  fall: 11, // ...and tipped forward, in that order, about the hips (radians)
  footL: 12, // f, s, h
  footR: 15,
  toeL: 18, // the toes pointing down
  toeR: 19,
  outL: 20, // the foot turned out
  outR: 21,
  handL: 22, // from the shoulder, in the trunk's own frame: f, s, h
  handR: 25,
  lift: 28, // how far his lowest part is off the ground
  kneeL: 29, // the knees pushed out sideways
  kneeR: 30,
  grab: 31, // how far (0-1) both hands have gone to (grabF, grabS, grabH), measured on the ground
  grabF: 32,
  grabS: 33,
  grabH: 34,
  free: 35, // 0-1: both feet are off the ground in a stride, so he isn't set down on the lower one
} as const
export const POSE_SIZE = 36
export type Pose = Float64Array

export const newPose = (): Pose => new Float64Array(POSE_SIZE)
export const TWO_PI = Math.PI * 2

const HIP = 0.93 // the hips' height standing easy

export const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v)
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k
export const smooth = (k: number) => (k <= 0 ? 0 : k >= 1 ? 1 : k * k * (3 - 2 * k))

/** ``b`` over ``a`` by ``k`` (0-1), into ``out``. */
export function blend(a: Pose, b: Pose, k: number, out: Pose): Pose {
  for (let i = 0; i < POSE_SIZE; i++) out[i] = a[i] + (b[i] - a[i]) * k
  return out
}

const PAIRS = [
  [P.footL, P.footR],
  [P.handL, P.handR],
] as const

/** The same pose the other way round: left for right. */
export function mirror(p: Pose): Pose {
  for (const i of [P.hipS, P.side, P.twist, P.turn, P.look, P.spin, P.roll, P.grabS]) p[i] = -p[i]
  for (const [l, r] of PAIRS) {
    for (let k = 0; k < 3; k++) {
      const a = p[l + k]
      const flip = k === 1 ? -1 : 1
      p[l + k] = p[r + k] * flip
      p[r + k] = a * flip
    }
  }
  swap(p, P.toeL, P.toeR)
  swap(p, P.outL, P.outR)
  swap(p, P.kneeL, P.kneeR)
  return p
}

function swap(p: Pose, a: number, b: number) {
  const k = p[a]
  p[a] = p[b]
  p[b] = k
}

function set3(p: Pose, at: number, f: number, s: number, h: number) {
  p[at] = f
  p[at + 1] = s
  p[at + 2] = h
}

/** Standing square, arms down: what every pose starts from. */
export function blank(p: Pose): Pose {
  p.fill(0)
  p[P.hipH] = HIP
  set3(p, P.footL, 0, -0.1, 0)
  set3(p, P.footR, 0, 0.1, 0)
  p[P.outL] = p[P.outR] = 0.18
  arms(p, 0.06, 0.08, -0.52, 0.06, 0.08, -0.52)
  return p
}

/** Both hands from their shoulders: forward, out from his side, up. */
function arms(p: Pose, lf: number, lo: number, lh: number, rf: number, ro: number, rh: number) {
  set3(p, P.handL, lf, -lo, lh)
  set3(p, P.handR, rf, ro, rh)
}

/** One hand taken ``k`` of the way to a place out from its shoulder (``side`` -1 left, 1 right). */
export function hand(p: Pose, side: number, k: number, f: number, out: number, h: number) {
  const at = side < 0 ? P.handL : P.handR
  p[at] = lerp(p[at], f, k)
  p[at + 1] = lerp(p[at + 1], side * out, k)
  p[at + 2] = lerp(p[at + 2], h, k)
}

// --- Getting about ----------------------------------------------------------------------------

/** What a pose is made from: his movement, and a clock for what goes on standing still. */
export interface Motion {
  phase: number // through the stride (radians); a full circle is two steps
  speed: number // metres a second, as it should look
  mf: number // which way he's going in his own frame (unit): forward...
  ms: number // ...and to his right
  leanF: number // the lean from speeding up or slowing down (radians)
  leanS: number // ...and from turning
  beat: number // seconds, each player's own offset
}

const SPEEDS = [0, 1.4, 2.4, 3.6, 5.2, 7.6]
const DUTY = [0.68, 0.61, 0.48, 0.39, 0.33, 0.27] // the share of a stride each foot is down for
const SWEEP = [0.24, 0.8, 0.84, 0.9, 0.96, 1.0] // how far it goes back under him meanwhile
const RISE = [0.02, 0.06, 0.13, 0.24, 0.38, 0.5] // how high the heel comes up behind
const LEAN = [0.02, 0.05, 0.1, 0.15, 0.2, 0.32]
const FLIGHT = [0, 0, 0.01, 0.035, 0.045, 0.035] // how far the hips rise between the two

/** ``table`` (one value for each of SPEEDS) at ``v``. */
function at(table: readonly number[], v: number): number {
  if (v <= 0) return table[0]
  for (let i = 1; i < SPEEDS.length; i++) {
    if (v <= SPEEDS[i]) return lerp(table[i - 1], table[i], (v - SPEEDS[i - 1]) / (SPEEDS[i] - SPEEDS[i - 1]))
  }
  return table[table.length - 1]
}

/** How much shorter a stride is going backward or sideways than forward. */
const shorter = (mf: number, ms: number) => (1 - 0.32 * Math.max(0, -mf)) * (1 - 0.5 * ms * ms)

/** The ground one full stride (two steps) covers for a man of life size. A foot that's down stays
 * where it is on the grass as long as the phase moves on by distance / cycle. */
export function cycle(speed: number, mf = 1, ms = 0): number {
  return (at(SWEEP, speed) * shorter(mf, ms)) / at(DUTY, speed)
}

/** The legs going over the ground at ``m``: a walk, a jog, a run or a sprint forward, a backpedal
 * backward, a shuffle to the side. ``wide``: how far apart the feet are. */
function gait(p: Pose, m: Motion, wide: number) {
  const v = m.speed
  const duty = at(DUTY, v)
  const back = Math.max(0, -m.mf)
  const across = Math.abs(m.ms)
  const sweep = at(SWEEP, v) * shorter(m.mf, m.ms)
  const run = clamp((v - 1.6) / 3.4, 0, 1)
  const high = at(RISE, v) * (1 - 0.55 * back) * (1 - 0.6 * across)
  // running, the foot comes down nearer under him and pushes off further behind
  const front = sweep * lerp(0.5, 0.38, run)
  const cycles = m.phase / TWO_PI
  let down = 0
  for (let leg = 0; leg < 2; leg++) {
    let ph = cycles + leg * 0.5
    ph -= Math.floor(ph)
    const foot = leg ? P.footR : P.footL
    const toe = leg ? P.toeR : P.toeL
    let go: number
    let h: number
    let tip: number
    if (ph < duty) {
      const u = ph / duty
      go = front - sweep * u
      // rolling off the toes at the end
      const off = u > 0.62 ? (u - 0.62) / 0.38 : 0
      h = lerp(0.055, 0.1, run) * off * off * Math.max(0.35, m.mf)
      tip = u < 0.14 ? -0.22 * (1 - u / 0.14) * (1 - back) : 0.75 * off * off * (1 - 0.5 * across)
      down++
    } else {
      const q = (ph - duty) / (1 - duty)
      const e = q * q * (3 - 2 * q)
      go = front - sweep + sweep * e
      // the heel comes up behind him first, then the knee drives through
      const k = Math.pow(q, lerp(0.95, 0.72, run))
      h = high * Math.sin(Math.PI * k) + lerp(0.055, 0.1, run) * (1 - q) * (1 - q) * Math.max(0.35, m.mf)
      tip = lerp(lerp(0.7, 1.15, run) * (1 - 0.6 * back), -0.22, smooth(q * 1.25)) * (1 - 0.6 * across)
    }
    const side = leg ? 1 : -1
    p[foot] = p[P.hipF] + m.mf * go
    p[foot + 1] = side * wide + m.ms * go
    p[foot + 2] = Math.max(0, h)
    p[toe] = tip
  }
  if (!down) {
    // both feet off the ground: a small hop, highest halfway
    const gap = 0.5 - duty
    let ph = cycles - duty
    ph -= Math.floor(ph * 2) / 2
    const k = clamp(ph / gap, 0, 1)
    p[P.free] = smooth(k * 5) * smooth((1 - k) * 5)
    p[P.hipH] += Math.sin(Math.PI * k) * at(FLIGHT, v) * (1 - 0.5 * back)
  }
  const s = Math.cos(m.phase) // +1: the left foot's in front
  p[P.turn] = 0.16 * run * s * Math.max(0, m.mf)
  p[P.outL] = p[P.outR] = lerp(0.16, 0.04, run) + 0.25 * across
}

/** Getting about at any speed: walking, jogging, running or sprinting forward, giving ground, or
 * shuffling across. */
export function moving(p: Pose, m: Motion): Pose {
  blank(p)
  const v = m.speed
  const fwd = Math.max(0, m.mf)
  const other = 1 - fwd
  const run = clamp((v - 1.6) / 3.4, 0, 1)
  const fast = clamp((v - 4.6) / 2.8, 0, 1)
  p[P.hipH] = HIP - 0.035 * run - 0.02 * fast - 0.07 * other * clamp(v / 2, 0, 1)
  p[P.lean] = lerp(0.2 + 0.1 * run, at(LEAN, v), fwd) + m.leanF
  p[P.side] = m.leanS
  gait(p, m, lerp(lerp(0.09, 0.055, run), 0.17, other))
  const s = Math.cos(m.phase - 0.25)
  pump(p, P.handL, -1, -s, run, fast, fwd)
  pump(p, P.handR, 1, s, run, fast, fwd)
  p[P.twist] = (0.1 + 0.2 * run) * -s * fwd * (v > 0.3 ? 1 : 0)
  p[P.nod] = -0.75 * p[P.lean] + 0.05
  return p
}

/** An arm swinging against the legs: ``k`` 1 in front, -1 behind. Walking it hangs; running the
 * elbow bends. Giving ground or going across, the arms are out for balance. */
function pump(p: Pose, i: number, side: number, k: number, run: number, fast: number, fwd: number) {
  const up = k > 0 ? k : 0
  const f = lerp(0.04 + 0.2 * k, 0.1 + (0.24 + 0.07 * fast) * k, run)
  const o = lerp(0.09, 0.1 - 0.12 * up, run)
  const h = lerp(-0.5 + 0.03 * Math.abs(k), -0.33 + (0.19 + 0.09 * fast) * up, run)
  p[i] = lerp(0.2 + 0.05 * k, f, fwd)
  p[i + 1] = side * lerp(0.17, o, fwd)
  p[i + 2] = lerp(-0.33, h, fwd)
}

/** On his feet with nothing on: his weight goes from leg to leg, he breathes and looks about.
 * ``habit`` picks what he does with his hands. */
export function standing(p: Pose, m: Motion, habit: number): Pose {
  blank(p)
  const breathe = Math.sin(m.beat * 2.0)
  const shift = Math.sin(m.beat * 0.83 + habit) // which leg he's resting on
  p[P.hipS] = 0.045 * shift
  p[P.side] = -0.05 * shift
  p[P.hipH] = HIP + 0.012 + 0.006 * breathe
  p[P.lean] = 0.03 + 0.014 * breathe
  p[P.turn] = 0.12 * shift
  p[P.look] = 0.3 * Math.sin(m.beat * 0.61 + habit * 2.1)
  set3(p, P.footL, 0.03 - 0.03 * shift, -0.13, 0)
  set3(p, P.footR, 0.03 + 0.03 * shift, 0.13, 0)
  const at = habit % 5
  if (at === 1) {
    // hands on his hips
    arms(p, 0.02, -0.03, -0.4 + 0.006 * breathe, 0.02, -0.03, -0.4 + 0.006 * breathe)
  } else if (at === 3) {
    // one hand on a hip
    arms(p, 0.05, 0.09, -0.53, 0.02, -0.03, -0.4)
  } else arms(p, 0.05, 0.08 + 0.01 * breathe, -0.52, 0.05, 0.08 + 0.01 * breathe, -0.52)
  return p
}

/** On his toes and ready to go, the feet never still: a man with a job, reading the play. */
export function ready(p: Pose, m: Motion): Pose {
  blank(p)
  const c = Math.sin(m.beat * 7.5)
  const slow = Math.sin(m.beat * 1.3)
  p[P.hipH] = HIP - 0.06 + 0.008 * Math.abs(c)
  p[P.lean] = 0.2 + 0.02 * slow
  p[P.nod] = -0.12
  p[P.hipS] = 0.03 * Math.sin(m.beat * 2.4) + 0.012 * c
  set3(p, P.footL, 0.05 + 0.02 * slow, -0.17, Math.max(0, c - 0.2) * 0.05)
  set3(p, P.footR, -0.04 - 0.02 * slow, 0.17, Math.max(0, -c - 0.2) * 0.05)
  p[P.toeL] = Math.max(0, c) * 0.25
  p[P.toeR] = Math.max(0, -c) * 0.25
  const w = 0.025 * Math.sin(m.beat * 3.1)
  arms(p, 0.18 + w, 0.13, -0.36, 0.18 - w, 0.13, -0.36)
  return p
}

const under = newPose()

/** ``still`` standing, and his feet going as soon as he's moving: over from the one to the other
 * between ``from`` and ``to`` metres a second. */
function either(p: Pose, m: Motion, still: (p: Pose, m: Motion) => Pose, from = 0.25, to = 0.8): number {
  const go = smooth((m.speed - from) / (to - from))
  if (go >= 1) moving(p, m)
  else {
    still(p, m)
    if (go > 0) blend(p, moving(under, m), go, p)
  }
  return go
}

const easy = (p: Pose, m: Motion) => standing(p, m, 0)

const JAB = 1.3 // seconds from one jab at the ball to the next

/** Side-on to the man with the ball, low, the arms out: a defender holding him up. ``lead`` -1 with
 * his left foot nearer him, 1 his right. */
export function jockey(p: Pose, m: Motion, lead: number, close = 0): Pose {
  const go = either(p, m, ready)
  p[P.hipH] -= 0.07
  p[P.lean] = 0.3 + m.leanF * 0.5
  p[P.nod] = -0.18
  p[P.footL] += (lead < 0 ? 0.16 : -0.14) * (1 - go)
  p[P.footR] += (lead < 0 ? -0.14 : 0.16) * (1 - go)
  p[P.turn] += -0.3 * lead
  const w = 0.03 * Math.sin(m.beat * 4.3)
  arms(p, 0.18, 0.3 + w, -0.24, 0.18, 0.3 - w, -0.24)
  // within reach of it he keeps threatening the ball: a foot out at it and back, first one, then the other
  const beat = m.beat / JAB
  const at = beat - Math.floor(beat)
  const jab = close * (at < 0.3 ? Math.sin((at / 0.3) * Math.PI) : 0)
  if (jab > 0) {
    const foot = Math.floor(beat) % 2 ? P.footL : P.footR
    p[foot] += 0.42 * jab
    p[foot + 1] += 0.05 * jab
    p[P.hipH] -= 0.05 * jab
    p[P.lean] += 0.12 * jab
  }
  return p
}

/** With the ball at his feet: shorter, busier steps than a man running free, the arms out a little. */
export function dribbling(p: Pose, m: Motion): Pose {
  either(p, m, ready)
  p[P.nod] += 0.22 // a glance down at it
  p[P.lean] += 0.03
  for (const i of [P.handL, P.handR]) {
    p[i + 1] += (i === P.handL ? -1 : 1) * 0.09
    p[i + 2] += 0.03
  }
  return p
}

// --- Actions ----------------------------------------------------------------------------------

/** A table of keys: ``t`` seconds from the moment that matters (0), and a row of values for each
 * number of the pose that it moves. */
interface Clip {
  t: readonly number[]
  rows: readonly (readonly number[])[] // [index in P, value at each t]
}

/** Lay ``clip`` at ``a`` over ``p``, ``w`` (0-1) of the way: smooth through the keys. */
function play(p: Pose, clip: Clip, a: number, w = 1) {
  const { t, rows } = clip
  const n = t.length
  let k = 0
  while (k < n - 2 && a >= t[k + 1]) k++
  const span = t[k + 1] - t[k]
  const u = clamp((a - t[k]) / span, 0, 1)
  const u2 = u * u
  const u3 = u2 * u
  const h1 = 2 * u3 - 3 * u2 + 1
  const h2 = u3 - 2 * u2 + u
  const h3 = -2 * u3 + 3 * u2
  const h4 = u3 - u2
  for (const row of rows) {
    const v1 = row[k + 1]
    const v2 = row[k + 2]
    // the slopes through the keys either side (flat at the ends and at a turning point)
    const s = (v2 - v1) / span
    const before = k > 0 ? (v1 - row[k]) / (t[k] - t[k - 1]) : 0
    const after = k < n - 2 ? (row[k + 3] - v2) / (t[k + 2] - t[k + 1]) : 0
    const m1 = k > 0 && before * s > 0 ? (before + s) / 2 : 0
    const m2 = k < n - 2 && after * s > 0 ? (after + s) / 2 : 0
    const v = h1 * v1 + h2 * m1 * span + h3 * v2 + h4 * m2 * span
    const i = row[0]
    p[i] = w >= 1 ? v : p[i] + (v - p[i]) * w
  }
}

/** How much of an action shows at ``a``: in from ``from``, out by ``to``. */
export function window(a: number, from: number, to: number, ease = 0.12): number {
  return smooth((a - from) / ease) * smooth((to - a) / ease)
}

const L = P.footL
const R = P.footR
const A = P.handL
const B = P.handR

/** Where each kick meets the ball, from the hips' ground: what the tables are written for. */
const BALL_F = 0.44
const BALL_S = 0.1
const BALL_H = 0.11

const PASS: Clip = {
  t: [-0.36, -0.15, 0, 0.13, 0.3, 0.52],
  rows: [
    [P.hipF, 0, 0.02, 0.1, 0.16, 0.1, 0],
    [P.hipS, 0, -0.03, -0.06, -0.05, -0.02, 0],
    [P.hipH, 0.91, 0.885, 0.875, 0.89, 0.9, 0.92],
    [P.lean, 0.12, 0.13, 0.2, 0.16, 0.1, 0.1],
    [P.side, 0, -0.07, -0.11, -0.07, 0, 0],
    [P.twist, 0, -0.18, 0.04, 0.24, 0.12, 0],
    [P.turn, 0, 0.22, 0.12, -0.12, -0.05, 0],
    [P.nod, 0.15, 0.35, 0.36, 0.12, -0.05, -0.05],
    [L, -0.2, 0.36, 0.37, 0.36, 0.26, 0],
    [L + 1, -0.1, -0.12, -0.12, -0.12, -0.12, -0.1],
    [L + 2, 0.1, 0, 0, 0, 0.02, 0],
    [P.toeL, 0.3, 0, 0, 0, 0.2, 0],
    [R, 0.12, -0.42, 0.31, 0.66, 0.5, 0.1],
    [R + 1, 0.11, 0.16, 0.1, 0.03, 0.07, 0.1],
    [R + 2, 0, 0.24, 0.05, 0.2, 0.16, 0],
    [P.toeR, 0, 0.45, -0.12, -0.25, 0, 0],
    [P.outR, 0.1, 0.8, 1.3, 1.15, 0.4, 0.1],
    [A, 0.1, 0.1, 0.24, 0.26, 0.16, 0.08],
    [A + 1, -0.12, -0.3, -0.26, -0.12, -0.12, -0.1],
    [A + 2, -0.42, -0.26, -0.24, -0.26, -0.36, -0.45],
    [B, 0.05, 0.2, 0.0, -0.2, -0.08, 0.05],
    [B + 1, 0.12, 0.18, 0.26, 0.26, 0.18, 0.1],
    [B + 2, -0.45, -0.34, -0.3, -0.32, -0.4, -0.46],
  ],
}

const DRIVE: Clip = {
  t: [-0.46, -0.19, 0, 0.14, 0.32, 0.6],
  rows: [
    [P.hipF, -0.04, 0.02, 0.14, 0.26, 0.2, 0],
    [P.hipS, 0, -0.05, -0.1, -0.08, -0.03, 0],
    [P.hipH, 0.91, 0.875, 0.87, 0.9, 0.9, 0.92],
    [P.lean, 0.14, -0.06, -0.02, 0.1, 0.18, 0.1],
    [P.side, 0, -0.14, -0.25, -0.2, -0.06, 0],
    [P.twist, 0, -0.5, -0.06, 0.5, 0.36, 0],
    [P.turn, 0, 0.42, 0.08, -0.38, -0.26, 0],
    [P.nod, 0.1, 0.42, 0.45, 0.2, -0.02, -0.05],
    [L, -0.35, 0.38, 0.4, 0.4, 0.28, 0],
    [L + 1, -0.1, -0.16, -0.16, -0.16, -0.14, -0.1],
    [L + 2, 0.16, 0, 0, 0.02, 0.05, 0],
    [P.toeL, 0.5, 0, 0, 0.1, 0.3, 0],
    [R, 0.2, -0.62, 0.3, 0.92, 0.82, 0.12],
    [R + 1, 0.1, 0.22, 0.12, -0.06, -0.18, 0.08],
    [R + 2, 0, 0.5, 0.1, 0.66, 0.6, 0],
    [P.toeR, 0, 0.9, 0.75, 0.5, 0.3, 0],
    [P.outR, 0.1, 0.2, 0.25, 0.1, 0, 0.1],
    [A, 0.14, 0.14, 0.34, 0.34, 0.24, 0.08],
    [A + 1, -0.14, -0.46, -0.34, -0.02, 0.02, -0.1],
    [A + 2, -0.4, 0.02, -0.12, -0.2, -0.28, -0.45],
    [B, 0, 0.16, -0.06, -0.3, -0.24, 0.05],
    [B + 1, 0.14, 0.24, 0.36, 0.36, 0.26, 0.1],
    [B + 2, -0.42, -0.34, -0.22, -0.18, -0.28, -0.46],
  ],
}

const SHOT: Clip = {
  t: [-0.5, -0.18, 0, 0.13, 0.32, 0.64],
  rows: [
    [P.hipF, -0.05, 0, 0.14, 0.3, 0.3, 0],
    [P.hipS, 0, -0.05, -0.1, -0.06, 0, 0],
    [P.hipH, 0.9, 0.86, 0.86, 0.91, 0.88, 0.92],
    [P.lean, 0.2, 0.08, 0.26, 0.34, 0.3, 0.12],
    [P.side, 0, -0.16, -0.26, -0.18, -0.02, 0],
    [P.twist, 0, -0.62, -0.04, 0.58, 0.4, 0],
    [P.turn, 0, 0.5, 0.08, -0.46, -0.36, 0],
    [P.nod, 0.05, 0.42, 0.42, 0.18, -0.15, -0.1],
    [L, -0.4, 0.38, 0.4, 0.38, 0.05, 0],
    [L + 1, -0.1, -0.17, -0.17, -0.17, -0.14, -0.1],
    [L + 2, 0.2, 0, 0, 0.04, 0.24, 0],
    [P.toeL, 0.6, 0, 0, 0.4, 0.8, 0],
    [R, 0.25, -0.66, 0.28, 0.98, 0.66, 0.12],
    [R + 1, 0.1, 0.24, 0.12, -0.04, -0.1, 0.08],
    [R + 2, 0, 0.6, 0.1, 0.62, 0.12, 0],
    [P.toeR, 0, 1.0, 0.85, 0.55, 0.1, 0],
    [P.outR, 0.1, 0.1, 0.1, 0, 0, 0.1],
    [A, 0.14, 0.12, 0.36, 0.38, 0.26, 0.08],
    [A + 1, -0.14, -0.5, -0.34, 0.02, 0.04, -0.1],
    [A + 2, -0.36, 0.08, -0.08, -0.18, -0.26, -0.42],
    [B, 0, 0.12, -0.1, -0.36, -0.28, 0.05],
    [B + 1, 0.14, 0.24, 0.38, 0.36, 0.26, 0.1],
    [B + 2, -0.4, -0.32, -0.18, -0.14, -0.26, -0.44],
    [P.lift, 0, 0, 0, 0.05, 0, 0],
  ],
}

export type KickStyle = 'pass' | 'drive' | 'shot' | 'cross'

/** Kicking with the right foot, ``a`` seconds from the ball leaving it. The ball is at (``bf``,
 * ``bs``, ``bh``) from him then; the planted foot stays where it is on the grass while he moves on at
 * ``vf`` metres a second. */
export function kick(p: Pose, a: number, style: KickStyle, bf: number, bs: number, bh: number, vf: number, w: number): Pose {
  const clip = style === 'pass' ? PASS : style === 'shot' ? SHOT : DRIVE
  play(p, clip, a, w)
  if (style === 'cross') {
    // wrapped round the ball, the body turning with it
    const k = smooth((a + 0.1) / 0.2) * w
    p[P.turn] -= 0.24 * k
    p[P.twist] -= 0.12 * k
    p[P.footR + 1] -= 0.14 * smooth(a / 0.14) * w
  }
  // Round the ball itself: strongest as he meets it.
  const near = Math.exp(-(a * a) / 0.012) * w
  const df = clamp(bf - BALL_F, -0.4, 0.45)
  const ds = clamp(bs - BALL_S, -0.4, 0.35)
  const dh = clamp(bh - BALL_H, 0, 1.2)
  p[P.footR] += df * near
  p[P.footR + 1] += ds * near
  p[P.footR + 2] += dh * near
  p[P.hipF] += 0.55 * df * near
  p[P.hipS] += 0.6 * ds * near
  // leaning back and away to get a leg up to it
  p[P.side] -= clamp(dh, 0, 0.8) * 0.7 * near
  p[P.lean] -= clamp(dh, 0, 0.8) * 0.45 * near
  p[P.hipF] -= clamp(dh, 0, 0.8) * 0.42 * near
  // the planted foot
  const plant = window(a, -0.2, 0.3, 0.1) * w
  p[P.footL] += (0.7 * df - clamp(vf * a, -0.5, 0.5)) * plant
  p[P.footL + 1] += 0.8 * ds * plant
  if (a > 0.05) p[P.toeL] += clamp(vf * a, 0, 0.6) * plant
  return p
}

const TRAP: Clip = {
  t: [-0.32, -0.1, 0, 0.14, 0.38],
  rows: [
    [P.hipF, 0, 0.02, 0.02, 0, 0],
    [P.hipS, 0, -0.06, -0.08, -0.06, 0],
    [P.hipH, 0.91, 0.89, 0.87, 0.87, 0.91],
    [P.lean, 0.12, 0.12, 0.18, 0.2, 0.12],
    [P.side, 0, -0.08, -0.1, -0.06, 0],
    [P.nod, 0.15, 0.4, 0.45, 0.4, 0.1],
    [P.turn, 0, 0.25, 0.3, 0.2, 0],
    [L, 0, 0.06, 0.06, 0.05, 0],
    [L + 1, -0.1, -0.12, -0.12, -0.12, -0.1],
    [L + 2, 0, 0, 0, 0, 0],
    [R, 0, 0.42, 0.31, 0.16, 0],
    [R + 1, 0.1, 0.1, 0.1, 0.1, 0.1],
    [R + 2, 0, 0.12, 0.05, 0.02, 0],
    [P.toeR, 0, -0.25, -0.2, -0.1, 0],
    [P.outR, 0.1, 1.2, 1.35, 1.1, 0.2],
    [A, 0.1, 0.14, 0.18, 0.18, 0.1],
    [A + 1, -0.12, -0.34, -0.38, -0.34, -0.12],
    [A + 2, -0.42, -0.22, -0.2, -0.24, -0.42],
    [B, 0.1, 0.0, -0.04, 0, 0.1],
    [B + 1, 0.12, 0.32, 0.36, 0.32, 0.12],
    [B + 2, -0.42, -0.24, -0.22, -0.26, -0.42],
  ],
}

const THIGH: Clip = {
  t: [-0.32, -0.06, 0, 0.16, 0.4],
  rows: [
    [P.hipH, 0.91, 0.91, 0.9, 0.9, 0.91],
    [P.hipS, 0, -0.06, -0.06, -0.04, 0],
    [P.lean, 0.1, -0.1, -0.08, 0.05, 0.1],
    [P.nod, 0, 0.4, 0.45, 0.4, 0.1],
    [L + 2, 0, 0, 0, 0, 0],
    [R, 0, 0.26, 0.24, 0.1, 0],
    [R + 1, 0.1, 0.12, 0.12, 0.1, 0.1],
    [R + 2, 0, 0.42, 0.36, 0.1, 0],
    [P.toeR, 0, 0.5, 0.5, 0.2, 0],
    [A, 0.1, 0.1, 0.1, 0.1, 0.1],
    [A + 1, -0.12, -0.42, -0.42, -0.3, -0.12],
    [A + 2, -0.42, -0.1, -0.12, -0.26, -0.42],
    [B, 0.1, 0.02, 0.02, 0.05, 0.1],
    [B + 1, 0.12, 0.42, 0.42, 0.3, 0.12],
    [B + 2, -0.42, -0.1, -0.12, -0.26, -0.42],
  ],
}

const CHEST: Clip = {
  t: [-0.34, -0.08, 0, 0.18, 0.44],
  rows: [
    [P.hipF, 0, 0.08, 0.06, 0.02, 0],
    [P.hipH, 0.91, 0.87, 0.85, 0.86, 0.91],
    [P.lean, 0.1, -0.3, -0.34, -0.02, 0.12],
    [P.nod, -0.2, 0.05, 0.4, 0.5, 0.15],
    [L, 0, 0.14, 0.14, 0.12, 0],
    [L + 2, 0, 0, 0, 0, 0],
    [R, 0, -0.16, -0.16, -0.14, 0],
    [R + 2, 0, 0, 0, 0, 0],
    [A, 0.1, -0.06, -0.08, 0.05, 0.1],
    [A + 1, -0.12, -0.44, -0.46, -0.34, -0.12],
    [A + 2, -0.42, -0.08, -0.08, -0.22, -0.42],
    [B, 0.1, -0.06, -0.08, 0.05, 0.1],
    [B + 1, 0.12, 0.44, 0.46, 0.34, 0.12],
    [B + 2, -0.42, -0.08, -0.08, -0.22, -0.42],
  ],
}

/** Taking the ball down with the right foot (``bh`` low), a thigh or the chest: he goes out to meet
 * it and gives with it. */
export function control(p: Pose, a: number, bf: number, bs: number, bh: number, w: number): Pose {
  if (bh > 0.95) return play(p, CHEST, a, w), p
  if (bh > 0.5) return play(p, THIGH, a, w), p
  play(p, TRAP, a, w)
  const near = Math.exp(-(a * a) / 0.02) * w
  const df = clamp(bf - BALL_F, -0.35, 0.35)
  const ds = clamp(bs - BALL_S, -0.35, 0.3)
  p[P.footR] += df * near
  p[P.footR + 1] += ds * near
  p[P.footR + 2] += clamp(bh - BALL_H, 0, 0.45) * near
  p[P.hipF] += 0.4 * df * near
  p[P.hipS] += 0.5 * ds * near
  return p
}

const NOD: Clip = {
  t: [-0.42, -0.2, 0, 0.16, 0.42],
  rows: [
    [P.hipF, 0, 0.08, 0, -0.04, 0],
    [P.lean, 0.06, -0.26, 0.26, 0.34, 0.1],
    [P.nod, -0.25, -0.35, 0.22, 0.3, 0],
    [A, 0.12, 0.3, 0.02, -0.1, 0.06],
    [A + 1, -0.14, -0.3, -0.34, -0.3, -0.1],
    [A + 2, -0.42, -0.1, -0.22, -0.32, -0.46],
    [B, 0.12, 0.3, 0.02, -0.1, 0.06],
    [B + 1, 0.14, 0.3, 0.34, 0.3, 0.1],
    [B + 2, -0.42, -0.1, -0.22, -0.32, -0.46],
  ],
}

/** How long he's in the air for a jump of ``high`` metres: from takeoff to the top (seconds). */
export const climb = (high: number) => Math.sqrt((2 * Math.max(0, high)) / 9.81)

/** Heading it, ``a`` seconds from the ball meeting his head, having jumped ``high`` metres (0: on his
 * feet). ``w``: how much of it shows. */
export function header(p: Pose, a: number, high: number, w: number): Pose {
  play(p, NOD, a, w)
  if (high > 0.06) {
    const up = climb(high)
    const k = 1 - (a * a) / (up * up)
    if (k > 0) {
      p[P.lift] = Math.max(p[P.lift], high * k * w)
      // the legs trail behind him as he hangs
      const air = smooth(k * 2) * w
      p[P.hipH] = lerp(p[P.hipH], 0.92, air)
      p[P.footL] = lerp(p[P.footL], -0.1, air)
      p[P.footR] = lerp(p[P.footR], -0.28, air)
      p[P.footL + 2] = lerp(p[P.footL + 2], 0.05, air)
      p[P.footR + 2] = lerp(p[P.footR + 2], 0.2, air)
      p[P.toeL] = lerp(p[P.toeL], 0.8, air)
      p[P.toeR] = lerp(p[P.toeR], 1.1, air)
    }
    // down for the jump, and to land
    const dip = Math.exp(-Math.pow((a + up + 0.07) / 0.09, 2)) + 0.7 * Math.exp(-Math.pow((a - up - 0.05) / 0.09, 2))
    p[P.hipH] -= 0.17 * dip * w
    p[P.lean] += 0.2 * dip * w
  } else {
    p[P.footL] = lerp(p[P.footL], 0.16, w)
    p[P.footR] = lerp(p[P.footR], -0.18, w)
    p[P.toeR] = lerp(p[P.toeR], 0.35, w)
    p[P.hipH] = lerp(p[P.hipH], 0.9, w)
  }
  return p
}

const TACKLE: Clip = {
  t: [-0.32, -0.12, 0, 0.18, 0.5],
  rows: [
    [P.hipF, 0, 0.12, 0.26, 0.24, 0],
    [P.hipS, 0, -0.02, -0.04, -0.03, 0],
    [P.hipH, 0.9, 0.82, 0.74, 0.76, 0.91],
    [P.lean, 0.2, 0.26, 0.16, 0.2, 0.12],
    [P.side, 0, -0.1, -0.16, -0.12, 0],
    [P.twist, 0, -0.25, 0.1, 0.18, 0],
    [P.nod, 0.1, 0.3, 0.36, 0.3, 0],
    [L, 0, -0.1, -0.2, -0.2, 0],
    [L + 1, -0.1, -0.15, -0.16, -0.15, -0.1],
    [L + 2, 0, 0, 0.03, 0.03, 0],
    [P.toeL, 0, 0.2, 0.5, 0.5, 0],
    [R, 0.05, 0.36, 0.74, 0.7, 0.05],
    [R + 1, 0.1, 0.08, 0.06, 0.06, 0.1],
    [R + 2, 0, 0.12, 0.05, 0, 0],
    [P.toeR, 0, -0.2, -0.3, -0.1, 0],
    [P.outR, 0.1, 0.8, 1.0, 0.8, 0.1],
    [A, 0.15, 0.2, 0.26, 0.22, 0.1],
    [A + 1, -0.16, -0.36, -0.42, -0.38, -0.12],
    [A + 2, -0.38, -0.16, -0.1, -0.16, -0.42],
    [B, 0.1, -0.06, -0.18, -0.14, 0.08],
    [B + 1, 0.16, 0.34, 0.4, 0.36, 0.12],
    [B + 2, -0.38, -0.2, -0.14, -0.18, -0.42],
  ],
}

/** A standing tackle: he steps in and puts his right foot through the ball, which is (``bf``, ``bs``)
 * from him at ``a`` 0. */
export function tackle(p: Pose, a: number, bf: number, bs: number, w: number): Pose {
  play(p, TACKLE, a, w)
  const near = Math.exp(-(a * a) / 0.02) * w
  p[P.footR] += clamp(bf - 0.84, -0.35, 0.3) * near
  p[P.footR + 1] += clamp(bs - 0.06, -0.35, 0.3) * near
  return p
}

const STEP_OVER: Clip = {
  t: [-0.18, -0.02, 0.1, 0.24, 0.36, 0.5],
  rows: [
    [P.hipF, 0, 0.08, 0.1, 0.06, 0.02, 0],
    [P.hipS, 0, -0.1, -0.02, 0.16, 0.12, 0],
    [P.hipH, 0.9, 0.83, 0.8, 0.8, 0.85, 0.91],
    [P.lean, 0.12, 0.24, 0.28, 0.26, 0.2, 0.12],
    [P.side, 0, -0.16, 0, 0.26, -0.18, 0],
    [P.twist, 0, 0.2, -0.05, -0.3, 0.2, 0],
    [P.nod, 0.1, 0.34, 0.34, 0.24, 0.1, 0],
    [L, 0, -0.02, -0.04, -0.08, 0.2, 0.1],
    [L + 1, -0.1, -0.14, -0.16, -0.18, -0.24, -0.1],
    [L + 2, 0, 0, 0, 0, 0.1, 0],
    [R, 0, 0.42, 0.66, 0.36, 0.06, 0],
    [R + 1, 0.1, -0.06, 0.14, 0.46, 0.3, 0.1],
    [R + 2, 0.02, 0.2, 0.2, 0.06, 0, 0],
    [P.toeR, 0, -0.1, 0, 0.1, 0, 0],
    [P.outR, 0.1, 0, 0.3, 0.5, 0.2, 0.1],
    [A, 0.1, 0.24, 0.2, 0.05, 0.12, 0.08],
    [A + 1, -0.14, -0.34, -0.42, -0.4, -0.3, -0.12],
    [A + 2, -0.42, -0.22, -0.14, -0.16, -0.3, -0.45],
    [B, 0.1, -0.1, -0.04, 0.16, 0.14, 0.08],
    [B + 1, 0.14, 0.3, 0.4, 0.44, 0.3, 0.12],
    [B + 2, -0.42, -0.26, -0.14, -0.14, -0.3, -0.45],
  ],
}

/** A step-over: the right foot round the outside of the ball, the weight thrown that way, and off the
 * other. */
export function stepOver(p: Pose, a: number, w: number): Pose {
  play(p, STEP_OVER, a, w)
  return p
}

const SLIDE: Clip = {
  t: [-0.42, -0.2, 0, 0.34, 0.66, 0.96, 1.3],
  rows: [
    [P.hipF, 0, 0, 0, 0, 0, 0, 0],
    [P.hipH, 0.9, 0.56, 0.24, 0.2, 0.22, 0.55, 0.92],
    [P.lean, 0.25, -0.2, -0.68, -0.76, -0.4, 0.75, 0.1],
    [P.side, 0, -0.2, -0.3, -0.3, -0.2, 0, 0],
    [P.twist, 0, 0.2, 0.3, 0.3, 0.2, 0, 0],
    [P.nod, 0, 0.35, 0.6, 0.6, 0.3, -0.3, 0],
    [L, -0.35, -0.1, 0.3, 0.32, 0.28, 0.2, 0],
    [L + 1, -0.1, -0.04, 0.02, 0.02, -0.02, -0.12, -0.1],
    [L + 2, 0.1, 0.08, 0.08, 0.08, 0.06, 0, 0],
    [P.toeL, 0.4, 0.6, 0.5, 0.5, 0.4, 0, 0],
    [P.kneeL, 0, 0.8, 1.5, 1.5, 1, 0.2, 0],
    [R, 0.35, 0.72, 0.9, 0.92, 0.86, -0.3, 0],
    [R + 1, 0.1, 0.06, 0.02, 0.02, 0.05, 0.12, 0.1],
    [R + 2, 0.06, 0.12, 0.05, 0, 0, 0.03, 0],
    [P.toeR, 0, -0.1, 0.3, 0.3, 0.2, 0.9, 0],
    [A, 0.1, -0.1, -0.3, -0.3, -0.2, 0.36, 0.08],
    [A + 1, -0.15, -0.3, -0.24, -0.24, -0.2, -0.1, -0.1],
    [A + 2, -0.4, -0.36, -0.36, -0.36, -0.42, -0.38, -0.46],
    [B, 0.1, 0.12, 0.2, 0.24, 0.1, 0.3, 0.08],
    [B + 1, 0.15, 0.4, 0.42, 0.36, 0.2, 0.1, 0.1],
    [B + 2, -0.4, -0.1, 0.02, -0.1, -0.3, -0.4, -0.46],
  ],
}

/** A slide tackle, right leg out: down by ``a`` 0, back on his feet by 1.3. */
export function slide(p: Pose, a: number, w: number): Pose {
  play(p, SLIDE, a, w)
  return p
}

const STUMBLE: Clip = {
  t: [-0.06, 0.12, 0.3, 0.5, 0.75],
  rows: [
    [P.lean, 0.15, 0.62, 0.5, 0.25, 0.12],
    [P.side, 0, 0.2, -0.14, 0.05, 0],
    [P.twist, 0, 0.35, -0.3, 0.1, 0],
    [P.nod, 0, 0.1, 0.1, 0, 0],
    [A, 0.1, 0.42, 0.3, 0.2, 0.08],
    [A + 1, -0.12, -0.34, -0.4, -0.2, -0.1],
    [A + 2, -0.42, -0.02, -0.1, -0.3, -0.45],
    [B, 0.1, 0.3, 0.42, 0.2, 0.08],
    [B + 1, 0.12, 0.42, 0.3, 0.2, 0.1],
    [B + 2, -0.42, -0.12, 0, -0.3, -0.45],
  ],
}

/** Knocked off balance but staying up: over the legs he's running on. */
export function stumble(p: Pose, a: number, w: number): Pose {
  play(p, STUMBLE, a, w)
  p[P.hipH] -= 0.08 * window(a, -0.05, 0.6, 0.15) * w
  return p
}

const TUMBLE: Clip = {
  t: [0, 0.16, 0.36, 0.56, 0.85, 1.2],
  rows: [
    [P.fall, 0, 0.4, 1.2, 1.5, 1.52, 1.5],
    [P.spin, 0, 0.1, 0.3, 0.7, 2.6, 3.0],
    [P.lean, 0.2, 0.3, 0.15, -0.05, 0, 0.1],
    [P.nod, 0, -0.4, -0.6, -0.4, 0, 0.2],
    [P.hipH, 0.9, 0.88, 0.9, 0.9, 0.88, 0.86],
    [L, 0, -0.1, -0.1, -0.05, 0.1, 0.22],
    [L + 1, -0.1, -0.14, -0.16, -0.16, -0.14, -0.12],
    [L + 2, 0, 0.12, 0.12, 0.08, 0.2, 0.26],
    [P.toeL, 0.2, 0.8, 1, 1, 0.8, 0.5],
    [R, 0, -0.32, -0.3, -0.2, 0.2, 0.3],
    [R + 1, 0.1, 0.12, 0.14, 0.14, 0.12, 0.1],
    [R + 2, 0, 0.3, 0.32, 0.22, 0.3, 0.42],
    [P.toeR, 0.2, 0.8, 1, 1, 0.8, 0.5],
    [A, 0.2, 0.46, 0.46, 0.3, 0.2, 0.3],
    [A + 1, -0.15, -0.24, -0.26, -0.3, -0.2, 0.1],
    [A + 2, -0.35, 0.02, 0.2, 0.26, 0, -0.32],
    [B, 0.2, 0.46, 0.46, 0.3, 0.2, 0.34],
    [B + 1, 0.15, 0.24, 0.26, 0.3, 0.2, 0],
    [B + 2, -0.35, 0.06, 0.22, 0.22, 0, -0.34],
    [P.lift, 0, 0.05, 0.03, 0, 0, 0],
  ],
}

/** Brought down, ``a`` seconds after: over he goes, rolls onto his back and holds his leg. */
export function tumble(p: Pose, a: number, w = 1): Pose {
  play(p, TUMBLE, a, w)
  return p
}

/** Lying where he fell, holding his leg: he rocks a little. */
export function hurt(p: Pose, beat: number): Pose {
  blank(p)
  play(p, TUMBLE, 1.2)
  const rock = Math.sin(beat * 2.6)
  p[P.spin] = 3.0 + 0.16 * rock
  p[P.footR] += 0.03 * rock
  p[P.nod] = 0.25 + 0.1 * Math.sin(beat * 1.7)
  return p
}

const RISE_UP: Clip = {
  t: [0, 0.26, 0.55, 0.85],
  rows: [
    [P.fall, 0, 0, 0, 0],
    [P.spin, 0, 0, 0, 0],
    [P.roll, 0, 0, 0, 0],
    [P.lift, 0, 0, 0, 0],
    [P.hipH, 0.34, 0.5, 0.66, 0.92],
    [P.hipF, -0.2, -0.16, -0.06, 0],
    [P.lean, 1.25, 1.1, 0.7, 0.1],
    [P.side, 0, 0, 0, 0],
    [P.nod, -0.5, -0.5, -0.3, 0],
    [L, -0.4, 0.1, 0.2, 0],
    [L + 1, -0.13, -0.13, -0.12, -0.1],
    [L + 2, 0.04, 0.04, 0, 0],
    [P.toeL, 1.3, 0.3, 0, 0],
    [R, -0.5, -0.46, -0.3, 0],
    [R + 1, 0.13, 0.13, 0.12, 0.1],
    [R + 2, 0.04, 0.05, 0.06, 0],
    [P.toeR, 1.3, 1.1, 0.8, 0],
    [A, 0.48, 0.5, 0.34, 0.06],
    [A + 1, -0.12, -0.12, -0.14, -0.1],
    [A + 2, -0.16, -0.24, -0.36, -0.48],
    [B, 0.48, 0.48, 0.3, 0.06],
    [B + 1, 0.12, 0.12, 0.05, 0.1],
    [B + 2, -0.16, -0.26, -0.3, -0.48],
  ],
}

/** Getting up off the ground, ``a`` seconds in: onto his hands and knees, a foot under him, and up by
 * 0.85. */
export function rise(p: Pose, a: number, w = 1): Pose {
  play(p, RISE_UP, a, w)
  return p
}

const BLOCK: Clip = {
  t: [-0.3, -0.08, 0, 0.18, 0.45],
  rows: [
    [P.hipF, 0, 0.1, 0.14, 0.1, 0],
    [P.hipS, 0, 0.16, 0.26, 0.2, 0],
    [P.hipH, 0.9, 0.78, 0.68, 0.74, 0.91],
    [P.lean, 0.2, 0.02, -0.08, 0.1, 0.12],
    [P.side, 0, -0.18, -0.34, -0.18, 0],
    [P.turn, 0, -0.35, -0.5, -0.4, 0],
    [P.twist, 0, -0.25, -0.4, -0.2, 0],
    [P.nod, 0, 0.2, 0.4, 0.2, 0],
    [L, 0, -0.1, -0.16, -0.12, 0],
    [L + 1, -0.1, -0.2, -0.26, -0.22, -0.1],
    [R, 0, 0.26, 0.4, 0.34, 0],
    [R + 1, 0.1, 0.5, 0.8, 0.66, 0.1],
    [R + 2, 0, 0.24, 0.3, 0.04, 0],
    [P.outR, 0.1, 0.9, 1.1, 0.8, 0.1],
    // the arms behind him, out of the way
    [A, 0.1, -0.12, -0.18, -0.1, 0.08],
    [A + 1, -0.12, 0.04, 0.08, 0.02, -0.1],
    [A + 2, -0.42, -0.42, -0.42, -0.44, -0.46],
    [B, 0.1, -0.12, -0.18, -0.1, 0.08],
    [B + 1, 0.12, -0.04, -0.08, -0.02, 0.1],
    [B + 2, -0.42, -0.42, -0.42, -0.44, -0.46],
  ],
}

/** Throwing himself in front of a shot, his right leg out to it, his arms behind his back. */
export function block(p: Pose, a: number, w: number): Pose {
  play(p, BLOCK, a, w)
  return p
}

const THROW: Clip = {
  t: [-1.1, -0.7, -0.24, 0, 0.16, 0.46],
  rows: [
    [P.hipF, 0, 0, 0.1, 0.14, 0.12, 0],
    [P.hipH, 0.92, 0.92, 0.89, 0.92, 0.9, 0.92],
    [P.lean, 0.05, 0.02, -0.36, 0.2, 0.42, 0.12],
    [P.nod, 0, 0, 0.2, 0.05, -0.1, 0],
    [L, 0.12, 0.16, 0.24, 0.24, 0.24, 0],
    [L + 1, -0.1, -0.1, -0.1, -0.1, -0.1, -0.1],
    [L + 2, 0, 0, 0, 0, 0, 0],
    [R, -0.12, -0.16, -0.24, -0.2, -0.14, 0],
    [R + 1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
    [R + 2, 0, 0, 0.05, 0.08, 0.08, 0],
    [P.toeR, 0, 0.1, 0.5, 0.8, 0.8, 0],
    [A, 0.3, 0.06, -0.2, 0.22, 0.42, 0.1],
    [A + 1, 0.08, 0.08, 0.08, 0.05, -0.02, -0.1],
    [A + 2, -0.05, 0.46, 0.36, 0.5, 0.18, -0.4],
    [B, 0.3, 0.06, -0.2, 0.22, 0.42, 0.1],
    [B + 1, -0.08, -0.08, -0.08, -0.05, 0.02, 0.1],
    [B + 2, -0.05, 0.46, 0.36, 0.5, 0.18, -0.4],
  ],
}

/** A throw-in: the ball up, back behind his head in both hands, and over. He lets go at ``a`` 0. */
export function throwIn(p: Pose, a: number, w = 1): Pose {
  play(p, THROW, Math.max(-1.1, a), w)
  return p
}

/** The wall: close together, hands low. */
export function wall(p: Pose, m: Motion, hop: number): Pose {
  blank(p)
  const breathe = Math.sin(m.beat * 2.2)
  p[P.hipH] = HIP - 0.01
  p[P.lean] = 0.08 + 0.012 * breathe
  p[P.nod] = 0.05
  p[P.hipS] = 0.012 * Math.sin(m.beat * 1.3)
  set3(p, P.footL, 0, -0.09, 0)
  set3(p, P.footR, 0, 0.09, 0)
  arms(p, 0.15, -0.14, -0.47, 0.17, -0.14, -0.47)
  if (hop > 0) {
    p[P.lift] = 0.38 * hop
    p[P.toeL] = p[P.toeR] = 0.9 * hop
    p[P.footL + 2] = 0.04 * hop
    p[P.footR + 2] = 0.06 * hop
  }
  return p
}

// --- Keepers ----------------------------------------------------------------------------------

/** Set for a shot: low, on his toes, the hands ready in front. ``k`` (0-1): how set he is. */
export function keeperSet(p: Pose, m: Motion, k: number): Pose {
  const on = k * (1 - either(p, m, ready))
  const c = Math.sin(m.beat * 6)
  p[P.hipH] = lerp(p[P.hipH], 0.78 + 0.01 * c, k)
  p[P.lean] = lerp(p[P.lean], 0.42, k)
  p[P.nod] = lerp(p[P.nod], -0.32, k)
  p[P.footL + 1] = lerp(p[P.footL + 1], -0.25, on)
  p[P.footR + 1] = lerp(p[P.footR + 1], 0.25, on)
  p[P.footL] = lerp(p[P.footL], 0.02, on)
  p[P.footR] = lerp(p[P.footR], 0.02, on)
  for (const side of [-1, 1]) hand(p, side, k, 0.36 + 0.012 * c * side, 0.16, -0.26)
  p[P.kneeL] = p[P.kneeR] = 0.35 * k
  return p
}

const DIVE: Clip = {
  t: [-0.5, -0.24, 0, 0.26, 0.62, 0.95, 1.5],
  rows: [
    [P.hipH, 0.82, 0.74, 0.88, 0.88, 0.86, 0.55, 0.92],
    [P.lean, 0.35, 0.2, 0.02, 0.05, 0.25, 1.0, 0.1],
    [P.side, 0, 0.25, 0.12, 0.06, 0, 0, 0],
    [P.turn, 0, 0.25, 0.1, 0, 0, 0, 0],
    [P.nod, -0.25, 0, 0.05, 0.05, 0.15, -0.4, 0],
    // the leg nearer the ball drives him, then both trail out behind
    [L, 0, -0.02, -0.12, -0.1, 0.1, 0.12, 0],
    [L + 1, -0.24, -0.34, -0.12, -0.1, -0.1, -0.12, -0.12],
    [L + 2, 0, 0, 0.06, 0.05, 0.14, 0.04, 0],
    [P.toeL, 0, 0.4, 0.9, 0.9, 0.7, 0.4, 0],
    [R, 0, 0.12, 0.2, 0.2, 0.3, -0.44, 0],
    [R + 1, 0.24, 0.3, 0.1, 0.1, 0.1, 0.12, 0.12],
    [R + 2, 0, 0, 0.32, 0.3, 0.34, 0.05, 0],
    [P.toeR, 0, 0, 0.6, 0.6, 0.6, 1.1, 0],
    [A, 0.34, 0.3, 0.14, 0.16, 0.32, 0.46, 0.06],
    [A + 1, -0.14, 0.06, 0.12, 0.14, 0.12, -0.12, -0.1],
    [A + 2, -0.28, 0.1, 0.5, 0.42, -0.04, -0.22, -0.48],
    [B, 0.34, 0.28, 0.1, 0.1, 0.3, 0.46, 0.06],
    [B + 1, 0.14, 0.24, 0.02, -0.02, -0.08, 0.12, 0.1],
    [B + 2, -0.28, 0.16, 0.55, 0.5, -0.02, -0.22, -0.48],
  ],
}

/** A dive to his right, ``a`` seconds from the ball reaching him. ``high`` (metres) is how far off
 * the ground he is then; ``far`` (0-1) how stretched. He lands, and is up again by 1.5. */
export function dive(p: Pose, a: number, high: number, far: number, w = 1): Pose {
  play(p, DIVE, a, w)
  const over = lerp(1.0, 1.5, far)
  let roll: number
  if (a < -0.24) roll = 0.3 * smooth((a + 0.5) / 0.26)
  else if (a < 0) roll = lerp(0.3, over, smooth((a + 0.24) / 0.24))
  else if (a < 0.26) roll = lerp(over, 1.54, smooth(a / 0.26))
  else roll = 1.54 * (1 - smooth((a - 0.62) / 0.33))
  p[P.roll] = lerp(p[P.roll], roll, w)
  // up to it, then down onto his side
  const up = a < 0 ? smooth((a + 0.24) / 0.24) : 1 - smooth(a / 0.26) * 1.0
  p[P.lift] = lerp(p[P.lift], high * Math.max(0, up), w)
  return p
}

const GATHER: Clip = {
  t: [-0.34, -0.1, 0, 0.22, 0.6],
  rows: [
    [P.hipF, 0, 0.04, 0.04, 0, 0],
    [P.hipH, 0.86, 0.66, 0.6, 0.74, 0.92],
    [P.lean, 0.3, 0.85, 0.95, 0.5, 0.08],
    [P.nod, -0.1, -0.1, 0, 0.1, 0],
    [L, 0, 0.12, 0.14, 0.1, 0],
    [L + 1, -0.14, -0.13, -0.13, -0.12, -0.1],
    [R, 0, -0.24, -0.26, -0.16, 0],
    [R + 1, 0.14, 0.13, 0.13, 0.12, 0.1],
    [R + 2, 0, 0.03, 0.04, 0.02, 0],
    [P.toeR, 0, 0.8, 0.9, 0.4, 0],
    [P.kneeR, 0, 0.5, 0.6, 0.3, 0],
  ],
}

/** Taking it into his hands standing: down to one along the ground, or up to one in the air
 * (``high`` metres of jump), then in to his chest. The ball is (``bf``, ``bs``, ``bh``) from him. */
export function take(p: Pose, a: number, bf: number, bs: number, bh: number, high: number, w: number): Pose {
  if (bh < 0.6) play(p, GATHER, a, w)
  if (high > 0.05) {
    const up = climb(high)
    const k = 1 - (a * a) / (up * up)
    if (k > 0) {
      p[P.lift] = Math.max(p[P.lift], high * k * w)
      const air = smooth(k * 2) * w
      // a knee up, as keepers do for a cross
      p[P.hipH] = lerp(p[P.hipH], 0.93, air)
      p[P.footL] = lerp(p[P.footL], -0.08, air)
      p[P.footL + 2] = lerp(p[P.footL + 2], 0.03, air)
      p[P.toeL] = lerp(p[P.toeL], 0.9, air)
      p[P.footR] = lerp(p[P.footR], 0.22, air)
      p[P.footR + 2] = lerp(p[P.footR + 2], 0.45, air)
      p[P.lean] = lerp(p[P.lean], -0.05, air)
    }
    const dip = Math.exp(-Math.pow((a + up + 0.07) / 0.09, 2)) + 0.8 * Math.exp(-Math.pow((a - up - 0.05) / 0.09, 2))
    p[P.hipH] -= 0.18 * dip * w
  }
  // the hands go to meet it, and bring it in
  const hold = smooth(a / 0.24)
  arms2(p, hold, w)
  p[P.grab] = smooth((a + 0.3) / 0.24) * (1 - hold) * w
  p[P.grabF] = bf
  p[P.grabS] = bs
  p[P.grabH] = bh
  p[P.nod] = lerp(p[P.nod], bh > 1.7 ? -0.5 : 0.1, w * (1 - hold))
  return p
}

/** Bending to the ball at his feet with both hands, ``k`` of the way down: setting it for a kick. */
export function setDown(p: Pose, m: Motion, k: number): Pose {
  standing(p, m, 0)
  play(p, GATHER, 0, k)
  p[P.grab] = k
  p[P.grabF] = 0.48
  p[P.grabS] = 0
  p[P.grabH] = 0.15
  return p
}

/** The hands round the ball at his chest, ``k`` of the way there. */
function arms2(p: Pose, k: number, w: number) {
  for (const side of [-1, 1]) hand(p, side, w * lerp(0.5, 1, k), 0.27, -0.07, -0.2)
}

/** The ball in his hands at his chest, walking or waiting. */
export function holding(p: Pose, m: Motion): Pose {
  either(p, m, easy)
  p[P.lean] = 0.08 + 0.3 * m.leanF
  p[P.twist] *= 0.3
  arms2(p, 1, 1)
  return p
}

const TIP: Clip = {
  t: [-0.42, -0.2, 0, 0.24, 0.6],
  rows: [
    [P.hipH, 0.84, 0.74, 0.93, 0.85, 0.92],
    [P.lean, 0.2, 0.05, -0.34, -0.2, 0.1],
    [P.side, 0, 0.05, 0.16, 0.05, 0],
    [P.nod, -0.3, -0.5, -0.5, -0.2, 0],
    [L, 0, 0, -0.16, -0.05, 0],
    [L + 2, 0, 0, 0.12, 0, 0],
    [R, 0, 0, 0.1, 0.1, 0],
    [R + 2, 0, 0, 0.26, 0, 0],
    [P.toeL, 0, 0.3, 0.9, 0.2, 0],
    [P.toeR, 0, 0.3, 0.9, 0.2, 0],
    [A, 0.3, 0.2, 0.24, 0.2, 0.06],
    [A + 1, -0.12, -0.2, -0.16, -0.2, -0.1],
    [A + 2, -0.2, 0, 0.3, 0, -0.46],
    [B, 0.3, 0.2, -0.02, 0, 0.06],
    [B + 1, 0.12, 0.12, 0.05, 0.16, 0.1],
    [B + 2, -0.2, 0.2, 0.58, 0.3, -0.46],
  ],
}

/** Up on one arm to push it over the bar, ``high`` metres off the ground at ``a`` 0. */
export function tipOver(p: Pose, a: number, high: number, w: number): Pose {
  play(p, TIP, a, w)
  const up = climb(high)
  const k = 1 - (a * a) / (up * up)
  if (k > 0) p[P.lift] = Math.max(p[P.lift], high * k * w)
  return p
}

const BOWL: Clip = {
  t: [-0.6, -0.25, 0, 0.18, 0.5],
  rows: [
    [P.hipF, 0, 0, 0.1, 0.12, 0],
    [P.hipH, 0.92, 0.88, 0.86, 0.88, 0.92],
    [P.lean, 0.06, -0.14, 0.3, 0.5, 0.1],
    [P.twist, 0.1, 0.7, -0.2, -0.6, 0],
    [L, 0.1, 0.3, 0.34, 0.34, 0],
    [L + 1, -0.1, -0.1, -0.1, -0.1, -0.1],
    [L + 2, 0, 0, 0, 0, 0],
    [R, -0.1, -0.24, -0.24, -0.1, 0],
    [R + 2, 0, 0, 0.06, 0.1, 0],
    [P.toeR, 0, 0.2, 0.7, 0.9, 0],
    [A, 0.24, 0.48, 0.12, -0.1, 0.06],
    [A + 1, 0.05, -0.1, -0.24, -0.24, -0.1],
    [A + 2, -0.2, 0.12, -0.2, -0.34, -0.48],
    [B, 0.24, -0.4, 0.26, 0.42, 0.06],
    [B + 1, -0.05, 0.22, 0.14, -0.1, 0.1],
    [B + 2, -0.2, 0.2, 0.48, -0.1, -0.48],
  ],
}

const ROLL: Clip = {
  t: [-0.55, -0.24, 0, 0.18, 0.5],
  rows: [
    [P.hipF, 0, 0.1, 0.2, 0.2, 0],
    [P.hipH, 0.92, 0.74, 0.6, 0.66, 0.92],
    [P.lean, 0.1, 0.55, 0.85, 0.6, 0.1],
    [P.nod, 0, -0.4, -0.7, -0.5, 0],
    [P.twist, 0, 0.35, 0, -0.3, 0],
    [L, 0, 0.42, 0.46, 0.46, 0.1],
    [L + 1, -0.1, -0.1, -0.1, -0.1, -0.1],
    [R, 0, -0.26, -0.34, -0.34, -0.1],
    [R + 1, 0.1, 0.12, 0.12, 0.12, 0.1],
    [P.toeR, 0, 0.6, 0.9, 0.9, 0],
    [A, 0.2, 0.3, 0.3, 0.2, 0.1],
    [A + 1, -0.1, -0.12, -0.12, -0.12, -0.1],
    [A + 2, -0.2, -0.3, -0.34, -0.36, -0.44],
    [B, 0.2, -0.42, 0.1, 0.44, 0.1],
    [B + 1, 0.1, 0.1, 0.04, 0, 0.1],
    [B + 2, -0.2, -0.24, -0.56, -0.2, -0.44],
  ],
}

/** A keeper rolling it out along the ground, underarm. */
export function rollOut(p: Pose, a: number, w: number): Pose {
  play(p, ROLL, a, w)
  return p
}

/** A keeper's throw, overarm with his right hand. */
export function bowl(p: Pose, a: number, w: number): Pose {
  play(p, BOWL, a, w)
  return p
}

// --- What they feel about it -------------------------------------------------------------------

/** Off to celebrate, his arms out like wings, tilting as he goes. */
export function wings(p: Pose, m: Motion): Pose {
  moving(p, m)
  const tilt = Math.sin(m.beat * 2.4) * 0.16
  p[P.side] += tilt
  p[P.nod] -= 0.1
  arms(p, 0.02, 0.5, 0.06 + tilt, 0.02, 0.5, 0.06 - tilt)
  return p
}

/** Jumping up and punching the air. */
export function leap(p: Pose, m: Motion): Pose {
  if (m.speed > 1.2) moving(p, m)
  else blank(p)
  const b = Math.max(0, Math.sin(m.beat * 5.2))
  const low = Math.max(0, -Math.sin(m.beat * 5.2))
  p[P.lift] = Math.max(p[P.lift], 0.34 * b)
  p[P.hipH] = HIP - 0.13 * low
  p[P.nod] = -0.2
  p[P.lean] = 0.04 + 0.1 * low
  if (m.speed <= 1.2) {
    set3(p, P.footL, -0.02 - 0.1 * b, -0.12, 0.05 * b)
    set3(p, P.footR, 0.04 + 0.16 * b, 0.12, 0.24 * b)
    p[P.toeL] = p[P.toeR] = 0.8 * b
  }
  // the fist drawn back at his chest, then punched at the sky
  arms(p, 0.12, 0.14, -0.26 + 0.1 * b, lerp(0.24, 0.05, b), lerp(0.08, 0.04, b), lerp(-0.16, 0.57, smooth(b * 1.4)))
  return p
}

/** Both arms up, turning to the crowd. */
export function armsUp(p: Pose, m: Motion): Pose {
  either(p, m, easy)
  const w = Math.sin(m.beat * 6) * 0.05
  p[P.nod] = -0.2
  arms(p, 0.08 + w, 0.2, 0.46, 0.08 - w, 0.2, 0.46)
  return p
}

const KNEES: Clip = {
  t: [0, 0.2, 0.5, 1.6, 2.0, 2.5],
  rows: [
    [P.hipH, 0.9, 0.56, 0.5, 0.5, 0.56, 0.92],
    [P.hipF, 0, 0, 0, 0, 0, 0],
    [P.lean, 0.2, -0.1, -0.34, -0.2, 0.4, 0.05],
    [P.nod, 0, -0.1, -0.35, -0.3, 0, 0],
    [L, 0, -0.3, -0.42, -0.42, 0.24, 0],
    [L + 1, -0.1, -0.13, -0.15, -0.15, -0.12, -0.1],
    [L + 2, 0, 0.04, 0.02, 0.02, 0, 0],
    [P.toeL, 0, 1.2, 1.5, 1.5, 0, 0],
    [R, 0, -0.34, -0.44, -0.44, -0.36, 0],
    [R + 1, 0.1, 0.13, 0.15, 0.15, 0.12, 0.1],
    [R + 2, 0.1, 0.04, 0.02, 0.02, 0.05, 0],
    [P.toeR, 0, 1.2, 1.5, 1.5, 1.1, 0],
    [A, 0.1, 0.1, 0, 0.05, 0.2, 0.06],
    [A + 1, -0.15, -0.4, -0.5, -0.42, -0.12, -0.1],
    [A + 2, -0.4, 0.05, 0.16, 0.3, -0.38, -0.5],
    [B, 0.1, 0.1, 0, 0.05, 0.2, 0.06],
    [B + 1, 0.15, 0.4, 0.5, 0.42, 0.12, 0.1],
    [B + 2, -0.4, 0.05, 0.16, 0.3, -0.38, -0.5],
  ],
}

/** A slide on his knees, his arms spread, ``a`` seconds in. He's up again by 2.5. */
export function kneeSlide(p: Pose, a: number, beat: number): Pose {
  blank(p)
  play(p, KNEES, a)
  p[P.handL + 2] += 0.04 * Math.sin(beat * 7)
  p[P.handR + 2] += 0.04 * Math.sin(beat * 7 + 1)
  return p
}

/** Arms round a team-mate, bouncing. */
export function hug(p: Pose, m: Motion): Pose {
  if (m.speed > 0.6) moving(p, m)
  else blank(p)
  const b = Math.abs(Math.sin(m.beat * 4.6))
  p[P.lift] = Math.max(p[P.lift], 0.1 * b)
  p[P.lean] = 0.16
  p[P.hipH] = HIP - 0.05 * (1 - b)
  // one arm over his shoulder, one round his back
  arms(p, 0.38, -0.04, 0.1, 0.3, 0.02, -0.2)
  p[P.look] = 0.5
  return p
}

function spent(p: Pose, m: Motion): Pose {
  standing(p, m, 0)
  // his hands on his knees
  p[P.lean] = 0.85 + 0.015 * Math.sin(m.beat * 2.4)
  p[P.hipF] = -0.14
  p[P.hipH] = HIP - 0.07
  arms(p, 0.42, 0, -0.26, 0.42, 0, -0.26)
  return p
}

/** It's gone in at the wrong end: hands on his head, on his hips, on his knees, or just head down. */
export function dejected(p: Pose, m: Motion, how: number): Pose {
  const go = either(p, m, how % 4 === 2 ? spent : easy)
  p[P.look] *= 0.3
  if (how % 4 !== 2) p[P.nod] = 0.5 + 0.05 * Math.sin(m.beat * 0.9)
  if (how % 4 === 0) {
    arms(p, 0.1, -0.1, 0.24, 0.1, -0.1, 0.24)
    p[P.nod] = 0.1
  } else if (how % 4 === 1) arms(p, 0.02, -0.03, -0.4, 0.02, -0.03, -0.4)
  else if (how % 4 === 2) p[P.nod] = lerp(0.1, 0.5, go)
  return p
}

/** Hands on his head: that was close. ``k`` of the way there. */
export function anguish(p: Pose, k: number): Pose {
  for (const side of [-1, 1]) hand(p, side, k, 0.1, -0.1, 0.25)
  p[P.lean] = lerp(p[P.lean], -0.08, k)
  p[P.nod] = lerp(p[P.nod], -0.1, k)
  return p
}

/** An arm out to where he wants it, or up for a flag: ``up`` 0 pointing ahead, 1 straight up. */
export function point(p: Pose, side: number, up: number, k: number): Pose {
  hand(p, side, k, lerp(0.52, 0.06, up), lerp(0.1, 0.04, up), lerp(0.06, 0.58, up))
  return p
}

/** Clapping: well played. */
export function clap(p: Pose, beat: number, k: number): Pose {
  const w = 0.09 + 0.09 * Math.sin(beat * 15)
  for (const side of [-1, 1]) hand(p, side, k, 0.34, -0.17 + w, -0.02)
  return p
}

/** Both palms out: what have I done? */
export function innocent(p: Pose, k: number): Pose {
  for (const side of [-1, 1]) hand(p, side, k, 0.3, 0.24, -0.12)
  p[P.lean] = lerp(p[P.lean], 0, k)
  return p
}

// --- Officials and the bench ---------------------------------------------------------------------

/** A hand at his mouth: the whistle. */
export function whistle(p: Pose, k: number): Pose {
  hand(p, 1, k, 0.17, -0.14, 0.1)
  return p
}

/** Arms folded, watching. */
export function folded(p: Pose, m: Motion): Pose {
  standing(p, m, 0)
  arms(p, 0.19, -0.22, -0.24, 0.23, -0.22, -0.2)
  p[P.look] *= 1.6
  return p
}

/** Sitting on a bench. */
export function seated(p: Pose, m: Motion, habit: number): Pose {
  blank(p)
  const breathe = Math.sin(m.beat * 1.9)
  p[P.hipH] = 0.45
  p[P.lean] = habit % 3 === 0 ? 0.5 : 0.05 + 0.02 * breathe
  p[P.nod] = habit % 3 === 0 ? -0.3 : 0
  p[P.look] = 0.5 * Math.sin(m.beat * 0.5 + habit)
  set3(p, P.footL, 0.38, -0.14, 0)
  set3(p, P.footR, 0.36 + 0.05 * (habit % 2), 0.14, 0)
  if (habit % 3 === 0) arms(p, 0.42, -0.02, -0.26, 0.42, -0.02, -0.26)
  else arms(p, 0.28, -0.02, -0.38, 0.28, -0.02, -0.38)
  return p
}
