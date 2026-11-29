import { Alert, Badge, Button, Card, Checkbox, Group, Stack, Table, Text, Title } from '@mantine/core'
import { useState } from 'react'

import { useReEntry, useReEntryList, useSignReEntry } from '../api/americas'
import type { ReEntryPlayer } from '../api/americas'
import { ApiError } from '../api/client'
import { longDate, money } from '../lib/format'
import ClubLink from './ClubLink'
import PlayerLink from './PlayerLink'

/** MLS's Re-Entry Draft: the out-of-contract MLS players in it, the user's selections for each
 * stage (their club takes the first still there when it's on the clock), and the selections
 * made. */
export default function ReEntryDraft() {
  const reEntry = useReEntry()
  const list = useReEntryList()
  const sign = useSignReEntry()
  const [error, setError] = useState<string | null>(null)
  if (reEntry.isError) return <Text c="dimmed">{reEntry.error instanceof ApiError ? reEntry.error.message : 'The Re-Entry Draft isn’t available.'}</Text>
  const data = reEntry.data
  if (!data) return null
  const onError = (e: Error) => setError(e instanceof ApiError ? e.message : 'That didn’t work.')
  const open = (stage: number) => data.in_mls && data.drawn_up && !data.stages_done.includes(stage)
  const toggle = (stage: number, id: number) => {
    const now = data.lists[String(stage)] ?? []
    const next = now.includes(id) ? now.filter((x) => x !== id) : [...now, id]
    list.mutate({ stage, player_ids: next }, { onSuccess: () => setError(null), onError })
  }
  const mine = data.players.filter((p) => p.mine && p.stage === 2 && !p.signed)

  return (
    <Stack>
      <Text size="sm" c="dimmed">
        {data.season} · Stage 1 {longDate(data.stage1)} · Stage 2 {longDate(data.stage2)}. {data.rules} Clubs select in the SuperDraft’s order;
        a club that passes is done for the stage. Stage 1 signs a player at once on his last wage; Stage 2 gives the club his MLS
        rights for the season, with an offer of a bit less. MLS clubs can’t sign them any other way until Stage 2; after it, those
        left are free agents.
      </Text>
      {!data.drawn_up ? (
        <Card withBorder padding="sm">
          <Text c="dimmed" size="sm">
            The Re-Entry Draft comes after the season: its players are the MLS contracts that run out at the season’s end.
          </Text>
        </Card>
      ) : (
        <>
          {data.in_mls && (
            <Group gap="xs">
              {[1, 2].map((s) => (
                <Badge key={s} variant="light" color={data.stages_done.includes(s) ? 'gray' : undefined} tt="none">
                  Stage {s}: {data.stages_done.includes(s) ? 'made' : `${(data.lists[String(s)] ?? []).length} on your list`}
                </Badge>
              ))}
            </Group>
          )}
          {mine.length > 0 && (
            <Card withBorder padding="sm" aria-label="Your Stage 2 selections">
              <Title order={4} mb="xs">
                Your Stage 2 selections
              </Title>
              <Stack gap={6}>
                {mine.map((p) => (
                  <Group key={p.player_id} justify="space-between">
                    <Text size="sm">
                      <PlayerLink player={{ id: p.player_id, name: p.name }} /> · offer {money(p.stage2_wage_eur)}/yr
                    </Text>
                    <Button size="compact-sm" loading={sign.isPending && sign.variables === p.player_id} onClick={() => sign.mutate(p.player_id, { onSuccess: () => setError(null), onError })}>
                      Sign
                    </Button>
                  </Group>
                ))}
              </Stack>
            </Card>
          )}
          {error && (
            <Alert color="red" variant="light">
              {error}
            </Alert>
          )}
          <Card withBorder padding="sm" aria-label="Re-Entry players">
            <Title order={4} mb="xs">
              In the draft ({data.players.length})
            </Title>
            {data.players.length === 0 ? (
              <Text c="dimmed" size="sm">
                Nobody this season.
              </Text>
            ) : (
              <Table.ScrollContainer minWidth={760}>
                <Table verticalSpacing={4} striped>
                  <Table.Thead>
                    <Table.Tr>
                      <Table.Th>Player</Table.Th>
                      <Table.Th>Last club</Table.Th>
                      <Table.Th ta="right">MLS seasons</Table.Th>
                      <Table.Th ta="right">Last wage</Table.Th>
                      <Table.Th ta="right">Stage 1 / 2 pay</Table.Th>
                      <Table.Th>Now</Table.Th>
                      {data.in_mls && <Table.Th>Your lists</Table.Th>}
                    </Table.Tr>
                  </Table.Thead>
                  <Table.Tbody>
                    {data.players.map((p) => (
                      <Table.Tr key={p.player_id}>
                        <Table.Td>
                          <PlayerLink player={{ id: p.player_id, name: p.name }} />
                          <Text size="xs" c="dimmed">
                            {p.position} · {p.age}y · {p.overall}
                          </Text>
                        </Table.Td>
                        <Table.Td>
                          <ClubLink club={p.last_club} />
                        </Table.Td>
                        <Table.Td ta="right">{p.mls_seasons}</Table.Td>
                        <Table.Td ta="right">{money(p.last_wage_eur)}</Table.Td>
                        <Table.Td ta="right">
                          {money(p.stage1_wage_eur)} / {money(p.stage2_wage_eur)}
                        </Table.Td>
                        <Table.Td>
                          <Status p={p} open={!data.stages_done.includes(2)} />
                        </Table.Td>
                        {data.in_mls && (
                          <Table.Td>
                            <Group gap={8} wrap="nowrap">
                              {[1, 2].map((s) => {
                                const rank = s === 1 ? p.list1 : p.list2
                                return (
                                  <Checkbox
                                    key={s}
                                    size="xs"
                                    label={rank ? `S${s} #${rank}` : `S${s}`}
                                    aria-label={`Stage ${s} list`}
                                    checked={rank !== null}
                                    disabled={!open(s) || p.selected_by !== null || list.isPending}
                                    onChange={() => toggle(s, p.player_id)}
                                  />
                                )
                              })}
                            </Group>
                          </Table.Td>
                        )}
                      </Table.Tr>
                    ))}
                  </Table.Tbody>
                </Table>
              </Table.ScrollContainer>
            )}
          </Card>
        </>
      )}
    </Stack>
  )
}

function Status({ p, open }: { p: ReEntryPlayer; open: boolean }) {
  if (p.selected_by) {
    return (
      <Text size="sm">
        Stage {p.stage}: <ClubLink club={p.selected_by} />
        {p.signed ? ' · signed' : ' · rights held'}
      </Text>
    )
  }
  if (p.now) {
    return (
      <Text size="sm">
        Signed elsewhere: <ClubLink club={p.now} />
      </Text>
    )
  }
  return (
    <Text size="sm" c="dimmed">
      {open ? 'In the draft' : 'Free agent'}
    </Text>
  )
}
