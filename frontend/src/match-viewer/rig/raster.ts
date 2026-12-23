// Adapted from CFB Coach's rig/raster.ts. The painter: capsules and ellipsoids into a small square of
// pixels, lit from up and to the left, with depth, so an arm passes in front of the chest and the far
// leg behind the near one. It paints at twice the picture's size and averages down, so edges are
// smooth, and puts a thin dark line round the whole figure so it stands out from the grass. No canvas
// here: it writes RGBA. The arrays are made once and reused.

import { INKS, TONES, type Paint } from './kit'

// Up and to the left, toward the camera.
const LX = -0.42
const LY = -0.68
const LZ = 0.6

/** How a surface is painted, beyond its material: see ``Skin.at``. */
export interface Skin {
  /** The material at a point of the surface: ``f`` forward, ``r`` right and ``u`` up from the shape's
   * middle, each -1 to 1 of its size. */
  at(f: number, r: number, u: number): number
}

export class Raster {
  readonly w: number
  readonly h: number
  readonly rgba: Uint8ClampedArray<ArrayBuffer>
  /** What was painted last, in pixels: nothing outside it needs drawing. */
  x0 = 0
  y0 = 0
  x1 = 0
  y1 = 0
  private readonly fine: number // samples a pixel, each way
  private readonly sw: number
  private readonly sh: number
  private readonly depth: Float32Array
  private readonly mat: Uint8Array
  private readonly part: Uint8Array
  private readonly light: Float32Array
  private readonly cover: Uint8Array
  private data: ImageData | null = null
  private scale = 1 // samples a metre
  private ox = 0
  private oy = 0
  // the box painted, in samples
  private a0 = 0
  private b0 = 0
  private a1 = 0
  private b1 = 0

  constructor(w: number, h: number, fine = 2) {
    this.w = w
    this.h = h
    this.fine = fine
    this.sw = w * fine
    this.sh = h * fine
    const n = this.sw * this.sh
    this.rgba = new Uint8ClampedArray(w * h * 4)
    this.depth = new Float32Array(n)
    this.mat = new Uint8Array(n)
    this.part = new Uint8Array(n)
    this.light = new Float32Array(n)
    this.cover = new Uint8Array(w * h)
  }

  /** The picture painted, for a canvas. */
  image(): ImageData {
    this.data ??= new ImageData(this.rgba, this.w, this.h)
    return this.data
  }

  /** Start a new picture: ``ppm`` pixels a metre, with (0, 0, 0) at (``ox``, ``oy``) pixels. */
  begin(ppm: number, ox: number, oy: number) {
    const { sw, a0, a1 } = this
    // clear only what was painted
    for (let y = this.b0; y < this.b1; y++) this.mat.fill(0, y * sw + a0, y * sw + a1)
    this.scale = ppm * this.fine
    this.ox = ox * this.fine
    this.oy = oy * this.fine
    this.a0 = this.sw
    this.b0 = this.sh
    this.a1 = 0
    this.b1 = 0
  }

  private grow(x0: number, y0: number, x1: number, y1: number) {
    if (x0 < this.a0) this.a0 = x0
    if (y0 < this.b0) this.b0 = y0
    if (x1 + 1 > this.a1) this.a1 = x1 + 1
    if (y1 + 1 > this.b1) this.b1 = y1 + 1
  }

