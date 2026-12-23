// The two sides before a ball has been kicked. The server has no frames to send until play starts, so
// everyone is stood where his formation has him for a kick-off, in his own half.

import { PITCH_LENGTH, PITCH_WIDTH, type Snapshot } from './pitch'
import type { LiveState } from './protocol'

export function linedUp(state: LiveState): Snapshot {
  const players = new Float32Array(44).fill(-10)
  for (const p of state.lineup) {
    if (!p.active) continue
    const slots = state.formations.find((f) => f.key === state.formation[p.team])?.slots
    const n = p.index % 11
    const slot = slots?.[n] ?? { x: n ? 0.2 + (n % 4) * 0.13 : 0.04, y: n ? 0.14 + ((n * 7) % 11) * 0.07 : 0.5 }
    // the engine's own shape for a kick-off: drawn in, and nobody over halfway
    let x = n === 0 ? 5.2 : Math.min(PITCH_LENGTH / 2 - 0.8, 12.7 + 52 * slot.x)
    let y = PITCH_WIDTH / 2 + (slot.y - 0.5) * 39
    const forward = slots ? Math.max(...slots.map((s) => s.x)) : 1
    if (slot.x === forward && Math.abs(slot.y - 0.5) < 0.2) {
      const kicks = state.restart ? state.restart.team === p.team : p.team === 0
      if (kicks) {
        x = PITCH_LENGTH / 2 - 0.4
        y = PITCH_WIDTH / 2
      } else x = Math.min(x, PITCH_LENGTH / 2 - 9.6)
    }
    players[p.index * 2] = p.team === 0 ? x : PITCH_LENGTH - x
    players[p.index * 2 + 1] = p.team === 0 ? y : PITCH_WIDTH - y
  }
  return { t: state.t, ball: [PITCH_LENGTH / 2, PITCH_WIDTH / 2, 0], owner: -1, players }
}
