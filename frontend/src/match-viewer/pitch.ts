// The pitch's size and the shape of the engine's frames. The viewer contains no football logic: it
// draws the positions the engine produced (backend/src/footsim/match/engine).

export const PITCH_LENGTH = 105 // metres
export const PITCH_WIDTH = 68
/** How far behind the goal line and the touchline the advertising boards stand (metres). */
export const BOARDS_X = 6.6
export const BOARDS_Y = 4.6

export interface PlayerInfo {
  index: number
  team: number
  name: string
  number: number
  position: string
  player_id: number
  active: boolean
  stamina: number
  /** The foot he kicks with, if the server says. */
  foot?: 'left' | 'right'
}

export interface Snapshot {
  t: number
  ball: [number, number, number]
  owner: number
  players: Float32Array // x0, y0, x1, y1, ...
}

export function toSnapshot(frame: number[]): Snapshot {
  return {
    t: frame[0],
    ball: [frame[1], frame[2], frame[3]],
    owner: frame[4],
    players: Float32Array.from(frame.slice(5)),
  }
}
