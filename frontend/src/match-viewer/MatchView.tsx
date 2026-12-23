// The live picture in the page: a canvas, the loop that draws it, and taps on it. Everything in the
// picture is show.ts's; it draws what the engine produced and decides nothing.

import { useEffect, useRef } from 'react'
import type { MouseEvent } from 'react'

import type { Clip } from './clips'
import type { Cue } from './cues'
import { haptic } from './haptics'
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

export default function MatchView({ match, fixture, view, debug, upright, selected, onSelect, onGoalView, heightFor, replay, onReplayOver, onClip }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const boxRef = useRef<HTMLDivElement>(null)
  const showRef = useRef<Show | null>(null)
  useMatchSound(match.live?.venue.size)
  const props = useRef({ view, debug, upright, selected, onGoalView, heightFor, replay, onReplayOver, onClip })

  useEffect(() => {
    props.current = { view, debug, upright, selected, onGoalView, heightFor, replay, onReplayOver, onClip }
  }, [view, debug, upright, selected, onGoalView, heightFor, replay, onReplayOver, onClip])

  useEffect(() => {
    const show = new Show(match.tape, fixture)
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
    let seen: GoalView = { banner: null, unseenT: null }
    let live = true
    void document.fonts?.ready.then(() => live && show.fonts())
    const render = (now: number) => {
      raf = requestAnimationFrame(render)
      const dt = Math.min(0.25, (now - last) / 1000)
      last = now
      const canvas = canvasRef.current
      const box = boxRef.current
      const state = match.liveRef.current
      const ctx = canvas?.getContext('2d', { alpha: false })
      if (!canvas || !box || !ctx || !state) return
      const width = box.clientWidth
      const wants = props.current
      const most = wants.heightFor(width, wants.view)
      const height = Math.round(wants.view === 'broadcast' ? most : Tactical.height(width, most, wants.upright))
      const dpr = Math.min(3, window.devicePixelRatio || 1)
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
      const settings = getSettings()
      on.view = wants.view
      on.debug = wants.debug && !rerun ? match.debugBuffer.current : null
      on.resize(width, height, dpr, wants.upright)
      on.look.names = settings.names[wants.view]
      on.look.radar = settings.radar && !rerun
      on.look.selected = rerun ? null : wants.selected
      on.look.calm = calm.matches
      canvas.dataset.replay = rerun ? rerun.done.toFixed(2) : ''
      if (rerun) {
        // the match itself waits where it was
        const { over } = rerun
        rerun.step(now, dt)
        on.draw(ctx)
        sound.bed(0.5 * on.roar)
        if (rerun.over && !over) wants.onReplayOver()
        return
      }
      const { time } = show
      show.step(now, dt, match.sync.current, asMatch(state))
      show.draw(ctx)
      sound.bed(state.paused && !time.holding ? 0.14 : show.roar)
      if (time.pt === null) return
      match.playhead.current = time.pt

      // for the browser tests: the match time on screen, the goal on it and how long it has been
      canvas.dataset.t = time.pt.toFixed(2)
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
  }, [match.tape, match.liveRef, match.sync, match.playhead, match.debugBuffer, fixture])

  const onClick = (event: MouseEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect()
    if (replay) return
    onSelect(showRef.current?.hit(event.clientX - rect.left, event.clientY - rect.top) ?? null)
  }

  return (
    <div ref={boxRef}>
      <canvas ref={canvasRef} style={{ display: 'block', cursor: 'pointer' }} onClick={onClick} />
    </div>
  )
}

const scratch = {} as Match

/** What the picture needs of the page's state. One object, used again for every picture. */
function asMatch(state: NonNullable<LiveMatch['live']>): Match {
  scratch.holding = state.holding
  scratch.playRate = state.playRate
  scratch.highlights = state.mode === 'highlights'
  scratch.going = !state.paused || state.finished || state.atBreak
  scratch.lineup = state.lineup
  scratch.kits = state.kits
  scratch.venue = state.venue
  // before kick-off they're waiting, not stopped
  scratch.stopped = state.paused && !state.finished && !state.atBreak && state.t > 0.05
  scratch.mine = state.userTeam
  return scratch
}
