import { Badge, Card, Grid, Group, Loader, SegmentedControl, SimpleGrid, Stack, Table, Text, Title, UnstyledButton } from '@mantine/core'
import { useNavigate, useParams } from '@tanstack/react-router'
import { useEffect, useMemo } from 'react'

import { useCareer, useClub, useClubPlayers } from '../api/hooks'
import BackButton from '../components/BackButton'
import type { ClubOverview, ClubPlayer, CollegeSeasonRecord, Fixture } from '../api/types'
import ClubHistoryCard from '../components/ClubHistoryCard'
import ClubLink from '../components/ClubLink'
import Overall from '../components/Overall'
import ResultBadge from '../components/ResultBadge'
import { money, ordinal, positionColor, score, shortDate, wage } from '../lib/format'
import { rememberPlayerList } from '../lib/playerList'
import { addRecent, careerKey } from '../lib/recent'
import { useDevice } from '../lib/device'
import { useUrlState } from '../lib/urlState'

type SortKey = 'position' | 'name' | 'age' | 'overall' | 'form' | 'appearances' | 'goals' | 'value_eur' | 'contract_end'

const GROUPS: Record<string, string[]> = {
  All: [],
  GK: ['GK'],
  DEF: ['CB', 'LB', 'RB', 'LWB', 'RWB'],
  MID: ['DM', 'CM', 'AM', 'LM', 'RM'],
  ATT: ['LW', 'RW', 'ST'],
}

const COLUMNS: { key: SortKey; label: string; numeric?: boolean }[] = [
  { key: 'position', label: 'Pos' },
  { key: 'name', label: 'Name' },
  { key: 'age', label: 'Age', numeric: true },
  { key: 'overall', label: 'OVR', numeric: true },
  { key: 'form', label: 'Form', numeric: true },
  { key: 'appearances', label: 'Apps', numeric: true },
  { key: 'goals', label: 'Goals', numeric: true },
  { key: 'value_eur', label: 'Value', numeric: true },
  { key: 'contract_end', label: 'Contract' },
]

const STATUS: Record<ClubPlayer['status'], { label: string; color: string } | null> = {
  available: null,
  injured: { label: 'INJ', color: 'red' },
  suspended: { label: 'SUS', color: 'orange' },
}

const PHONE_HIDDEN: SortKey[] = ['age', 'form', 'appearances', 'goals', 'contract_end']

