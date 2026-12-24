// The football clock as shown on the scoreboard (mirrors backend match/engine/clock.py).

import type { LiveState } from './protocol'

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

type Standing = Pick<LiveState, 'finished' | 'atBreak' | 'pens'> & { clock: { period: number } }

/** What the clock says with the picture at ``playhead`` (null: before there is one). */
export function clockText(live: Standing & { t: number; clock: { elapsed: number } }, playhead: number | null): string {
  const { period, elapsed } = live.clock
  if (live.finished) return live.pens ? 'Pens' : period > 2 ? 'AET' : 'FT'
  if (live.atBreak) return period === 1 ? 'HT' : formatClock(period, (PERIOD_SECONDS[period] ?? 2700) - 1e-6).replace(/\d+:59$/, (last) => last)
  return formatClock(period, Math.max(0, elapsed + (playhead === null ? 0 : playhead - live.t)))
}

export function periodName({ clock: { period }, atBreak, finished, pens }: Standing): string {
  if (finished) return pens ? 'After penalties' : period > 2 ? 'After extra time' : 'Full time'
  if (atBreak) return period === 1 ? 'Half-time' : period === 2 ? 'Before extra time' : 'Extra-time break'
  return period === 1 ? '1st half' : period === 2 ? '2nd half' : period === 3 ? 'Extra time' : 'Extra time, 2nd half'
}
