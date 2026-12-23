// A man as the painter wants him: his skeleton's joints turned the way he faces and seen from the
// camera, then dressed. Shirt in the kit's pattern with his number on it, shorts, socks turned down,
// boots, hair of his own, and whatever he's holding.

import type { Kit } from '../protocol'
import { M, distance, type Paint } from './kit'
import type { Look } from './look'
import type { Raster, Skin } from './raster'
import { J, JOINTS, type Skeleton } from './skeleton'

export interface Eye {
  yaw: number // the way he faces on the screen's ground: 0 right, π/2 toward the camera
  pitch: number // how steeply the camera looks down: 0 level with him, π/2 straight above
}

/** What's in his hands. */
export type Prop = 'none' | 'ball' | 'flag' | 'card'

const PATTERNS = ['plain', 'stripes', 'hoops', 'halves', 'sleeves', 'sash', 'band', 'pinstripes']

/** What's on his shirt. */
export interface Suit {
  pattern: number // in PATTERNS
  number: string // '' for none
  panel: number // the material behind the number on a patterned shirt (the one it reads best on), or 0
  keeper: boolean
}

export function suitFor(kit: Kit, keeper: boolean, number: number | null): Suit {
  const pattern = keeper ? 0 : Math.max(0, PATTERNS.indexOf(kit.pattern))
  const busy = pattern !== 0 && pattern !== 4 // sleeves leave the back plain
  return {
    pattern,
    number: number === null ? '' : String(number % 100),
    panel: !busy ? 0 : distance(kit.number, kit.shirt) >= distance(kit.number, kit.second) ? M.shirt : M.second,
    keeper,
  }
}

// Block numbers, six squares by nine.
const DIGITS = [
  ' #### ########  ####  ####  ####  ####  ######## #### ',
  '  ##   ###  ####    ##    ##    ##    ##  ############',
  ' #### ########  ##    ##   ##   ##   ##   ############',
  '##### ######    ##  ###   ###     ##    ########### ',
  '   ##   ###  #### ## ## ## ## ############   ##    ## ',
  '##############    ##### ######    ####  ######## #### ',
  ' #### ##### ##    ##### ########  ####  ######## #### ',
  '############    ##   ##    ##   ##    ##   ##    ##   ',
  ' #### ########  ## ####  #### ##  ####  ######## #### ',
  ' #### ########  ####  ########  #####    ## ####  ### ',
]

/** Whether (``x``, ``y``), each 0 to 1 across and down the number, is on its ink. */
function inked(text: string, x: number, y: number): boolean {
  if (x < 0 || x >= 1 || y < 0 || y >= 1) return false
  const cells = text.length * 7 - 1
  const c = Math.floor(x * cells)
  const n = Math.floor(c / 7)
  const col = c - n * 7
  if (col > 5) return false
  return DIGITS[text.charCodeAt(n) - 48]?.[Math.floor(y * 9) * 6 + col] === '#'
}

/** The shirt: the kit's pattern, the collar, and the number, on whichever part of the trunk is being
 * painted. One of these is reused for every man. */
class Shirt implements Skin {
  suit: Suit | null = null
  up = 0 // where the shape's middle is up the trunk (metres from the hips)
  rr = 0 // its size to the side and up
  ru = 0
  big = 1 // the number is drawn a little larger when he's far away

  at(f: number, r: number, u: number): number {
    const s = this.suit!
    const x = r * this.rr // metres to his right
    const v = this.up + u * this.ru // ...and up from the hips
    if (s.number) {
      if (f < 0) {
        // his back: read from behind, his right is on our right
        const w = (s.number.length === 2 ? 0.115 : 0.055) * this.big
        const h = 0.128 * this.big
        const mid = 0.272
        if (x > -w && x < w && v > mid - h && v < mid + h && inked(s.number, (x + w) / (2 * w), (mid + h - v) / (2 * h))) return M.number
        if (s.panel && Math.abs(x) < w + 0.03 && v > mid - h - 0.03 && v < mid + h + 0.03) return s.panel
      } else {
        // small on the front, read from in front
        const w = s.number.length === 2 ? 0.05 : 0.024
        const h = 0.052
        const mid = 0.27
        if (x > -w && x < w && v > mid - h && v < mid + h && inked(s.number, (w - x) / (2 * w), (mid + h - v) / (2 * h))) return M.number
      }
    }
    if (v > 0.47 && Math.abs(x) < 0.085) return M.trim // the collar
    return worn(s.pattern, x, v, this.big)
  }
}

