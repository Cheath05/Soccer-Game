// The live picture in the page: a canvas, the loop that draws it, and taps on it. Everything in the
// picture is show.ts's; it draws what the engine produced and decides nothing.

import { useEffect, useRef } from 'react'
import type { MouseEvent } from 'react'

import type { Clip } from './clips'
import type { Cue } from './cues'
import { haptic } from './haptics'
import type { Legs } from './legs'
import type { LiveState } from './protocol'
import { Rerun } from './replay'
import { getSettings, type ViewChoice } from './settings'
import { Show, type Match } from './show'
import { sound, useMatchSound } from './sound'
import { Tactical } from './tactical'
import type { GoalView } from './timeline'
import type { LiveMatch } from './useLiveMatch'

interface Props {
  match: LiveMatch
  fixture: number
  view: ViewChoice
  debug: boolean
  /** A phone held upright: the pitch from above stands on end. */
  upright: boolean
  selected: number | null
  /** The man somebody's playing: he's marked, and the camera keeps him in the picture. */
  me?: number | null
  /** What moves him, and how full his bar is (play/). */
  legs?: Legs | null
  power?: () => number | null
  onSelect: (index: number | null) => void
  onGoalView?: (view: GoalView) => void
  /** The broadcast picture's height for a width, and the most the pitch from above may take (CSS
   * pixels). */
  heightFor: (width: number, view: ViewChoice) => number
  /** A goal or chance to show again in place of the match, and what to do when it's over. */
  replay: Clip | null
  onReplayOver: () => void
  /** Given each goal and big chance once it's been seen. */
  onClip: (clip: Clip) => void
}

// The least time between two pictures (milliseconds): sixty a second with the ball in play, however
// fast the screen is, half that while they only stand about, and next to nothing for one that's paused
// and hasn't changed.
const PLAY = 11
const IDLE = 28
const STILL = 240
const SETTLES = 700 // ...once a change to it has had time to show
/** The most dots in a picture. A big screen's own number of them is more than the eye can use, and it
 * all has to be painted sixty times a second. */
const DOTS = 4e6

