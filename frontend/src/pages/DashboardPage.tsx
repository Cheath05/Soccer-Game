import { Badge, Button, Card, Grid, Group, Stack, Text, VisuallyHidden } from '@mantine/core'
import { Link, useNavigate } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import { useConferences, useNextSeason, wdl } from '../api/americas'
import { useCareer, useFinances, useInternational, useMyNation, useTable } from '../api/hooks'
import { useProgram } from '../api/program'
import { useRecruiting } from '../api/recruiting'
import type { Career, Fixture } from '../api/types'
import { Crest } from '../components/Crest'
import NeedsYou from '../components/dashboard/NeedsYou'
import Panel, { Empty, Figures } from '../components/dashboard/Panel'
import RankTag from '../components/RankTag'
import ResultBadge from '../components/ResultBadge'
import { careerKind } from '../lib/career'
import { confidenceColor, daysBetween, longDate, money, ordinal, score, shortDate, stageLabel } from '../lib/format'

/** Home: the next match and what needs the manager, then how it's going in three cards that each
 * open the page with the rest. */
export default function DashboardPage() {
  const career = useCareer().data
  if (!career) return null
  const kind = careerKind(career)
  const next = career.next_fixture
  const nationId = kind === 'nation' ? career.club.id : career.nation?.id
  // The next match is the national team's (an international window): Home is about the country,
  // not the club, until it's over.
  const nation = kind === 'nation' || (nationId !== undefined && !!next && (next.home.id === nationId || next.away.id === nationId))

  return (
    <Stack gap="md">
      <VisuallyHidden component="h1">Home</VisuallyHidden>
      <Grid gap="md">
        <Grid.Col span={{ base: 12, md: 7 }}>
          <NextMatch career={career} nation={nation} />
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <NeedsYou career={career} nation={nation} />
        </Grid.Col>
        {nation && nationId !== undefined ? (
          <>
            <Third>
              <CountryPanel />
            </Third>
            <Third>
              <NationResults teamId={nationId} />
            </Third>
            <Third>
              <NationFixtures teamId={nationId} />
            </Third>
          </>
        ) : (
          <>
            <Third>{kind === 'college' ? <ConferencePanel career={career} /> : <LeaguePanel career={career} />}</Third>
            <Third>
              <Panel title="Results" to="/fixtures">
                <Results fixtures={career.recent} teamId={career.club.id} />
              </Panel>
            </Third>
            <Third>{kind === 'college' ? <ProgramPanel career={career} /> : <MoneyPanel />}</Third>
          </>
        )}
      </Grid>
    </Stack>
  )
}

function Third({ children }: { children: ReactNode }) {
  return <Grid.Col span={{ base: 12, sm: 6, lg: 4 }}>{children}</Grid.Col>
}

function NextMatch({ career, nation }: { career: Career; nation: boolean }) {
  const navigate = useNavigate()
  const next = career.next_fixture
  const today = next?.date === career.date
  const days = next ? daysBetween(career.date, next.date) : null
  const mine = (id: number) => id === career.club.id || id === career.nation?.id
  return (
    <Card component="section" aria-label="Next match" className="fs-hero" data-matchday={today || undefined} padding="lg" h="100%">
      <Group justify="space-between" align="center">
        <span className="fs-label">{today ? 'Match day' : 'Next match'}</span>
        {next && !today && (
          <Badge variant="light" color="gray">
            in {days} {days === 1 ? 'day' : 'days'}
          </Badge>
        )}
      </Group>
      {next ? (
        <Stack justify="space-between" style={{ flex: 1 }} gap="md" mt="md">
          <Group justify="space-between" align="flex-start" wrap="nowrap" gap="xs">
            <Side id={next.home.id} name={next.home.name} mine={mine(next.home.id)} />
            <Text className="fs-num" fz={26} c="dimmed" pt={14}>
              V
            </Text>
            <Side id={next.away.id} name={next.away.name} mine={mine(next.away.id)} />
          </Group>
          <Text size="sm" c="dimmed" ta="center">
            {longDate(next.date)} · {next.competition_name} · {stageLabel(next.stage, next.round, next.tie, next.leg, next.stage_name)}
          </Text>
          {today ? (
            <Button fullWidth size="md" color="orange" onClick={() => void navigate({ to: '/matchday' })}>
              Go to match day
            </Button>
          ) : (
            <Button variant="default" mx="auto" onClick={() => void navigate({ to: '/tactics', search: nation && career.nation && !career.nation_only ? { team: 'nation' } : {} })}>
              Set up the team
            </Button>
          )}
          <Text size="sm" ta="center">
            <Link to="/play" className="fs-accent">
              Play a match as one of your players
            </Link>
          </Text>
        </Stack>
      ) : (
        <Text mt="xs" c="dimmed">
          {nation ? 'Nothing scheduled yet. Continue moves on to the next international window.' : 'No fixtures scheduled.'}
        </Text>
      )}
    </Card>
  )
}