/** Which of the kit's two colours is at ``x`` metres to his right and ``v`` up his trunk. */
function worn(pattern: number, x: number, v: number, big: number): number {
  const band = 0.05 * big // a stripe's width: broader when he's small, or they'd run together
  let other = false
  if (pattern === 1) other = (Math.floor((x + 0.5 * band) / band) & 1) !== 0
  else if (pattern === 2) other = (Math.floor(v / 0.088) & 1) !== 0
  else if (pattern === 3) other = x > 0
  else if (pattern === 5) other = Math.abs(v - 0.25 - 1.15 * x) < 0.075
  else if (pattern === 6) other = v > 0.25 && v < 0.36
  else if (pattern === 7) other = x + 10 - Math.floor((x + 10) / 0.052) * 0.052 < 0.012
  return other ? M.second : M.shirt
}

/** The head: where the hair starts, the eyes, a beard, a headband. */
class Face implements Skin {
  look: Look | null = null

  at(f: number, r: number, u: number): number {
    const k = this.look!
    const line = hairline(f)
    if (k.headband && Math.abs(u - 0.24 - 0.3 * f) < 0.085) return M.white
    if (k.hair !== 'bald' && u > line) return k.hair === 'ridge' ? M.stubble : M.hair
    if (f > 0.5 && u > -0.04 && u < 0.17) {
      const e = Math.abs(r)
      if (e > 0.24 && e < 0.5) return M.eye
    }
    if (k.beard && u < -0.32 - 0.12 * Math.abs(r) && f > -0.1) return k.beard === 2 ? M.hair : M.stubble
    return M.skin
  }
}

/** How far down the hair comes at ``f`` (1 his forehead, -1 the back of his head). */
const hairline = (f: number) => (f > 0 ? 0.14 + 0.54 * f : 0.14 + 0.66 * f)

/** Hair standing off the head: only where there is any. */
class Cap implements Skin {
  open = 0 // how much of the face it leaves
  at(f: number, _r: number, u: number): number {
    if (this.open) return f > 0.3 && u < 0.5 ? 0 : u < -0.55 ? 0 : M.hair
    return u > hairline(f) + 0.02 ? M.hair : 0
  }
}

/** The ball's twelve dark panels. */
class Panels implements Skin {
  at(f: number, r: number, u: number): number {
    for (let i = 0; i < 12; i++) {
      if (f * PANELS[i * 3] + r * PANELS[i * 3 + 1] + u * PANELS[i * 3 + 2] > 0.915) return M.black
    }
    return M.white
  }
}
const PANELS = (() => {
  const g = (1 + Math.sqrt(5)) / 2
  const n = Math.hypot(1, g)
  const out: number[] = []
  for (const a of [-1, 1]) for (const b of [-g, g]) out.push(0, a / n, b / n, a / n, b / n, 0, b / n, 0, a / n)
  return Float64Array.from(out)
})()

/** An assistant's flag: red and yellow quarters. */
class Quarters implements Skin {
  at(_f: number, r: number, u: number): number {
    if (Math.abs(r) > 0.72 || Math.abs(u) > 0.62) return 0 // square at the corners
    return r > 0 === u > 0 ? M.flagA : M.flagB
  }
}

// The head's size, forward, to the side and up.
const HEAD_F = 0.114
const HEAD_R = 0.102
const HEAD_U = 0.128

const shirt = new Shirt()
const face = new Face()
const cap = new Cap()
export const PANELLED: Skin = new Panels()
const quarters = new Quarters()

const v = new Float64Array(JOINTS * 3)
const trunk = new Float64Array(9)
const hips = new Float64Array(9)
const head = new Float64Array(9)
const still = Float64Array.from([1, 0, 0, 0, 1, 0, 0, 0, 1])

let cy = 1
let sy = 0
let cp = 1
let sp = 0