export default function MatchView({ match, fixture, view, debug, upright, selected, me = null, legs = null, power, onSelect, onGoalView, heightFor, replay, onReplayOver, onClip }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const boxRef = useRef<HTMLDivElement>(null)
  const showRef = useRef<Show | null>(null)
  const { copy } = match
  const cut = match.link !== 'open' && match.link !== 'closed' // the line's gone: the match waits
  useMatchSound(match.live?.venue.size)
  const props = useRef({ cut, view, debug, upright, selected, me, legs, power, onGoalView, heightFor, replay, onReplayOver, onClip })

  useEffect(() => {
    props.current = { cut, view, debug, upright, selected, me, legs, power, onGoalView, heightFor, replay, onReplayOver, onClip }
  }, [cut, view, debug, upright, selected, me, legs, power, onGoalView, heightFor, replay, onReplayOver, onClip])

  useEffect(() => {
    const show = new Show(copy.tape, fixture)
    showRef.current = show
    const hear = (cue: Cue, loud: number) => {
      for (const s of cue.sounds) sound.play(s.sound, s.level * loud, s.late)
      haptic(cue.haptic)
    }
    show.onCue = hear
    show.onClip = (clip) => props.current.onClip(clip)
    let rerun: Rerun | null = null
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)')
    let raf = 0
    let last = performance.now()
    let forgot = 0
    let slept = false // the last picture was of a match that's stopped
    let looked = '' // how the last picture was to look, and until when a change to that is still showing
    let until = 0
    let written = 0 // goes up when the page's fonts arrive
    let seen: GoalView = { banner: null, unseenT: null }
    let live = true
    void document.fonts?.ready.then(() => {
      if (!live) return
      show.fonts()
      written++
    })
    const render = (now: number) => {
      raf = requestAnimationFrame(render)
      const canvas = canvasRef.current
      const box = boxRef.current
      const { state, sync } = copy
      if (!canvas || !box || !state || !sync) return
      const wants = props.current
      const width = box.clientWidth
      const most = wants.heightFor(width, wants.view)
      const height = Math.round(wants.view === 'broadcast' ? most : Tactical.height(width, most, wants.upright))
      if (!(width > 0 && height > 0)) return
      const dpr = Math.min(3, window.devicePixelRatio || 1, Math.max(1, Math.sqrt(DOTS / (width * height))))
      const settings = getSettings()
      const names = settings.names[wants.view]
      const looks = `${width} ${height} ${dpr} ${wants.view} ${wants.upright} ${wants.debug} ${wants.selected} ${wants.me} ${names} ${settings.radar} ${calm.matches} ${written}`
      if (looks !== looked) until = now + SETTLES
      looked = looks

      // is there anything to draw yet?
      const { time } = show
      const stopped = state.paused || wants.cut
      const again = wants.replay !== null || rerun !== null
      const still = show.still && stopped && !again
      const standing = !still && !again && !time.holding && (state.finished || state.atBreak || (time.pt ?? 0) < 0.05)
      if (now - last < (still && now > until ? STILL : standing ? IDLE : PLAY)) return
      // (nothing moved while it was stopped, so there's no time to make up for)
      const dt = Math.min(slept && !still ? 1 / 60 : 0.25, (now - last) / 1000)
      last = now
      slept = still

      const ctx = canvas.getContext('2d', { alpha: false })
      if (!ctx) return
      if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
        canvas.width = Math.round(width * dpr)
        canvas.height = Math.round(height * dpr)
        canvas.style.width = `${width}px`
        canvas.style.height = `${height}px`
      }
      if (wants.replay !== (rerun?.clip ?? null)) {
        rerun = wants.replay && new Rerun(wants.replay, show)
        if (rerun) rerun.show.onCue = hear
        else show.back()
      }
      const on = rerun?.show ?? show
      on.view = wants.view
      on.debug = wants.debug && !rerun ? copy.debug : null
      on.resize(width, height, dpr, wants.upright)
      on.look.names = names
      on.look.radar = settings.radar && !rerun
      on.look.selected = rerun ? null : wants.selected
      on.look.me = rerun ? null : wants.me
      on.look.calm = calm.matches
      on.legs = rerun ? null : wants.legs
      on.power = wants.power?.() ?? null
      on.guides = settings.guides
      canvas.dataset.replay = rerun ? rerun.done.toFixed(2) : ''
      if (rerun) {
        // the match itself waits where it was
        const { over } = rerun
        rerun.step(dt)
        on.draw(ctx)
        sound.bed(0.5 * on.roar)
        if (rerun.over && !over) wants.onReplayOver()
        return
      }
      show.step(now, dt, sync, asMatch(state, wants.cut))
      show.draw(ctx)
      sound.bed(stopped && !time.holding ? 0.14 : show.roar)
      if (time.pt === null) return
      copy.playhead = time.pt

      // for the browser tests: the match time on screen, the goal on it and how long it has been
      canvas.dataset.t = time.pt.toFixed(2)
      canvas.dataset.rate = time.rate.toFixed(2)
      canvas.dataset.goal = time.goal ? `${time.goal.t}:${time.goal.u.toFixed(2)}${time.holding ? ':held' : ''}` : ''
      canvas.dataset.holding = state.holding ? String(state.holding.t) : ''
      if (time.banner?.t !== seen.banner?.t || time.unseenT !== seen.unseenT) {
        seen = { banner: time.banner, unseenT: time.unseenT }
        wants.onGoalView?.(seen)
      }
      if (now - forgot > 5000) {
        forgot = now
        show.forget()
      }
    }
    raf = requestAnimationFrame(render)
    return () => {
      live = false
      cancelAnimationFrame(raf)
    }
  }, [copy, fixture])

  const onClick = (event: MouseEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect()
    if (replay) return
    onSelect(showRef.current?.hit(event.clientX - rect.left, event.clientY - rect.top) ?? null)
  }

  return (
    <div ref={boxRef}>
      <canvas ref={canvasRef} role="img" aria-label={view === 'broadcast' ? 'The match, seen from the stand' : 'The match, seen from above'} style={{ display: 'block', cursor: 'pointer' }} onClick={onClick} />
    </div>
  )
}

const scratch = {} as Match

/** What the picture needs of the page's copy. One object, used again for every picture. ``cut``: the
 * line to the server is down. */
function asMatch(state: LiveState, cut: boolean): Match {
  scratch.holding = state.holding
  scratch.lineup = state.lineup
  scratch.kits = state.kits
  scratch.venue = state.venue
  // before kick-off they're waiting, not stopped
  scratch.stopped = (state.paused || cut) && !state.finished && !state.atBreak && state.t > 0.05
  scratch.over = state.finished
  scratch.mine = state.userTeam
  scratch.own = state.own
  return scratch
}
