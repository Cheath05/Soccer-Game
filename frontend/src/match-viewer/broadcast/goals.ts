// The goals: posts, a bar and a net with real depth, in two parts so that men and the ball can be
// inside. The net gives where the ball hits it and settles again.

import { PITCH_LENGTH, PITCH_WIDTH } from '../pitch'
import type { Camera } from './camera'

const HALF = 7.32 / 2
const HIGH = 2.44
const DEEP = 2.1 // the net's depth on the ground, and under the bar
const SHALLOW = 0.95
const POST = 0.1 // half a post's width (drawn a little stout)
const COLS = 14
const ROWS = 7
const MID = PITCH_WIDTH / 2

class Net {
  y = MID // where the ball hit it, and how high
  z = 1
  push = 0 // how far out it is there (metres), and how fast it's going
  private v = 0

  hit(y: number, z: number, speed: number) {
    this.y = y
    this.z = Math.min(z, 2)
    this.v = Math.min(15, 5 + speed * 0.45)
  }

  step(dt: number) {
    if (this.push === 0 && this.v === 0) return
    for (let left = Math.min(dt, 0.1); left > 0; left -= 0.008) {
      const h = Math.min(0.008, left)
      this.v += (-190 * this.push - 7.5 * this.v) * h
      this.push += this.v * h
    }
    if (Math.abs(this.push) < 0.002 && Math.abs(this.v) < 0.02) this.push = this.v = 0
  }

  /** How far out the net is at (``y``, ``z``). */
  at(y: number, z: number): number {
    if (this.push === 0) return 0
    const d = (y - this.y) * (y - this.y) + (z - this.z) * (z - this.z) * 1.4
    return this.push * Math.exp(-d / 1.7)
  }
}

export class Goals {
  private readonly nets = [new Net(), new Net()]

  /** The ball has hit the net of the goal at ``end`` (0 left, 1 right). */
  hit(end: number, y: number, z: number, speed: number) {
    this.nets[end].hit(y, z, speed)
  }

  step(dt: number) {
    this.nets[0].step(dt)
    this.nets[1].step(dt)
  }

  reset() {
    this.nets[0] = new Net()
    this.nets[1] = new Net()
  }

  /** x of the net's back at height ``z``. */
  private back(end: number, z: number): number {
    const d = DEEP + (SHALLOW - DEEP) * Math.pow(z / HIGH, 1.6)
    return end ? PITCH_LENGTH + d : -d
  }

  private seen(cam: Camera, end: number): boolean {
    const x = end ? PITCH_LENGTH : 0
    const px = cam.sx(x, cam.k(MID))
    return px > -4 * cam.zoom && px < cam.w + 4 * cam.zoom
  }

  /** The net and the frame behind whatever is in the goal: the far side, the back, the roof. */
  behind(ctx: CanvasRenderingContext2D, cam: Camera, end: number) {
    if (!this.seen(cam, end)) return
    const net = this.nets[end]
    const x = end ? PITCH_LENGTH : 0
    const o = end ? 1 : -1
    const far = MID - HALF
    ctx.strokeStyle = 'rgba(240,246,250,0.42)'
    ctx.lineWidth = Math.max(0.5, 0.035 * cam.zoom)
    ctx.beginPath()
    // the back, and the roof over it
    for (let r = 0; r <= ROWS; r++) {
      const z = (HIGH * r) / ROWS
      for (let c = 0; c <= COLS; c++) {
        const y = far + (2 * HALF * c) / COLS
        this.to(ctx, cam, this.back(end, z) + o * net.at(y, z), y, z, c === 0)
      }
    }
    for (let c = 0; c <= COLS; c++) {
      const y = far + (2 * HALF * c) / COLS
      for (let r = 0; r <= ROWS; r++) {
        const z = (HIGH * r) / ROWS
        this.to(ctx, cam, this.back(end, z) + o * net.at(y, z), y, z, r === 0)
      }
      this.to(ctx, cam, x, y, HIGH, false)
    }
    this.side(ctx, cam, end, far)
    ctx.stroke()
    // the far post, the bar, and the frame along the ground
    ctx.fillStyle = 'rgba(214,220,226,0.55)'
    const deep = this.back(end, 0)
    this.beam(ctx, cam, deep, far, 0, deep, MID + HALF, 0, 0.035)
    this.beam(ctx, cam, x, far, 0, deep, far, 0, 0.035)
    ctx.fillStyle = '#e9edf0'
    this.beam(ctx, cam, x, far, 0, x, far, HIGH, POST)
    ctx.fillStyle = '#fbfcfd'
    this.beam(ctx, cam, x, far - POST, HIGH, x, MID + HALF + POST, HIGH, POST)
  }

  /** The near side of the net and the near post, in front of whatever is in the goal. */
  front(ctx: CanvasRenderingContext2D, cam: Camera, end: number) {
    if (!this.seen(cam, end)) return
    const x = end ? PITCH_LENGTH : 0
    const near = MID + HALF
    ctx.strokeStyle = 'rgba(245,250,253,0.5)'
    ctx.lineWidth = Math.max(0.5, 0.035 * cam.zoom)
    ctx.beginPath()
    this.side(ctx, cam, end, near)
    ctx.stroke()
    ctx.fillStyle = '#ffffff'
    this.beam(ctx, cam, x, near, -0.02, x, near, HIGH + POST * 0.8, POST)
  }

  /** One side of the net. */
  private side(ctx: CanvasRenderingContext2D, cam: Camera, end: number, y: number) {
    const x = end ? PITCH_LENGTH : 0
    for (let r = 0; r <= ROWS; r++) {
      const z = (HIGH * r) / ROWS
      this.to(ctx, cam, x, y, z, true)
      this.to(ctx, cam, this.back(end, z), y, z, false)
    }
    for (let c = 1; c <= 4; c++) {
      for (let r = 0; r <= ROWS; r++) {
        const z = (HIGH * r) / ROWS
        this.to(ctx, cam, x + ((this.back(end, z) - x) * c) / 4, y, z, r === 0)
      }
    }
  }

  private to(ctx: CanvasRenderingContext2D, cam: Camera, x: number, y: number, z: number, move: boolean) {
    const k = cam.k(y, z)
    if (move) ctx.moveTo(cam.sx(x, k), cam.sy(y, z, k))
    else ctx.lineTo(cam.sx(x, k), cam.sy(y, z, k))
  }

  /** A pole from one place to another, ``half`` its width. */
  private beam(ctx: CanvasRenderingContext2D, cam: Camera, xa: number, ya: number, za: number, xb: number, yb: number, zb: number, half: number) {
    const ka = cam.k(ya, za)
    const kb = cam.k(yb, zb)
    const ax = cam.sx(xa, ka)
    const ay = cam.sy(ya, za, ka)
    const bx = cam.sx(xb, kb)
    const by = cam.sy(yb, zb, kb)
    const d = Math.hypot(bx - ax, by - ay) || 1
    const nx = (-(by - ay) / d) * half
    const ny = ((bx - ax) / d) * half
    const ta = Math.max(ka, 1 / (2 * half))
    const tb = Math.max(kb, 1 / (2 * half))
    ctx.beginPath()
    ctx.moveTo(ax + nx * ta, ay + ny * ta)
    ctx.lineTo(bx + nx * tb, by + ny * tb)
    ctx.lineTo(bx - nx * tb, by - ny * tb)
    ctx.lineTo(ax - nx * ta, ay - ny * ta)
    ctx.closePath()
    ctx.fill()
  }
}
