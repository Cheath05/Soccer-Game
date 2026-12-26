// Messages of the live match WebSocket (protocol v3, see backend/src/footsim/api/live.py).

import type { PlayerInfo } from './pitch'

export interface ClockInfo {
  period: number
  display: string
  label: string
  state: 'playing' | 'break' | 'finished'
  added: number | null
  elapsed: number
  rate?: number // football seconds a second of play: more than 1 in short halves (play/)
}

export interface FeedItem {
  n: number // the page's own count of them, to tell one line from another
  t: number
  minute: number
  clock: string
  period: number
  second: number
  type: string
  team: number | null
  text: string
}

// A goal the picture is holding on (LiveSession: the timeline stops for a few seconds).
export interface GoalInfo {
  t: number
  team: number
  scorer: string | null
  assist: string | null
  own_goal: boolean
  penalty: boolean
  clock: string | null
  score: [number, number]
}

// A player on the pitch: ability (ovr) and today's performance (rating) are different things.
export interface PlayerStatus {
  index: number
  team: number
  player_id: number
  name: string
  short_name: string
  number: number
  position: string
  slot: string // the formation slot he fills
  role: string
  active: boolean
  ovr: number
  rating: number
  energy: number
  condition: number
  yellow: number
  red: boolean
  roles?: RoleOption[] // the user's players on the pitch: each role of his position, best first
  goals: number
  assists: number
  shots: number
  on_target: number
  passes: number
  pass_pct: number | null
  tackles: number
  interceptions: number
  fouls: number
  saves: number
  xg: number
  minutes: number
}

export interface BenchStatus {
  player_id: number
  name: string
  short_name: string
  number: number
  position: string
  ovr: number
  condition: number
  age: number
  positions: string[]
  fit?: Record<string, number> // OVR if he replaced the player with this id
}

export interface RoleOption {
  key: string
  name: string
  ovr: number
}

// A substitution not made yet. ``staged``: chosen while paused or at a break, made when play goes on.
// Otherwise it waits for the next stoppage. Either can be called off.
export interface PendingSub {
  out: number
  in: number
  role: string | null
  staged: boolean
  roles?: RoleOption[] // the user's: roles the newcomer could play in the outgoing player's position
}

export interface Status {
  players: PlayerStatus[]
  bench: BenchStatus[][]
  vacant_slots?: { id: string; position: string }[] // the user's formation slots with no player
}

// What a side wears (backend/src/footsim/match/live/kits.py). Colours are #rrggbb.
export interface Kit {
  pattern: string // plain | stripes | hoops | halves | sleeves | sash | band | pinstripes
  shirt: string
  second: string // the pattern's other colour, or the trim on a plain shirt
  shorts: string
  socks: string
  number: string
  keeper: { shirt: string; number: string }
}

export interface Venue {
  name: string | null
  size: number // 0 a park, 1 the biggest ground there is
}

// What players do and when (backend/src/footsim/match/live/actions.py), for drawing them. ``t`` is
// the match time it happens, ``p`` the player's index (-1: nobody), (x, y) the place.
interface Did {
  t: number
  p: number
  x: number
  y: number
}
export type Action = Did &
  (
    // headed: he sent it on with the header just before
    | { k: 'pass'; to: number; kind: string; lofted: boolean; restart: string | null; headed: boolean }
    | { k: 'receive'; won: string | null }
    | { k: 'touch' }
    | { k: 'header'; o: number | null; won: string }
    | { k: 'claim' }
    | { k: 'clear'; headed: boolean }
    | { k: 'duel'; o: number; outcome: 'won' | 'beaten' | 'foul'; slide: boolean; smother?: boolean }
    | { k: 'foul'; o: number; card: 'none' | 'yellow' | 'second_yellow' | 'red'; penalty: boolean }
    | {
        k: 'shot'
        header: boolean
        penalty: boolean
        free_kick: boolean
        outcome: 'goal' | 'saved' | 'off' | 'blocked'
        aim: [number, number] // where it crosses the goal line's plane: y and height
        xg: number
        shootout?: boolean
      }
    // what a penalty in a shootout came to, and who has won it (-1: nobody yet)
    | { k: 'pen'; scored: boolean; winner: number }
    | { k: 'save'; how: 'catch' | 'tip' | 'parry'; z: number }
    // a shot or a cross: cleared, corner, throw, loose; or a pass that came off him: pass. The engine may
    // add more, so anything else is an ordinary block
    | { k: 'block'; how: string }
    | { k: 'goal'; team: number; own_goal: boolean; penalty: boolean; assist: number | null }
    | { k: 'offside' }
    // a man somebody's playing: he goes in and there's nobody there, makes a skill move, calls for it
    | { k: 'lunge'; slide: boolean }
    | { k: 'skill' }
    | { k: 'call' }
    | { k: 'restart'; kind: string; variant: string; team: number; shootout?: boolean }
    | { k: 'taken'; kind: string; variant: string }
    | { k: 'injury' }
    | { k: 'sub' }
    | { k: 'period'; period: number }
  )

