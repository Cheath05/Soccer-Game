import { describe, expect, it } from 'vitest'
import { chanceClip, clipText, goalClip, replayPace } from './clips'
import type { Snapshot } from './pitch'
import type { Action, FeedItem, Kit } from './protocol'
import { Tape } from './track'

const frame = (t: number): Snapshot => ({ t, ball: [80, 34, 0], owner: 9, players: new Float32Array(44) })
const shot = (t: number, xg: number, outcome: string) => ({ t, k: 'shot', p: 9, x: 90, y: 34, xg, outcome, header: false, aim: [36, 3] }) as unknown as Action & { k: 'shot' }
const kit = {} as Kit
const sides = { lineup: [{ index: 9, name: 'Morgan' }] as never, kits: [kit, kit] as [Kit, Kit], venue: { name: null, size: 0.3 }, mine: 0 }

/** A minute of frames, ten a second, up to ``to``. */
function tape(to: number, actions: Action[]): Tape {
  const out = new Tape()
  out.restart(Array.from({ length: 600 }, (_, i) => frame(to - 60 + i / 10)), actions)
  return out
}

describe('stretches kept to be seen again', () => {
  it('starts a goal some way before the shot, and stops as it goes in', () => {
    const goal = { t: 100.8, k: 'goal', p: 9, x: 105, y: 35, team: 0 } as unknown as Action
    const clip = goalClip(tape(104, [shot(100, 0.4, 'goal'), goal]), 100.8, null, sides)!
    expect(clip.from).toBeCloseTo(92, 0)
    expect(clip.to).toBe(100.8)
    expect(clip.who).toBe('Morgan')
    expect(clip.frames.at(-1)!.t).toBeGreaterThan(clip.to) // enough to see where it was going
  })

  it('keeps big chances only, and says how they ended', () => {
    const t = tape(105, [])
    expect(chanceClip(t, shot(100, 0.05, 'saved'), sides)).toBeNull()
    expect(chanceClip(t, shot(100, 0.4, 'goal'), sides)).toBeNull()
    expect(chanceClip(t, shot(100, 0.4, 'saved'), sides)!.how).toBe('saved')
    expect(chanceClip(t, shot(100, 0.4, 'off'), sides)!.how).toBe('over')
  })

  it('makes do with a tape that has only just started', () => {
    const t = new Tape()
    t.restart([frame(99), frame(99.5), frame(100), frame(100.5), frame(101)], [])
    const clip = chanceClip(t, shot(100, 0.4, 'saved'), sides)!
    expect([clip.from, clip.to]).toEqual([99, 101])
  })

  it('is in slow motion from just before the shot', () => {
    const pace = replayPace({ shot: 100 })
    expect(pace.at(95)).toBeGreaterThan(1)
    expect(pace.at(99.5)).toBeLessThan(0.6)
  })

  it("is called by the commentary's minute", () => {
    const clip = chanceClip(tape(105, []), shot(100, 0.4, 'saved'), sides)!
    expect(clipText(clip, [{ t: 100.1, clock: "78'" } as FeedItem])).toBe("Morgan's chance, 78' (saved)")
    expect(clipText(clip, [])).toBe("Morgan's chance (saved)")
  })
})
