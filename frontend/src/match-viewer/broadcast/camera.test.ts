import { describe, expect, it } from 'vitest'
import { PITCH_LENGTH, PITCH_WIDTH } from '../pitch'
import { Camera } from './camera'

const STEP = 1 / 60
// ``lost``: the share of the time the ball may be out of the picture when play goes end to end. A phone
// upright can't hold the two near corners even at its widest, or the men would be specks: it goes to them.
const SIZES = [
  { name: 'a computer', w: 846, h: 558, lost: 0.02 },
  { name: 'a phone upright', w: 390, h: 374, lost: 0.03 },
  { name: 'a phone on its side', w: 852, h: 335, lost: 0.02 },
  { name: 'a tablet, full screen', w: 1194, h: 752, lost: 0.02 },
  { name: 'a tablet upright, full screen', w: 834, h: 1112, lost: 0.03 },
]

/** Where a point on the grass is, as shares of the picture's width and height. */
function seen(cam: Camera, x: number, y: number): [number, number] {
  const k = cam.k(y)
  return [cam.sx(x, k) / cam.w, cam.sy(y, 0, k) / cam.h]
}

/** Follow the ball along ``path`` (real seconds → where it is) at ``rate``, telling ``look`` each picture. */
function follow(cam: Camera, seconds: number, rate: (t: number) => number, path: (t: number) => [number, number], look: (t: number) => void) {
  for (let t = 0; t < seconds; t += STEP) {
    cam.step(STEP, rate(t), ...path(t), ...path(t + 0.3), 0, 0, t === 0, false)
    look(t)
  }
}

describe('the television camera', () => {
  for (const { name, w, h, lost } of SIZES) {
    it(`keeps the ball in the picture, going up and down the pitch at a changing pace, on ${name}`, () => {
      const cam = new Camera()
      cam.resize(w, h)
      let out = 0
      let n = 0
      // end to end and back in ten seconds, the pace going between slow and quick as it does in a match
      const rate = (t: number) => 2 + 11 * (1 + Math.sin(t * 0.7))
      const path = (t: number): [number, number] => [PITCH_LENGTH * (0.5 + 0.47 * Math.sin(t * 0.63)), PITCH_WIDTH * (0.5 + 0.45 * Math.sin(t * 0.55))]
      follow(cam, 60, rate, path, (t) => {
        const [x, y] = seen(cam, ...path(t))
        n++
        if (x < 0 || x > 1 || y < 0 || y > 1) out++
      })
      expect(out / n).toBeLessThan(lost)
    })
  }

  it('comes in close when the match is slow, and has the whole pitch when it is quick', () => {
    const cam = new Camera()
    cam.resize(846, 558)
    const middle = (): [number, number] => [PITCH_LENGTH / 2, PITCH_WIDTH / 2]
    follow(cam, 4, () => 2, middle, () => {})
    expect(cam.w / cam.zoom).toBeLessThan(45)
    follow(cam, 6, () => 25, middle, () => {})
    for (const [x, y] of [[0, 0], [PITCH_LENGTH, 0]]) {
      const [sx, sy] = seen(cam, x, y)
      expect(sx).toBeGreaterThan(0)
      expect(sx).toBeLessThan(1)
      expect(sy).toBeGreaterThan(0)
    }
  })

  it('comes in on play by a goal when a quick stretch ends there, with the ball in the picture on the way', () => {
    for (const { w, h } of SIZES) {
      for (const [bx, by] of [[102, 36], [104, 62], [3, 30], [86, 25]]) {
        const cam = new Camera()
        cam.resize(w, h)
        // the ball gets there in a second, and the pace drops as it does
        const path = (t: number): [number, number] => {
          const u = Math.min(1, Math.max(0, t - 2))
          return [60 + (bx - 60) * u, 34 + (by - 34) * u]
        }
        let out = 0
        follow(cam, 5.5, (t) => (t < 2.5 ? 24 : 2 + 22 * Math.exp((2.5 - t) * 4)), path, (t) => {
          const [x, y] = seen(cam, ...path(t))
          if (x < 0 || x > 1 || y < 0 || y > 1) out += STEP
        })
        expect(cam.w / cam.zoom).toBeLessThan(w < 560 ? 32 : 50)
        expect(out).toBeLessThan(0.3)
      }
    }
  })

  it('never whips about when the pace changes suddenly', () => {
    const cam = new Camera()
    cam.resize(846, 558)
    let was = NaN
    let zoomed = 0
    let panned = 0
    let x = NaN
    follow(cam, 30, (t) => (Math.floor(t / 3) % 2 ? 25 : 2), () => [70, 30], () => {
      if (!Number.isNaN(was)) {
        zoomed = Math.max(zoomed, Math.abs(Math.log(cam.zoom / was)) / STEP)
        panned = Math.max(panned, (Math.abs(cam.x - x) * cam.zoom) / cam.w / STEP)
      }
      was = cam.zoom
      x = cam.x
    })
    expect(zoomed).toBeLessThan(2.2) // no quicker than about double or half in a third of a second
    expect(panned).toBeLessThan(1)
  })

  it('leaves the ball be while it is near the middle of the picture', () => {
    const cam = new Camera()
    cam.resize(846, 558)
    follow(cam, 3, () => 2, () => [60, 34], () => {})
    const at = cam.x
    for (let i = 0; i < 60; i++) cam.step(STEP, 2, 62, 34, 62, 34, 0, 0, false, false)
    expect(Math.abs(cam.x - at)).toBeLessThan(0.6)
  })

  it('keeps the near touchline and the players on it in the picture when it is wide', () => {
    for (const { w, h } of SIZES) {
      const cam = new Camera()
      cam.resize(w, h)
      follow(cam, 5, () => 25, () => [PITCH_LENGTH / 2, 60], () => {})
      expect(seen(cam, PITCH_LENGTH / 2, PITCH_WIDTH)[1]).toBeLessThan(1)
    }
  })

  it('knows which bit of grass is under a tap', () => {
    const cam = new Camera()
    cam.resize(846, 558)
    follow(cam, 1, () => 2, () => [80, 20], () => {})
    const at = new Float64Array(2)
    const k = cam.k(25)
    cam.ground(cam.sx(75, k), cam.sy(25, 0, k), at)
    expect(at[0]).toBeCloseTo(75, 3)
    expect(at[1]).toBeCloseTo(25, 3)
  })
})
