import { Alert, Button, Stack, Text } from '@mantine/core'
import { useNavigate, useSearch } from '@tanstack/react-router'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'

import GoalBanner from '../match-viewer/GoalBanner'
import LineNotice from '../match-viewer/LineNotice'
import MatchView from '../match-viewer/MatchView'
import ScoreBar from '../match-viewer/ScoreBar'
import StatsPanel from '../match-viewer/StatsPanel'
import { SoundButton } from '../match-viewer/WatchOptions'
import { coverPage } from '../match-viewer/cover'
import { haptic } from '../match-viewer/haptics'
import { Legs } from '../match-viewer/legs'
import type { PlayerStatus } from '../match-viewer/protocol'
import { setSettings, useSettings } from '../match-viewer/settings'
import type { GoalView } from '../match-viewer/timeline'
import { useLiveMatch } from '../match-viewer/useLiveMatch'
import { lastChoice, useStartPlaying, type PlayChoice } from '../play/api'
import { ButtonGuide, Hints } from '../play/Buttons'
import { ASSISTS, assists, HOW, keepAssists } from '../play/assists'
import { isDown, type Raw, REST } from '../play/controller'
import { Hands, stick } from '../play/hands'
import { useController } from '../play/useController'

const CALLS = { pass: 'Calling for a pass', through: 'Calling for one in behind', lob: 'Calling for a cross', shoot: 'Telling him to shoot' }
const WAITS = 900 // milliseconds that the card at the whistle takes no notice: he was still playing
const PUSHED = 0.6 // the stick this far over moves along a menu

/** A match with one of the user's men in his hands (play/, api/play.py). */
export default function PlayMatchPage() {
  const { n = 1 } = useSearch({ from: '/play/match' })
  return <Playing key={n} n={n} /> // another match starts afresh
}

