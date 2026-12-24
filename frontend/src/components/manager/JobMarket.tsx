import { Badge, Button, Card, Group, SegmentedControl, Stack, Text } from '@mantine/core'
import { useState } from 'react'

import { type Manager, type Vacancy, useApply, useWithdraw } from '../../api/manager'
import { longDate, money } from '../../lib/format'
import ClubLink from '../ClubLink'
import { chanceLabel } from './chance'

type Show = 'reach' | 'clubs' | 'college'

/** Clubs and programs without a manager. Those he has a chance at come first. */
export default function JobMarket({ me }: { me: Manager }) {
  const [show, setShow] = useState<Show>('reach')
  const apply = useApply()
  const withdraw = useWithdraw()
  const shown = me.vacancies.filter((v) =>
    show === 'reach' ? v.chance >= 0.1 || v.applied : show === 'college' ? v.college : !v.college,
  )
  const full = me.applications >= me.max_applications
  const error = apply.error ?? withdraw.error
  const offered = new Set(me.offers.map((o) => o.club.id))

  const action = (v: Vacancy) => {
    if (offered.has(v.club.id)) return <Text size="sm">Offer made</Text>
    if (v.refused) return <Text size="sm" c="dimmed">Ruled out for now</Text>
    if (v.applied)
      return (
        <Button variant="subtle" color="gray" disabled={withdraw.isPending} onClick={() => withdraw.mutate(v.club.id)}>
          Withdraw
        </Button>
      )
    return (
      <Button variant="default" disabled={full || apply.isPending} onClick={() => apply.mutate(v.club.id)} aria-label={`Apply to ${v.club.name}`}>
        Apply
      </Button>
    )
  }

  return (
    <Stack gap="sm">
      <Group justify="space-between">
        <SegmentedControl
          value={show}
          onChange={(v) => setShow(v as Show)}
          data={[
            { value: 'reach', label: 'Within reach' },
            { value: 'clubs', label: 'All clubs' },
            { value: 'college', label: 'All NCAA' },
          ]}
        />
        <Text size="sm" c="dimmed">
          {me.applications} of {me.max_applications} applications in
        </Text>
      </Group>
      {error && <Text c="red">{error.message}</Text>}
      {shown.length === 0 && (
        <Card withBorder>
          <Text c="dimmed">
            {show === 'reach' ? 'No open jobs within your reach right now. New ones come up on the first of each month.' : 'No open jobs here right now.'}
          </Text>
        </Card>
      )}
      {shown.map((v) => {
        const odds = chanceLabel(v.chance)
        return (
          <Card key={v.club.id} withBorder padding="sm">
            <Group justify="space-between" wrap="nowrap">
              <div style={{ minWidth: 0 }}>
                <Group gap="xs">
                  <Text fw={600}>
                    <ClubLink club={v.club} />
                  </Text>
                  <Badge variant="light" color={odds.color}>
                    {odds.label}
                  </Badge>
                </Group>
                <Text size="sm" c="dimmed">
                  {[v.college ? 'NCAA Division I' : v.league, `about ${money(v.salary_eur)} a year`, v.sacked ? 'last manager sacked' : 'last manager moved on'].filter(Boolean).join(' · ')}
                </Text>
                {v.applied && v.answer_by && <Text size="sm">Answer due by {longDate(v.answer_by)}</Text>}
              </div>
              {action(v)}
            </Group>
          </Card>
        )
      })}
    </Stack>
  )
}
