import { describe, expect, it } from 'vitest'
import { Pace, type Point } from './pace'

// The server's test has the same numbers (backend/tests/unit/test_live_pace.py): if one changes, so must
// the other, or the picture and the server would drift apart.
const LINES: Point[] = [[0, 2.5], [10, 2.5], [18, 18], [60, 18], [64, 28], [80, 28], [94, 1.5], [100, 1.5]]
/** From a match time, so many real seconds, to a match time. */
const STEPS = [[0, 1, 2.5], [0, 4.5, 12.109225], [12, 0.5, 17.378523], [30, 2, 68.384807], [70, 1, 90.411438], [80, 2, 94.680697], [99, 2, 102]]

describe('the pace of the match', () => {
  const pace = new Pace(LINES)

  it('adds up as the server adds it up, there and back', () => {
    for (const [from, seconds, to] of STEPS) {
      expect(pace.after(from, seconds)).toBeCloseTo(to, 5)
      expect(pace.seconds(from, to)).toBeCloseTo(seconds, 5)
      expect(pace.seconds(to, from)).toBeCloseTo(-seconds, 5)
    }
  })

  it('comes to the same in one step or in many', () => {
    let t = 3
    for (let n = 0; n < 600; n++) t = pace.after(t, 1 / 60)
    expect(t).toBeCloseTo(pace.after(3, 10), 6)
  })

  it('stays as it is before the first point and after the last', () => {
    expect([pace.at(-5), pace.at(200)]).toEqual([2.5, 1.5])
    expect(new Pace([[7, 3]]).after(5, 2)).toBeCloseTo(11, 9)
  })
})
