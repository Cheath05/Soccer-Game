import { Badge, Button, Card, Group, Progress, Select, SimpleGrid, Stack, Text } from '@mantine/core'
import { useState } from 'react'

import { type Coach, type Coaches as Staff, useCoaches, useHireCoach, useLetCoachGo } from '../../api/manager'
import { money } from '../../lib/format'
import SandboxCard from '../SandboxCard'
import { Learners } from '../StyleTraining'

const TIER_COLORS = ['gray', 'blue', 'grape', 'yellow']
const percent = (share: number) => `${Math.round(100 * share)}%`

/** What a coach is good for: his styles, how far he can take a side in each, and his price. */
function About({ coach }: { coach: Coach }) {
  return (
    <>
      <Group justify="space-between" wrap="nowrap" align="flex-start">
        <div>
          <Text fw={700}>{coach.name}</Text>
          {coach.nation && (
            <Text size="xs" c="dimmed">
              {coach.nation}
            </Text>
          )}
        </div>
        <Badge color={TIER_COLORS[coach.tier - 1]} variant="light" style={{ flex: 'none' }}>
          {coach.tier_name}
        </Badge>
      </Group>
      <Text size="sm" mt="xs">
        <b>{coach.style_name}</b> up to {percent(coach.limit)}
      </Text>
      <Text size="sm" c={coach.second ? undefined : 'dimmed'}>
        {coach.second ? `${coach.second_name} up to ${percent(coach.second_limit)}` : 'No second style'}
      </Text>
      {coach.growth > 0 && (
        <Text size="xs" c="dimmed" mt={4}>
          Players his style leans on grow {percent(coach.growth)} faster
        </Text>
      )}
    </>
  )
}

/** Why he can't be hired now, or null if he can. */
function obstacle(coach: Coach, staff: Staff): string | null {
  if (!coach.would_come) return `Wants a manager with reputation ${coach.reputation}`
  if (staff.hired.length >= staff.places) return 'Let a coach go first'
  if (coach.fee_eur > staff.savings_eur) return 'You can’t afford his signing fee yet'
  return null
}

/** The coaches he has, what they've taught his side, and who's looking for work. */
export default function Coaches() {
  const { data: staff, error } = useCoaches()
  const hire = useHireCoach()
  const letGo = useLetCoachGo()
  const [style, setStyle] = useState<string | null>(null)
  const [sandbox, setSandbox] = useState(false)
  const [leaving, setLeaving] = useState<string | null>(null) // asked once more before he goes
  if (error) return <Text c="dimmed">No coaches to show: {error.message}</Text>
  if (!staff) return null
  const busy = hire.isPending || letGo.isPending
  const styles = [...new Map(staff.market.flatMap((c) => [[c.style, c.style_name], ...(c.second ? [[c.second, c.second_name!]] : [])] as [string, string][])).entries()]
  const found = staff.market.filter((c) => !style || c.style === style || c.second === style)
  const wrong = hire.error ?? letGo.error

  return (
    <Stack>
      <Text size="sm" c="dimmed">
        A coach teaches your side his playing style. The better it knows the style it plays, the quicker everyone thinks. You pay coaches from your own savings, and they follow you to a new job.
      </Text>

      <div>
        <Group justify="space-between" align="baseline" mb="xs">
          <Text fw={600}>
            Your coaches ({staff.hired.length} of {staff.places})
          </Text>
          {staff.pay_eur > 0 && (
            <Text size="sm" c={staff.pay_eur > staff.income_eur ? 'orange' : 'dimmed'}>
              {money(staff.pay_eur)} a year of your {money(staff.income_eur)} salary
            </Text>
          )}
        </Group>
        {staff.hired.length === 0 && <Text size="sm">Nobody yet. Choose one below.</Text>}
        <SimpleGrid cols={{ base: 1, sm: 2 }}>
          {staff.hired.map((coach) => (
            <Card key={coach.id} withBorder>
              <About coach={coach} />
              <Group justify="space-between" mt="sm" gap="xs">
                <Text size="sm">{money(coach.pay_eur)} a year</Text>
                {leaving === coach.id ? (
                  <Group gap="xs">
                    <Button size="sm" variant="default" onClick={() => setLeaving(null)}>
                      Keep him
                    </Button>
                    <Button size="sm" color="red" disabled={busy} onClick={() => letGo.mutate(coach.id, { onSettled: () => setLeaving(null) })}>
                      Pay {money(coach.fee_eur)} and part
                    </Button>
                  </Group>
                ) : (
                  <Button size="sm" variant="default" disabled={busy} onClick={() => setLeaving(coach.id)}>
                    Let go
                  </Button>
                )}
              </Group>
            </Card>
          ))}
        </SimpleGrid>
      </div>

      {staff.known.length > 0 && (
        <Card withBorder>
          <Text fw={600} mb="xs">
            How well your side knows each style
          </Text>
          <Stack gap="sm">
            {staff.known.map((k) => (
              <div key={k.style}>
                <Group justify="space-between">
                  <Text size="sm">{k.name}</Text>
                  <Text size="sm" className="fs-num">
                    {percent(k.known)}
                    <Text span size="xs" c="dimmed">
                      {k.weeks !== null ? ` · ${percent(k.limit)} in about ${k.weeks === 1 ? 'a week' : `${k.weeks} weeks`}` : k.known > k.limit ? ' · fading' : ' · as far as your coaches can take it'}
                    </Text>
                  </Text>
                </Group>
                <Progress mt={4} value={100 * k.known} aria-label={`${k.name}: ${percent(k.known)}`} />
              </div>
            ))}
          </Stack>
        </Card>
      )}

      <Learners />

      <div>
        <Group justify="space-between" mb="xs">
          <div>
            <Text fw={600}>Looking for work</Text>
            <Text size="xs" c="dimmed">
              A new list each month
            </Text>
          </div>
          <Select aria-label="Style" placeholder="Every style" clearable value={style} onChange={setStyle} data={styles.map(([value, label]) => ({ value, label }))} w={170} />
        </Group>
        {wrong && (
          <Text c="red" size="sm" mb="xs">
            {wrong.message}
          </Text>
        )}
        {(sandbox || staff.market.some((c) => !c.would_come || c.fee_eur > staff.savings_eur)) && (
          <Stack gap="xs" mb="sm" align="flex-start">
            <Button size="compact-sm" variant="subtle" aria-expanded={sandbox} onClick={() => setSandbox((s) => !s)}>
              {sandbox ? 'Hide the sandbox' : 'Can’t get the coach you want? Use the sandbox'}
            </Button>
            {sandbox && <SandboxCard own />}
          </Stack>
        )}
        <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }}>
          {found.map((coach) => {
            const why = obstacle(coach, staff)
            return (
              <Card key={coach.id} withBorder>
                <About coach={coach} />
                <Group justify="space-between" align="flex-end" gap="xs" style={{ marginTop: 'auto', paddingTop: 12 }}>
                  <div style={{ flex: 1 }}>
                    <Text size="sm">{money(coach.pay_eur)} a year</Text>
                    <Text size="xs" c={why ? 'orange' : 'dimmed'}>
                      {why ?? `${money(coach.fee_eur)} to sign`}
                    </Text>
                  </div>
                  <Button size="sm" disabled={why !== null || busy} loading={hire.isPending && hire.variables === coach.id} onClick={() => hire.mutate(coach.id)}>
                    Hire
                  </Button>
                </Group>
              </Card>
            )
          })}
        </SimpleGrid>
      </div>
    </Stack>
  )
}