function Side({ id, name, mine }: { id: number; name: string; mine: boolean }) {
  return (
    <Stack align="center" gap={8} style={{ flex: 1, minWidth: 0 }}>
      <Crest name={name} size={56} mine={mine} />
      <Text className="fs-num" fz={20} lh={1.1} ta="center" tt="uppercase" lineClamp={2} c={mine ? undefined : 'dark.1'}>
        <RankTag clubId={id} />
        {name}
      </Text>
    </Stack>
  )
}

function LeaguePanel({ career }: { career: Career }) {
  const table = useTable(career.competition?.key)
  return <Standing title={career.competition?.name ?? 'League'} to="/league" position={career.position} rows={table.data?.rows ?? []} clubId={career.club.id} />
}

function ConferencePanel({ career }: { career: Career }) {
  const conference = useConferences(true).data?.find((c) => c.key === career.college?.conference)
  const rows = (conference?.rows ?? []).map((r) => ({ position: r.position, club: r.club, played: r.played, goal_difference: r.goals_for - r.goals_against, points: r.points }))
  return <Standing title={career.college?.conference_name ?? 'Conference'} to="/college" search={{ tab: 'tables' }} position={career.position} rows={rows} clubId={career.club.id} />
}

interface Row {
  position: number
  club: { id: number; name: string }
  played: number
  goal_difference: number
  points: number
}

