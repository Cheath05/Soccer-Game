import { Alert, Box, Button, Card, Checkbox, CloseButton, Group, ScrollArea, SegmentedControl, Select, Stack, Tabs, Text } from '@mantine/core'
import { useNavigate, useParams } from '@tanstack/react-router'
import { useMediaQuery } from '@mantine/hooks'
import { useCallback, useEffect, useRef, useState } from 'react'

import { useCareer } from '../api/hooks'
import { useDevice } from '../lib/device'

import GoalBanner from '../match-viewer/GoalBanner'
import HalfTimePanel from '../match-viewer/HalfTimePanel'
import MatchView from '../match-viewer/MatchView'
import PlaybackControls from '../match-viewer/PlaybackControls'
import PlayerCard from '../match-viewer/PlayerCard'
import { AgainOffer, ReplayBar, WatchAgain } from '../match-viewer/ReplayControls'
import ScoreBar, { type LiveLayout } from '../match-viewer/ScoreBar'
import StatsPanel from '../match-viewer/StatsPanel'
import SubsPanel from '../match-viewer/SubsPanel'
import { clipText, type Clip, type Clips } from '../match-viewer/clips'
import { swatch } from '../match-viewer/colors'
import { useSettings, type ViewChoice } from '../match-viewer/settings'
import type { GoalView } from '../match-viewer/timeline'
import { useLiveMatch } from '../match-viewer/useLiveMatch'

const IMPORTANT = new Set(['goal', 'red', 'yellow', 'penalty', 'sub', 'injury', 'half_time', 'full_time', 'penalties', 'added_time', 'period_start'])

