// How fast the match goes by on screen: match seconds a real second at normal speed, in straight lines
// between points of match time. The server plans it (slow for attacks, quick between) and sends the
// part still to come with every message. The picture adds up the same lines in the same way
// (backend/src/footsim/match/live/pace.py), so the two agree between messages without being told.

/** [match time, match seconds a real second] */
export type Point = [number, number]

/** Real seconds to cover ``span`` match seconds going evenly from one rate to another. */
function real(low: number, high: number, span: number): number {
  return Math.abs(high - low) < 1e-6 * low ? span / low : (span * Math.log(high / low)) / (high - low)
}

export class Pace {
  private readonly points: readonly Point[]

  constructor(points: readonly Point[]) {
    this.points = points
  }

  /** The first point after ``t`` (one past the last, if there's none). */
  private next(t: number): number {
    let k = 0
    while (k < this.points.length && this.points[k][0] <= t) k++
    return k
  }

  /** The rate at match time ``t``. Before the first point and after the last it stays as it is there. */
  at(t: number): number {
    const p = this.points
    const k = this.next(t)
    if (k === 0) return p[0][1]
    if (k === p.length) return p[k - 1][1]
    const [t0, r0] = p[k - 1]
    const [t1, r1] = p[k]
    return r0 + ((r1 - r0) * (t - t0)) / (t1 - t0)
  }

  /** The match time on screen ``seconds`` real seconds after ``t``. */
  after(t: number, seconds: number): number {
    const p = this.points
    while (seconds > 0) {
      const k = this.next(t)
      const rate = this.at(t)
      if (k === p.length) return t + rate * seconds
      const [end, then] = p[k]
      const left = real(rate, then, end - t)
      if (seconds < left) {
        const slope = (then - rate) / (end - t)
        return Math.abs(slope) < 1e-9 ? t + rate * seconds : t + (rate * Math.expm1(slope * seconds)) / slope
      }
      seconds -= left
      t = end
    }
    return t
  }

  /** Real seconds from match time ``a`` to ``b``: less than none if ``b`` comes first. */
  seconds(a: number, b: number): number {
    if (b < a) return -this.seconds(b, a)
    let sum = 0
    while (a < b) {
      const k = this.next(a)
      const end = k < this.points.length ? Math.min(b, this.points[k][0]) : b
      sum += real(this.at(a), this.at(end), end - a)
      a = end
    }
    return sum
  }
}
