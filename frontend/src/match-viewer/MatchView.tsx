// The live picture in the page: a canvas, the loop that draws it, and taps on it. Everything in the
// picture is show.ts's; it draws what the engine produced and decides nothing.

import { Box } from '@mantine/core'
import { useEffect, useRef } from 'react'
import type { MouseEvent } from 'react'

import { Show, type Match } from './show'
import type { GoalView } from './timeline'
import type { LiveMatch } from './useLiveMatch'

interface Props {
  match: LiveMatch
  fixture: number
  showNames: boolean
  selected: number | null
  onSelect: (index: number | null) => void
  onGoalView?: (view: GoalView) => void
  /** The picture's height for a width (CSS pixels). */
  heightFor: (width: number) => number
}

export default function MatchView({ match, fixture, showNames, selected, onSelect, onGoalView, heightFor }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const boxRef = useRef<HTMLDivElement>(null)
  const showRef = useRef<Show | null>(null)
  const props = useRef({ showNames, selected, onGoalView, heightFor })

  useEffect(() => {
    props.current = { showNames, selected, onGoalView, heightFor }
  }, [showNames, selected, onGoalView, heightFor])

  useEffect(() => {
    const show = new Show(match.tape, fixture)
    showRef.current = show
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)')
    let raf = 0
    let last = performance.now()
    let forgot = 0
    let view: GoalView = { banner: null, unseenT: null }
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
      const height = Math.round(props.current.heightFor(width))
      const dpr = Math.min(3, window.devicePixelRatio || 1)
      if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
        canvas.width = Math.round(width * dpr)
        canvas.height = Math.round(height * dpr)
        canvas.style.width = `${width}px`
        canvas.style.height = `${height}px`
      }
      show.resize(width, height, dpr)
      show.look.names = props.current.showNames
      show.look.selected = props.current.selected
      show.look.calm = calm.matches
      const { time } = show
      show.step(now, dt, match.sync.current, asMatch(state))
      if (time.pt === null) return
      show.draw(ctx)
      match.playhead.current = time.pt

      // for the browser tests: the match time on screen, the goal on it and how long it has been
      canvas.dataset.t = time.pt.toFixed(2)
      canvas.dataset.goal = time.goal ? `${time.goal.t}:${time.goal.u.toFixed(2)}${time.holding ? ':held' : ''}` : ''
      canvas.dataset.holding = state.holding ? String(state.holding.t) : ''
      if (time.banner?.t !== view.banner?.t || time.unseenT !== view.unseenT) {
        view = { banner: time.banner, unseenT: time.unseenT }
        props.current.onGoalView?.(view)
      }
      if (now - forgot > 5000) {
        forgot = now
        show.forget()
      }
    }
    raf = requestAnimationFrame(render)
    return () => cancelAnimationFrame(raf)
  }, [match.tape, match.liveRef, match.sync, match.playhead, fixture])

  const onClick = (event: MouseEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect()
    onSelect(showRef.current?.hit(event.clientX - rect.left, event.clientY - rect.top) ?? null)
  }

  return (
    <Box
      ref={boxRef}
      style={{
        width: '100%',
        borderRadius: 14,
        overflow: 'hidden',
        background: '#174b2d',
        boxShadow: '0 1px 2px rgba(0,0,0,0.18), 0 8px 24px rgba(8,30,18,0.28)',
      }}
    >
      <canvas ref={canvasRef} style={{ display: 'block', cursor: 'pointer' }} onClick={onClick} />
    </Box>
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
  scratch.stopped = state.paused && !state.finished && !state.atBreak
  return scratch
}