  /** A limb from (ax, ay, az) to (bx, by, bz) (metres: right, down, toward us), ``ra`` thick at one
   * end and ``rb`` at the other. Past ``cut`` of its length it's made of ``tip`` instead of ``mat``. */
  capsule(ax: number, ay: number, az: number, bx: number, by: number, bz: number, ra: number, rb: number, mat: number, part: number, tip = 0, cut = 1) {
    const s = this.scale
    ax = ax * s + this.ox
    ay = ay * s + this.oy
    az *= s
    bx = bx * s + this.ox
    by = by * s + this.oy
    bz *= s
    ra = Math.max(0.7, ra * s)
    rb = Math.max(0.7, rb * s)
    const r = ra > rb ? ra : rb
    const x0 = Math.max(0, Math.floor(Math.min(ax, bx) - r))
    const x1 = Math.min(this.sw - 1, Math.ceil(Math.max(ax, bx) + r))
    const y0 = Math.max(0, Math.floor(Math.min(ay, by) - r))
    const y1 = Math.min(this.sh - 1, Math.ceil(Math.max(ay, by) + r))
    if (x1 < x0 || y1 < y0) return
    this.grow(x0, y0, x1, y1)
    const dx = bx - ax
    const dy = by - ay
    const dz = bz - az
    const len2 = dx * dx + dy * dy
    const len = Math.sqrt(len2)
    const full = Math.sqrt(len2 + dz * dz)
    // the surface leans with the limb
    const tilt = full > 1e-3 ? len / full : 0
    const lean = tilt > 0.05 && len > 1e-3
    const kx = lean ? (dx / len) * (dz / full) : 0
    const ky = lean ? (dy / len) * (dz / full) : 0
    const flat = len2 < 1e-6
    const { depth, mat: mats, part: parts, light, sw } = this
    for (let y = y0; y <= y1; y++) {
      const py = y + 0.5 - ay
      let i = y * sw + x0
      for (let x = x0; x <= x1; x++, i++) {
        const px = x + 0.5 - ax
        let t = flat ? (dz > 0 ? 1 : 0) : (px * dx + py * dy) / len2
        const inside = t > 0 && t < 1
        t = t < 0 ? 0 : t > 1 ? 1 : t
        const qx = px - dx * t
        const qy = py - dy * t
        const rad = ra + (rb - ra) * t
        const d2 = qx * qx + qy * qy
        if (d2 > rad * rad) continue
        const up = Math.sqrt(rad * rad - d2)
        const z = az + dz * t + up
        if (mats[i] !== 0 && z <= depth[i]) continue
        let nx = qx / rad
        let ny = qy / rad
        let nz = up / rad
        if (lean && inside) {
          nx -= kx * nz
          ny -= ky * nz
          nz *= tilt
        }
        depth[i] = z
        light[i] = nx * LX + ny * LY + nz * LZ
        mats[i] = tip !== 0 && t >= cut ? tip : mat
        parts[i] = part
      }
    }
  }

  /** An ellipsoid round (cx, cy, cz): ``axes`` are its forward, right and up on the screen (unit, nine
   * numbers), ``rf``, ``rr`` and ``ru`` how far it goes along each. ``skin`` paints its surface. */
  ellipsoid(cx: number, cy: number, cz: number, axes: Float64Array, rf: number, rr: number, ru: number, mat: number, part: number, skin: Skin | null = null) {
    const s = this.scale
    cx = cx * s + this.ox
    cy = cy * s + this.oy
    cz *= s
    rf *= s
    rr *= s
    ru *= s
    const fx = axes[0]
    const fy = axes[1]
    const fz = axes[2]
    const gx = axes[3]
    const gy = axes[4]
    const gz = axes[5]
    const ux = axes[6]
    const uy = axes[7]
    const uz = axes[8]
    // how far it reaches either way on the screen
    const wx = Math.sqrt(fx * fx * rf * rf + gx * gx * rr * rr + ux * ux * ru * ru)
    const wy = Math.sqrt(fy * fy * rf * rf + gy * gy * rr * rr + uy * uy * ru * ru)
    const x0 = Math.max(0, Math.floor(cx - wx))
    const x1 = Math.min(this.sw - 1, Math.ceil(cx + wx))
    const y0 = Math.max(0, Math.floor(cy - wy))
    const y1 = Math.min(this.sh - 1, Math.ceil(cy + wy))
    if (x1 < x0 || y1 < y0) return
    this.grow(x0, y0, x1, y1)
    const d0 = fz / rf
    const d1 = gz / rr
    const d2 = uz / ru
    const A = d0 * d0 + d1 * d1 + d2 * d2
    const { depth, mat: mats, part: parts, light, sw } = this
    for (let y = y0; y <= y1; y++) {
      const py = y + 0.5 - cy
      let i = y * sw + x0
      for (let x = x0; x <= x1; x++, i++) {
        const px = x + 0.5 - cx
        const q0 = (px * fx + py * fy) / rf
        const q1 = (px * gx + py * gy) / rr
        const q2 = (px * ux + py * uy) / ru
        const B = q0 * d0 + q1 * d1 + q2 * d2
        const C = q0 * q0 + q1 * q1 + q2 * q2 - 1
        const D = B * B - A * C
        if (D < 0) continue
        const z = (-B + Math.sqrt(D)) / A
        if (mats[i] !== 0 && cz + z <= depth[i]) continue
        // where on it: forward, right and up, each -1 to 1
        const sf = q0 + z * d0
        const sr = q1 + z * d1
        const su = q2 + z * d2
        const m = skin ? skin.at(sf, sr, su) : mat
        if (m === 0) continue
        depth[i] = cz + z
        mats[i] = m
        parts[i] = part
        const nf = sf / rf
        const nr = sr / rr
        const nu = su / ru
        const nx = nf * fx + nr * gx + nu * ux
        const ny = nf * fy + nr * gy + nu * uy
        const nz = nf * fz + nr * gz + nu * uz
        light[i] = (nx * LX + ny * LY + nz * LZ) / (Math.sqrt(nx * nx + ny * ny + nz * nz) || 1)
      }
    }
  }

