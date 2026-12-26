import { describe, expect, it } from 'vitest'
import { clockText, periodName } from './clock'

const at = (period: number, elapsed: number, more: object = {}) => ({ t: 100, clock: { period, elapsed }, atBreak: false, finished: false, pens: null, ...more })

describe('the clock on the scoreboard', () => {
  it('has the time of the moment on screen, which is a little off the last message', () => {
    expect(clockText(at(1, 60), 100)).toBe('01:00')
    expect(clockText(at(2, 60), 103.5)).toBe('46:03')
    expect(clockText(at(1, 2797), 99)).toBe('45:00 +01:36')
    expect(clockText(at(1, 60), null)).toBe('01:00')
    expect(clockText({ ...at(1, 60), clock: { period: 1, elapsed: 60, rate: 15 } }, 102)).toBe('01:30') // in short halves
  })

  it('says which break it is, and how a match ended', () => {
    const texts = [at(1, 2790, { atBreak: true }), at(2, 2790, { atBreak: true }), at(3, 930, { atBreak: true })].map((s) => [clockText(s, 0), periodName(s)])
    expect(texts).toEqual([['HT', 'Half-time'], ['90:00', 'Before extra time'], ['105:00', 'Extra-time break']])
    const ends = [at(2, 2790, { finished: true }), at(4, 930, { finished: true }), at(4, 930, { finished: true, pens: [4, 3] })].map((s) => [clockText(s, 0), periodName(s)])
    expect(ends).toEqual([['FT', 'Full time'], ['AET', 'After extra time'], ['Pens', 'After penalties']])
  })

  it('knows a shootout, which has no clock, and the break before one', () => {
    const texts = [at(2, 2790, { atBreak: true, nextPeriod: 5 }), at(4, 930, { atBreak: true, nextPeriod: 5 }), at(5, 40), at(5, 300, { finished: true })].map((s) => [clockText(s, 120), periodName(s)])
    expect(texts).toEqual([['FT', 'Before penalties'], ['AET', 'Before penalties'], ['Pens', 'Penalty shootout'], ['Pens', 'After penalties']])
  })
})
