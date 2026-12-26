import { Box, Button, SegmentedControl, Tooltip } from '@mantine/core'
import { useMediaQuery } from '@mantine/hooks'
import type { ReactNode } from 'react'

import { useDevice } from '../lib/device'
import type { LiveLayout } from './ScoreBar'
import { setSettings, useSettings, type ShowChoice, type ViewChoice } from './settings'
import type { LiveMatch } from './useLiveMatch'
import WatchOptions, { FullButton, SoundButton } from './WatchOptions'

interface Props {
  match: LiveMatch
  view: ViewChoice
  layout: LiveLayout
  /** The button for a replay. */
  replay: ReactNode
  /** Opens the talk of the match in full screen, where it has no room of its own. */
  onPanel: () => void
}

// Speed only changes how fast you watch: the match is the same at any speed.
export default function PlaybackControls({ match, view, layout, replay, onPanel }: Props) {
  const { live, link, ended, send } = match
  const { touch, phone } = useDevice()
  const { full } = useSettings()
  const roomy = !useMediaQuery('(max-height: 31.25em)', false, { getInitialValueInEffect: false }) && !phone // not a phone
  // a narrow bar (the smallest phones on their side, a tablet upright): which view it is goes in with
  // the other choices
  const tight = !!useMediaQuery(roomy ? '(max-width: 899px)' : '(max-width: 739px)', false, { getInitialValueInEffect: false }) && layout === 'side'
  const big = touch || layout !== 'desk' // tap targets of at least 44px
  const h = big ? 44 : 34
  const over = !live || ended || live.finished
  const off = link !== 'open' // no line to the match: nothing to tell it with
  const segments = {
    size: big ? 'sm' : 'xs',
    radius: 'xl',
    styles: big ? { root: { minHeight: 44 }, label: { minHeight: 36, display: 'flex', alignItems: 'center' } } : { root: { minHeight: 34 }, label: { minHeight: 26, display: 'flex', alignItems: 'center' } },
  } as const

  const play = (
    <Button
      key="play"
      w={big ? 92 : 88}
      h={h}
      px="xs"
      radius="xl"
      variant={live?.paused ? 'filled' : 'light'}
      color={live?.paused ? 'teal' : 'gray'}
      disabled={over || off || live?.atBreak}
      onClick={() => send({ type: live?.paused ? 'resume' : 'pause' })}
    >
      {live?.paused ? 'Play' : 'Pause'}
    </Button>
  )
  const speed = (
    <Tooltip key="speed" multiline w={250} label="At 1× a half takes about 5 minutes. It slows down for attacks and shots, and moves on quickly in between.">
      <SegmentedControl {...segments} disabled={off} aria-label="Speed" value={String(live?.speed ?? 1)} onChange={(v) => send({ type: 'speed', value: Number(v) })} data={(live?.speeds ?? [1]).map((s) => ({ value: String(s), label: `${s}×` }))} />
    </Tooltip>
  )
  const mode = (
    <SegmentedControl
      key="mode"
      {...segments}
      disabled={off}
      aria-label="Show"
      value={live?.mode === 'highlights' ? 'highlights' : 'full'}
      onChange={(v) => setSettings({ show: v as ShowChoice })} // LivePage tells the match
      data={[
        { value: 'highlights', label: 'Highlights' },
        { value: 'full', label: 'Full match' },
      ]}
    />
  )
  const camera = (
    <SegmentedControl
      key="view"
      {...segments}
      aria-label="View"
      value={view}
      onChange={(v) => setSettings({ view: v as ViewChoice })}
      data={[
        { value: 'broadcast', label: 'Broadcast' },
        { value: 'tactical', label: 'Tactical' },
      ]}
    />
  )
  const finish = (close?: () => void) => (
    <Button
      key="finish"
      variant="default"
      radius="xl"
      h={h}
      px={big ? 'md' : 'sm'}
      disabled={over || off}
      onClick={() => {
        send({ type: 'finish' })
        close?.()
      }}
    >
      Instant result
    </Button>
  )
  const icons = (
    <Box key="icons" style={{ display: 'flex', gap: 8, marginLeft: layout === 'phone' ? undefined : 'auto' }}>
      {replay}
      <SoundButton size={h} />
      {(roomy || (full && !phone)) && <FullButton size={h} />}
      <WatchOptions view={view} size={h} more={layout === 'side' ? (close) => [tight && camera, mode, finish(close)] : undefined} />
    </Box>
  )
  if (layout === 'side') {
    return (
      <div className="fs-live-controls">
        {play}
        {speed}
        {!tight && camera}
        {icons}
        <Button variant="default" radius="xl" h={h} px="sm" onClick={onPanel}>
          Match
        </Button>
      </div>
    )
  }
  return <div className="fs-live-controls">{layout === 'phone' ? [play, speed, camera, icons, mode, finish()] : [play, speed, camera, mode, icons, finish()]}</div>
}