/** ``from`` (forward, right, up) turned onto the screen: right, down, toward us. */
function turned(from: Float64Array, to: Float64Array, n: number) {
  for (let i = 0; i < n; i += 3) {
    const f = from[i]
    const s = from[i + 1]
    const h = from[i + 2]
    const g = f * sy + s * cy
    to[i] = f * cy - s * sy
    to[i + 1] = g * sp - h * cp
    to[i + 2] = g * cp + h * sp
  }
}

/** Paint the man ``sk`` stands as into ``r`` (begun already), looking like ``look`` in ``suit``. Call
 * ``r.end`` with his colours after. */
export function drawMan(r: Raster, sk: Skeleton, look: Look, suit: Suit, eye: Eye, prop: Prop = 'none', big = 1) {
  cy = Math.cos(eye.yaw)
  sy = Math.sin(eye.yaw)
  cp = Math.cos(eye.pitch)
  sp = Math.sin(eye.pitch)
  turned(sk.at, v, JOINTS * 3)
  turned(sk.trunk, trunk, 9)
  turned(sk.hips, hips, 9)
  turned(sk.head, head, 9)
  const w = look.wide
  const t = look.tall
  if (t !== 1) for (let i = 0; i < v.length; i++) v[i] *= t
  const thick = 0.5 + 0.5 * w
  const long = look.sleeves || suit.keeper

  // --- legs: skin to the knee, the shorts over it, a sock turned down, a boot
  for (let k = 0; k < 2; k++) {
    const hip = (J.hipL + k) * 3
    const knee = (J.kneeL + k) * 3
    const ankle = (J.ankleL + k) * 3
    const toe = (J.toeL + k) * 3
    const n = 1 + k * 4
    limb(r, hip, knee, 0, 1, 0.082 * thick, 0.053 * thick, M.skin, n)
    limb(r, hip, knee, -0.02, 0.62, 0.098 * thick, 0.092 * thick, M.shorts, n)
    // the shin: skin just under the knee, then the sock, its top folded over
    limb(r, knee, ankle, 0, 0.3, 0.05 * thick, 0.056 * thick, M.skin, n + 1, M.band, 0.55)
    limb(r, knee, ankle, 0.26, 1, 0.058 * thick, 0.038 * thick, M.sock, n + 1)
    // the boot, heel to toe
    const dx = v[toe] - v[ankle]
    const dy = v[toe + 1] - v[ankle + 1]
    const dz = v[toe + 2] - v[ankle + 2]
    r.capsule(v[ankle] - dx * 0.26, v[ankle + 1] - dy * 0.26 + 0.026 * cp, v[ankle + 2] - dz * 0.26 - 0.026 * sp, v[toe], v[toe + 1], v[toe + 2], 0.042, 0.032, M.boot, n + 2)
    limb(r, knee, ankle, 0.86, 1.02, 0.041, 0.044, M.sock, n + 2, M.boot, 0.75)
  }

  // --- the trunk: shorts, then the shirt hanging over them
  shirt.suit = suit
  shirt.big = big
  part(r, J.pelvis, hips, -0.03, 0.112 * thick, 0.158 * w, 0.115, M.shorts, 10, null, t)
  part(r, J.pelvis, trunk, 0.035, 0.116 * thick, 0.158 * w, 0.1, M.shirt, 11, shirt, t)
  part(r, J.pelvis, trunk, 0.17, 0.112 * thick, 0.156 * w, 0.2, M.shirt, 11, shirt, t)
  part(r, J.pelvis, trunk, 0.345, 0.12 * thick, 0.188 * w, 0.175, M.shirt, 11, shirt, t)
  const neck = J.neck * 3
  const top = J.top * 3
  for (let k = 0; k < 2; k++) {
    const sh = (J.shoulderL + k) * 3
    const elbow = (J.elbowL + k) * 3
    const wrist = (J.wristL + k) * 3
    const hand = (J.handL + k) * 3
    const n = 12 + k * 3
    const mine = k ? M.sleeveR : M.sleeveL
    // from the neck out over the shoulder
    r.capsule(lerp(v[top], v[neck], 0.4), lerp(v[top + 1], v[neck + 1], 0.4), lerp(v[top + 2], v[neck + 2], 0.4), v[sh], v[sh + 1], v[sh + 2], 0.05 * thick, 0.073 * thick, suit.pattern === 3 ? (k ? M.second : M.shirt) : M.shirt, 11)
    if (suit.pattern === 2) {
      // hoops go round the sleeves too
      limb(r, sh, elbow, 0, 0.3, 0.075 * thick, 0.07 * thick, M.second, n)
      limb(r, sh, elbow, 0.3, 0.64, 0.07 * thick, 0.066 * thick, M.shirt, n, M.trim, 0.8)
    } else limb(r, sh, elbow, 0, 0.64, 0.075 * thick, 0.066 * thick, mine, n, M.trim, 0.86)
    const arm = long ? mine : M.skin
    const fat = long ? 1.18 : 1
    limb(r, sh, elbow, 0.5, 1, 0.046 * thick * fat, 0.041 * thick * fat, arm, n)
    limb(r, elbow, wrist, 0, 1, 0.042 * thick * fat, 0.032 * thick * fat, arm, n + 1, long ? M.trim : 0, 0.9)
    if (suit.keeper) limb(r, wrist, hand, -0.35, 1.25, 0.046, 0.06, M.glove, n + 2)
    else limb(r, wrist, hand, 0, 1, 0.034, 0.036, M.skin, n + 2)
  }

  // --- the head
  const h = J.head * 3
  r.capsule(v[top], v[top + 1], v[top + 2], lerp(v[neck], v[h], 0.6), lerp(v[neck + 1], v[h + 1], 0.6), lerp(v[neck + 2], v[h + 2], 0.6), 0.055, 0.05, M.skin, 20)
  face.look = look
  r.ellipsoid(v[h], v[h + 1], v[h + 2], head, HEAD_F, HEAD_R, HEAD_U, M.skin, 21, face)
  on(r, 0.97, 0, -0.1, 1.12, 0, -0.18, 0.017, 0.018, M.skin, 21) // his nose
  drawHair(r, look, h)

  // --- in his hands
  if (prop === 'none') return
  const l = J.handL * 3
  const q = J.handR * 3
  if (prop === 'ball') {
    // between his hands, or on the one it's in if they're apart
    r.ellipsoid((v[l] + v[q]) / 2, (v[l + 1] + v[q + 1]) / 2, (v[l + 2] + v[q + 2]) / 2, still, 0.12, 0.12, 0.12, M.white, 24, PANELLED)
  } else {
    // out along the forearm
    const e = J.elbowR * 3
    const n = Math.hypot(v[q] - v[e], v[q + 1] - v[e + 1], v[q + 2] - v[e + 2]) || 1
    const dx = (v[q] - v[e]) / n
    const dy = (v[q + 1] - v[e + 1]) / n
    const dz = (v[q + 2] - v[e + 2]) / n
    if (prop === 'card') {
      r.ellipsoid(v[q] + dx * 0.09, v[q + 1] + dy * 0.09, v[q + 2] + dz * 0.09 + 0.04, still, 0.075, 0.1, 0.03, M.card, 24, null)
    } else {
      r.capsule(v[q] - dx * 0.05, v[q + 1] - dy * 0.05, v[q + 2] - dz * 0.05, v[q] + dx * 0.5, v[q + 1] + dy * 0.5, v[q + 2] + dz * 0.5, 0.013, 0.013, M.wood, 24)
      // the cloth hangs from the far end of the stick
      cloth[0] = 0
      cloth[1] = 0
      cloth[2] = 1
      cloth[6] = dx
      cloth[7] = dy
      cloth[8] = dz * 0.2
      const m = Math.hypot(cloth[6], cloth[7], cloth[8]) || 1
      cloth[6] /= m
      cloth[7] /= m
      cloth[8] /= m
      cloth[3] = cloth[7]
      cloth[4] = -cloth[6]
      cloth[5] = 0
      const side = cloth[4] > 0 || (Math.abs(cloth[4]) < 0.3 && cloth[3] > 0) ? 1 : -1
      r.ellipsoid(v[q] + dx * 0.33 + cloth[3] * 0.15 * side, v[q + 1] + dy * 0.33 + cloth[4] * 0.15 * side, v[q + 2] + dz * 0.33, cloth, 0.02, 0.24, 0.22, M.flagA, 25, quarters)
    }
  }
}
const cloth = new Float64Array(9)