export default function LivePage() {
  const { fixtureId } = useParams({ from: '/live/$fixtureId' })
  const navigate = useNavigate()
  const match = useLiveMatch(fixtureId)
  const { live, error, notice, ended, send } = match
  const settings = useSettings()
  const [debug, setDebug] = useState(false)
  const debugAvailable = new URLSearchParams(window.location.search).get('debug') === '1'
  const view = debug ? 'tactical' : settings.view // the overlay is drawn over the pitch from above
  const [selected, setSelected] = useState<number | null>(null)
  // What the pitch shows of a goal (the ball in the net, or on its way): the banner and the
  // score and commentary follow it.
  const [goalView, setGoalView] = useState<GoalView>({ banner: null, unseenT: null })
  const { phone, touch } = useDevice()
  const upright = useMediaQuery('(orientation: portrait)', false, { getInitialValueInEffect: false })
  const short = useMediaQuery('(max-height: 31.25em)', false, { getInitialValueInEffect: false })
  // a phone held upright, or on its side: there the picture has the whole screen
  const layout: LiveLayout = touch && short && !upright ? 'side' : phone ? 'phone' : 'desk'
  const portrait = layout === 'phone' && !!upright // the pitch from above stands on end
  const picture = useRef<HTMLDivElement>(null)
  const [panel, setPanel] = useState(false) // on its side: the talk of the match, over the picture
  useEffect(() => {
    if (layout !== 'side') return
    const { overflow } = document.body.style
    document.body.style.overflow = 'hidden' // the page behind it stays put
    return () => {
      document.body.style.overflow = overflow
      setPanel(false)
    }
  }, [layout])
  // The picture is the star: as tall as it can be with the controls still under it.
  const heightFor = useCallback(
    (width: number, view: ViewChoice) => {
      const tall = window.innerHeight
      if (layout === 'side') return Math.max(160, picture.current?.clientHeight ?? tall - 58)
      if (layout === 'phone') return view === 'tactical' ? tall * 0.62 : Math.max(300, Math.min(width * 0.96, tall * 0.48))
      const most = Math.max(340, tall - 290) // the header, the score and the controls take the rest
      return view === 'tactical' ? most : Math.max(340, Math.min(width * 0.66, most))
    },
    [layout],
  )
  // Replays: what there is to see again, the one on now, and the one offered over the picture.
  const [clips, setClips] = useState<Clips>({ goal: null, chance: null })
  const [replay, setReplay] = useState<Clip | null>(null)
  const [offer, setOffer] = useState<Clip | null>(null)
  const wasPlaying = useRef(false)
  const onClip = useCallback((clip: Clip) => {
    setClips((c) => ({ ...c, [clip.kind]: clip }))
    setOffer(clip)
  }, [])
  useEffect(() => {
    if (!offer) return
    const timer = window.setTimeout(() => setOffer(null), 8000)
    return () => window.clearTimeout(timer)
  }, [offer])
  // The match is paused while a replay is on, and then left as it was.
  const watch = (clip: Clip) => {
    if (!replay) {
      wasPlaying.current = !!live && !live.paused && !live.atBreak && !live.finished
      if (wasPlaying.current) send({ type: 'pause' })
    }
    setOffer(null)
    setSelected(null)
    setReplay(clip)
  }
  const { liveRef } = match
  const endReplay = useCallback(() => {
    if (wasPlaying.current && liveRef.current?.paused) send({ type: 'resume' })
    wasPlaying.current = false
    setReplay(null)
  }, [send, liveRef])
  const career = useCareer()
  const fixture = career.data?.next_fixture
  const competition = fixture && String(fixture.id) === fixtureId ? (fixture.stage_name ? `${fixture.competition_name} · ${fixture.stage_name}` : fixture.competition_name) : null
  const firstLeg: [number, number] | null =
    fixture && String(fixture.id) === fixtureId && fixture.leg1_home !== null && fixture.leg1_away !== null ? [fixture.leg1_home, fixture.leg1_away] : null

  if (error) {
    return (
      <Stack>
        <Alert color="red">{error}</Alert>
        <Button variant="default" onClick={() => void navigate({ to: '/' })}>
          Back to dashboard
        </Button>
      </Stack>
    )
  }

  const user = live?.userTeam ?? 0
  const playhead = match.playhead.current ?? 0
  // Commentary follows the picture: nothing is told before it has been seen.
  const feed = (live?.feed ?? []).filter(
    (f) =>
      live?.finished ||
      (f.t <= playhead + 0.5 && !(f.type === 'goal' && goalView.unseenT !== null && Math.abs(f.t - goalView.unseenT) < 0.01)),
  )
  const selectedStatus = selected !== null ? live?.status.players.find((p) => p.index === selected) : undefined

  const lines = (
    <Stack gap={4}>
      {feed.map((f, i) => (
        <Text key={`${f.t}-${i}`} size="sm" fw={IMPORTANT.has(f.type) ? 700 : 400} c={f.type === 'goal' ? 'teal' : undefined}>
          <Text span c="dimmed" size="xs" style={{ fontVariantNumeric: 'tabular-nums' }}>
            {f.clock}{' '}
          </Text>
          {f.team !== null && (
            <Box component="span" display="inline-block" w={8} h={8} mr={6} style={{ background: swatch(live?.kits[f.team]), borderRadius: 2 }} />
          )}
          {f.text}
        </Text>
      ))}
    </Stack>
  )

  return (
    <div className="fs-live" data-layout={layout}>
      <div className="fs-live-score">
        <ScoreBar match={match} competition={competition} firstLeg={firstLeg} unseenGoalT={goalView.unseenT} layout={layout} />
      </div>
      <div className="fs-live-main">
        <div className="fs-live-picture" ref={picture}>
          <MatchView match={match} fixture={Number(fixtureId)} view={view} debug={debug} upright={portrait} selected={selected} onSelect={setSelected} onGoalView={setGoalView} heightFor={heightFor} replay={replay} onReplayOver={endReplay} onClip={onClip} />
          <GoalBanner goal={replay ? null : goalView.banner} live={live} />
          {replay && (
            <div className="fs-live-replay">
              <b>REPLAY</b>
              {clipText(replay, live?.feed ?? [])}
            </div>
          )}
          {offer && !replay && !live?.finished && !live?.atBreak && <AgainOffer clip={offer} big={touch || phone} onWatch={watch} />}
          {selectedStatus && (
            <Box pos="absolute" top={layout === 'side' ? 48 : 8} left={8}>
              <PlayerCard
                player={selectedStatus}
                kit={live?.kits[selectedStatus.team]}
                onClose={() => setSelected(null)}
                onRole={(role) => send({ type: 'role', player: selectedStatus.player_id, role })}
              />
            </Box>
          )}
          {live?.atBreak && !live.finished && !replay && layout === 'phone' && <HalfTimePanel match={match} sheet />}
          {live?.atBreak && !live.finished && !replay && layout !== 'phone' && (
            <Box pos="absolute" top={layout === 'side' ? 46 : 0} left={0} right={0} bottom={0} style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <HalfTimePanel match={match} low={layout === 'side'} />
            </Box>
          )}
        </div>
        {replay ? (
          <ReplayBar clips={clips} showing={replay} feed={live?.feed ?? []} big={touch || phone} onWatch={watch} onBack={endReplay} />
        ) : (
          <PlaybackControls
            match={match}
            view={view}
            layout={layout}
            replay={<WatchAgain clips={clips} feed={live?.feed ?? []} size={touch || phone ? 44 : 34} onWatch={watch} />}
            onPanel={() => setPanel(true)}
          />
        )}
        {debugAvailable && layout !== 'side' && (
          <Checkbox
            size="xs"
            label="Debug overlay: team lines, targets, pressers and the ball carrier's options"
            checked={debug}
            onChange={(e) => {
              const on = e.currentTarget.checked
              setDebug(on)
              send({ type: 'debug', value: on })
            }}
          />
        )}
        <div className="fs-live-notes">
          {notice && (
            <Text size="sm" c="orange">
              {notice}
            </Text>
          )}
          {ended && (
            <Alert color="teal" title="Full time">
              <Group>
                <Text>
                  {live?.teams[0].name} {ended[0]} – {ended[1]} {live?.teams[1].name}
                </Text>
                <Button size="xs" onClick={() => void navigate({ to: '/match/$fixtureId', params: { fixtureId } })}>
                  Match report
                </Button>
                <Button size="xs" variant="default" onClick={() => void navigate({ to: '/' })}>
                  Dashboard
                </Button>
              </Group>
            </Alert>
          )}
        </div>
      </div>

      <div className="fs-live-panel" data-open={panel || undefined}>
        <div className="fs-live-close">
          <Text fw={700}>
            {live?.teams[0].name} v {live?.teams[1].name}
          </Text>
          <CloseButton size={44} aria-label="Back to the picture" onClick={() => setPanel(false)} />
        </div>
        <Card withBorder radius="lg" padding="xs">
          <Tabs defaultValue="feed" variant="pills" radius="xl">
            <Tabs.List grow>
              <Tabs.Tab value="feed">Commentary</Tabs.Tab>
              <Tabs.Tab value="stats">Stats</Tabs.Tab>
              <Tabs.Tab value="tactics">Tactics</Tabs.Tab>
              <Tabs.Tab value="subs">Subs</Tabs.Tab>
            </Tabs.List>

            <Tabs.Panel value="feed" pt="xs">
              {layout === 'phone' ? <ScrollArea h="40vh">{lines}</ScrollArea> : lines}
            </Tabs.Panel>

            <Tabs.Panel value="stats" pt="xs">
              {live && <StatsPanel stats={live.stats} kits={live.kits} />}
            </Tabs.Panel>

            <Tabs.Panel value="tactics" pt="xs">
              {live && (
                <Stack gap="xs">
                  <Checkbox
                    size="xs"
                    label="Assistant adjusts tactics to the score and the opponent"
                    checked={live.aiManager?.[user] ?? false}
                    onChange={(e) => send({ type: 'assistant', value: e.currentTarget.checked })}
                  />
                  <Select
                    label="Formation"
                    data={live.formations.map((f) => ({ value: f.key, label: f.name }))}
                    value={live.formation[user]}
                    onChange={(v) => v && send({ type: 'formation', key: v })}
                    allowDeselect={false}
                  />
                  {live.instructionOptions.map((ins) => (
                    <div key={ins.key}>
                      <Text size="xs" c="dimmed">
                        {ins.label}
                      </Text>
                      <SegmentedControl
                        fullWidth
                        size="xs"
                        value={live.instructions[user][ins.key]}
                        onChange={(v) => send({ type: 'instruction', key: ins.key, value: v })}
                        data={ins.options}
                      />
                    </div>
                  ))}
                  <Text size="xs" c="dimmed">
                    Changes apply straight away: watch the shape change on the pitch. With the assistant on, your
                    choices become its plan and it adjusts from there.
                  </Text>
                </Stack>
              )}
            </Tabs.Panel>

            <Tabs.Panel value="subs" pt="xs">
              <SubsPanel match={match} onInspect={setSelected} />
            </Tabs.Panel>
          </Tabs>
        </Card>
      </div>
    </div>
  )
}
