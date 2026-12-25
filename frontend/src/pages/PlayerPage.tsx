import { Badge, Box, Button, Card, Grid, Group, Loader, Modal, NumberInput, Progress, SegmentedControl, Select, SimpleGrid, Stack, Table, Tabs, Text, Title } from '@mantine/core'
import { useNavigate, useParams } from '@tanstack/react-router'
import { useEffect, useState } from 'react'

import { useCareer, useClubPlayers, useOfferRules, usePlayer, usePlayerSeasons, useReleasePlayer, useSetAskingPrice } from '../api/hooks'
import { type Training, useSetTraining, useTraining } from '../api/training'
import { type AvailabilityStatus, useAvailability, useSetAvailability } from '../api/transfers'
import BackButton from '../components/BackButton'
import PlayerActions from '../components/PlayerActions'
import { useAskToStay } from '../api/americas'
import type { CollegePlayerInfo, FamiliarityBand, PlayerSeasonLine, PositionRating } from '../api/types'
import AutoTrainingSwitch from '../components/AutoTrainingSwitch'
import { StyleTrainingCard } from '../components/StyleTraining'
import ClubLink from '../components/ClubLink'
import { SeasonChange } from '../components/SeasonChange'
import { useDevice } from '../lib/device'
import { recallPlayerList } from '../lib/playerList'
import { addRecent, careerKey } from '../lib/recent'
import { useUrlState } from '../lib/urlState'
import { CLASS_NAMES, scholarshipLabel } from '../lib/college'
import { CURRENCIES, attributeLabel, matchRatingColor, money, positionColor, ratingColor, toEuros, useCurrency, wage } from '../lib/format'

const GROUP_TITLES: Record<string, string> = {
  technical: 'Technical',
  mental: 'Mental',
  physical: 'Physical',
  defensive: 'Defending',
  goalkeeping: 'Goalkeeping',
}

