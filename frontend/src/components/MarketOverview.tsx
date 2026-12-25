import { Anchor, Badge, Button, Card, Loader, Stack, Table, Text } from '@mantine/core'
import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { useMarketOverview } from '../api/transfers'
import type { ClubRef } from '../api/types'
import { useDevice } from '../lib/device'
import { money, positionColor, shortDate } from '../lib/format'
import ClubLink from './ClubLink'

function PlayerLink({ player }: { player: ClubRef }) {
  const navigate = useNavigate()
  return (
    <Anchor size="sm" fw={500} onClick={() => void navigate({ to: '/players/$playerId', params: { playerId: String(player.id) } })}>
      {player.name}
    </Anchor>
  )
}

function Club({ club, fallback }: { club: ClubRef | null; fallback: string }) {
  return club ? <ClubLink club={club} /> : <Text span size="sm" c="dimmed">{fallback}</Text>
}

const STEP = 50

/** The season's biggest transfers anywhere, as many as he cares to read. */
export default function MarketOverview() {
  const { phone } = useDevice()
  const [limit, setLimit] = useState(STEP)
  const overview = useMarketOverview(limit)
  if (overview.isPending) return <Loader />
  if (!overview.data) return <Text c="red">{overview.error?.message}</Text>
  const o = overview.data
  const left = Math.min(o.total, 500) - o.biggest_transfers.length
  return (
    <Stack>
      <Text size="sm" c="dimmed">
        The biggest of {o.total.toLocaleString()} transfers for a fee in {o.season}
      </Text>
      <Card withBorder p={0}>
        <Table.ScrollContainer minWidth={phone ? 0 : 640}>
          <Table highlightOnHover striped>
            <Table.Thead>
              <Table.Tr>
                <Table.Th visibleFrom="sm">Date</Table.Th>
                <Table.Th>Player</Table.Th>
                <Table.Th visibleFrom="sm">Pos</Table.Th>
                <Table.Th ta="right">OVR</Table.Th>
                <Table.Th visibleFrom="sm">Move</Table.Th>
                <Table.Th ta="right">Fee</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {o.biggest_transfers.length === 0 && (
                <Table.Tr>
                  <Table.Td colSpan={6}>
                    <Text c="dimmed" size="sm">No transfers with a fee yet this season.</Text>
                  </Table.Td>
                </Table.Tr>
              )}
              {o.biggest_transfers.map((t, i) => (
                <Table.Tr key={`${t.player.id}-${i}`} fw={t.yours ? 600 : undefined}>
                  <Table.Td c="dimmed" visibleFrom="sm">{shortDate(t.date)}</Table.Td>
                  <Table.Td>
                    <PlayerLink player={t.player} />
                    <Text size="xs" c="dimmed" hiddenFrom="sm">
                      {shortDate(t.date)}{t.position ? ` · ${t.position}` : ''} · {t.from_club?.name ?? 'Free agent'} → {t.to_club?.name ?? 'released'}
                    </Text>
                  </Table.Td>
                  <Table.Td visibleFrom="sm">{t.position && <Badge size="sm" variant="light" color={positionColor(t.position)}>{t.position}</Badge>}</Table.Td>
                  <Table.Td ta="right" fw={700}>{t.overall ?? '–'}</Table.Td>
                  <Table.Td visibleFrom="sm">
                    <Club club={t.from_club} fallback="Free agent" /> → <Club club={t.to_club} fallback="released" />
                  </Table.Td>
                  <Table.Td ta="right" fw={600}>{money(t.fee_eur)}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      </Card>
      {left > 0 && (
        <Button variant="default" loading={overview.isPlaceholderData} onClick={() => setLimit((n) => n + STEP)} style={{ alignSelf: 'center' }}>
          Show {Math.min(STEP, left)} more
        </Button>
      )}
    </Stack>
  )
}
