import { describe, expect, it } from 'vitest'
import { LiveCopy, type Message } from './copy'

const clock = (elapsed: number) => ({ period: 1, display: '', label: '', state: 'playing', added: null, elapsed })
const row = (t: number) => [t, 50, 34, 0, -1, ...Array.from({ length: 44 }, () => 20)]
const rows = (from: number, to: number) => Array.from({ length: Math.round((to - from) * 10) + 1 }, (_, i) => row(from + i / 10))
const line = (t: number, text: string) => ({ t, minute: 1, clock: "1'", period: 1, second: t, type: 'shot', team: 0, text })

/** A message from the server with the match at ``t``, sent at ``at`` by its clock (seconds). */
const message = (type: string, t: number, at: number, more: Message = {}): Message => ({
  type, t, server_time: at, score: [0, 0], holding: null, hold_at: null, clock: clock(t), paused: false, speed: 1, mode: 'full', finished: false,
  at_break: false, restart: null, pending_subs: [[], []], subs_left: [5, 5], pace: [[t, 10]], frames: [], ...more,
})
const opening = (t: number, at: number, more: Message = {}) =>
  message('init', t, at, { teams: [{ name: 'A' }, { name: 'B' }], lineup: [{ index: 0, stamina: 1 }], stats: { shots: [0, 0] }, feed: [], frames: rows(t, t + 4), actions: [], paused: true, ...more })

/** The page's copy, the match having opened at ``t`` (our clock is 500 seconds ahead of the server's). */
function opened(t = 0, more: Message = {}): LiveCopy {
  const copy = new LiveCopy()
  copy.take(opening(t, 100, more), 600_000)
  return copy
}

describe("the page's copy of the match", () => {
  it('has the page drawn again only for something it shows', () => {
    const copy = opened()
    expect(copy.take(message('frames', 0.5, 100.05), 600_050)).toBe(true) // it has been started
    expect(copy.take(message('frames', 1, 100.1), 600_100)).toBe(false)
    expect(copy.state!.t).toBe(1) // kept, all the same: the clock reads it
    expect(copy.take(message('frames', 1.5, 100.15, { stats: { shots: [1, 0] } }), 600_150)).toBe(true)
    expect(copy.take(message('frames', 2, 100.2), 600_200)).toBe(false)
    expect(copy.take(message('frames', 2.5, 100.25, { score: [1, 0], holding: { t: 2.5, team: 0 } }), 600_250)).toBe(true)
    expect(copy.take(message('frames', 2.5, 100.3, { score: [1, 0], holding: { t: 2.5, team: 0 } }), 600_300)).toBe(false)
    expect(copy.state!.stats).toEqual({ shots: [1, 0] })
  })

  it('counts the commentary, newest first, so that a line keeps its place on the page', () => {
    const copy = opened(0, { feed: [line(1, 'one'), line(2, 'two')] })
    copy.take(message('frames', 5, 100.5, { feed: [line(3, 'three'), line(3, 'four')] }), 600_500)
    expect(copy.state!.feed.map((f) => [f.n, f.text])).toEqual([[3, 'four'], [2, 'three'], [1, 'two'], [0, 'one']])
  })

  it('takes the moment on screen by the quickest message there has been, not the one that dawdled', () => {
    const copy = opened()
    copy.take(message('frames', 1, 100.1), 600_110) // ten thousandths of a second on the way
    copy.take(message('frames', 1.5, 100.15), 600_290) // and this one a good deal longer
    expect(copy.sync!.wall).toBeCloseTo(600_150, 3)
  })

  it('starts again somewhere else for a highlight', () => {
    const copy = opened()
    const { cut } = copy.tape
    copy.take(message('frames', 300, 100.5, { highlight: true, frames: rows(300, 304), actions: [] }), 600_500)
    expect([copy.tape.cut, copy.tape.start, copy.tape.frames[0].t, copy.playhead]).toEqual([cut + 1, 300, 300, 300])
  })

  it('keeps what is only coming behind what has happened, and changes it for the next', () => {
    const copy = opened()
    const pass = (t: number) => ({ t, k: 'pass', p: 7, x: 50, y: 34, to: 9, kind: 'pass', lofted: false, restart: null, headed: false })
    copy.take(message('frames', 1, 100.1, { frames: rows(4.1, 4.2), actions: [], coming: { frames: rows(4.3, 5.5), actions: [pass(5)] } }), 600_100)
    const { tape } = copy
    expect([tape.frames.at(-1)!.t, tape.actions.length, tape.sure]).toEqual([5.5, 1, 0])
    copy.take(message('frames', 1.1, 100.15, { frames: rows(4.3, 4.3), actions: [], coming: { frames: rows(4.4, 5.6), actions: [] } }), 600_150)
    expect(tape.actions).toEqual([])
    expect(tape.frames.at(-1)!.t).toBeCloseTo(5.6)
    expect(tape.frames.map((f) => f.t)).toEqual([...tape.frames.map((f) => f.t)].sort((a, b) => a - b))
    expect(new Set(tape.frames.map((f) => f.t)).size).toBe(tape.frames.length)
  })

  it('runs on to the whistle at the end of a match that was watched', () => {
    const copy = opened(5396)
    copy.take(message('frames', 5399.6, 100.1, { frames: rows(5400.1, 5400.4), paused: true }), 600_100)
    copy.playhead = 5399.5
    expect(copy.take({ type: 'end', score: [2, 1], stats: {}, clock: clock(2700), status: { players: [], bench: [] }, feed: [line(5400, 'Full time')], pens: null }, 600_150)).toBe(true)
    expect(copy.sync!.shown).toBe(5399.6)
    expect(copy.state).toMatchObject({ finished: true, score: [2, 1], holding: null })
    expect(copy.state!.feed[0].text).toBe('Full time')
  })

  it('stays where it was for an instant result, off the goal it was on, with the shoot-out it never showed', () => {
    const copy = opened(100)
    copy.take(message('frames', 130, 100.1, { frames: rows(104.1, 180), holding: { t: 130, team: 0 }, hold_at: 130, score: [1, 0] }), 600_100)
    copy.playhead = 130
    copy.take({ type: 'end', score: [1, 1], stats: {}, clock: clock(900), status: { players: [], bench: [] }, feed: [], pens: [4, 3] }, 600_150)
    expect(copy.sync).toMatchObject({ shown: 130, moving: false, holdAt: null })
    expect(copy.state).toMatchObject({ holding: null, pens: [4, 3], score: [1, 1] })
  })

  it('waits where the picture is when the line drops, and goes back to the match when it returns', () => {
    const copy = opened()
    copy.take(message('frames', 3, 100.3), 600_300)
    copy.playhead = 3.4
    copy.stop()
    expect(copy.sync).toMatchObject({ shown: 3.4, moving: false })
    // the server was restarted: its clock starts again too
    copy.take(opening(3.6, 2), 700_000)
    expect(copy.sync!.wall).toBeCloseTo(700_000, 3)
    expect([copy.tape.start, copy.playhead, copy.state!.paused]).toEqual([3.6, 3.6, true])
  })

  it('makes nothing of a message before the match has opened', () => {
    const copy = new LiveCopy()
    expect(copy.take(message('frames', 1, 1), 1000)).toBe(false)
    expect(copy.take({ type: 'end' }, 1000)).toBe(false)
    expect(copy.state).toBeNull()
  })
})
