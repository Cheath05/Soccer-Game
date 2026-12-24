// "Watch again": a goal or a chance (clips.ts) once more, in slow motion. A replay is a small match of
// its own, with a tape that ends a moment after the ball does, shown in the same ground. Nothing goes to
// the server; the page pauses the match while it's on.

import { replayPace, type Clip } from './clips'
import type { Match, Show } from './show'
import type { Sync } from './timeline'

const CHEER = 3 // real seconds of a goal's celebrations

/** A replay being shown. */
export class Rerun {
  readonly clip: Clip
  readonly show: Show
  over = false
  /** How far through it is (0-1). */
  done = 0
  private now = 0 // its own clock, in milliseconds: it waits if the page is hidden
  private after = 0 // real seconds since the last of it
  private readonly sync: Sync
  private readonly match: Match

  constructor(clip: Clip, live: Show) {
    this.clip = clip
    this.show = live.again(clip.frames, clip.actions, clip.from)
    this.sync = { shown: clip.from, wall: 0, speed: 1, pace: replayPace(clip), moving: true, holdAt: clip.kind === 'goal' ? clip.t : null }
    this.match = { holding: null, stopped: false, over: false, lineup: clip.lineup, kits: clip.kits, venue: clip.venue, mine: clip.mine }
  }

  /** On by ``dt`` seconds. */
  step(dt: number) {
    const { clip, show } = this
    this.now += dt * 1000
    show.step(this.now, dt, this.sync, this.match)
    const at = show.time.pt ?? clip.from
    if (at >= clip.to - 0.01) this.after += dt
    this.over = this.after > (clip.kind === 'goal' ? CHEER : 0.5)
    this.done = Math.min(1, (at - clip.from) / Math.max(0.1, clip.to - clip.from))
  }
}