function Playing({ n }: { n: number }) {
  const navigate = useNavigate()
  const match = useLiveMatch('/api/play/live')
  const { live, copy, link, error, ended, send, tell, again } = match
  const start = useStartPlaying()
  const [goalView, setGoalView] = useState<GoalView>({ banner: null, unseenT: null })
  const [help, setHelp] = useState(false)
  const [helped, setHelped] = useState(assists)
  const { vibration, guides, hints } = useSettings()
  const picture = useRef<HTMLDivElement>(null)
  const menu = useRef<HTMLDivElement>(null)
  const working = useRef<Hands | null>(null)
  const [legs] = useState(() => new Legs())
  const held = useRef<{ raw: Raw; on: boolean; pushed: number; menu: string | null; since: number }>({ raw: REST, on: false, pushed: 0, menu: null, since: 0 })
  useEffect(coverPage, [])

  const pause = useCallback(() => {
    const now = copy.state
    if (now && !now.paused && !now.finished && !now.atBreak) send({ type: 'pause' })
  }, [copy, send])

  const pad = useController((raw) => {
    const now = performance.now()
    const hands = (working.current ??= new Hands())
    const was = held.current
    const pressed = raw.down & ~was.raw.down
    const down = (name: Parameters<typeof isDown>[1]) => isDown({ ...raw, down: pressed }, name)
    was.raw = raw
    const state = copy.state
    const on = !!state && link === 'open' && state.own?.stage === 'on' && !state.paused && !state.atBreak && !state.finished
    if (on && !was.on) hands.again(raw)
    was.on = on
    if (on) {
      hands.fills = state.own!.fills
      const [x, y] = stick(raw.x, raw.y)
      legs.take({ x, y, sprint: isDown(raw, 'r2'), slow: isDown(raw, 'l2') })
      const message = hands.feel(raw, now, legs.on)
      if (message) tell({ ...message, me: legs.report() ?? undefined })
    }
    // the menus: up and down, and Cross for the one that's lit
    const open = menu.current
    const title = open?.getAttribute('aria-label') ?? null
    if (title !== was.menu) {
      was.menu = title
      was.since = now
    }
    if (!open) {
      if (down('options')) pause()
      return
    }
    const buttons = [...open.querySelectorAll<HTMLButtonElement>('button:enabled')]
    const at = buttons.indexOf(document.activeElement as HTMLButtonElement)
    const push = Math.abs(raw.y) > PUSHED ? Math.sign(raw.y) : 0
    const step = down('down') ? 1 : down('up') ? -1 : push !== was.pushed ? push : 0
    was.pushed = push
    if ((title === 'Half-time' || title === 'Full time') && now - was.since < WAITS) return
    if (step && buttons.length) buttons[(at + step + buttons.length) % buttons.length].focus()
    if (down('cross')) (buttons[at] ?? buttons[0])?.click()
    else if (down('options')) buttons[0]?.click()
  }, true)
  const keys = !pad
  const power = useCallback(() => (held.current.on ? (working.current?.power(performance.now())?.share ?? null) : null), [])

  // Nobody's looking, or nobody has hold of it: the match waits.
  useEffect(() => {
    const away = () => document.hidden && pause()
    document.addEventListener('visibilitychange', away)
    window.addEventListener('blur', pause)
    return () => {
      document.removeEventListener('visibilitychange', away)
      window.removeEventListener('blur', pause)
    }
  }, [pause])
  const [had, setHad] = useState(pad)
  const lost = !!had && !pad
  if (pad && pad !== had) setHad(pad)
  useEffect(() => {
    if (lost) pause()
  }, [lost, pause])

  const own = live?.own ?? null
  const me = own?.player ?? null
  const him = live?.status.players.find((p) => p.index === me)
  const leave = () => void navigate({ to: '/play' })
  const more = () => start.mutate(lastChoice() as PlayChoice, { onSuccess: ({ seed }) => void navigate({ to: '/play/match', search: { n: seed }, replace: true }) })

  if (error) {
    return (
      <Stack>
        <Alert color="red">{error}</Alert>
        <Button variant="default" onClick={leave}>
          Pick another match
        </Button>
      </Stack>
    )
  }
  const over = !!live && (ended || live.finished)
  const fresh = !!live && live.t < 0.05
  const goal = goalView.banner
  const card: ReactNode = !live ? null : over ? (
    <Menu title="Full time" at={menu}>
      <Score match={live} />
      {him && <Line him={him} rating={own?.rating ?? him.rating} />}
      <Button color="teal" size="md" loading={start.isPending} onClick={more}>
        Play again
      </Button>
      <Button variant="default" size="md" onClick={leave}>
        Change player or opponent
      </Button>
      <Button variant="default" size="md" onClick={() => void navigate({ to: '/' })}>
        Home
      </Button>
      {start.error && <Alert color="red">{start.error.message}</Alert>}
      <StatsPanel stats={live.stats} kits={live.kits} />
    </Menu>
  ) : live.atBreak ? (
    <Menu title="Half-time" at={menu}>
      <Score match={live} />
      {him && <Line him={him} rating={own?.rating ?? him.rating} />}
      <Button color="teal" size="md" onClick={() => send({ type: 'start_period' })}>
        Second half
      </Button>
      <StatsPanel stats={live.stats} kits={live.kits} />
    </Menu>
  ) : live.paused ? (
    <Menu title={fresh ? (him?.name ?? 'Ready?') : lost ? 'The controller has gone' : 'Paused'} at={menu}>
      {fresh && (
        <Text>
          {him?.position}, {him?.ovr} overall. {own?.plays === 'full' ? 'You play the whole match.' : 'You play the moments that matter.'} {keys ? 'No controller found, so the keyboard has it.' : ''}
        </Text>
      )}
      {lost && <Text>Turn it back on and press any button. The keyboard works meanwhile.</Text>}
      {!fresh && him && <Line him={him} rating={own?.rating ?? him.rating} />}
      <Button color="teal" size="md" onClick={() => send({ type: 'resume' })}>
        {fresh ? 'Kick off' : 'Carry on'}
      </Button>
      <Button variant="default" size="md" onClick={() => setHelp(!help)}>
        {help ? 'Hide the buttons' : 'Show the buttons'}
      </Button>
      {help && <ButtonGuide keys={keys} />}
      {ASSISTS.map(({ what, label, choices }) => (
        <Button
          key={what}
          variant="default"
          size="md"
          onClick={() => {
            const to = { ...helped, [what]: choices[(choices.indexOf(helped[what]) + 1) % choices.length] }
            setHelped(to)
            keepAssists(to)
            send({ type: 'assist', ...to })
          }}
        >
          {label} help: {HOW[helped[what]]}
        </Button>
      ))}
      <Button variant="default" size="md" onClick={() => setSettings({ guides: !guides })}>
        Aiming guides: {guides ? 'on' : 'off'}
      </Button>
      <Button variant="default" size="md" onClick={() => setSettings({ hints: !hints })}>
        Button hints: {hints ? 'on' : 'off'}
      </Button>
      {!keys && (
        <Button
          variant="default"
          size="md"
          onClick={() => {
            setSettings({ vibration: !vibration })
            haptic('medium')
          }}
        >
          Vibration: {vibration ? 'on' : 'off'}
        </Button>
      )}
      {!fresh && (
        <Button variant="default" size="md" onClick={() => send({ type: 'finish' })}>
          Skip to the result
        </Button>
      )}
      <Button variant="default" size="md" onClick={leave}>
        Leave
      </Button>
    </Menu>
  ) : null

  return (
    <div className="fs-live fs-play" data-layout="side">
      <div className="fs-live-score">
        <ScoreBar match={match} unseenGoalT={live?.finished ? null : goalView.unseenT} layout="side" />
      </div>
      <div className="fs-live-main">
        <div className="fs-live-picture" ref={picture}>
          <MatchView match={match} fixture={n} view="broadcast" debug={false} upright={false} selected={null} me={me} legs={legs} power={power} onSelect={noop} onGoalView={setGoalView} heightFor={() => picture.current?.clientHeight ?? 400} replay={null} onReplayOver={noop} onClip={noop} />
          <GoalBanner goal={over ? null : goal} live={live} />
          <LineNotice link={link} again={again} />
          {live && own && !card && (
            <>
              {own.stage === 'run_up' && (
                <div className="fs-play-word" role="status">
                  Moment {own.moment} · yours in {Math.ceil(own.starts_in)}
                </div>
              )}
              {own.called && !own.has_it && <div className="fs-play-word">{CALLS[own.called]}</div>}
              {own.off && <div className="fs-play-word">You’re off. The rest is played without you</div>}
              {hints && own.stage === 'on' && !live.restart && <Hints own={own} keys={keys} />}
            </>
          )}
          {him && !card && !goal && (
            <div className="fs-play-him">
              <Text span fw={700}>
                {him.short_name}
              </Text>
              {own?.said && (
                <div className="fs-play-said" key={own.said[0]} data-bad={own.said[2] < 0 || undefined}>
                  {own.said[1]} {own.said[2] < 0 ? '−' : '+'}
                  {Math.abs(own.said[2]).toFixed(1)}
                </div>
              )}
              <Text span className="fs-num" fz={20} aria-label="Match rating">
                {(own?.rating ?? him.rating).toFixed(1)}
              </Text>
              <div className="fs-play-energy" role="meter" aria-label="Energy" aria-valuenow={him.energy} aria-valuemin={0} aria-valuemax={100} data-low={him.energy < 40 || undefined}>
                <div style={{ width: `${him.energy}%` }} />
              </div>
            </div>
          )}
          {!card && (
            <div className="fs-play-corner">
              <SoundButton size={44} />
              <Button variant="default" radius="xl" h={44} onClick={pause}>
                Pause
              </Button>
            </div>
          )}
          {card}
        </div>
      </div>
    </div>
  )
}

