import { Card, Group, SimpleGrid, Stack, Text } from '@mantine/core'

import type { Manager } from '../../api/manager'
import { longDate, money } from '../../lib/format'
import ClubLink from '../ClubLink'

/** Where he's worked, and what's come in and gone out of his savings. */
export default function Record({ me }: { me: Manager }) {
  return (
    <SimpleGrid cols={{ base: 1, md: 2 }}>
      <Card withBorder>
        <Text fw={700} mb="xs">
          Clubs
        </Text>
        <Stack gap="sm">
          {me.spells.length === 0 && <Text c="dimmed">No club yet</Text>}
          {me.spells.map((s) => (
            <div key={`${s.club.id}-${s.start}`}>
              <ClubLink club={s.club} />
              <Text size="sm" c="dimmed">
                {longDate(s.start)} – {s.end ? longDate(s.end) : 'now'} · {s.played} played: {s.won} won, {s.drawn} drawn, {s.lost} lost
              </Text>
            </div>
          ))}
        </Stack>
      </Card>
      <Card withBorder>
        <Text fw={700} mb="xs">
          Savings
        </Text>
        <Stack gap={6}>
          {me.ledger.length === 0 && <Text c="dimmed">Your first pay comes on the first of the month</Text>}
          {me.ledger.map((m, i) => (
            <Group key={`${m.day}-${i}`} justify="space-between" wrap="nowrap">
              <Text size="sm" truncate>
                {longDate(m.day)} · {m.what}
              </Text>
              <Text size="sm" className="fs-num" c={m.amount_eur < 0 ? undefined : 'teal'}>
                {m.amount_eur < 0 ? '' : '+'}
                {money(m.amount_eur)}
              </Text>
            </Group>
          ))}
        </Stack>
      </Card>
    </SimpleGrid>
  )
}
