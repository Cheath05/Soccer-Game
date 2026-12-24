import { afterEach, describe, expect, it, vi } from 'vitest'
import { sound } from './sound'

/** A setting of the audio's that remembers what it was told to ease to, and when. */
class Param {
  value = 0
  told: [number, number][] = []
  setTargetAtTime(v: number, t: number) {
    this.told.push([t, v])
  }
  setValueAtTime() {}
  linearRampToValueAtTime() {}
  exponentialRampToValueAtTime() {}
}

/** As much of the browser's audio as the sound board needs. */
class Audio {
  static made: Audio | null = null
  currentTime = 0
  sampleRate = 800
  state = 'running'
  destination = {}
  gains: { gain: Param }[] = []
  constructor() {
    Audio.made = this
  }
  private node(more: object = {}) {
    const n = { connect: (to: unknown) => to, start() {}, stop() {}, buffer: null, loop: false, type: '', frequency: new Param(), Q: new Param(), gain: new Param(), threshold: new Param(), ratio: new Param(), ...more }
    return n
  }
  createGain() {
    const n = this.node()
    this.gains.push(n)
    return n
  }
  createOscillator = () => this.node()
  createBiquadFilter = () => this.node()
  createBufferSource = () => this.node()
  createDynamicsCompressor = () => this.node()
  createBuffer = (_: number, length: number) => ({ getChannelData: () => new Float32Array(length) })
  resume = () => Promise.resolve()
  suspend = () => Promise.resolve()
}

describe("the crowd's noise", () => {
  afterEach(() => vi.unstubAllGlobals())

  it('stays up after a goal for as long as they go on about it', () => {
    vi.stubGlobal('AudioContext', Audio)
    sound.configure(true, 60)
    sound.ground(1)
    sound.unlock()
    const audio = Audio.made!
    // the ones told anything over time: the master volume and the crowd
    const crowd = () => audio.gains.map((g) => g.gain).filter((p) => p.told.length > 1)[0]
    const target = () => crowd().told.filter(([t]) => t <= audio.currentTime).sort((a, b) => a[0] - b[0]).at(-1)![1]
    /** On to ``to``, with the crowd as worked up as ``roar`` says. */
    const on = (to: number, roar: (t: number) => number) => {
      for (; audio.currentTime < to; audio.currentTime += 1 / 60) sound.bed(roar(audio.currentTime))
    }
    on(1, () => 0.4)
    const before = target()
    sound.play('cheer', 1)
    on(1.5, (t) => 0.4 + 0.5 * Math.min(1, t - 1))
    expect(target()).toBeGreaterThan(before * 2)
    on(7, (t) => 0.4 + 0.5 * Math.min(1, t - 1)) // the surge is over by now, and they aren't
    expect(target()).toBeGreaterThan(before * 2)
    on(12, () => 0.3)
    expect(target()).toBeLessThan(before)
  })
})
