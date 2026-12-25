import { ActionIcon, Card, Group, Loader, Table, Text } from '@mantine/core'
import { useNavigate } from '@tanstack/react-router'

import { useResults } from '../api/hooks'
import type { Fixture } from '../api/types'
import { longDate, score } from '../lib/format'
import { useUrlState } from '../lib/urlState'
import ClubLink from './ClubLink'

/** A competition's results, a match day at a time, with an arrow to the days either side. Opens on
 * the latest played. ``conference``: only a college conference's clubs. */
export default function ResultsByDay({ competition, season = null, conference, userId }: { competition: string; season?: number | null; conference?: string | null; userId?: number }) {
  const [day, setDay] = useUrlState<string | null>('day', null)
  const results = useResults(competition, day, season, conference)
  const data = results.data
  if (results.isPending) return <Loader size="sm" />
  if (!data) return <Text c="red">{results.error?.message}</Text>
  if (!data.day) return <Text c="dimmed">No matches yet this season.</Text>
  return (
    <Card withBorder padding="sm" aria-label={`${data.name} results`}>
      <Group justify="space-between" wrap="nowrap" mb={4}>
        <Step to={data.previous} label="Earlier results" mark="‹" onPick={setDay} />
        <Text fw={600} ta="center">
          {longDate(data.day)}
        </Text>
        <Step to={data.next} label="Later matches" mark="›" onPick={setDay} />
      </Group>
      <Table highlightOnHover>
        <Table.Tbody>
          {data.fixtures.map((f) => (
            <Match key={f.id} f={f} mine={userId === f.home.id || userId === f.away.id} />
          ))}
        </Table.Tbody>
      </Table>
    </Card>
  )
}

function Step({ to, label, mark, onPick }: { to: string | null; label: string; mark: string; onPick: (day: string) => void }) {
  return (
    <ActionIcon variant="light" size="lg" aria-label={label} disabled={!to} onClick={() => to && onPick(to)}>
      {mark}
    </ActionIcon>
  )
}

function Match({ f, mine }: { f: Fixture; mine: boolean }) {
  const navigate = useNavigate()
  const played = f.status === 'played'
  return (
    <Table.Tr
      fw={mine ? 700 : undefined}
      bg={mine ? 'var(--mantine-primary-color-light)' : undefined}
      style={{ cursor: played ? 'pointer' : undefined }}
      onClick={() => played && void navigate({ to: '/match/$fixtureId', params: { fixtureId: String(f.id) } })}
    >
      <Table.Td ta="right" w="42%">
        <ClubLink club={f.home} />
      </Table.Td>
      <Table.Td ta="center" style={{ whiteSpace: 'nowrap' }}>
        {played ? score(f) : 'v'}
      </Table.Td>
      <Table.Td w="42%">
        <ClubLink club={f.away} />
      </Table.Td>
    </Table.Tr>
  )
}
