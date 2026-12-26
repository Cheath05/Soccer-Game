import { Alert, Box, Button, Card, Checkbox, CloseButton, Group, ScrollArea, SegmentedControl, Select, Stack, Tabs, Text } from '@mantine/core'
import { useNavigate, useParams } from '@tanstack/react-router'
import { useFocusReturn, useFocusTrap, useMediaQuery } from '@mantine/hooks'
import { useCallback, useEffect, useRef, useState } from 'react'

import { useCareer } from '../api/hooks'
import { useDevice, useTall } from '../lib/device'
import { useShortcut } from '../lib/shortcuts'

import Commentary from '../match-viewer/Commentary'
import GoalBanner from '../match-viewer/GoalBanner'
import ShootoutBoard from '../match-viewer/ShootoutBoard'
import HalfTimePanel from '../match-viewer/HalfTimePanel'
import LineNotice from '../match-viewer/LineNotice'
import MatchView from '../match-viewer/MatchView'
import PaceNote from '../match-viewer/PaceNote'
import PlaybackControls from '../match-viewer/PlaybackControls'
import PlayerCard from '../match-viewer/PlayerCard'
import { AgainOffer, ReplayBar, WatchAgain } from '../match-viewer/ReplayControls'
import ScoreBar, { type LiveLayout } from '../match-viewer/ScoreBar'
import StatsPanel from '../match-viewer/StatsPanel'
import SubsPanel from '../match-viewer/SubsPanel'
import { clipText, type Clip, type Clips } from '../match-viewer/clips'
import { periodName } from '../match-viewer/clock'
import { setSettings, useSettings, type ViewChoice } from '../match-viewer/settings'
import type { GoalView } from '../match-viewer/timeline'
import { useLiveMatch } from '../match-viewer/useLiveMatch'