export default function PlayerPage() {
  const { playerId } = useParams({ from: '/players/$playerId' })
  const { phone } = useDevice()
  const player = usePlayer(Number(playerId))
  const navigate = useNavigate()
  const [view, setView] = useUrlState('view', 'ability')
  const clubPlayers = useClubPlayers(player.data?.club?.id ?? 0)
  // The list he was opened from (the squad as sorted and filtered), else his club's squad.
  const remembered = recallPlayerList()
  const order = remembered.includes(Number(playerId)) ? remembered : (clubPlayers.data ?? []).map((c) => c.id)
  const at = order.indexOf(Number(playerId))
  const previous = at > 0 ? order[at - 1] : undefined
  const next = at >= 0 && at < order.length - 1 ? order[at + 1] : undefined
  const names = new Map((clubPlayers.data ?? []).map((c) => [c.id, c.name]))
  const go = (id: number | undefined) => {
    if (id !== undefined) void navigate({ to: '/players/$playerId', params: { playerId: String(id) }, search: (prev) => prev, replace: true })
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return
      if (target && (['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) || target.isContentEditable)) return
      if (document.querySelector('[role="dialog"]')) return
      if (event.key === 'ArrowLeft' && previous !== undefined) go(previous)
      else if (event.key === 'ArrowRight' && next !== undefined) go(next)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [previous, next])

  // For the search, which offers the last ones looked at (his own players are on Squad).
  const career = useCareer().data
  const seen = player.data
  useEffect(() => {
    if (career && seen && !seen.own_player) addRecent(careerKey(career), { kind: 'player', id: seen.id, name: seen.name, detail: `${seen.position} ${seen.overall} · ${seen.age}y · ${seen.club?.name ?? 'Free agent'}` })
  }, [career, seen])

  if (player.isPending) return <Loader />
  if (!player.data) return <Text c="red">{player.error?.message}</Text>
  const p = player.data
  const keeper = p.position === 'GK'
  const trains = p.own_player || !!p.trains_with_you
  const forSale = p.own_player && !p.college
  const views = [
    { value: 'ability', label: 'Ability' },
    { value: 'positions', label: trains ? 'Positions & training' : 'Positions' },
    ...(forSale ? [{ value: 'sale', label: 'For sale or loan' }] : []),
    { value: 'record', label: 'Record' },
  ]
  // The next player may not have the view the last one was on (another club's isn't for you to sell).
  const shown = views.some((v) => v.value === view) ? view : 'ability'
  const groups = keeper
    ? ['goalkeeping', 'physical', 'mental', 'technical']
    : ['technical', 'mental', 'physical', 'defensive']

  const actions = (
    <PlayerActions key={p.id} player={p}>
      {p.own_player && <ReleaseButton playerId={p.id} name={p.name} college={!!p.college} />}
    </PlayerActions>
  )

  return (
    <Stack>
      <Group justify="space-between">
        <BackButton fallback="/squad" />
        {order.length > 1 && (
          <Group gap="xs">
            <Button variant="default" size="compact-sm" disabled={previous === undefined} onClick={() => go(previous)} title={previous !== undefined ? names.get(previous) : undefined}>
              ‹ Previous
            </Button>
            <Text size="xs" c="dimmed">
              {at >= 0 ? `${at + 1} of ${order.length}` : ''}
            </Text>
            <Button variant="default" size="compact-sm" disabled={next === undefined} onClick={() => go(next)} title={next !== undefined ? names.get(next) : undefined}>
              Next ›
            </Button>
          </Group>
        )}
      </Group>
      <Group justify="space-between" align="start">
        <div>
          <Title order={2}>{p.name}</Title>
          <Text c="dimmed">
            {p.age} years · {p.nationality ?? 'Unknown'} · {p.club ? <ClubLink club={p.club} /> : p.retired ? 'Retired' : 'Free agent'}
          </Text>
          <Group gap={6} mt={6}>
            {Object.entries(p.familiarity)
              .filter(([, f]) => f >= 15)
              .sort((a, b) => b[1] - a[1])
              .map(([pos]) => (
                <Badge key={pos} color={positionColor(pos)} variant={pos === p.position ? 'filled' : 'light'}>
                  {pos}
                </Badge>
              ))}
          </Group>
          {!phone && <Box mt="md">{actions}</Box>}
        </div>
        <Group>
          <Group align="stretch" wrap="nowrap" gap="sm">
          <Card withBorder padding="sm" ta="center" miw={90}>
            <Text size="xs" c="dimmed">
              Overall
            </Text>
            <Text fz={32} fw={800} c={ratingColor(p.overall)}>
              {p.overall}
            </Text>
            {!!p.trend && (
              <Text size="xs" fw={600} c={p.trend > 0 ? 'green.7' : 'red.7'}>
                {p.trend > 0 ? '▲ Rising lately' : '▼ Falling lately'}
              </Text>
            )}
            {p.season_start_overall != null && (
              <Text size="xs" c="dimmed">
                Start of season {p.season_start_overall}
                {p.overall !== p.season_start_overall && (
                  <>
                    {' · '}
                    <SeasonChange start={p.season_start_overall} now={p.overall} />
                  </>
                )}
              </Text>
            )}
          </Card>
          <Card withBorder padding="sm" ta="center" miw={150}>
            <Text size="xs" c="dimmed">
              Potential (scouted)
            </Text>
            <Text fz={22} fw={700}>
              {p.potential.low === p.potential.high ? p.potential.low : `${p.potential.low}–${p.potential.high}`}
            </Text>
            <Text size="xs">{p.potential.label}</Text>
          </Card>
          </Group>
          {phone && actions}
        </Group>
      </Group>

      {p.own_player && p.college && p.college.class_year !== 'Sr' && (p.college.draft_risk || p.college.declared || p.college.stay_answer) && <DraftCard playerId={p.id} name={p.name} info={p.college} />}

      <Tabs value={shown} onChange={(v) => v && setView(v)} keepMounted={false}>
        <Tabs.List mb="md" className="fs-scroll-tabs">
          {views.map((v) => (
            <Tabs.Tab key={v.value} value={v.value}>
              {v.label}
            </Tabs.Tab>
          ))}
        </Tabs.List>
        <Tabs.Panel value="ability">
          <Stack>
      <Stack gap={4}>
        <SimpleGrid cols={{ base: 3, sm: 6 }}>
          {Object.entries(p.face).map(([k, v]) => {
            const key = (p.face_key ?? []).includes(k)
            return (
              <Card
                key={k}
                withBorder
                padding="xs"
                ta="center"
                style={key ? { borderColor: 'var(--mantine-primary-color-filled)' } : undefined}
              >
                <Text size="xs" c={key ? undefined : 'dimmed'} fw={key ? 700 : undefined}>
                  {k}
                </Text>
                <Text fw={700} fz="xl" c={ratingColor(v)}>
                  {v}
                </Text>
              </Card>
            )
          })}
        </SimpleGrid>
        <Text size="xs" c="dimmed">
          Outlined: what counts most for a {p.position}
        </Text>
      </Stack>

      <Grid>
        <Grid.Col span={{ base: 12, md: 8 }}>
          <SimpleGrid cols={{ base: 1, sm: 2 }}>
            {groups.map((g) => (
              <Card key={g} withBorder padding="sm">
                <Text fw={600} mb={4}>
                  {GROUP_TITLES[g]}
                </Text>
                {(p.attributes[g] ?? []).map((a) => (
                  <Group key={a.key} justify="space-between" gap={4}>
                    <Text size="sm">{attributeLabel(a.key)}</Text>
                    <Text size="sm" fw={700} c={ratingColor(a.value)}>
                      {a.value}
                    </Text>
                  </Group>
                ))}
              </Card>
            ))}
          </SimpleGrid>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 4 }}>
          <Stack>
            <Card withBorder padding="sm">
              <Text fw={600} mb={4}>
                Best roles
              </Text>
              {p.roles.map((r) => (
                <Group key={r.key} justify="space-between">
                  <Text size="sm">{r.name}</Text>
                  <Text size="sm" fw={700} c={ratingColor(r.rating)}>
                    {r.rating}
                  </Text>
                </Group>
              ))}
            </Card>
            <Card withBorder padding="sm">
              <Text fw={600} mb={4}>
                Details
              </Text>
              <Table verticalSpacing={2}>
                <Table.Tbody>
                  <Row label="Height" value={p.height_cm ? `${p.height_cm} cm` : '–'} />
                  <Row label="Weight" value={p.weight_kg ? `${p.weight_kg} kg` : '–'} />
                  <Row label="Foot" value={`${p.preferred_foot} (weak foot ${p.weak_foot}★)`} />
                  <Row label="Skill moves" value={`${p.skill_moves}★`} />
                  {p.college ? (
                    <>
                      <Row label="Class" value={`${CLASS_NAMES[p.college.class_year]}${p.college.declared ? ' · declared for the MLS SuperDraft' : ''}`} />
                      <Row label="Scholarship" value={scholarshipLabel(p.college.scholarship)} />
                      <Row label="Leaves" value={`after ${p.college.leaves}`} />
                    </>
                  ) : (
                    <>
                      <Row label="Value" value={money(p.value_eur)} />
                      {p.wage_weekly_eur !== null && <Row label="Wage" value={wage(p.wage_weekly_eur)} />}
                      <Row label="Contract" value={`until ${p.contract_end}`} />
                    </>
                  )}
                  {p.condition !== null && <Row label="Condition" value={`${p.condition}%`} />}
                  <Row label="Season" value={`${p.appearances} apps · ${p.goals} goals · ${p.assists} assists`} />
                  {p.average_rating !== null && <Row label="Avg rating" value={p.average_rating.toFixed(2)} />}
                </Table.Tbody>
              </Table>
            </Card>
            {p.traits.length > 0 && (
              <Card withBorder padding="sm">
                <Text fw={600} mb={4}>
                  Traits
                </Text>
                <Group gap={6}>
                  {p.traits.map((t) => (
                    <Badge key={t} variant="outline">
                      {t.replaceAll('_', ' ')}
                    </Badge>
                  ))}
                </Group>
              </Card>
            )}
          </Stack>
        </Grid.Col>
      </Grid>
          </Stack>
        </Tabs.Panel>
        <Tabs.Panel value="positions">
          <Stack>
            <PositionsCard playerId={p.id} ratings={p.position_ratings ?? []} own={trains} />
            {trains && <TrainingCard playerId={p.id} familiarity={p.familiarity} ratings={p.position_ratings ?? []} team={p.own_player ? 'club' : 'nation'} />}
            {trains && <StyleTrainingCard playerId={p.id} />}
          </Stack>
        </Tabs.Panel>
        <Tabs.Panel value="sale">{forSale && <AvailabilityCard playerId={p.id} value={p.value_eur} />}</Tabs.Panel>
        <Tabs.Panel value="record">
          <Stack>
            <SeasonRecord playerId={p.id} />
      {p.international && (
        <Card withBorder padding="sm" aria-label="International">
          <Title order={4} mb={4}>
            International
          </Title>
          <Text size="sm">
            <ClubLink club={p.international.team} />: {p.international.caps} {p.international.caps === 1 ? 'cap' : 'caps'}, {p.international.goals}{' '}
            {p.international.goals === 1 ? 'goal' : 'goals'}
            {p.international.in_squad ? ' · in the current squad' : ''}
          </Text>
          {p.international.home_based && (
            <Text size="xs" c="dimmed" mt={4}>
              He plays at home, for a club outside the leagues in the game, so he can’t be signed.
            </Text>
          )}
        </Card>
      )}
          </Stack>
        </Tabs.Panel>
      </Tabs>
    </Stack>
  )
}

/** The player's record season by season, the current one first: a line for each competition
 * and a total. A retired player keeps his. */
function SeasonRecord({ playerId }: { playerId: number }) {
  const { phone } = useDevice()
  const seasons = usePlayerSeasons(playerId).data
  if (!seasons) return null
  const cells = (line: PlayerSeasonLine) => (
    <>
      <Table.Td ta="right">{line.appearances}</Table.Td>
      <Table.Td ta="right" visibleFrom="sm">{line.starts}</Table.Td>
      <Table.Td ta="right" visibleFrom="sm">{line.minutes}</Table.Td>
      <Table.Td ta="right">{line.goals}</Table.Td>
      <Table.Td ta="right" visibleFrom="sm">{line.assists}</Table.Td>
      <Table.Td ta="right">
        {line.average_rating !== null && (
          <Text size="sm" fw={600} c={matchRatingColor(line.average_rating)} span>
            {line.average_rating.toFixed(2)}
          </Text>
        )}
      </Table.Td>
      <Table.Td ta="right" visibleFrom="sm">{line.yellow}</Table.Td>
      <Table.Td ta="right" visibleFrom="sm">{line.red}</Table.Td>
    </>
  )
  // A college player's seasons are at a school; one who has also played as a pro has both.
  const lines = seasons.flatMap((s) => s.lines)
  const schools = lines.filter((l) => l.school).length
  const clubTitle = schools === 0 ? 'Club' : schools === lines.length ? 'School' : 'Club / school'
  return (
    <Card withBorder padding="sm" aria-label="Seasons">
      <Title order={4} mb={4}>
        Seasons
      </Title>
      {seasons.length === 0 ? (
        <Text size="sm" c="dimmed">
          No matches played yet.
        </Text>
      ) : (
        <Table.ScrollContainer minWidth={phone ? 0 : 760}>
          <Table verticalSpacing={4}>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Season</Table.Th>
                <Table.Th>{clubTitle}</Table.Th>
                <Table.Th visibleFrom="sm">Competition</Table.Th>
                <Table.Th ta="right">Apps</Table.Th>
                <Table.Th ta="right" visibleFrom="sm">Starts</Table.Th>
                <Table.Th ta="right" visibleFrom="sm">Mins</Table.Th>
                <Table.Th ta="right">Goals</Table.Th>
                <Table.Th ta="right" visibleFrom="sm">Assists</Table.Th>
                <Table.Th ta="right">Rating</Table.Th>
                <Table.Th ta="right" visibleFrom="sm">YC</Table.Th>
                <Table.Th ta="right" visibleFrom="sm">RC</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {seasons.flatMap((s) => [
                ...s.lines.map((line, i) => (
                  <Table.Tr key={`${s.season_id}-${line.competition_key}-${line.club?.id}`}>
                    <Table.Td fw={600}>{i === 0 ? s.season : ''}</Table.Td>
                    <Table.Td>
                      {line.club ? <ClubLink club={line.club} /> : '–'}
                      <Text size="xs" c="dimmed" hiddenFrom="sm">{line.competition}</Text>
                    </Table.Td>
                    <Table.Td visibleFrom="sm">{line.competition}</Table.Td>
                    {cells(line)}
                  </Table.Tr>
                )),
                <Table.Tr key={`${s.season_id}-total`} fw={700} bg="var(--mantine-color-default-hover)">
                  <Table.Td>
                    <Text span inherit hiddenFrom="sm">Total</Text>
                  </Table.Td>
                  <Table.Td />
                  <Table.Td visibleFrom="sm">Total {s.season}</Table.Td>
                  {cells(s.total)}
                </Table.Tr>,
              ])}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      )}
    </Card>
  )
}

const TRAIN_POSITIONS = ['GK', 'CB', 'LB', 'RB', 'LWB', 'RWB', 'DM', 'CM', 'AM', 'LM', 'RM', 'LW', 'RW', 'ST']

const BAND_COLOR: Record<FamiliarityBand, string> = {
  natural: 'green',
  accomplished: 'teal',
  competent: 'yellow',
  awkward: 'orange',
  unconvincing: 'red',
}

/** Months until the position being trained is natural, from the training rate (at least 1). */
function monthsLeft(t: Training, familiarity: number): number | null {
  if (!t.position || t.rate_per_month <= 0) return null
  return Math.max(1, Math.ceil((t.natural - familiarity - t.progress) / t.rate_per_month))
}

const monthsText = (m: number) => `about ${m} ${m === 1 ? 'month' : 'months'} left`

/** His rating at every position, with the cost of not being natural there; on the user's own
 * players, a Train action on each position he isn't natural in. */
function PositionsCard({ playerId, ratings, own }: { playerId: number; ratings: PositionRating[]; own: boolean }) {
  const training = useTraining(playerId, own)
  const set = useSetTraining(playerId)
  const t = training.data
  return (
    <Card withBorder padding="sm" aria-label="Positions">
      <Title order={4} mb={4}>
        Positions
      </Title>
      <Text size="xs" c="dimmed" mb="xs">
        A player rates his full ability only in positions he&apos;s natural in (18+ familiarity). Elsewhere a familiarity penalty applies: accomplished −3%, competent −7%, awkward −15%.
      </Text>
      <Stack gap={6}>
        {ratings.map((r) => {
          const loss = r.full_rating - r.rating
          const trained = t?.position === r.position
          const have = t?.positions.find((x) => x.position === r.position)?.familiarity ?? r.familiarity
          const months = trained && t ? monthsLeft(t, have) : null
          return (
            <Group key={r.position} gap="xs" wrap="nowrap" align="center">
              <Badge color={positionColor(r.position)} variant={r.primary ? 'filled' : 'light'} w={52} style={{ flexShrink: 0 }} title={r.name}>
                {r.position}
              </Badge>
              <Text size="xs" c="dimmed" w={40} visibleFrom="sm">
                {r.primary ? 'Main' : ''}
              </Text>
              <Badge color={BAND_COLOR[r.band]} variant="light" w={126} style={{ flexShrink: 0 }}>
                {r.band}
              </Badge>
              <Text size="sm" style={{ flex: 1 }}>
                <Text span fw={700} c={ratingColor(r.rating)}>
                  {r.rating}
                </Text>
                {loss > 0 && (
                  <Text span c="dimmed">
                    {' '}
                    (−{loss})
                  </Text>
                )}
                {trained && (
                  <Text span size="xs" c="blue.7" fw={600} visibleFrom="sm">
                    {' '}
                    · training{months !== null ? `, ${monthsText(months)}` : ''}
                  </Text>
                )}
              </Text>
              <Progress value={Math.min(100, (r.familiarity / 18) * 100)} w={70} visibleFrom="sm" title={`Familiarity ${r.familiarity} of 18`} />
              <Text size="xs" c="dimmed" w={34} ta="right">
                {r.familiarity}/18
              </Text>
              {own && (
                <div style={{ width: 56, flexShrink: 0 }}>
                  {r.band !== 'natural' &&
                    (trained ? (
                      <Button size="compact-xs" variant="default" loading={set.isPending} onClick={() => set.mutate(null)}>
                        Stop
                      </Button>
                    ) : (
                      <Button size="compact-xs" loading={set.isPending} onClick={() => set.mutate(r.position)}>
                        Train
                      </Button>
                    ))}
                </div>
              )}
            </Group>
          )
        })}
      </Stack>
      {set.error && (
        <Text c="red" size="sm" mt="xs">
          {set.error.message}
        </Text>
      )}
    </Card>
  )
}

/** A college coach's underclassman who may leave early for the draft (or has declared): the
 * warning, and asking him to stay, once a season. */
function DraftCard({ playerId, name, info }: { playerId: number; name: string; info: CollegePlayerInfo }) {
  const ask = useAskToStay()
  const result = ask.data
  const answer = info.stay_answer
  const status = info.declared
    ? `${name} has declared for the MLS SuperDraft. He can still withdraw before the draft in January.`
    : info.draft_risk === 'likely'
      ? `${name} is likely to declare early for the MLS SuperDraft after the College Cup: as things stand he’d be one of the country’s top underclassmen.`
      : `${name} is on the draft watch: he could declare early for the MLS SuperDraft after the College Cup if he keeps progressing.`
  return (
    <Card withBorder padding="sm" aria-label="Draft" bg={info.declared || info.draft_risk === 'likely' ? 'var(--mantine-color-orange-light)' : undefined}>
      <Title order={4} mb={4}>
        Leaving early for the draft?
      </Title>
      <Text size="sm">{status}</Text>
      {answer === 'stays' || result?.stays ? (
        <Text size="sm" mt="xs" fw={600} c="teal">
          He has agreed to stay another season.
        </Text>
      ) : answer === 'leaving' || result?.stays === false ? (
        <Text size="sm" mt="xs" fw={600} c="orange">
          You asked him to stay: he has made up his mind to leave after this season.
        </Text>
      ) : info.stay_chance !== null && info.stay_chance !== undefined ? (
        <Group mt="xs" gap="sm">
          <Button size="xs" loading={ask.isPending} onClick={() => ask.mutate(playerId)}>
            Ask him to stay
          </Button>
          <Text size="xs" c="dimmed">
            About a {Math.round(info.stay_chance * 100)}% chance: more with more playing time and a bigger program, less the bigger a prospect he is{info.declared ? ' and now that he has declared' : ''}. You can ask once a season.
          </Text>
        </Group>
      ) : null}
      {ask.error && (
        <Text c="red" size="sm">
          {ask.error.message}
        </Text>
      )}
    </Card>
  )
}

/** Teach one of the user's players (his club's, or his national squad's) a new position, one at a
 * time. */
function TrainingCard({ playerId, familiarity, ratings, team }: { playerId: number; familiarity: Record<string, number>; ratings: PositionRating[]; team: 'club' | 'nation' }) {
  const training = useTraining(playerId, true)
  const set = useSetTraining(playerId)
  const [choice, setChoice] = useState<string | null>(null)
  const t = training.data
  if (!t) return null
  const fam = new Map<string, number>(Object.entries(familiarity))
  for (const row of t.positions) fam.set(row.position, row.familiarity)
  const options = TRAIN_POSITIONS.filter((pos) => (fam.get(pos) ?? 0) < t.natural)
  const current = t.position
  const have = current ? (fam.get(current) ?? 0) : 0
  const months = monthsLeft(t, have)
  const rating = (pos: string | null) => ratings.find((r) => r.position === pos)
  const now = rating(current)
  const picked = rating(choice)
  return (
    <Card withBorder padding="sm" aria-label="Position training">
      <Title order={4} mb={4}>
        Position training
      </Title>
      <Text size="xs" c="dimmed" mb="xs">
        Training works on one position at a time. When it finishes he is natural there, so he plays it at his full rating with no penalty, and you can then train another. It doesn&apos;t change his attributes.
      </Text>
      <Stack gap="xs">
        {current ? (
          <>
            <Group justify="space-between">
              <Text size="sm" fw={600}>
                Training {current}
              </Text>
              <Button size="compact-xs" variant="default" color="red" loading={set.isPending} onClick={() => set.mutate(null)}>
                Stop
              </Button>
            </Group>
            <Progress value={Math.round(t.progress * 100)} />
            <Text size="xs" c="dimmed">
              Familiarity {have} of {t.natural}
              {months !== null ? ` · ${monthsText(months)} until natural` : ''}
              {now ? ` · rates ${now.rating} there now, ${now.full_rating} when natural` : ''}
            </Text>
          </>
        ) : (
          <Text size="sm" c="dimmed">
            Not training a new position.
          </Text>
        )}
        <Group align="flex-end" gap="xs">
          <Select label={current ? 'Switch to' : 'Learn'} placeholder="Position" data={options} value={choice} onChange={setChoice} w={140} />
          <Button disabled={!choice} loading={set.isPending} onClick={() => choice && set.mutate(choice, { onSuccess: () => setChoice(null) })}>
            Train
          </Button>
          {picked && (
            <Text size="sm" c="dimmed">
              Rates {picked.rating} there now, {picked.full_rating} when natural
            </Text>
          )}
        </Group>
        {set.error && (
          <Text c="red" size="sm">
            {set.error.message}
          </Text>
        )}
        <AutoTrainingSwitch compact team={team} />
      </Stack>
    </Card>
  )
}

/** Not for sale, on the transfer list (clubs bid to buy him) or on the loan list (clubs ask to borrow him). */
function AvailabilityCard({ playerId, value }: { playerId: number; value: number }) {
  const availability = useAvailability().data
  const set = useSetAvailability()
  const status: AvailabilityStatus = availability?.transfer.includes(playerId) ? 'transfer' : availability?.loan.includes(playerId) ? 'loan' : 'none'
  const hint: Record<AvailabilityStatus, string> = {
    none: 'He stays with you. Clubs may still make an offer, which you can turn down.',
    transfer: 'Clubs bid to buy him. Offers arrive under Transfers, in Offers for your players, over the following days while the window is open.',
    loan: 'Clubs that need cover ask to borrow him for the season, at any age. Offers arrive under Transfers, in Offers for your players, while the window is open.',
  }
  return (
    <Card withBorder padding="sm" aria-label="Availability">
      <Title order={4} mb={4}>
        Up for sale, or up for loan
      </Title>
      <SegmentedControl
        value={status}
        disabled={!availability || set.isPending}
        onChange={(v) => set.mutate({ playerId, status: v as AvailabilityStatus })}
        data={[
          { value: 'none', label: 'Not for sale' },
          { value: 'transfer', label: 'Transfer list' },
          { value: 'loan', label: 'Loan list' },
        ]}
      />
      <Text size="xs" c="dimmed" mt={6}>
        {hint[status]}
      </Text>
      <AskingPrice playerId={playerId} value={value} />
      {set.error && (
        <Text c="red" size="sm">
          {set.error.message}
        </Text>
      )}
    </Card>
  )
}

/** The price you want for him: when transfer offers are answered for you (Settings), a bid at or
 * above it sells him and a lower one is countered at it. */
function AskingPrice({ playerId, value }: { playerId: number; value: number }) {
  const rules = useOfferRules().data
  const save = useSetAskingPrice()
  const current = rules?.asking_prices[String(playerId)] ?? null
  const [typed, setTyped] = useState<number | string>('')
  const { symbol, perEuro } = CURRENCIES[useCurrency()]
  const millions = (eur: number) => Math.round((eur * perEuro) / 100_000) / 10
  return (
    <Stack gap={4} mt="sm">
      <Text size="sm" fw={600}>
        Asking price: {current === null ? 'none' : money(current)}
      </Text>
      <Group gap="xs" align="flex-end" wrap="nowrap">
        <NumberInput
          aria-label="Asking price"
          size="xs"
          w={150}
          min={0.1}
          step={0.5}
          decimalScale={1}
          prefix={symbol}
          suffix="M"
          placeholder={`${symbol}${millions(value * 1.25)}M`}
          value={typed}
          onChange={setTyped}
        />
        <Button size="compact-sm" disabled={typed === '' || Number(typed) <= 0} loading={save.isPending} onClick={() => save.mutate({ playerId, feeEur: toEuros(Number(typed) * 1_000_000) }, { onSuccess: () => setTyped('') })}>
          Set
        </Button>
        {current !== null && (
          <Button size="compact-sm" variant="subtle" color="gray" disabled={save.isPending} onClick={() => save.mutate({ playerId, feeEur: null })}>
            Clear
          </Button>
        )}
      </Group>
      <Text size="xs" c="dimmed">
        His value is {money(value)}. {rules?.mode === 'auto' ? 'Offers are answered for you (Settings): a bid at or above this price sells him; a lower one is countered at it.' : 'Used when transfer offers are answered for you (Settings → Transfer offers).'}
      </Text>
      {save.error && (
        <Text c="red" size="sm">
          {save.error.message}
        </Text>
      )}
    </Stack>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <Table.Tr>
      <Table.Td c="dimmed">{label}</Table.Td>
      <Table.Td>{value}</Table.Td>
    </Table.Tr>
  )
}

function ReleaseButton({ playerId, name, college }: { playerId: number; name: string; college: boolean }) {
  const [opened, setOpened] = useState(false)
  const release = useReleasePlayer()
  return (
    <>
      <Button variant="subtle" color="red" size="xs" onClick={() => setOpened(true)}>
        Release
      </Button>
      <Modal opened={opened} onClose={() => setOpened(false)} title={`Release ${name}?`} centered>
        <Stack>
          <Text size="sm">
            {college
              ? 'He leaves your program today and turns pro as a free agent. His scholarship comes free for next season.'
              : 'His contract ends today and he leaves as a free agent: any club can sign him from the transfer market without a fee, yours included. Free agents nobody signs leave the professional game.'}
          </Text>
          {release.error && (
            <Text c="red" size="sm">
              {release.error.message}
            </Text>
          )}
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setOpened(false)}>
              Keep him
            </Button>
            <Button color="red" loading={release.isPending} onClick={() => release.mutate(playerId, { onSuccess: () => setOpened(false) })}>
              Release
            </Button>
          </Group>
        </Stack>
      </Modal>
    </>
  )
}
