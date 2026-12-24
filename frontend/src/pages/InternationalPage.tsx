import { Badge, Card, Grid, Group, SegmentedControl, Stack, Table, Tabs, Text, TextInput, Title } from '@mantine/core'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'

import { useCareer, useInternational } from '../api/hooks'
import ClubLink from '../components/ClubLink'
import ClubWorldCup from '../components/ClubWorldCup'
import NationManager from '../components/NationManager'
import WorldCupQualifiers from '../components/WorldCupQualifiers'
import { foldText, longDate } from '../lib/format'
import { useUrlState } from '../lib/urlState'

const CONFEDERATIONS = ['All', 'UEFA', 'CONMEBOL', 'CONCACAF', 'AFC', 'CAF', 'OFC']
const SHOWN = 60

const TABS: Record<string, string> = { ranking: 'World rankings', wc: 'World Cup', cwc: 'Club World Cup', mine: 'My country' }

/** International football: every national team ranked by its Elo (World Football Elo, moving
 * with every international result), and the latest international matches. */
export default function InternationalPage() {
  const data = useInternational().data
  const career = useCareer().data
  // A national team's manager without a club opens on his country, and has each of these in his
  // menu; a club's manager with a country as well has it there under My country (lib/nav.ts).
  const only = !!career?.nation_only
  const country = only || !!career?.nation
  const [chosen, setTab] = useUrlState('tab', only ? 'mine' : 'ranking')
  const tab = TABS[chosen] ? chosen : 'ranking'
  const [confederation, setConfederation] = useState('All')
  const [search, setSearch] = useState('')
  if (!data) return null
  const needle = foldText(search.trim())
  const teams = data.teams.filter(
    (t) => (confederation === 'All' || t.confederation === confederation) && (!needle || foldText(t.team.name).includes(needle) || t.code.toLowerCase().includes(needle)),
  )
  const alone = only || (country && tab === 'mine') // one page, not a set of tabs
  return (
    <Stack>
      <Title order={2}>{!alone ? 'International' : only && tab === 'mine' ? 'Squad' : TABS[tab]}</Title>
      <Tabs value={tab} onChange={(v) => v && setTab(v)} keepMounted={false}>
        {!alone && (
          <Tabs.List mb="sm" className="fs-scroll-tabs">
            {Object.entries(TABS)
              .filter(([key]) => key !== 'mine' || !country)
              .map(([key, label]) => (
                <Tabs.Tab key={key} value={key}>
                  {key === 'mine' ? 'Manage a country' : label}
                </Tabs.Tab>
              ))}
          </Tabs.List>
        )}
        <Tabs.Panel value="mine">
          <NationManager />
        </Tabs.Panel>
        <Tabs.Panel value="cwc">
          <ClubWorldCup />
        </Tabs.Panel>
        <Tabs.Panel value="wc">
          <WorldCupQualifiers />
        </Tabs.Panel>
        <Tabs.Panel value="ranking">
      <Grid gap="md">
        <Grid.Col span={{ base: 12, lg: 7 }}>
          <Card withBorder padding="sm" aria-label="Ranking">
            <Group justify="space-between" mb="xs" gap="xs">
              <Text size="xs" c="dimmed">
                By Elo rating, which moves with every international result
              </Text>
              <TextInput size="xs" placeholder="Find a country" value={search} onChange={(e) => setSearch(e.currentTarget.value)} aria-label="Find a country" />
            </Group>
            <SegmentedControl size="xs" mb="xs" fullWidth value={confederation} onChange={setConfederation} data={CONFEDERATIONS} aria-label="Confederation" />
            <Table.ScrollContainer minWidth={0}>
              <Table highlightOnHover>
                <Table.Thead>
                  <Table.Tr>
                    <Table.Th w={40}>#</Table.Th>
                    <Table.Th>Team</Table.Th>
                    <Table.Th visibleFrom="sm">Confederation</Table.Th>
                    <Table.Th ta="right">Elo</Table.Th>
                    <Table.Th ta="right">+/−</Table.Th>
                  </Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                  {teams.slice(0, needle ? undefined : SHOWN).map((t) => (
                    <Table.Tr key={t.code}>
                      <Table.Td className="fs-num" c="dimmed">
                        {t.rank}
                      </Table.Td>
                      <Table.Td>
                        <ClubLink club={t.team} />
                      </Table.Td>
                      <Table.Td visibleFrom="sm">
                        <Badge size="sm" variant="light" color="gray">
                          {t.confederation}
                        </Badge>
                      </Table.Td>
                      <Table.Td ta="right" className="fs-num">
                        {t.elo}
                      </Table.Td>
                      <Table.Td ta="right" className="fs-num" c={t.change > 0 ? 'teal' : t.change < 0 ? 'red' : 'dimmed'}>
                        {t.change > 0 ? `+${t.change}` : t.change}
                      </Table.Td>
                    </Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
            </Table.ScrollContainer>
            {!needle && teams.length > SHOWN && (
              <Text size="xs" c="dimmed" mt="xs">
                The top {SHOWN} of {teams.length}: find a country to see the rest.
              </Text>
            )}
          </Card>
        </Grid.Col>
        <Grid.Col span={{ base: 12, lg: 5 }}>
          <Card withBorder padding="sm" aria-label="Latest results">
            <Title order={4} mb="xs">
              Latest results
            </Title>
            {data.results.length === 0 && (
              <Text size="sm" c="dimmed">
                No international matches yet: the first window is in September.
              </Text>
            )}
            <Stack gap={4}>
              {data.results.map((f) => (
                <Group key={f.id} justify="space-between" wrap="nowrap" className="fs-row">
                  <Text size="sm" truncate>
                    <ClubLink club={f.home} /> v <ClubLink club={f.away} />
                  </Text>
                  <Group gap="xs" wrap="nowrap">
                    <Text size="xs" c="dimmed" visibleFrom="sm">
                      {longDate(f.date)}
                    </Text>
                    <Link to="/match/$fixtureId" params={{ fixtureId: String(f.id) }}>
                      <Text className="fs-num" fw={600}>
                        {f.home_goals}–{f.away_goals}
                      </Text>
                    </Link>
                  </Group>
                </Group>
              ))}
            </Stack>
          </Card>
        </Grid.Col>
      </Grid>
        </Tabs.Panel>
      </Tabs>
    </Stack>
  )
}