export default function ClubPage() {
  const { clubId } = useParams({ from: '/clubs/$clubId' })
  const id = Number(clubId)
  const club = useClub(id)
  // Asked for along with the club, so its table isn't late.
  const players = useClubPlayers(id)
  // For the search, which offers the last ones looked at.
  const career = useCareer().data
  const seen = club.data
  useEffect(() => {
    if (career && seen && !seen.own_club) addRecent(careerKey(career), { kind: 'club', id: seen.club.id, name: seen.club.name, detail: [seen.competition?.name, seen.nation].filter(Boolean).join(' · ') })
  }, [career, seen])
  if (club.isPending) return <Loader />
  if (!club.data) return <Text c="red">{club.error?.message}</Text>
  const c = club.data

  return (
    <Stack>
      {!c.own_club && (
        <Group>
          <BackButton fallback="/league" />
        </Group>
      )}
      <Group justify="space-between" align="start">
        <div>
          <Group gap="xs">
            <Title order={2}>{c.club.name}</Title>
            {c.own_club && <Badge variant="light">Your club</Badge>}
          </Group>
          <Text c="dimmed">
            {[c.competition?.name, c.nation, c.stadium_name && `${c.stadium_name}${c.stadium_capacity ? ` (${c.stadium_capacity.toLocaleString('en-GB')})` : ''}`]
              .filter(Boolean)
              .join(' · ')}
          </Text>
        </div>
      </Group>

      {c.national ? (
        <SimpleGrid cols={{ base: 2, sm: 4 }}>
          <Fact label="World ranking" value={ordinal(c.national.rank)} note={`Elo ${c.national.elo}`} />
          <Fact label="Confederation" value={c.national.confederation} />
          <Fact label="Squad" value={`${c.squad_size} players`} note={`Average age ${c.average_age.toFixed(1)} · OVR ${c.average_overall.toFixed(1)}`} />
          <Fact label="Best player" value={c.top_players[0]?.name ?? '–'} note={c.top_players[0] ? `${c.top_players[0].position} · ${c.top_players[0].overall} OVR` : undefined} />
        </SimpleGrid>
      ) : c.college ? (
        <CollegeFacts r={c.college} squad={c} />
      ) : (
      <SimpleGrid cols={{ base: 2, sm: 4 }}>
        <Fact label="League position" value={c.position ? ordinal(c.position) : '–'} note={c.position ? `${c.points} pts from ${c.played} ${c.played === 1 ? 'game' : 'games'}` : 'Season not started'} />
        <Fact label="Squad" value={`${c.squad_size} players`} note={`Average age ${c.average_age.toFixed(1)} · OVR ${c.average_overall.toFixed(1)}`} />
        <Fact label="Manager" value={c.manager ?? '–'} note={c.own_club ? 'You' : 'Not yet in the game'} />
        <Fact label="Reputation" value={String(c.reputation)} />
        <Fact label="Wage bill" value={`${c.own_club ? '' : '≈ '}${wage(c.wage_bill_weekly_eur)}`} note={c.own_club ? undefined : 'Estimate'} />
        <Fact label="Budget" value={`${c.own_club ? '' : '≈ '}${money(c.budget_eur)}`} note={c.own_club ? 'For transfer fees and new wages this season' : 'From their accounts, rounded'} />
        <Fact label="Bank balance" value={`${c.own_club ? '' : '≈ '}${money(c.balance_eur)}`} note={c.own_club ? undefined : 'Rounded'} />
        <Fact label="Best player" value={c.top_players[0]?.name ?? '–'} note={c.top_players[0] ? `${c.top_players[0].position} · ${c.top_players[0].overall} OVR` : undefined} />
        <Fact
          label="Recent transfers"
          value={c.recent_transfers[0] ?? 'None yet'}
          note={c.recent_transfers.length > 1 ? c.recent_transfers.slice(1).join(' · ') : undefined}
        />
      </SimpleGrid>
      )}

      <Grid>
        <Grid.Col span={{ base: 12, md: 6 }}>
          <FixtureCard title="Recent results" fixtures={c.recent} clubId={id} empty="No matches played yet." />
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 6 }}>
          <FixtureCard title="Next fixtures" fixtures={c.upcoming} clubId={id} empty="No fixtures left this season." />
        </Grid.Col>
      </Grid>

      <ClubHistoryCard clubId={id} />

      {/* Your own squad has a page of its own, with more in it. */}
      {(!c.own_club || !!c.national) && <Squad players={players} />}
    </Stack>
  )
}

