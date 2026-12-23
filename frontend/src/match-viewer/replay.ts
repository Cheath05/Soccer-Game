// "Watch again": a goal or a chance (clips.ts) once more, in slow motion. A replay is a small match of
// its own, with a tape that ends a moment after the ball does, shown in the same ground. Nothing goes to
// the server; the page pauses the match while it's on.

import { paceAt, type Clip } from './clips'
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
  private at: number
  private rate: number
  private after = 0 // real seconds since the last of it
  private readonly sync: Sync
  private readonly match: Match

  constructor(clip: Clip, live: Show) {
    this.clip = clip
    this.show = live.again(clip.frames, clip.actions, clip.from)
    this.at = clip.from
    this.rate = paceAt(clip, clip.from)
    this.sync = { shown: this.at, wall: 0, rate: this.rate, moving: true, holdAt: clip.kind === 'goal' ? clip.t : null }
    this.match = {
      holding: null,
      playRate: this.rate,
      highlights: false,
      going: true,
      stopped: false,
      lineup: clip.lineup,
      kits: clip.kits,
      venue: clip.venue,
      mine: clip.mine,
    }
  }

  step(now: number, dt: number) {
    const { clip, sync, match } = this
    this.rate += (paceAt(clip, this.at) - this.rate) * Math.min(1, dt * 5)
    this.at = Math.min(clip.to, this.at + dt * this.rate)
    if (this.at >= clip.to) this.after += dt
    sync.shown = this.at
    sync.wall = now
    sync.rate = match.playRate = this.rate
    sync.moving = this.at < clip.to
    this.show.step(now, dt, sync, match)
    this.over = this.after > (clip.kind === 'goal' ? CHEER : 0.5)
    this.done = Math.min(1, (this.at - clip.from) / Math.max(0.1, clip.to - clip.from))
  }
}
