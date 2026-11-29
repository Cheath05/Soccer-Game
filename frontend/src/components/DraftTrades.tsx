import { Alert, Badge, Button, Card, Checkbox, Grid, Group, NumberInput, Select, Stack, Table, Text, Title } from '@mantine/core'
import { useState } from 'react'

import { pickKey, useEvaluateTrade, useMakeTrade, useTrades } from '../api/americas'
import type { PickAsset, TradeClub, TradeProposal, TradeVerdict } from '../api/americas'
import { ApiError } from '../api/client'
import { CURRENCIES, longDate, money, useCurrency } from '../lib/format'
import ClubLink from './ClubLink'

interface Pending {
  picks: string[] // pick keys as text
  gamShown: number | string // in the shown currency
  player: string | null
}

const empty = (): Pending => ({ picks: [], gamShown: 0, player: null })
const keyText = (p: PickAsset) => pickKey(p).join(':')

/** Trading SuperDraft picks with another MLS club: picks, GAM and a player each way (the other
 * club takes the trade when it's worth more to it than what it gives). */
export default function DraftTrades() {
  const [clubId, setClubId] = useState<number | null>(null)
  const trades = useTrades(clubId)
  const [give, setGive] = useState<Pending>(empty)
  const [get, setGet] = useState<Pending>(empty)
  const [verdict, setVerdict] = useState<TradeVerdict | null>(null)
  const evaluate = useEvaluateTrade()
  const make = useMakeTrade()
  const { perEuro, symbol } = CURRENCIES[useCurrency()]
  const data = trades.data
  if (trades.isError) return <Text c="dimmed">{trades.error instanceof ApiError ? trades.error.message : 'Trades aren’t available.'}</Text>
  if (!data) return null

  const proposal = (): TradeProposal | null => {
    if (!clubId) return null
    const side = (p: Pending) => ({
      picks: p.picks.map((k) => k.split(':').map(Number) as [number, number, number]),
      gam_eur: Math.round((Number(p.gamShown) || 0) / perEuro),
      player_id: p.player ? Number(p.player) : null,
    })
    return { club_id: clubId, give: side(give), get: side(get) }
  }
  const failed = (e: Error) => setVerdict({ accepted: false, message: e instanceof ApiError ? e.message : 'That trade can’t be made.' })
  const changed = (f: () => void) => {
    f()
    setVerdict(null)
  }

  return (
    <Stack>
      {!data.in_mls ? (
        <Text c="dimmed">Only MLS clubs trade SuperDraft picks. The trades made this season are below.</Text>
      ) : (
        <>
          <Text size="sm" c="dimmed">
            Trade this season’s picks (until the draft is made) and next season’s, for GAM, a player or other picks. A player
            moves on his contract, in a transfer window, within MLS’s roster rules. The other club takes a trade worth more to
            it than what it gives, and won’t trade its best players.
          </Text>
          <Select
            label="Trade with"
            placeholder="Pick an MLS club"
            searchable
            maw={360}
            data={data.clubs.map((c) => ({ value: String(c.id), label: c.name }))}
            value={clubId ? String(clubId) : null}
            onChange={(v) =>
              changed(() => {
                setClubId(v ? Number(v) : null)
                setGet(empty())
                setGive((g) => ({ ...g, player: null }))
              })
            }
          />
          {data.mine && (
            <Grid>
              <Grid.Col span={{ base: 12, md: 6 }}>
                <SideCard title="You give" club={data.mine} pending={give} onChange={(p) => changed(() => setGive(p))} symbol={symbol} perEuro={perEuro} />
              </Grid.Col>
              <Grid.Col span={{ base: 12, md: 6 }}>
                {data.partner ? (
                  <SideCard title="You get" club={data.partner} pending={get} onChange={(p) => changed(() => setGet(p))} symbol={symbol} perEuro={perEuro} />
                ) : (
                  <Card withBorder padding="sm">
                    <Text c="dimmed" size="sm">
                      Choose a club to see its picks, GAM and players.
                    </Text>
                  </Card>
                )}
              </Grid.Col>
            </Grid>
          )}
          {data.partner && (
            <Group>
              <Button
                variant="default"
                loading={evaluate.isPending}
                onClick={() => {
                  const body = proposal()
                  if (body) evaluate.mutate(body, { onSuccess: setVerdict, onError: failed })
                }}
              >
                Would they take it?
              </Button>
              <Button
                loading={make.isPending}
                onClick={() => {
                  const body = proposal()
                  if (body)
                    make.mutate(body, {
                      onSuccess: (v) => {
                        setVerdict(v)
                        setGive(empty())
                        setGet(empty())
                      },
                      onError: failed,
                    })
                }}
              >
                Propose the trade
              </Button>
            </Group>
          )}
          {verdict && (
            <Alert color={verdict.accepted ? 'teal' : 'red'} variant="light">
              {verdict.message}
            </Alert>
          )}
        </>
      )}
      <Card withBorder padding="sm" aria-label="Pick trades this season">
        <Title order={4} mb="xs">
          Pick trades this season
        </Title>
        {data.log.length === 0 ? (
          <Text c="dimmed" size="sm">
            None yet.
          </Text>
        ) : (
          <Table.ScrollContainer minWidth={520}>
            <Table verticalSpacing={4}>
              <Table.Tbody>
                {data.log.map((t, k) => (
                  <Table.Tr key={k} fw={t.yours ? 700 : undefined}>
                    <Table.Td c="dimmed" style={{ whiteSpace: 'nowrap' }}>
                      {longDate(t.date)}
                    </Table.Td>
                    <Table.Td>
                      <ClubLink club={t.a} /> send {t.a_gives} to <ClubLink club={t.b} /> for {t.b_gives}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
        )}
      </Card>
    </Stack>
  )
}

function SideCard({ title, club, pending, onChange, symbol, perEuro }: { title: string; club: TradeClub; pending: Pending; onChange: (p: Pending) => void; symbol: string; perEuro: number }) {
  const toggle = (k: string) => onChange({ ...pending, picks: pending.picks.includes(k) ? pending.picks.filter((x) => x !== k) : [...pending.picks, k] })
  return (
    <Card withBorder padding="sm" aria-label={title}>
      <Group justify="space-between" mb="xs">
        <Title order={4}>{title}</Title>
        <ClubLink club={club.club} bold />
      </Group>
      <Stack gap={6}>
        <Text size="xs" c="dimmed" fw={700}>
          Picks
        </Text>
        {club.picks.length === 0 && (
          <Text size="sm" c="dimmed">
            No tradeable picks.
          </Text>
        )}
        {club.picks.map((p) => (
          <Group key={keyText(p)} justify="space-between" wrap="nowrap">
            <Checkbox size="xs" label={p.label} checked={pending.picks.includes(keyText(p))} onChange={() => toggle(keyText(p))} />
            <Badge variant="light" color="gray" tt="none">
              ≈ {money(p.value_eur)}
            </Badge>
          </Group>
        ))}
        <NumberInput
          label={`GAM (${money(club.gam_eur)} to trade)`}
          size="xs"
          maw={220}
          min={0}
          max={Math.floor(club.gam_eur * perEuro)}
          step={25_000}
          thousandSeparator=","
          leftSection={<Text size="xs">{symbol}</Text>}
          value={pending.gamShown}
          onChange={(v) => onChange({ ...pending, gamShown: v })}
        />
        <Select
          label="A player"
          size="xs"
          clearable
          searchable
          placeholder="None"
          data={club.players.map((p) => ({
            value: String(p.id),
            label: `${p.name} · ${p.position} · ${p.overall} · ${money(p.value_eur)}${p.tradeable ? '' : ' (not for trade)'}`,
            disabled: !p.tradeable,
          }))}
          value={pending.player}
          onChange={(v) => onChange({ ...pending, player: v })}
        />
      </Stack>
    </Card>
  )
}
