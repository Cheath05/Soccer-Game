import { describe, expect, it } from 'vitest'
import { DEFAULTS, settingsFrom } from './settings'

describe('how this device likes to watch', () => {
  it('is what was stored', () => {
    const mine = { view: 'tactical', show: 'full', names: { broadcast: true, tactical: false }, radar: false, full: true, quick: false, sound: false, volume: 25, vibration: false, guides: false, hints: false }
    expect(settingsFrom(JSON.parse(JSON.stringify(mine)))).toEqual(mine)
  })

  it('is as usual where nothing sensible was stored', () => {
    for (const odd of [null, undefined, 7, 'loud', [], {}, { names: null }]) expect(settingsFrom(odd)).toEqual(DEFAULTS)
    expect(settingsFrom({ view: 'upside down', volume: 'loud', radar: 'yes', names: { broadcast: 1, tactical: false } })).toEqual({ ...DEFAULTS, names: { broadcast: false, tactical: false } })
    expect(settingsFrom({ volume: 400 }).volume).toBe(100)
    expect(settingsFrom({ volume: null }).volume).toBe(DEFAULTS.volume)
  })
})
