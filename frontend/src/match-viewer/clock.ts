// The football clock as shown on the scoreboard (mirrors backend match/engine/clock.py).

const PERIOD_START_MINUTE: Record<number, number> = { 1: 0, 2: 45, 3: 90, 4: 105 }
const PERIOD_SECONDS: Record<number, number> = { 1: 2700, 2: 2700, 3: 900, 4: 900 }

function mmss(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds))
  return `${String(Math.floor(whole / 60)).padStart(2, '0')}:${String(whole % 60).padStart(2, '0')}`
}

// "52:17", or "45:00 +01:37" in added time.
export function formatClock(period: number, elapsed: number): string {
  const start = (PERIOD_START_MINUTE[period] ?? 0) * 60
  const regulation = PERIOD_SECONDS[period] ?? 2700
  if (elapsed < regulation) return mmss(start + elapsed)
  return `${mmss(start + regulation)} +${mmss(elapsed - regulation)}`
}

/** What of a live match's state (protocol.ts LiveState) says how far it has got. */
interface Standing {
  t: number
  /** ``rate``: football seconds a second of play, when a match goes by in short halves. */
  clock: { period: number; elapsed: number; rate?: number }
  atBreak: boolean
  finished: boolean
  pens: [number, number] | null
  /** The period to come, at a break. */
  nextPeriod?: number | null
}

/** The period a penalty shootout is. */
export const SHOOTOUT = 5

/** What the scoreboard's clock says with the picture at match time ``playhead`` (null: not there yet). */
export function clockText({ t, clock: { period, elapsed, rate = 1 }, atBreak, finished, pens, nextPeriod }: Standing, playhead: number | null): string {
  if (finished) return pens || period === SHOOTOUT ? 'Pens' : period > 2 ? 'AET' : 'FT'
  if (atBreak && nextPeriod === SHOOTOUT) return period > 2 ? 'AET' : 'FT'
  if (period === SHOOTOUT) return 'Pens'
  if (atBreak) return period === 1 ? 'HT' : mmss((PERIOD_START_MINUTE[period + 1] ?? 0) * 60)
  return formatClock(period, elapsed + (playhead === null ? 0 : (playhead - t) * rate))
}

export function periodName({ clock: { period }, atBreak, finished, pens, nextPeriod }: Standing): string {
  if (finished) return pens || period === SHOOTOUT ? 'After penalties' : period > 2 ? 'After extra time' : 'Full time'
  if (atBreak && nextPeriod === SHOOTOUT) return 'Before penalties'
  if (period === SHOOTOUT) return 'Penalty shootout'
  if (atBreak) return period === 1 ? 'Half-time' : period === 2 ? 'Before extra time' : 'Extra-time break'
  return period === 1 ? '1st half' : period === 2 ? '2nd half' : period === 3 ? 'Extra time' : 'Extra time, 2nd half'
}
