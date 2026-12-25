import { Box, Text } from '@mantine/core'
import { useEffect, useState } from 'react'

import { aggText } from '../lib/format'
import { clockText, periodName } from './clock'
import { swatch } from './colors'
import type { LiveMatch } from './useLiveMatch'

const RESTART_NAMES: Record<string, string> = {
  throw_in: 'Throw-in',
  long_throw: 'Long throw',
  goal_kick: 'Goal kick',
  corner: 'Corner',
  free_kick: 'Free kick',
  dangerous_free_kick: 'Free kick in range',
  quick_free_kick: 'Quick free kick',
  offside: 'Offside',
  penalty: 'Penalty',
  kickoff: 'Kick-off',
  kickoff_after_goal: 'Kick-off',
}

/** The page's layouts: a computer (or tablet), a phone held upright, and the picture over the whole
 * screen (a phone on its side, or anything bigger when it's asked for). */
export type LiveLayout = 'desk' | 'phone' | 'side'

interface Props {
  match: LiveMatch
  competition?: string | null // e.g. "Premier League", shown with the clock
  firstLeg?: [number, number] | null // a second leg: the first leg's goals for the home and away side
  unseenGoalT?: number | null // a goal the picture has not shown in the net yet: not counted
  layout: LiveLayout
}

function Team({ name, color, side, layout }: { name: string; color: string; side: 'home' | 'away'; layout: LiveLayout }) {
  const bar = <Box w={layout === 'side' ? 8 : 12} h={layout === 'side' ? 20 : 28} style={{ background: color, borderRadius: 3, flex: 'none', boxShadow: 'inset 0 0 0 1px rgba(255,255,255,0.28)' }} />
  return (
    <Box style={{ display: 'flex', alignItems: 'center', gap: layout === 'desk' ? 10 : 8, minWidth: 0, maxWidth: layout === 'side' ? 'min(200px, 20vw)' : undefined, justifyContent: side === 'home' ? 'flex-end' : 'flex-start' }}>
      {side === 'away' && bar}
      {/* a phone has room for "Mansfield Town" on two lines, not on one */}
      <Text fw={700} c="white" lineClamp={layout === 'phone' ? 2 : 1} ta={side === 'home' ? 'right' : 'left'} style={{ fontSize: layout === 'desk' ? 'clamp(0.95rem, 2vw, 1.3rem)' : layout === 'phone' ? 14.5 : 13.5, lineHeight: 1.15, letterSpacing: 0.2 }}>
        {name}
      </Text>
      {side === 'home' && bar}
    </Box>
  )
}

/** The football clock. It follows the picture, and keeps itself: nothing else on the page has to be
 * drawn again for it. */
function Clock({ copy }: { copy: LiveMatch['copy'] }) {
  const [text, setText] = useState('')
  useEffect(() => {
    const look = () => copy.state && setText(clockText(copy.state, copy.playhead))
    look()
    const timer = window.setInterval(look, 100)
    return () => window.clearInterval(timer)
  }, [copy])
  return <>{text}</>
}

// Score and football clock, as they stand at the moment on screen.
export default function ScoreBar({ match, competition, firstLeg = null, unseenGoalT = null, layout }: Props) {
  const { live, copy } = match
  if (!live) return null
  const score: [number, number] = [live.score[0], live.score[1]]
  // a goal counts once it has been seen in the net
  const { holding } = live
  if (holding && unseenGoalT !== null && Math.abs(holding.t - unseenGoalT) < 0.05) score[holding.team] -= 1
  const running = !live.paused && !live.atBreak && !live.finished && match.link === 'open'
  const status =
    live.restart && !live.atBreak && !live.finished
      ? `${RESTART_NAMES[live.restart.variant] ?? live.restart.kind} · ${live.teams[live.restart.team].name}`
      : periodName(live)
  const small = layout !== 'desk'
  const figures = (
    <Text c="white" fw={800} aria-label="Score" style={{ fontSize: layout === 'desk' ? '2.3rem' : layout === 'phone' ? '1.8rem' : '1.25rem', lineHeight: 1, fontVariantNumeric: 'tabular-nums', letterSpacing: 1, whiteSpace: 'nowrap' }}>
      {score[0]} – {score[1]}
    </Text>
  )
  const time = (
    <Box style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
      <Box
        role="timer"
        aria-label="Match clock"
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          background: 'rgba(255,255,255,0.12)',
          color: '#fff',
          borderRadius: 999,
          padding: '2px 10px',
          fontSize: 13,
          fontWeight: 700,
          fontVariantNumeric: 'tabular-nums',
        }}
      >
        {running && <Box w={7} h={7} style={{ background: '#ef4444', borderRadius: '50%' }} />}
        <Clock copy={copy} />
      </Box>
      {live.clock.added !== null && !live.finished && !live.atBreak && (
        <Box style={{ background: 'rgba(251,146,60,0.25)', color: '#fdba74', borderRadius: 999, padding: '2px 8px', fontSize: 12, fontWeight: 700 }}>
          +{live.clock.added}
        </Box>
      )}
    </Box>
  )
  const pens = live.pens ?? live.shootout?.score
  const shootOut = pens && (
    <Text span aria-label="Penalties" fw={600} style={{ color: 'rgba(255,255,255,0.75)', fontSize: small ? 12 : 14, fontVariantNumeric: 'tabular-nums' }}>
      ({pens[0]}–{pens[1]} pens)
    </Text>
  )
  const aggregate = firstLeg && (
    <Text span aria-label="Aggregate" fw={600} style={{ color: 'rgba(255,255,255,0.75)', fontSize: small ? 12 : 14, fontVariantNumeric: 'tabular-nums' }}>
      {aggText(firstLeg[0] + score[0], firstLeg[1] + score[1])}
    </Text>
  )
  const home = <Team name={live.teams[0].name} color={swatch(live.kits[0])} side="home" layout={layout} />
  const away = <Team name={live.teams[1].name} color={swatch(live.kits[1])} side="away" layout={layout} />
  // on its side, a phone has it in the corner of the picture, as television does
  if (layout === 'side') {
    return (
      <Box style={{ display: 'flex', alignItems: 'center', gap: 9, background: 'rgba(10, 17, 27, 0.8)', borderRadius: 10, padding: '5px 8px 5px 10px', pointerEvents: 'none' }}>
        {home}
        {figures}
        {away}
        {time}
        {aggregate}
        {shootOut}
      </Box>
    )
  }
  return (
    <Box
      style={{
        background: 'linear-gradient(135deg, #0e1a2b 0%, #16263d 55%, #12202f 100%)',
        borderRadius: 14,
        padding: small ? '8px 10px 7px' : '10px 18px',
        boxShadow: '0 1px 2px rgba(0,0,0,0.2), 0 6px 18px rgba(10,20,35,0.22)',
      }}
    >
      <Box style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) auto minmax(0,1fr)', alignItems: 'center', columnGap: small ? 9 : 14 }}>
        {home}
        {figures}
        {away}
      </Box>
      <Box style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', flexWrap: 'wrap', gap: '2px 10px', marginTop: small ? 5 : 7 }}>
        {time}
        <Text span size="xs" style={{ color: 'rgba(255,255,255,0.72)' }}>
          {status}
        </Text>
        {aggregate}
        {shootOut}
        {competition && !small && (
          <Text span size="xs" style={{ color: 'rgba(255,255,255,0.5)' }}>
            {competition}
          </Text>
        )}
      </Box>
    </Box>
  )
}