const lerp = (a: number, b: number, k: number) => a + (b - a) * k

/** A length of limb between two joints, from ``p`` to ``q`` of the way along. */
function limb(r: Raster, a: number, b: number, p: number, q: number, ra: number, rb: number, mat: number, part: number, tip = 0, cut = 1) {
  const x = v[b] - v[a]
  const y = v[b + 1] - v[a + 1]
  const z = v[b + 2] - v[a + 2]
  r.capsule(v[a] + x * p, v[a + 1] + y * p, v[a + 2] + z * p, v[a] + x * q, v[a + 1] + y * q, v[a + 2] + z * q, ra, rb, mat, part, tip, cut)
}

/** A rounded part of the trunk, ``up`` metres along ``axes`` from joint ``j``. */
function part(r: Raster, j: number, axes: Float64Array, up: number, rf: number, rr: number, ru: number, mat: number, id: number, skin: Skin | null, tall: number) {
  const o = j * 3
  const k = up * tall
  if (skin === shirt) {
    shirt.up = up
    shirt.rr = rr
    shirt.ru = ru
  }
  r.ellipsoid(v[o] + axes[6] * k, v[o + 1] + axes[7] * k, v[o + 2] + axes[8] * k, axes, rf, rr, ru * tall, mat, id, skin)
}

