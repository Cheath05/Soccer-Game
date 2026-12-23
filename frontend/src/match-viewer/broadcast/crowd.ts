// The people in the stands. A stretch of a row, twelve metres long with a gangway at its end, is
// painted once in several versions: sitting, shifting about, on their feet with their arms up, and
// with scarves out. The stands are built from those stretches, so a full ground costs very little to
// draw and still moves.

import { chance } from '../rig/look'
import { mix } from '../rig/kit'

export const STRETCH = 12 // metres
const PPM = 26 // the strip's pixels a metre
export const ROW_HIGH = 1.5 // metres of picture a stretch needs, arms and all
const W = STRETCH * PPM
const H = Math.ceil(ROW_HIGH * PPM)
export const VERSIONS = 5 // different people
/** What they're up to: two of sitting, two of jumping with their arms up, two with scarves. */
export const SIT = 0
export const JUMP = 2
export const SCARF = 4
const MOODS = 6
const SEAT = 0.6 // metres from one to the next
const AISLE = 1.1

const COATS = ['#23262d', '#2f343d', '#3b4252', '#4a3b35', '#5a5f66', '#1d2a3f', '#6b5b4a', '#7d828a', '#33413a', '#8b2f2f', '#c9ccd1', '#2b2b2b']
const SKIN = ['#f0c6a4', '#e2b08a', '#c9956b', '#a06d47', '#6f4a30']
const HAIR = ['#1c1512', '#3a271a', '#6b4a2b', '#a57f49', '#8d8b87', '#c4c2be', '#5b2d18']

export class Crowd {
  readonly canvas = document.createElement('canvas')

  /** Supporters in ``main`` and ``other``; ``full`` (0-1): how many of the seats are taken;
   * ``keen`` (0-1): how many wear their colours. */
  constructor(main: string, other: string, full: number, keen: number, seed: number, night: boolean) {
    this.canvas.width = W
    this.canvas.height = H * VERSIONS * MOODS
    const ctx = this.canvas.getContext('2d')!
    const dim = (c: string) => (night ? mix(c, '#0c1424', 0.3) : c)
    const seats = Math.floor((STRETCH - AISLE) / SEAT)
    for (let v = 0; v < VERSIONS; v++) {
      for (let mood = 0; mood < MOODS; mood++) {
        const foot = (v * MOODS + mood + 1) * H
        for (let i = 0; i < seats; i++) {
          const id = seed + v * 977 + i * 31
          if (chance(id, 1) > full) continue
          const fan = chance(id, 2) < keen
          const coat = dim(fan ? (chance(id, 3) < 0.72 ? main : other) : COATS[Math.floor(chance(id, 4) * COATS.length)])
          const skin = dim(SKIN[Math.floor(Math.pow(chance(id, 5), 1.6) * SKIN.length)])
          const hat = chance(id, 6) < 0.2
          const hair = dim(hat ? (chance(id, 7) < 0.5 ? main : COATS[Math.floor(chance(id, 8) * COATS.length)]) : HAIR[Math.floor(chance(id, 9) * HAIR.length)])
          const up = mood >= JUMP
          const other2 = (mood & 1) === 1
          const lean = (chance(id, other2 ? 11 : 10) - 0.5) * 0.09
          const x = (AISLE / 2 + SEAT * (i + 0.5) + (chance(id, 12) - 0.5) * 0.1 + lean) * PPM
          const lift = up ? (other2 ? 0.16 : 0.02) + 0.12 * chance(id, 13) : (chance(id, other2 ? 15 : 14) - 0.5) * 0.04
          const y = foot - lift * PPM
          const big = (0.9 + 0.2 * chance(id, 16)) * PPM
          // arms first, behind the head
          const arms = up && (mood >= SCARF ? true : chance(id, 17) < 0.82)
          if (arms) {
            ctx.strokeStyle = coat
            ctx.lineWidth = 0.12 * big
            ctx.lineCap = 'round'
            const wide = mood >= SCARF ? 0.27 : 0.17 + 0.16 * chance(id, other2 ? 19 : 18)
            const high = mood >= SCARF ? 1.12 : 1.02 + 0.2 * chance(id, other2 ? 21 : 20)
            ctx.beginPath()
            ctx.moveTo(x - 0.2 * big, y - 0.56 * big)
            ctx.lineTo(x - wide * big, y - high * big)
            ctx.moveTo(x + 0.2 * big, y - 0.56 * big)
            ctx.lineTo(x + wide * big, y - high * big)
            ctx.stroke()
            if (mood >= SCARF && chance(id, 22) < 0.7) {
              // a scarf stretched between the hands, in halves
              const sy = y - (high + 0.02) * big
              for (let q = 0; q < 4; q++) {
                ctx.fillStyle = dim(q & 1 ? other : main)
                ctx.fillRect(x - 0.3 * big + q * 0.15 * big, sy - 0.07 * big, 0.155 * big, 0.14 * big)
              }
            }
          }
          // shoulders and chest
          ctx.fillStyle = coat
          ctx.beginPath()
          ctx.roundRect(x - 0.27 * big, y - 0.64 * big, 0.54 * big, 0.7 * big, 0.13 * big)
          ctx.fill()
          ctx.fillStyle = 'rgba(0,0,0,0.2)'
          ctx.fillRect(x + 0.1 * big, y - 0.56 * big, 0.17 * big, 0.6 * big)
          if (fan && mood < JUMP && chance(id, 23) < 0.4) {
            // a scarf round his neck
            ctx.fillStyle = dim(coat === dim(main) ? other : main)
            ctx.fillRect(x - 0.14 * big, y - 0.65 * big, 0.28 * big, 0.1 * big)
          }
          // the head
          const hy = y - 0.79 * big
          ctx.fillStyle = skin
          ctx.beginPath()
          ctx.ellipse(x, hy, 0.115 * big, 0.14 * big, 0, 0, Math.PI * 2)
          ctx.fill()
          ctx.fillStyle = hair
          ctx.beginPath()
          ctx.ellipse(x, hy - 0.035 * big, 0.125 * big, 0.12 * big, 0, Math.PI * 1.02, Math.PI * 1.98)
          ctx.fill()
        }
      }
    }
  }

  /** Draw part of a stretch: version ``v`` in ``mood``, from ``a`` to ``b`` metres along it, into the
   * box (``x``, ``y``, ``w``, ``h``). */
  draw(ctx: CanvasRenderingContext2D, v: number, mood: number, a: number, b: number, x: number, y: number, w: number, h: number) {
    ctx.drawImage(this.canvas, a * PPM, (v * MOODS + mood) * H, (b - a) * PPM, H, x, y, w, h)
  }
}
