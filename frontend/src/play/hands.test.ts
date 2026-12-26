import { describe, expect, it } from 'vitest'

import { BIT, type Button, fromBrowser, type Raw, REST } from './controller'
import { Hands, stick } from './hands'

const raw = (buttons: Button[], more: Partial<Raw> = {}): Raw => ({ ...REST, down: buttons.reduce((all, b) => all | (1 << BIT[b]), 0), ...more })

describe('the sticks', () => {
  it('have some slack in the middle, and get to the end', () => {
    expect(stick(0.1, 0.05)).toEqual([0, 0])
    expect(stick(1, 0)).toEqual([1, 0])
    expect(stick(0.96, 0)).toEqual([1, 0])
    const [x, y] = stick(0.4, -0.4)
    expect(x).toBeCloseTo(-y)
    expect(Math.hypot(x, y)).toBeLessThan(0.566)
  })
})

describe('what the buttons say', () => {
  it('says how things stand once, and then only when they change', () => {
    const hands = new Hands()
    expect(hands.feel(REST, 0)).toMatchObject({ x: 0, y: 0, sprint: false, did: [] })
    expect(hands.feel(REST, 100)).toBeNull()
    expect(hands.feel(raw(['r2'], { x: 1 }), 200)).toMatchObject({ x: 1, sprint: true })
    expect(hands.feel(raw(['r2'], { x: 0.98 }), 300)).toBeNull()
    expect(hands.feel(raw(['l2'], { x: 1 }), 400)).toMatchObject({ sprint: false, l2: true })
  })

  it("doesn't send every twitch of the stick, but always the last of it", () => {
    const hands = new Hands()
    hands.feel(REST, 0)
    expect(hands.feel(raw([], { x: 0.5 }), 100)).not.toBeNull()
    expect(hands.feel(raw([], { x: 0.8 }), 110)).toBeNull() // too soon
    expect(hands.feel(raw([], { x: 0.8 }), 135)).toMatchObject({ type: 'pad' })
    expect(hands.feel(REST, 200)).toMatchObject({ x: 0, y: 0 })
  })

  it('winds a shot up for as long as its button is down, with the buttons that go with it', () => {
    const hands = new Hands()
    hands.fills = 1
    hands.feel(REST, 0)
    expect(hands.feel(raw(['circle']), 100)?.did).toEqual([['shoot', 'down', 0, false, false]])
    expect(hands.power(600)).toEqual({ what: 'shoot', share: 0.5 })
    hands.feel(raw(['circle', 'r1']), 400)
    expect(hands.feel(raw([]), 600)?.did).toEqual([['shoot', 'up', 0.5, false, true]])
    expect(hands.power(600)).toBeNull()
    hands.feel(raw(['cross']), 700)
    expect(hands.feel(REST, 5000)?.did).toEqual([['pass', 'up', 1, false, false]])
  })

  it('has a skill move for each flick of the right stick', () => {
    const hands = new Hands()
    hands.feel(REST, 0)
    const flicks = [0.9, 0.9, 0.45, 0.9, 0.1, 0.9].map((rx, i) => hands.feel(raw([], { rx }), 100 * (i + 1))?.did.length ?? 0)
    expect(flicks).toEqual([1, 0, 0, 0, 0, 1])
  })

  it('starts afresh when he is handed over: a button already down is nothing until it is pressed again', () => {
    const hands = new Hands()
    const held = raw(['circle', 'r2'], { x: 1 })
    hands.feel(held, 0)
    hands.again(held)
    expect(hands.feel(held, 10)).toMatchObject({ x: 1, sprint: true, did: [] })
    expect(hands.power(500)).toBeNull()
    expect(hands.feel(raw(['r2'], { x: 1 }), 600)).toBeNull()
    expect(hands.feel(held, 700)?.did).toEqual([['shoot', 'down', 0, false, false]])
  })
})

it("reads a browser's controller, whose triggers go down gradually", () => {
  const button = (value: number) => ({ pressed: value > 0.9, touched: false, value })
  const buttons = Array.from({ length: 17 }, (_, i) => button(i === 7 ? 0.5 : i === 0 ? 1 : 0))
  expect(fromBrowser({ axes: [0.5, -0.5, 0, 1], buttons })).toEqual({ x: 0.5, y: -0.5, rx: 0, ry: 1, down: 0b10000001 })
})