const noop = () => undefined

function Menu({ title, at, children }: { title: string; at: React.RefObject<HTMLDivElement | null>; children: ReactNode }) {
  // the first of its buttons is ready for whoever has the keyboard or the controller
  useEffect(() => at.current?.querySelector<HTMLElement>('button')?.focus({ preventScroll: true }), [at, title])
  return (
    <div className="fs-play-veil">
      <div className="fs-play-menu" role="dialog" aria-label={title} ref={at}>
        <Text className="fs-num" fz={28} lh={1.1}>
          {title}
        </Text>
        {children}
      </div>
    </div>
  )
}

function Score({ match }: { match: { teams: { name: string }[]; score: [number, number] } }) {
  return (
    <Text fw={700} fz="lg">
      {match.teams[0].name} {match.score[0]} – {match.score[1]} {match.teams[1].name}
    </Text>
  )
}

/** How he has done. */
function Line({ him, rating }: { him: PlayerStatus; rating: number }) {
  const did: [string, string | number][] = [
    ['Rating', rating.toFixed(1)],
    ['Goals', him.goals],
    ['Assists', him.assists],
    ['Shots', him.shots],
    ['On target', him.on_target],
    ['Passes', him.passes],
    ['Completed', him.pass_pct === null ? '–' : `${him.pass_pct}%`],
    ['Tackles', him.tackles],
  ]
  return (
    <div className="fs-play-line">
      {did.map(([what, n]) => (
        <div key={what}>
          <Text className="fs-num" fz={22} lh={1}>
            {n}
          </Text>
          <Text size="xs" c="dimmed">
            {what}
          </Text>
        </div>
      ))}
    </div>
  )
}
