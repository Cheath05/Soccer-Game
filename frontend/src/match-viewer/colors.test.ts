import { describe, expect, it } from 'vitest'
import { apart, onGrass, onPanel, sideColors } from './colors'
import type { Kit } from './protocol'

const kit = (shirt: string, second: string): Kit => ({ pattern: 'plain', shirt, second, shorts: shirt, socks: shirt, number: second, keeper: { shirt: '#f9dd2e', number: '#16171b' } })
const RED = '#d11f2f'
const WHITE = '#f4f4f0'
const NAVY = '#142452'
const BLACK = '#16171b'
const GREEN = '#138a4a'

describe("the two sides' colours", () => {
  it('are their shirts, when those can be told apart', () => {
    expect(sideColors([kit(RED, WHITE), kit(WHITE, NAVY)], onPanel)).toEqual([RED, WHITE])
    expect(sideColors([kit(NAVY, WHITE), kit(RED, BLACK)], onGrass)).toEqual([NAVY, RED])
  })

  it('are never the same, nor lost on what is behind them', () => {
    const shirts = [RED, WHITE, NAVY, BLACK, GREEN, '#0e5a34', '#f9dd2e', '#7a1a33']
    for (const lost of [onPanel, onGrass]) {
      for (const a of shirts) {
        for (const b of shirts) {
          for (const [trimA, trimB] of [[WHITE, WHITE], [BLACK, NAVY]]) {
            const [home, away] = sideColors([kit(a, trimA), kit(b, trimB)], lost)
            expect(apart(home, away)).toBeGreaterThanOrEqual(0.2)
            expect([lost(home), lost(away)]).toEqual([false, false])
          }
        }
      }
    }
  })

  it('can be told apart by someone who cannot see red from green', () => {
    // much the same to him, and nothing like each other to anyone else
    expect(apart('#b03a2e', '#5a6b1e')).toBeLessThan(0.12)
    const [home, away] = sideColors([kit('#b03a2e', WHITE), kit('#5a6b1e', WHITE)], onGrass)
    expect(apart(home, away)).toBeGreaterThanOrEqual(0.2)
  })
})