/** A short capsule on the head, between two places given as shares of its size. */
function on(r: Raster, f0: number, r0: number, u0: number, f1: number, r1: number, u1: number, ra: number, rb: number, mat: number, id: number) {
  const o = J.head * 3
  const x = (f: number, s: number, u: number, i: number) => v[o + i] + head[i] * f * HEAD_F + head[3 + i] * s * HEAD_R + head[6 + i] * u * HEAD_U
  r.capsule(x(f0, r0, u0, 0), x(f0, r0, u0, 1), x(f0, r0, u0, 2), x(f1, r1, u1, 0), x(f1, r1, u1, 1), x(f1, r1, u1, 2), ra, rb, mat, id)
}

function drawHair(r: Raster, look: Look, h: number) {
  const k = look.hair
  if (k === 'bald' || k === 'buzz') return
  if (k === 'ridge') {
    on(r, 0.72, 0, 0.78, -0.2, 0, 1.06, 0.03, 0.036, M.hair, 21)
    on(r, -0.2, 0, 1.06, -0.95, 0, 0.45, 0.036, 0.028, M.hair, 21)
    return
  }
  const puff = k === 'curly' ? 0.03 : k === 'afro' ? 0.062 : 0.014
  cap.open = k === 'afro' ? 1 : 0
  const up = k === 'afro' ? 0.03 : 0.012
  const back = k === 'afro' ? 0.02 : 0.006
  r.ellipsoid(v[h] + head[6] * up - head[0] * back, v[h + 1] + head[7] * up - head[1] * back, v[h + 2] + head[8] * up - head[2] * back, head, HEAD_F + puff * 0.8, HEAD_R + puff, HEAD_U + puff * 0.7, M.hair, 21, cap)
  if (k === 'quiff') on(r, 0.15, 0, 1.02, 0.85, 0, 0.92, 0.036, 0.03, M.hair, 21)
  else if (k === 'tail') on(r, -0.95, 0, 0.4, -1.5, 0, -0.75, 0.034, 0.018, M.hair, 22)
  else if (k === 'bun') on(r, -0.75, 0, 0.95, -0.85, 0, 1.0, 0.045, 0.045, M.hair, 22)
  else if (k === 'long') {
    on(r, -0.62, 0, 0.1, -0.85, 0, -1.25, 0.075, 0.055, M.hair, 22)
    for (const s of [-0.8, 0.8]) on(r, -0.35, s, 0.15, -0.55, s, -1.05, 0.042, 0.032, M.hair, 22)
  }
}

/** A man's colours are worked out once (kit.ts ``paintFor``) and kept. */
export type { Paint }
