import { Button, Card, Divider, Group, NumberInput, Stack, Switch, Text, Title } from '@mantine/core'
import { useState } from 'react'

import { useSandbox, useSandboxChange } from '../api/sandbox'
import { CURRENCIES, money, toEuros, useCurrency } from '../lib/format'

/** The sandbox: money for his club and for himself, whenever he likes, and coaches who'll work for
 * anyone. `own`: only what helps him hire coaches (My career). */
export default function SandboxCard({ own = false }: { own?: boolean }) {
  const { data: s } = useSandbox()
  const change = useSandboxChange()
  if (!s) return null
  return (
    <Card withBorder padding="md">
      <Title order={4} mb={4}>
        Sandbox
      </Title>
      <Text size="sm" c="dimmed" mb="sm">
        {own ? 'Skip the wait: give yourself the money and the pull to hire the best.' : 'Skip the wait: give yourself what the players and coaches you want cost.'} Money added can’t be taken back out.
      </Text>
      <Stack gap="md">
        {!own && s.club_for && (
          <>
            <AddMoney
              label={s.club_for === 'program' ? 'Program money' : 'Transfer budget'}
              about={s.club_for === 'program' ? 'For scholarships, training facilities and the stadium.' : 'For transfer fees and wages. With the board on, your budget is worked out again each season; with it off, you keep what you don’t spend.'}
              has={s.club_eur}
              presets={[10, 100, 500]}
              busy={change.isPending}
              add={(club_eur) => change.mutate({ club_eur })}
            />
            <Divider />
          </>
        )}
        {!own && s.full_rides !== null && (
          <>
            <Switch
              label="A full scholarship for everyone"
              description="Your program can afford a full ride for every player on the roster, so money never costs you a recruit."
              checked={change.isPending && change.variables.full_rides !== undefined ? change.variables.full_rides : s.full_rides}
              disabled={change.isPending}
              onChange={(e) => change.mutate({ full_rides: e.currentTarget.checked })}
            />
            <Divider />
          </>
        )}
        <AddMoney
          label="Your own savings"
          about="For coaches (they’re paid by you) and for improving yourself."
          has={s.own_eur}
          presets={[1, 10, 100]}
          busy={change.isPending}
          add={(own_eur) => change.mutate({ own_eur })}
        />
        <Switch
          label="Any coach will work for you"
          description="Even World-class ones, whatever your reputation. They still want their fee and pay."
          checked={change.isPending && change.variables.any_coach !== undefined ? change.variables.any_coach : s.any_coach}
          disabled={change.isPending}
          onChange={(e) => change.mutate({ any_coach: e.currentTarget.checked })}
        />
        {change.error && (
          <Text c="red" size="sm">
            {change.error.message}
          </Text>
        )}
      </Stack>
    </Card>
  )
}

/** Presets in millions of the money shown, or any amount typed. */
function AddMoney({ label, about, has, presets, busy, add }: { label: string; about: string; has: number; presets: number[]; busy: boolean; add: (eur: number) => void }) {
  const { symbol } = CURRENCIES[useCurrency()]
  const [typed, setTyped] = useState<number | string>('')
  const amount = Number(typed)
  const give = (millions: number) => add(toEuros(millions * 1_000_000))
  return (
    <div>
      <Group justify="space-between" gap="xs" align="baseline">
        <Text fw={600}>{label}</Text>
        <Text fw={700} className="fs-num" aria-label={`${label} now`}>
          {money(has)}
        </Text>
      </Group>
      <Text size="xs" c="dimmed" mb={8}>
        {about}
      </Text>
      <Group gap="xs">
        {presets.map((m) => (
          <Button key={m} size="sm" variant="light" disabled={busy} onClick={() => give(m)}>
            + {symbol}
            {m}M
          </Button>
        ))}
        <Group gap={6} wrap="nowrap">
          <NumberInput aria-label={`${label}: another amount, in millions`} placeholder="Other" w={110} min={0} max={5000} decimalScale={2} leftSection={symbol} rightSection={<Text size="xs">M</Text>} value={typed} onChange={setTyped} />
          <Button
            size="sm"
            variant="default"
            disabled={busy || !(amount > 0)}
            onClick={() => {
              give(amount)
              setTyped('')
            }}
          >
            Add
          </Button>
        </Group>
      </Group>
    </div>
  )
}
