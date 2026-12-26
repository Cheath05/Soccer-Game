import { describe, expect, it } from 'vitest'
import { cueOf, feelOf, missOf } from './cues'
import type { Action } from './protocol'

type Shot = Action & { k: 'shot' }

const shot = (p: number, xg: number, more: Partial<Shot> = {}): Shot =>
  ({ t: 10, k: 'shot', p, x: 90, y: 34, outcome: 'saved', xg, header: false, aim: [36, 1], ...more }) as Shot
const save = (p: number, how = 'parry'): Action => ({ t: 11, k: 'save', p, x: 104, y: 35, how }) as unknown as Action
const goal = (team: number): Action => ({ t: 11, k: 'goal', p: team * 11 + 9, team, x: 105, y: 35, own_goal: false }) as unknown as Action
const foul = (p: number, more: object): Action => ({ t: 5, k: 'foul', p, x: 80, y: 30, card: 'none', penalty: false, ...more }) as unknown as Action
const sounds = (a: Action, s: Shot | null = null, mine = 0) => cueOf(a, s, mine)!.sounds.map((n) => n.sound)

describe('what a moment sounds like and says', () => {
  it('cheers a home goal and groans at a visiting one', () => {
    expect(sounds(goal(0))).toContain('cheer')
    expect(sounds(goal(0))).not.toContain('groan')
    expect(sounds(goal(1))).toContain('groan')
    expect(cueOf(goal(1), null, 0)!.pop).toMatchObject({ text: 'GOAL!', team: 1 })
  })

  it("taps the phone the way the player's own side would feel it", () => {
    expect(cueOf(goal(0), null, 0)!.haptic).toBe('success')
    expect(cueOf(goal(0), null, 1)!.haptic).toBe('warning')
  })

  it("gives whoever plays a man his own touches and knocks, and nobody else's", () => {
    const duel = (p: number, o: number, outcome: string) => ({ t: 5, k: 'duel', p, o, outcome, slide: false, x: 50, y: 30 }) as Action
    expect([duel(7, 14, 'won'), duel(14, 7, 'won'), duel(14, 7, 'beaten'), duel(6, 14, 'won')].map((a) => feelOf(a, null, 7))).toEqual(['medium', 'medium', 'light', null])
    expect([shot(7, 0.1), shot(9, 0.3)].map((a) => feelOf(a, 'light', 7))).toEqual(['medium', null])
    expect(feelOf(goal(1), 'warning', 7)).toBe('warning')
  })

  it('says more about a save from a good chance than from a poor one', () => {
    expect(cueOf(save(0), shot(20, 0.4), 0)!.pop!.text).toBe('WHAT A SAVE')
    expect(cueOf(save(0), shot(20, 0.05), 0)!.pop!.text).toBe('SAVED')
    expect(cueOf(save(0, 'tip'), shot(20, 0.05), 0)!.pop!.text).toBe('TIPPED OVER')
    expect(cueOf(save(0, 'catch'), shot(20, 0.03), 0)!.pop).toBeNull()
  })

  it('says BLOCKED for a shot or a cross, whatever became of it, and not for a pass that came off somebody', () => {
    const block = (how: string): Action => ({ t: 11, k: 'block', p: 14, x: 88, y: 12, how }) as Action
    for (const how of ['cleared', 'corner', 'throw', 'loose', 'something new']) expect(cueOf(block(how), null, 0)!.pop).toMatchObject({ text: 'BLOCKED', team: 1 })
    expect(cueOf(block('pass'), null, 0)!.pop).toBeNull()
    expect(sounds(block('pass'))).toEqual(['thud'])
  })

  it('shows the right card for the man who fouled, and the penalty for the side that won it', () => {
    expect(cueOf(foul(16, { card: 'yellow' }), null, 0)!.pop).toMatchObject({ card: 'yellow', team: 1, who: 16 })
    expect(cueOf(foul(3, { card: 'red' }), null, 0)!.pop).toMatchObject({ card: 'red', team: 0, who: 3 })
    expect(cueOf(foul(16, { penalty: true }), null, 0)!.pop).toMatchObject({ text: 'PENALTY', team: 0 })
    expect(cueOf(foul(16, {}), null, 0)!.pop).toBeNull()
  })

  it('puts a miss at the goal it was aimed at', () => {
    expect(missOf(shot(9, 0.3, { outcome: 'off', aim: [34, 3.4] })).pop).toMatchObject({ text: 'OVER THE BAR', x: 105 })
    expect(missOf(shot(20, 0.3, { outcome: 'off', x: 14, aim: [41, 1] })).pop).toMatchObject({ text: 'WIDE', x: 0, y: 41 })
    expect(missOf(shot(9, 0.02, { outcome: 'off', aim: [41, 1] })).pop).toBeNull()
  })
})