export default function LivePage() {
  const { fixtureId } = useParams({ from: '/live/$fixtureId' })
  const navigate = useNavigate()
  const match = useLiveMatch(fixtureId)
  const { live, copy, link, error, notice, ended, send, again } = match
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
  // a phone held upright, or the picture over the whole screen: a phone on its side, or when it's asked for
  const layout: LiveLayout = (touch && short && !upright) || (settings.full && !phone) ? 'side' : phone ? 'phone' : 'desk'
  const portrait = layout !== 'desk' && !!upright // the pitch from above stands on end
  const big = touch || layout !== 'desk' // buttons for a finger
  const bar = short ? 48 : 64 // full screen: how far down the score comes, over the picture
  const picture = useRef<HTMLDivElement>(null)
  const [panel, setPanel] = useState(false) // full screen: the talk of the match, over the picture
  useEffect(() => {
    if (layout !== 'side') return
    const { overflow } = document.body.style
    document.body.style.overflow = 'hidden' // the page behind it stays put...
    const behind = document.querySelectorAll('.mantine-AppShell-header, .mantine-AppShell-navbar, .mantine-AppShell-footer')
    for (const part of behind) part.toggleAttribute('inert', true) // ...and out of the keyboard's way
    return () => {
      for (const part of behind) part.toggleAttribute('inert', false)
      document.body.style.overflow = overflow
      setPanel(false)
    }
  }, [layout])
  // Escape puts away the panel, or leaves full screen, unless it's for a menu or a list that's open. (Looked
  // at before the page has it, or the menu would be gone already. Lists stay in the page when they're shut.)
  useEffect(() => {
    if (layout !== 'side') return
    const leave = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      const open = document.querySelectorAll('.mantine-Popover-dropdown, .mantine-Menu-dropdown, .mantine-Modal-content')
      if ([...open].some((menu) => menu.getClientRects().length)) return
      if (panel) setPanel(false)
      else setSettings({ full: false })
    }
    window.addEventListener('keydown', leave, true)
    return () => window.removeEventListener('keydown', leave, true)
  }, [layout, panel])
  // While it's open the keyboard stays in it.
  const trap = useFocusTrap(panel)
  useFocusReturn({ opened: panel })
  const dialog = layout === 'side' && {
    role: 'dialog',
    'aria-modal': true,
    'aria-label': 'Commentary, stats, tactics and subs',
  }
  // The picture is the star: as tall as it can be with the controls still under it.
  const tall = useTall()
  const heightFor = useCallback(
    (width: number, view: ViewChoice) => {
      if (layout === 'side') return Math.max(160, picture.current?.clientHeight ?? tall - 58)
      if (layout === 'phone') return view === 'tactical' ? tall * 0.62 : Math.max(300, Math.min(width * 0.96, tall * 0.48))
      const most = Math.max(340, tall - 290) // the header, the score and the controls take the rest
      return view === 'tactical' ? most : Math.max(340, Math.min(width * 0.66, most))
    },
    [layout, tall],
  )
  // A phone that's put away stops the match: it would go on with nobody watching until the line dropped.
  useEffect(() => {
    if (!touch) return
    const away = () => {
      const now = copy.state
      if (document.hidden && now && !now.paused && !now.finished) send({ type: 'pause' })
    }
    document.addEventListener('visibilitychange', away)
    return () => document.removeEventListener('visibilitychange', away)
  }, [touch, copy, send])
  // How this device likes the pace, told to the match when it isn't going that way.
  const gentle = !settings.quick
  const differs = link === 'open' && !!live && !live.finished && live.gentle !== gentle
  useEffect(() => {
    if (differs) send({ type: 'gentle', value: gentle })
  }, [differs, gentle, send])
  // And how much of it to show: the highlights, unless this device was last watching it all.
  const { show } = settings
  const other = link === 'open' && !!live && !live.finished && live.mode !== show
  useEffect(() => {
    if (other) send({ type: 'mode', value: show })
  }, [other, show, send])
  // Half-time lies over the picture, and over a card left open. One opened then lies on top.
  const [resting, setResting] = useState(false)
  if (live && live.atBreak !== resting) {
    setResting(live.atBreak)
    if (live.atBreak) setSelected(null)
  }
  // Replays: what there is to see again, the one on now, and the one offered over the picture.
  const [clips, setClips] = useState<Clips>({ goal: null, chance: null })
  const [replay, setReplay] = useState<Clip | null>(null)
  const [offer, setOffer] = useState<Clip | null>(null)
  const wasPlaying = useRef(false)
  // (the next goal's banner takes the place of an offer to see the one before it)
  const onGoalView = useCallback((view: GoalView) => {
    setGoalView(view)
    if (view.banner) setOffer(null)
  }, [])
  const onClip = useCallback((clip: Clip) => {
    setClips((c) => ({ ...c, [clip.kind]: clip }))
    setOffer(clip)
  }, [])
  useEffect(() => {
    if (!offer) return
    const timer = window.setTimeout(() => setOffer(null), 8000)
    return () => window.clearTimeout(timer)
  }, [offer])
  // A replay's buttons take the place of the match's, and back again: whoever is using the keyboard goes
  // on from the first of them, instead of from the top of the page.
  const main = useRef<HTMLDivElement>(null)
  const held = useRef(false)
  useEffect(() => {
    if (held.current && document.activeElement === document.body) {
      main.current?.querySelector<HTMLElement>('.fs-live-controls button:enabled')?.focus({ preventScroll: true })
    }
    held.current = false
  }, [replay])
  // The match is paused while a replay is on, and then left as it was.
  const watch = (clip: Clip) => {
    held.current = document.activeElement !== document.body
    if (!replay) {
      wasPlaying.current = !!live && !live.paused && !live.atBreak && !live.finished
      if (wasPlaying.current) send({ type: 'pause' })
    }
    setOffer(null)
    setSelected(null)
    setReplay(clip)
  }
  const endReplay = useCallback(() => {
    held.current = document.activeElement !== document.body
    if (wasPlaying.current && copy.state?.paused) send({ type: 'resume' })
    wasPlaying.current = false
    setReplay(null)
  }, [send, copy])
  // The space bar is Pause and Play.
  useShortcut(' ', () => send({ type: live?.paused ? 'resume' : 'pause' }), { when: link === 'open' && !!live && !live.atBreak && !live.finished && !ended && !replay })
  // Which match it is, kept: once it's over it's no longer the career's next one.
  const next = useCareer().data?.next_fixture ?? null
  const [fixture, setFixture] = useState(next)
  if (next && next !== fixture && String(next.id) === fixtureId) setFixture(next)
  const ours = fixture && String(fixture.id) === fixtureId ? fixture : null
  const competition = ours && (ours.stage_name ? `${ours.competition_name} · ${ours.stage_name}` : ours.competition_name)
  const firstLeg: [number, number] | null = ours && ours.leg1_home !== null && ours.leg1_away !== null ? [ours.leg1_home, ours.leg1_away] : null

  if (error) {
    return (
      <Stack>
        <Alert color="red">{error}</Alert>
        <Button variant="default" onClick={() => void navigate({ to: '/' })}>
          Back to Home
        </Button>
      </Stack>
    )
  }

  const user = live?.userTeam ?? 0
  const selectedStatus = selected !== null ? live?.status.players.find((p) => p.index === selected) : undefined
  const unseenT = live?.finished ? null : goalView.unseenT
  const lines = live && <Commentary feed={live.feed} kits={live.kits} unseenT={unseenT} />
  const [home, away] = live?.teams ?? []
  const pens = live?.pens ?? null

  return (
    <div className="fs-live" data-layout={layout} data-roomy={!short || undefined}>
      <div className="fs-live-score">
        <ScoreBar match={match} competition={competition} firstLeg={firstLeg} unseenGoalT={unseenT} layout={layout} />
      </div>
      <div className="fs-live-main" ref={main}>
        <div className="fs-live-picture" ref={picture}>
          <MatchView match={match} fixture={Number(fixtureId)} view={view} debug={debug} upright={portrait} selected={selected} onSelect={setSelected} onGoalView={onGoalView} heightFor={heightFor} replay={replay} onReplayOver={endReplay} onClip={onClip} />
          <GoalBanner goal={replay || ended ? null : goalView.banner} live={live} />
          {live && !replay && !live.paused && !live.atBreak && !live.finished && <PaceNote copy={copy} />}
          {live && !replay && <ShootoutBoard live={live} />}
          <LineNotice link={link} again={again} />
          {replay && (
            <div className="fs-live-replay">
              <b>REPLAY</b>
              {clipText(replay, live?.feed ?? [])}
            </div>
          )}
          {offer && !replay && !live?.finished && !live?.atBreak && <AgainOffer clip={offer} big={big} onWatch={watch} />}
          {live?.atBreak && !live.finished && !replay && layout === 'phone' && <HalfTimePanel match={match} sheet />}
          {live?.atBreak && !live.finished && !replay && layout !== 'phone' && (
            <Box pos="absolute" top={layout === 'side' ? bar - 2 : 0} left={0} right={0} bottom={0} style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <HalfTimePanel match={match} low={layout === 'side'} />
            </Box>
          )}
          {selectedStatus && (
            <Box pos="absolute" top={layout === 'side' ? bar : 8} left={8}>
              <PlayerCard
                player={selectedStatus}
                kit={live?.kits[selectedStatus.team]}
                onClose={() => setSelected(null)}
                onRole={(role) => send({ type: 'role', player: selectedStatus.player_id, role })}
              />
            </Box>
          )}
        </div>
        {replay ? (
          <ReplayBar clips={clips} showing={replay} feed={live?.feed ?? []} big={big} onWatch={watch} onBack={endReplay} />
        ) : (
          <PlaybackControls
            match={match}
            view={view}
            layout={layout}
            replay={<WatchAgain clips={clips} feed={live?.feed ?? []} size={big ? 44 : 34} onWatch={watch} />}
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
            <Alert color="teal" title={live && periodName(live)}>
              <Group>
                <Text>
                  {home?.name} {live?.score[0]} – {live?.score[1]} {away?.name}
                  {pens && `. ${(pens[0] > pens[1] ? home : away)?.name} win ${Math.max(...pens)}–${Math.min(...pens)} on penalties.`}
                </Text>
                <Button size="xs" onClick={() => void navigate({ to: '/match/$fixtureId', params: { fixtureId } })}>
                  Match report
                </Button>
                <Button size="xs" variant="default" onClick={() => void navigate({ to: '/' })}>
                  Home
                </Button>
              </Group>
            </Alert>
          )}
        </div>
      </div>

      <div className="fs-live-panel" data-open={panel || undefined} ref={trap} {...dialog}>
        <div className="fs-live-close">
          <Text fw={700}>
            {home?.name} v {away?.name}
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
                  <Select
                    label="Playing style"
                    placeholder="Your own mix"
                    data={live.styles.map((s) => ({ value: s.key, label: s.name }))}
                    value={live.styles.find((s) => Object.entries(s.instructions).every(([key, value]) => live.instructions[user][key] === value))?.key ?? null}
                    onChange={(v) => {
                      const style = live.styles.find((s) => s.key === v)
                      for (const [key, value] of Object.entries(style?.instructions ?? {})) {
                        if (live.instructions[user][key] !== value) send({ type: 'instruction', key, value })
                      }
                    }}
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