/** The table around the user's club: five places of it. */
function Standing({ title, to, search, position, rows, clubId }: { title: string; to: string; search?: Record<string, string>; position: number | null; rows: Row[]; clubId: number }) {
  const at = rows.findIndex((r) => r.club.id === clubId)
  const from = Math.max(0, Math.min(at - 2, rows.length - 5))
  return (
    <Panel
      title={title}
      to={to}
      search={search}
      right={
        position && (
          <Text className="fs-num fs-accent" fz={22} lh={1}>
            {ordinal(position)}
          </Text>
        )
      }
    >
      <table className="fs-standing">
        <thead>
          <tr>
            <th scope="col" aria-label="Place" />
            <th scope="col" aria-label="Team" />
            <th scope="col">P</th>
            <th scope="col">GD</th>
            <th scope="col">Pts</th>
          </tr>
        </thead>
        <tbody>
          {rows.slice(from, from + 5).map((r) => (
            <tr key={r.club.id} data-mine={r.club.id === clubId || undefined}>
              <td className="fs-num">{r.position}</td>
              <td>{r.club.name}</td>
              <td>{r.played}</td>
              <td>{r.goal_difference > 0 ? `+${r.goal_difference}` : r.goal_difference}</td>
              <td className="fs-num">{r.points}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  )
}

function Results({ fixtures, teamId }: { fixtures: Fixture[]; teamId: number }) {
  if (fixtures.length === 0) return <Empty>No matches played yet.</Empty>
  return fixtures.slice(0, 5).map((f) => {
    const home = f.home.id === teamId
    const opponent = home ? f.away : f.home
    return (
      <Link key={f.id} to="/match/$fixtureId" params={{ fixtureId: String(f.id) }} className="fs-result">
        <ResultBadge fixture={f} clubId={teamId} />
        <span className="fs-result-text">
          <b>
            <RankTag clubId={opponent.id} />
            {opponent.name} <span>({f.neutral ? 'N' : home ? 'H' : 'A'})</span>
          </b>
          <small>
            {shortDate(f.date)} · {f.competition_name}
          </small>
        </span>
        <Text span className="fs-num" fz={20} style={{ whiteSpace: 'nowrap' }}>
          {score(f)}
        </Text>
      </Link>
    )
  })
}

function MoneyPanel() {
  const f = useFinances().data
  if (!f) return null
  return (
    <Panel title="Finances" to="/finances">
      <Figures
        rows={[
          { label: 'Transfer budget', value: money(f.budget_eur) },
          { label: 'Balance', value: money(f.balance_eur), color: f.balance_eur < 0 ? 'red.5' : undefined },
          { label: 'Each month', value: money(f.monthly.profit_eur), color: f.monthly.profit_eur < 0 ? 'red.5' : 'teal' },
          ...(f.board ? [{ label: 'The board', value: f.board.mood, color: confidenceColor(f.board.confidence) }] : []),
        ]}
      />
    </Panel>
  )
}

function ProgramPanel({ career }: { career: Career }) {
  const college = career.college!
  const record = useConferences(true)
    .data?.find((c) => c.key === college.conference)
    ?.rows.find((r) => r.club.id === career.club.id)?.overall
  const recruiting = useRecruiting(true).data
  const outlook = useNextSeason(true).data
  const program = useProgram(college.mode === 'builder').data
  return (
    <Panel title="Your program" to="/program">
      <Figures
        rows={[
          { label: 'Season record', value: wdl(record) },
          { label: 'RPI rank', value: college.rpi_rank ? ordinal(college.rpi_rank) : '–' },
          { label: 'Prestige', value: `${college.prestige}` },
          ...(program?.mode === 'builder' ? [{ label: 'Balance', value: money(program.balance_eur), color: program.balance_eur < 0 ? 'red.5' : undefined }] : []),
          ...(recruiting ? [{ label: 'Next class', value: `${recruiting.class_count} signed` }] : []),
          ...(outlook ? [{ label: 'Next season’s roster', value: `${outlook.staying + outlook.joining} of ${outlook.roster_max}` }] : []),
        ]}
      />
    </Panel>
  )
}

/** The country: its world ranking, squad and place on the road to the World Cup. */
function CountryPanel() {
  const mine = useMyNation().data
  const ranked = useInternational().data?.teams.find((t) => t.code === mine?.code)
  if (!mine?.team) return null
  return (
    <Panel title={mine.team.name} to="/international" search={{ tab: 'mine' }}>
      <Figures
        rows={[
          { label: 'World rank', value: ranked ? ordinal(ranked.rank) : '–' },
          { label: 'Elo rating', value: ranked ? `${Math.round(ranked.elo)}` : '–' },
          { label: 'Called up', value: `${mine.players.filter((p) => p.selected).length} of ${mine.squad_size}` },
        ]}
      />
      {mine.world_cup && (
        <Text size="sm" mt="sm" c="dimmed">
          {mine.world_cup}
        </Text>
      )}
    </Panel>
  )
}

function NationResults({ teamId }: { teamId: number }) {
  return (
    <Panel title="Results" to="/fixtures">
      <Results fixtures={useMyNation().data?.recent ?? []} teamId={teamId} />
    </Panel>
  )
}

function NationFixtures({ teamId }: { teamId: number }) {
  const fixtures = useMyNation().data?.fixtures ?? []
  return (
    <Panel title="Coming up" to="/calendar">
      {fixtures.length === 0 && <Empty>Nothing else scheduled yet.</Empty>}
      {fixtures.slice(0, 5).map((f) => {
        const home = f.home.id === teamId
        return (
          <div key={f.id} className="fs-result">
            <span className="fs-result-text">
              <b>
                {home ? f.away.name : f.home.name} <span>({f.neutral ? 'N' : home ? 'H' : 'A'})</span>
              </b>
              <small>{f.competition_name}</small>
            </span>
            <Text span size="sm" c="dimmed" style={{ whiteSpace: 'nowrap' }}>
              {shortDate(f.date)}
            </Text>
          </div>
        )
      })}
    </Panel>
  )
}
