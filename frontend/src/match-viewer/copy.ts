// The page's copy of a live match, kept up to date from the server's messages (protocol.ts). The
// picture reads the tape and the sync for itself, sixty times a second. The rest of the page is only
// told when something it shows has changed: messages come twenty times a second, and most of them just
// say how far the match has got.

import { Pace, type Point } from './pace'
import { toSnapshot } from './pitch'
import type { Action, DebugSnapshot, FeedItem, LiveState } from './protocol'
import type { Sync } from './timeline'
import { Tape } from './track'

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Message = Record<string, any>

const DEBUG = 400 // of the engine's debug snapshots kept

/** What's in every message. */
function always(msg: Message) {
  return {
    score: msg.score,
    t: msg.t,
    holding: msg.holding ?? null,
    clock: msg.clock,
    paused: msg.paused,
    speed: msg.speed,
    mode: msg.mode,
    gentle: msg.gentle ?? false,
    finished: msg.finished,
    atBreak: msg.at_break,
    restart: msg.restart,
    shootout: msg.shootout ?? null,
    own: msg.own ?? null,
    nextPeriod: msg.next_period ?? null,
    pendingSubs: msg.pending_subs,
    subsLeft: msg.subs_left,
  } satisfies Partial<LiveState>
}

/** What's only in a message when it has changed. */
const SOMETIMES = { lineup: 'lineup', formation: 'formation', stats: 'stats', status: 'status', instructions: 'instructions', auto_subs: 'autoSubs', ai_manager: 'aiManager' } as const

export class LiveCopy {
  readonly tape = new Tape()
  /** The latest there is of everything. */
  state: LiveState | null = null
  sync: Sync | null = null
  /** The match time on screen, as the picture has it. */
  playhead: number | null = null
  debug: DebugSnapshot[] = [] // only while the overlay is on
  // How far the server's clock is behind ours, in seconds: the least seen, so what was on screen is put
  // at the moment the server meant and not when its message happened to arrive.
  private offset = Infinity
  private lines = 0
  private told = '' // what the page last had of what's in every message

  /** Take in a message that arrived at ``now`` (performance.now()). True if the page has something new
   * to show. */
  take(msg: Message, now: number): boolean {
    if (msg.type === 'end') return this.end(msg)
    const init = msg.type === 'init'
    if (!init && (msg.type !== 'frames' || !this.state)) return false
    this.offset = Math.min(init ? Infinity : this.offset, now / 1000 - msg.server_time)
    const before = this.state
    const next: LiveState = init
      ? {
          ...always(msg),
          teams: msg.teams,
          userTeam: msg.user_team,
          speeds: msg.speeds,
          lineup: msg.lineup,
          kits: msg.kits,
          venue: msg.venue,
          formation: msg.formation,
          formations: msg.formations,
          instructions: msg.instructions,
          instructionOptions: msg.instruction_options,
          styles: msg.styles ?? [],
          autoSubs: msg.auto_subs,
          aiManager: msg.ai_manager,
          stats: msg.stats,
          status: msg.status,
          feed: this.numbered(msg.feed),
          pens: null,
        }
      : { ...before!, ...always(msg) }
    this.sync = {
      shown: msg.t,
      wall: (msg.server_time + this.offset) * 1000,
      speed: msg.speed,
      pace: new Pace(msg.pace as Point[]),
      moving: !msg.paused && !msg.holding,
      holdAt: msg.hold_at ?? null,
    }
    let changed = init
    if (!init) {
      for (const [key, name] of Object.entries(SOMETIMES)) {
        if (msg[key] === undefined) continue
        Object.assign(next, { [name]: msg[key] })
        changed = true
      }
      if (msg.lineup_stamina) {
        next.lineup = next.lineup.map((p) => ({ ...p, stamina: msg.lineup_stamina[p.index] }))
        changed = true
      }
      if (msg.feed?.length) {
        next.feed = [...this.numbered(msg.feed), ...before!.feed]
        changed = true
      }
    }
    this.state = next
    this.play(msg, init)
    const { t: _, clock, holding, own, ...rest } = always(msg)
    // (his legs and his aim are the picture's, and change all the time)
    const says = JSON.stringify([rest, own && { ...own, legs: 0, goto: 0, aim: 0, free: 0 }, holding?.t, clock.period, clock.state, clock.added])
    if (says !== this.told) changed = true
    this.told = says
    return changed
  }

  /** The line has gone, or somebody else has the match: it waits where the picture is. */
  stop() {
    if (this.sync) this.sync = { ...this.sync, shown: this.playhead ?? this.sync.shown, moving: false }
  }

  /** What to draw: the play from here, and what the players did in it. */
  private play(msg: Message, init: boolean) {
    const frames = (msg.frames as number[][]).map(toSnapshot)
    const actions = (msg.actions as Action[] | undefined) ?? []
    if (init || msg.highlight) {
      // from the start, or another part of the match
      this.playhead = msg.t
      this.tape.restart(frames, actions, msg.t)
      this.debug = init ? [] : this.debug.filter((d) => d.t >= msg.t)
    } else if (frames.length || actions.length || msg.coming) {
      const { coming } = msg
      this.tape.add(frames, actions, coming && { frames: (coming.frames as number[][]).map(toSnapshot), actions: coming.actions as Action[] })
    }
    if (msg.debug) {
      this.debug.push(msg.debug as DebugSnapshot)
      if (this.debug.length > DEBUG) this.debug.splice(0, this.debug.length - DEBUG)
    }
  }

  private end(msg: Message): boolean {
    if (!this.state) return false
    this.state = {
      ...this.state,
      score: msg.score,
      stats: msg.stats,
      clock: msg.clock,
      status: msg.status,
      feed: [...this.numbered(msg.feed ?? []), ...this.state.feed],
      pens: msg.pens ?? null,
      holding: null,
      finished: true,
      paused: true,
      restart: null,
    }
    // Seen to the end, the picture has a moment left to run to the whistle. After an instant result it
    // hasn't got there: it stays where it was, and nothing more happens in it.
    const { sync, playhead, tape } = this
    const last = tape.frames.at(-1)
    if (sync && playhead !== null && last && sync.pace.seconds(playhead, last.t) > sync.speed) this.sync = { ...sync, shown: playhead, moving: false, holdAt: null }
    return true
  }

  /** Commentary, oldest first as it's sent, turned newest first and counted. */
  private numbered(lines: Omit<FeedItem, 'n'>[]): FeedItem[] {
    return lines.map((line) => ({ ...line, n: this.lines++ })).reverse()
  }
}