export interface LiveState {
  teams: { name: string; club_id: number }[]
  userTeam: number
  score: [number, number]
  t: number // the match time on screen: everything else here is as it stands then
  holding: GoalInfo | null // the picture is holding on this goal
  clock: ClockInfo
  paused: boolean
  speed: number
  speeds: number[]
  mode: string
  gentle: boolean // it doesn't speed through quiet play
  finished: boolean
  atBreak: boolean
  restart: { kind: string; variant: string; team: number } | null
  pendingSubs: PendingSub[][]
  subsLeft: [number, number]
  lineup: PlayerInfo[]
  kits: [Kit, Kit]
  venue: Venue
  formation: string[]
  formations: { key: string; name: string; slots?: { id: string; position: string; x: number; y: number }[] }[]
  instructions: Record<string, string>[]
  instructionOptions: { key: string; label: string; options: string[] }[]
  styles: { key: string; name: string; instructions: Record<string, string> }[] // instructions that go together
  autoSubs: boolean[]
  aiManager: boolean[] // the AI manager adjusts that side's tactics during the match
  stats: Record<string, number[]>
  feed: FeedItem[] // newest first
  status: Status
  pens: [number, number] | null // a shoot-out's score, once it's over
  shootout: ShootoutInfo | null // ...and how it stands meanwhile
  own: OwnInfo | null // somebody plays this one as one of his men
  nextPeriod: number | null // at a break: the period to come (clock.ts SHOOTOUT)
}

/** The man somebody plays himself (backend/src/footsim/match/live/play.py), and how it is for him. */
export interface OwnInfo {
  player: number // his index
  stage: 'seek' | 'run_up' | 'on' | 'after' // 'on': he's the player's to play
  moment: number // which one it is
  plays: 'full' | 'moments'
  starts_in: number // real seconds until he's handed over
  has_it: boolean
  ours: boolean // his side has the ball
  off: boolean
  called: 'pass' | 'through' | 'lob' | 'shoot' | null // what he's calling for
  rating: number // his own, by each thing he does
  said: [n: number, what: string, points: number] | null // the last of them
  fills: number // seconds of holding a button that fill the bar
  free: boolean // he goes where the stick says, and the picture moves him (legs.ts)
  legs: LegsInfo | null
  goto: { x: number; y: number; fast: boolean; held: boolean } | null // where he's helped to
  aim: AimInfo | null
}

/** What his legs are good for (backend own_man.yaml `legs`): metres and match seconds. */
export interface LegsInfo {
  top: number
  jogs: number // shares of that
  jockeys: number
  helps: number // degrees
  grip: number
  brakes: number
  launch: number
  fast: number
  fades: number
  ball: number
  carries: number
}

/** Where the ball would go, if he let go of the button now. */
export interface AimInfo {
  kind: 'pass' | 'through' | 'cross' | 'shot'
  to: number // whom it's for: -1 for a shot
  at: [number, number]
  high: boolean
  z: number // how high a shot is to cross the line
}

/** A penalty shootout so far, as far as it has been seen. */
export interface ShootoutInfo {
  score: [number, number]
  first: number // the side that goes first
  kicks: [team: number, scored: boolean, taker: string][]
  next: string | null // who's taking the next one, or is walking up
  winner: number // -1: nobody yet
}

// The engine's debug snapshot (sent only while the viewer asks for it; see
// MatchEngine.debug_snapshot). Positions are pitch metres; players by engine index.
export interface DebugTeam {
  phase?: string
  attacking?: boolean
  width?: number
  back?: number // x of the back line
  mid?: number | null // x of the midfield line, out of possession
  front?: number // x of the front line
  pressers?: number[]
  offside?: number | null // x of the offside line this team attacks against
}

export interface DebugOption {
  kind: string
  utility: number
  target: [number, number] | null
  estimate: number | null // the passer's estimated chance of success
  chosen: boolean
}

export interface DebugSnapshot {
  t: number
  tick: number
  clock: string
  state: string
  owner: number
  restart: { kind: string; variant: string; team: number; taker: number | null; wait: number } | null
  teams: DebugTeam[]
  targets: number[] // x0, y0, x1, y1, ...
  urgent: number[]
  running: number[]
  stamina: number[]
  decision: { t: number; player: number; options: DebugOption[] } | null
  instructions: Record<string, string>[]
}

/** The role key of a player on the pitch (status gives its name). */
export function currentRoleKey(p: PlayerStatus): string | undefined {
  return p.roles?.find((r) => r.name === p.role)?.key
}
