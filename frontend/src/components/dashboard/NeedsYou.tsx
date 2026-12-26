import { Card, Text, UnstyledButton } from '@mantine/core'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'

import { useNextSeason } from '../../api/americas'
import { useSavedUpdates } from '../../api/findPlayers'
import { useFinances, useMyNation, useSquad, useTactics } from '../../api/hooks'
import { useManager } from '../../api/manager'
import { useGodPlayer, useRecruiting } from '../../api/recruiting'
import { useBids, useExpiring } from '../../api/transfers'
import type { Career, SquadPlayer } from '../../api/types'
import { careerKind } from '../../lib/career'
import { daysBetween, money, shortDate } from '../../lib/format'
import { payAgainst } from '../manager/savings'

// "Needs you" on Home: what is waiting for a decision, the most pressing first, each a tap from
// where it's made. Nothing here is news: it goes once it's dealt with.

const SHOWN = 4
const TIRED = 80 // condition under this is worth a change, close to a match
const NEW_JOB = 14 // days a job counts as new
const FAIR = 0.3 // the chance at which one is worth telling him about
const CONTRACT_DAYS = 200 // contracts running out within this are worth a look

interface Todo {
  key: string
  tone: 'red' | 'orange' | 'blue' | 'gray'
  title: string
  detail?: string
  to: string
  search?: Record<string, string>
}

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`
const names = (list: string[]) => (list.length > 3 ? `${list.slice(0, 3).join(', ')} and ${list.length - 3} more` : list.join(', '))

function out(p: SquadPlayer): string {
  return p.injury ? `${p.short_name} (${p.injury.toLowerCase()}${p.injured_until ? `, back ${shortDate(p.injured_until)}` : ''})` : `${p.short_name} (suspended)`
}

/** The to-dos of this career. `nation`: the next match is the country's. */
function useTodos(career: Career, nation: boolean): Todo[] {
  const kind = careerKind(career)
  const hasClub = kind !== 'nation'
  const college = kind === 'college'
  const squad = useSquad(hasClub ? career.club.id : undefined).data ?? []
  const tactics = useTactics(hasClub ? 'club' : 'nation').data
  const bids = useBids(kind === 'club').data ?? []
  const contracts = useExpiring(kind === 'club').data ?? []
  const finances = useFinances(kind === 'club').data
  const recruiting = useRecruiting(college).data
  const special = useGodPlayer(college).data
  const outlook = useNextSeason(college).data
  const me = useManager().data
  const country = useMyNation(!!career.nation || !hasClub).data
  const saved = useSavedUpdates().data

  const todos: Todo[] = []
  const matchIn = career.next_fixture ? daysBetween(career.date, career.next_fixture.date) : null
  const starters = new Set((tactics?.starters ?? []).map((s) => s.player_id))

  if (bids.length > 0) {
    const [first] = bids
    todos.push({
      key: 'bids',
      tone: 'orange',
      title: bids.length === 1 ? `${first.bidder.name} want ${first.player.name}` : `${bids.length} offers for your players`,
      detail: `Answer by ${shortDate(bids.map((b) => b.expires).sort()[0])}`,
      to: '/transfers',
      search: { tab: 'bids' },
    })
  }
  if (saved && saved.unread > 0) {
    const [latest] = saved.lines
    todos.push({
      key: 'saved',
      tone: 'blue',
      title: saved.unread === 1 ? 'News of a player you saved' : `${saved.unread} pieces of news of players you saved`,
      detail: latest.text[0].toUpperCase() + latest.text.slice(1),
      to: kind === 'club' ? '/transfers' : '/players',
      search: { tab: kind === 'club' ? 'shortlist' : 'saved' },
    })
  }
  const jobs = me?.offers.filter((o) => !o.renewal) ?? []
  if (jobs.length > 0) {
    const until = `Answer by ${shortDate(jobs.map((o) => o.until).sort()[0])}`
    todos.push({ key: 'job', tone: 'orange', title: jobs.length === 1 ? `${jobs[0].club.name} want you as manager` : `${jobs.length} clubs want you as manager`, detail: until, to: '/manager' })
  }
  const renewal = me?.offers.find((o) => o.renewal)
  if (renewal) todos.push({ key: 'renewal', tone: 'blue', title: 'Your club offers you a new contract', detail: `${money(renewal.salary_eur)} a year; answer by ${shortDate(renewal.until)}`, to: '/manager' })
  const better = (me?.vacancies ?? []).filter((v) => v.chance >= FAIR && !v.applied && !v.refused && payAgainst(v.salary_eur, me!.salary_eur) === 1 && !me!.offers.some((o) => o.club.id === v.club.id) && daysBetween(v.opened, career.date) <= NEW_JOB)
  if (better.length > 0)
    todos.push({ key: 'openings', tone: 'gray', title: `${plural(better.length, 'better-paid job')} within your reach`, detail: names([...better].sort((a, b) => b.salary_eur - a.salary_eur).map((v) => v.club.name)), to: '/manager', search: { tab: 'jobs' } })
  if (me && !me.course) {
    const affordable = me.skills.filter((s) => s.cost_eur !== null && s.cost_eur <= me.savings_eur)
    if (affordable.length > 0) todos.push({ key: 'course', tone: 'gray', title: 'You can afford a coaching course', detail: names(affordable.map((s) => s.name)), to: '/manager' })
  }
  if (country?.club_offers?.length && !hasClub) {
    todos.push({ key: 'jobs', tone: 'orange', title: plural(country.club_offers.length, 'club wants you', 'clubs want you'), detail: names(country.club_offers.map((o) => o.club.name)), to: '/international', search: { tab: 'mine' } })
  }
  if (country?.team && (nation || !hasClub)) {
    const called = country.players.filter((p) => p.selected)
    const missing = called.filter((p) => p.injured || (country.next_competitive && (p.banned ?? 0) > 0))
    if (missing.length > 0)
      todos.push({ key: 'called', tone: 'red', title: `${plural(missing.length, 'player')} called up can’t play`, detail: names(missing.map((p) => p.name)), to: '/international', search: { tab: 'mine' } })
    if (called.length > 0 && called.length < country.squad_size)
      todos.push({ key: 'places', tone: 'blue', title: `${plural(country.squad_size - called.length, 'place')} left in ${country.team.name}’s squad`, detail: `${called.length} of ${country.squad_size} called up`, to: '/international', search: { tab: 'mine' } })
  }
  const missing = squad.filter((p) => p.injury || p.suspended > 0)
  if (missing.length > 0) {
    const inTeam = missing.filter((p) => starters.has(p.id))
    todos.push(
      inTeam.length > 0
        ? { key: 'out', tone: 'red', title: `${plural(inTeam.length, 'starter')} can’t play`, detail: names([...inTeam, ...missing.filter((p) => !inTeam.includes(p))].map(out)), to: '/tactics' }
        : { key: 'out', tone: 'gray', title: `${plural(missing.length, 'player is', 'players are')} out`, detail: names(missing.map(out)), to: '/squad' },
    )
  }
  const tired = (tactics?.starters ?? []).filter((s) => s.available && s.condition < TIRED)
  if (tired.length > 0 && matchIn !== null && matchIn <= 3 && !nation) {
    todos.push({ key: 'tired', tone: 'orange', title: `${plural(tired.length, 'starter is', 'starters are')} tired`, detail: names(tired.map((s) => `${s.name} ${s.condition}%`)), to: '/tactics' })
  }
  if (recruiting && (recruiting.phase === 'open' || recruiting.phase === 'late')) {
    const places = recruiting.places - recruiting.returning - recruiting.class_count
    const left = Math.max(0, recruiting.funding - recruiting.returning_money - recruiting.class_money)
    const until = recruiting.phase === 'open' ? `signing day ${shortDate(recruiting.signing_day)}` : `the class closes ${shortDate(recruiting.close)}`
    if (recruiting.targets === 0) todos.push({ key: 'targets', tone: 'orange', title: 'Pick your recruiting targets', detail: `Your staff have nobody to work on; ${until}`, to: '/recruiting' })
    else if (places > 0) todos.push({ key: 'class', tone: 'blue', title: `${plural(places, 'roster place')} to fill`, detail: `${left.toFixed(1)} scholarships left; ${until}`, to: '/recruiting', search: { tab: 'targets' } })
  }
  if (special?.available) todos.push({ key: 'special', tone: 'blue', title: 'You can sign an OP player', detail: 'A freshman with a pro’s ratings', to: '/recruiting' })
  if (outlook && outlook.may_leave > 0) {
    todos.push({ key: 'leaving', tone: 'orange', title: `${plural(outlook.may_leave, 'player')} may leave early for the draft`, detail: 'Ask them to stay', to: '/squad', search: { view: 'next' } })
  }
  if (finances && finances.balance_eur < 0) todos.push({ key: 'debt', tone: 'red', title: 'The club is in debt', detail: 'No budget next season unless it recovers', to: '/finances' })
  if (finances?.board?.confidence != null && finances.board.confidence < 30)
    todos.push({ key: 'board', tone: 'red', title: 'The board is losing faith in you', detail: `Confidence ${finances.board.confidence} of 100`, to: '/finances' })
  const ending = contracts.filter((c) => daysBetween(career.date, c.end_date) <= CONTRACT_DAYS)
  if (ending.length > 0) {
    todos.push({ key: 'contracts', tone: 'blue', title: `${plural(ending.length, 'contract')} running out`, detail: names([...ending].sort((a, b) => b.overall - a.overall).map((c) => c.name)), to: '/transfers', search: { tab: 'contracts' } })
  }
  const order = { red: 0, orange: 1, blue: 2, gray: 3 }
  return todos.sort((a, b) => order[a.tone] - order[b.tone])
}

export default function NeedsYou({ career, nation }: { career: Career; nation: boolean }) {
  const todos = useTodos(career, nation)
  const [all, setAll] = useState(false)
  const shown = all ? todos : todos.slice(0, SHOWN)
  return (
    <Card component="section" aria-label="Needs you" withBorder h="100%" padding="md">
      <div className="fs-panel-head">
        <h2>Needs you</h2>
        {todos.length > 0 && <span className="fs-count">{todos.length}</span>}
      </div>
      {todos.length === 0 && (
        <Text size="sm" c="dimmed" py="xs">
          Nothing right now. Press Continue when you’re ready.
        </Text>
      )}
      {shown.map((t) => (
        <Link key={t.key} to={t.to as never} search={(t.search ?? {}) as never} className="fs-todo" data-tone={t.tone}>
          <span className="fs-todo-text">
            <b>{t.title}</b>
            {t.detail && <small>{t.detail}</small>}
          </span>
          <span aria-hidden className="fs-todo-go">
            ›
          </span>
        </Link>
      ))}
      {todos.length > shown.length && (
        <UnstyledButton className="fs-todo-more" onClick={() => setAll(true)}>
          {todos.length - shown.length} more
        </UnstyledButton>
      )}
    </Card>
  )
}