  /** Finish the picture in ``paint``'s colours: samples averaged to pixels, a darker line where one
   * part passes in front of another, and a dark edge round the figure ``edge`` (0-1) strong. */
  end(paint: Paint, edge = 0.8) {
    const { fine, sw, w, h, depth, mat, part, light, cover, rgba } = this
    // clear the last picture
    for (let y = this.y0; y < this.y1; y++) {
      rgba.fill(0, (y * w + this.x0) * 4, (y * w + this.x1) * 4)
      cover.fill(0, y * w + this.x0, y * w + this.x1)
    }
    if (this.a1 <= this.a0) {
      this.x0 = this.x1 = this.y0 = this.y1 = 0
      return
    }
    const step = 0.03 * this.scale
    const a1 = Math.min(this.a1, sw - 1)
    const b1 = Math.min(this.b1, this.sh - 1)
    for (let y = this.b0; y < b1; y++) {
      let i = y * sw + this.a0
      for (let x = this.a0; x < a1; x++, i++) {
        if (mat[i] === 0) continue
        for (let n = 0; n < 2; n++) {
          const j = n ? i + sw : i + 1
          if (mat[j] === 0 || part[j] === part[i]) continue
          const d = depth[j] - depth[i]
          if (d > step) light[i] -= 0.55
          else if (d < -step) light[j] -= 0.55
        }
      }
    }
    // the pixels the figure covers, with one all round for its edge
    const px0 = Math.max(0, Math.floor(this.a0 / fine) - 1)
    const px1 = Math.min(w, Math.ceil(this.a1 / fine) + 1)
    const py0 = Math.max(0, Math.floor(this.b0 / fine) - 1)
    const py1 = Math.min(h, Math.ceil(this.b1 / fine) + 1)
    this.x0 = px0
    this.x1 = px1
    this.y0 = py0
    this.y1 = py1
    const { r: R, g: G, b: B } = paint
    const all = fine * fine
    for (let y = py0; y < py1; y++) {
      for (let x = px0; x < px1; x++) {
        let r = 0
        let g = 0
        let b = 0
        let n = 0
        for (let v = 0; v < fine; v++) {
          let i = (y * fine + v) * sw + x * fine
          for (let u = 0; u < fine; u++, i++) {
            const m = mat[i]
            if (m === 0) continue
            let k = ((light[i] + 0.55) * (TONES - 1)) / 1.5
            k = k < 0 ? 0 : k > TONES - 1 ? TONES - 1 : k | 0
            const c = m * TONES + k
            r += R[c]
            g += G[c]
            b += B[c]
            n++
          }
        }
        if (n === 0) continue
        const at = y * w + x
        const o = at * 4
        rgba[o] = r / n
        rgba[o + 1] = g / n
        rgba[o + 2] = b / n
        rgba[o + 3] = (255 * n) / all
        cover[at] = (255 * n) / all
      }
    }
    if (edge <= 0) return
    for (let y = py0; y < py1; y++) {
      for (let x = px0; x < px1; x++) {
        const at = y * w + x
        const c = cover[at]
        if (c === 255) continue
        let near = 0
        if (x > 0 && cover[at - 1] > near) near = cover[at - 1]
        if (x < w - 1 && cover[at + 1] > near) near = cover[at + 1]
        if (y > 0 && cover[at - w] > near) near = cover[at - w]
        if (y < h - 1 && cover[at + w] > near) near = cover[at + w]
        let far = 0
        if (x > 0 && y > 0) far = cover[at - w - 1]
        if (x < w - 1 && y > 0 && cover[at - w + 1] > far) far = cover[at - w + 1]
        if (x > 0 && y < h - 1 && cover[at + w - 1] > far) far = cover[at + w - 1]
        if (x < w - 1 && y < h - 1 && cover[at + w + 1] > far) far = cover[at + w + 1]
        far *= 0.6
        const line = (near > far ? near : far) * edge
        if (line <= c) continue
        // the edge behind what the figure covers of the pixel
        const a = c / 255
        const k = (line / 255) * (1 - a)
        const t = a + k
        const o = at * 4
        rgba[o] = (rgba[o] * a + INKS.edge[0] * k) / t
        rgba[o + 1] = (rgba[o + 1] * a + INKS.edge[1] * k) / t
        rgba[o + 2] = (rgba[o + 2] * a + INKS.edge[2] * k) / t
        rgba[o + 3] = t * 255
      }
    }
  }
}