/** The club's players, seen from outside. */
function Squad({ players }: { players: ReturnType<typeof useClubPlayers> }) {
  const { phone } = useDevice()
  const navigate = useNavigate()
  const [group, setGroup] = useUrlState('group', 'All')
  const [sort, setSort] = useUrlState<{ key: SortKey; desc: boolean }>('sort', { key: 'position', desc: false })

  const rows = useMemo(() => {
    const list = (players.data ?? []).filter((p) => group === 'All' || GROUPS[group].includes(p.position))
    if (sort.key === 'position') return sort.desc ? [...list].reverse() : list
    const sorted = [...list].sort((a, b) => compare(a, b, sort.key))
    return sort.desc ? sorted.reverse() : sorted
  }, [players.data, group, sort])

  return (
    <>
      <Group justify="space-between">
        <Title order={3}>Squad</Title>
        <SegmentedControl value={group} onChange={setGroup} data={Object.keys(GROUPS)} />
      </Group>
      <Table.ScrollContainer minWidth={phone ? 0 : 760}>
        <Table highlightOnHover striped>
          <Table.Thead>
            <Table.Tr>
              {COLUMNS.map((col) => (
                <Table.Th key={col.key} ta={col.numeric ? 'right' : undefined} visibleFrom={PHONE_HIDDEN.includes(col.key) ? 'sm' : undefined}>
                  <UnstyledButton fw={600} fz="sm" onClick={() => setSort((s) => ({ key: col.key, desc: s.key === col.key ? !s.desc : !!col.numeric }))}>
                    {col.label}
                    {sort.key === col.key ? (sort.desc ? ' ▾' : ' ▴') : ''}
                  </UnstyledButton>
                </Table.Th>
              ))}
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {rows.map((p) => (
              <Table.Tr key={p.id} style={{ cursor: 'pointer' }} onClick={() => {
                rememberPlayerList(rows.map((r) => r.id))
                void navigate({ to: '/players/$playerId', params: { playerId: String(p.id) } })
              }}>
                <Table.Td>
                  <Badge color={positionColor(p.position)} variant="light" w={44}>
                    {p.position}
                  </Badge>
                </Table.Td>
                <Table.Td>
                  <Group gap={6} wrap="nowrap">
                    <div>
                      <Text size="sm" fw={500}>
                        {p.name}
                      </Text>
                      <Text size="xs" c="dimmed" hiddenFrom="sm">
                        {p.age}y · {p.appearances} apps · {p.goals} goals
                      </Text>
                    </div>
                    {STATUS[p.status] && (
                      <Badge color={STATUS[p.status]!.color} size="xs">
                        {STATUS[p.status]!.label}
                      </Badge>
                    )}
                  </Group>
                </Table.Td>
                <Table.Td ta="right" visibleFrom="sm">{p.age}</Table.Td>
                <Table.Td ta="right">
                  <Overall value={p.overall} trend={p.trend} />
                </Table.Td>
                <Table.Td ta="right" visibleFrom="sm">{p.form.toFixed(1)}</Table.Td>
                <Table.Td ta="right" visibleFrom="sm">{p.appearances}</Table.Td>
                <Table.Td ta="right" visibleFrom="sm">{p.goals}</Table.Td>
                <Table.Td ta="right">{money(p.value_eur)}</Table.Td>
                <Table.Td visibleFrom="sm">{p.contract_end.slice(0, 4)}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>
    </>
  )
}

function Fact({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <Card withBorder padding="sm">
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text fw={700} size="lg" lineClamp={1}>
        {value}
      </Text>
      {note && (
        <Text size="xs" c="dimmed">
          {note}
        </Text>
      )}
    </Card>
  )
}

function FixtureCard({ title, fixtures, clubId, empty }: { title: string; fixtures: Fixture[]; clubId: number; empty: string }) {
  const navigate = useNavigate()
  return (
    <Card withBorder padding="sm">
      <Text fw={600} mb={4}>
        {title}
      </Text>
      {fixtures.length === 0 ? (
        <Text size="sm" c="dimmed">
          {empty}
        </Text>
      ) : (
        <Table verticalSpacing={2}>
          <Table.Tbody>
            {fixtures.map((f) => {
              const home = f.home.id === clubId
              const opponent = home ? f.away : f.home
              const played = f.status === 'played'
              return (
                <Table.Tr
                  key={f.id}
                  style={{ cursor: played ? 'pointer' : undefined }}
                  onClick={() => played && void navigate({ to: '/match/$fixtureId', params: { fixtureId: String(f.id) } })}
                >
                  <Table.Td w={70}>{shortDate(f.date)}</Table.Td>
                  <Table.Td w={24}>{f.neutral ? 'N' : home ? 'H' : 'A'}</Table.Td>
                  <Table.Td>
                    <ClubLink club={opponent} />
                    <Text size="xs" c="dimmed">
                      {f.competition_name}
                    </Text>
                  </Table.Td>
                  <Table.Td ta="right">{played ? score(f) : ''}</Table.Td>
                  <Table.Td w={36}>
                    <ResultBadge fixture={f} clubId={clubId} />
                  </Table.Td>
                </Table.Tr>
              )
            })}
          </Table.Tbody>
        </Table>
      )}
    </Card>
  )
}

function compare(a: ClubPlayer, b: ClubPlayer, key: SortKey): number {
  const x = a[key]
  const y = b[key]
  if (typeof x === 'number' && typeof y === 'number') return x - y
  return String(x).localeCompare(String(y))
}

const TITLE_NAMES: Record<string, string> = {
  'regular season': 'Conference regular season',
  'conference tournament': 'Conference tournament',
  national: 'NCAA champions',
}

/** A college program's season: its record, conference finish, RPI, NCAA and All-Division runs. */
function CollegeFacts({ r, squad }: { r: CollegeSeasonRecord; squad: ClubOverview }) {
  const played = r.won + r.drawn + r.lost
  const lower = (r.division ?? 1) > 1
  const confPlayed = r.conference_won + r.conference_drawn + r.conference_lost
  return (
    <SimpleGrid cols={{ base: 2, sm: 4 }}>
      <Fact
        label={`${r.season} record`}
        value={played ? `${r.won}-${r.drawn}-${r.lost}` : '–'}
        note={played ? `W-D-L · goals ${r.goals_for}-${r.goals_against}` : 'No games yet'}
      />
      <Fact
        label={r.conference}
        value={r.conference_position ? `${ordinal(r.conference_position)} of ${r.conference_teams}` : '–'}
        note={confPlayed ? `${r.conference_won}-${r.conference_drawn}-${r.conference_lost} in conference · ${r.conference_points} pts` : 'No conference games yet'}
      />
      <Fact label={lower ? 'Division ranking' : 'RPI ranking'} value={r.rpi_rank ? ordinal(r.rpi_rank) : '–'} note={lower ? 'RPI, in its division' : 'Nationally'} />
      <Fact
        label={lower ? 'National tournament' : 'NCAA tournament'}
        value={!r.ncaa ? 'Not in it' : /champions$/i.test(r.ncaa) ? 'Champions' : r.ncaa.includes(': out') ? 'Knocked out' : 'Still in it'}
        note={r.ncaa && !/champions$/i.test(r.ncaa) ? r.ncaa.replace(/^(NCAA|National) tournament: |^In the (NCAA|national) tournament(: )?/, '') : undefined}
      />
      {r.all_division && (
        <Fact
          label="All-Division Tournament"
          value={/champions$/i.test(r.all_division) ? 'Champions' : r.all_division.includes(': out') ? 'Knocked out' : 'Still in it'}
          note={/champions$/i.test(r.all_division) ? 'The best team in college soccer' : r.all_division.replace(/^All-Division Tournament: /, '')}
        />
      )}
      <Fact
        label="Titles this season"
        value={r.titles.length ? String(r.titles.length) : 'None'}
        note={r.titles.length ? r.titles.map((t) => TITLE_NAMES[t] ?? t).join(' · ') : undefined}
      />
      <Fact label="Program" value={lower ? `Division ${r.division === 2 ? 'II' : 'III'}` : `Tier ${r.tier}`} note={lower ? 'NCAA, played with quick results' : `Prestige ${r.prestige.toFixed(0)}${r.prestige_facilities ? ` (+${r.prestige_facilities.toFixed(0)} facilities)` : ''}`} />
      <Fact label="Squad" value={`${squad.squad_size} players`} note={`Average age ${squad.average_age.toFixed(1)} · OVR ${squad.average_overall.toFixed(1)}`} />
      <Fact label="Best player" value={squad.top_players[0]?.name ?? '–'} note={squad.top_players[0] ? `${squad.top_players[0].position} · ${squad.top_players[0].overall} OVR` : undefined} />
    </SimpleGrid>
  )
}
