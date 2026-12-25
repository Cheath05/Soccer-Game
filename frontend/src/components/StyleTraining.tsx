import { Badge, Button, Card, Group, NativeSelect, Progress, Stack, Table, Text, Title, UnstyledButton } from '@mantine/core'
import { useState } from 'react'

import { type Learner, type Learners as LearnersData, type StyleOption, useLearners, useSetStyleCoaching, useSetStyleTraining, useStyleTraining } from '../api/training'
import { attributeLabel } from '../lib/format'
import PlayerLink from './PlayerLink'

/** How well he suits a style, on the Tactics page's scale (match/styles.py GOOD and POOR). */
function verdict(points: number): { text: string; color: string } {
  if (points >= 1.5) return { text: 'Suits him', color: 'teal' }
  return points <= -1.5 ? { text: 'Doesn’t suit him', color: 'orange' } : { text: 'Workable', color: 'gray' }
}

const time = (months: number) => (months === 1 ? 'about a month' : months < 24 ? `about ${months} months` : `about ${Math.round(months / 12)} years`)

/** How far he has come from where he started, in percent. */
const covered = (from: number, now: number, goal: number) => (goal - from < 0.05 ? 100 : Math.max(0, Math.min(100, (100 * (now - from)) / (goal - from))))

function Bar({ start, points, goal, months, name, waiting }: { start: number; points: number; goal: number; months: number | null; name: string; waiting: boolean }) {
  const done = Math.round(covered(start, points, goal))
  return (
    <>
      <Progress value={done} aria-label={`${name}: ${done}%`} />
      <Text size="xs" c="dimmed" mt={4}>
        {done}% of the way{waiting ? ' · waiting for a place: hire a coach, or stop another player' : months !== null ? ` · ${time(months)} to go` : ''}
      </Text>
    </>
  )
}

/** What a style asks of his position, with his rating and a usual one for a player as good as he is. */
function Asks({ option }: { option: StyleOption }) {
  return (
    <Table verticalSpacing={4} fz="sm" aria-label={`What ${option.name} asks of him`}>
      <Table.Thead>
        <Table.Tr>
          <Table.Th>It asks for</Table.Th>
          <Table.Th ta="right">His</Table.Th>
          <Table.Th ta="right">Usual</Table.Th>
          <Table.Th ta="right">Trained</Table.Th>
        </Table.Tr>
      </Table.Thead>
      <Table.Tbody>
        {option.asks.map((a) => (
          <Table.Tr key={a.rating}>
            <Table.Td>{attributeLabel(a.rating)}</Table.Td>
            <Table.Td ta="right" className="fs-num" c={a.value >= a.usual ? 'teal' : 'orange'}>
              {a.value}
            </Table.Td>
            <Table.Td ta="right" className="fs-num" c="dimmed">
              {a.usual}
            </Table.Td>
            <Table.Td ta="right" className="fs-num" c="dimmed">
              {a.gained ? `${a.gained > 0 ? '+' : '−'}${Math.abs(a.gained)}` : ''}
            </Table.Td>
          </Table.Tr>
        ))}
      </Table.Tbody>
    </Table>
  )
}

/** On your own player's page: the style he's learning, or the ones he could. */
export function StyleTrainingCard({ playerId }: { playerId: number }) {
  const { data } = useStyleTraining(playerId)
  const set = useSetStyleTraining(playerId)
  const [open, setOpen] = useState<string | null>(null)
  if (!data || data.options.length === 0) return null // no style asks anything special of a goalkeeper
  const current = data.options.find((o) => o.key === data.style)
  const others = data.options.filter((o) => o !== current).sort((a, b) => b.points - a.points)
  const full = !current && data.full
  return (
    <Card withBorder padding="sm" aria-label="Style training">
      <Title order={4} mb={4}>
        Style training
      </Title>
      <Text size="xs" c="dimmed" mb="xs">
        Each month a few points move into the ratings a style asks for. Each costs him a point somewhere the style doesn&apos;t need, so his overall stays about the same. The better he suits the style you play, the surer he is in a match. He learns faster when he is young, and when your side has been taught the style. Pace hardly moves.
      </Text>
      <Stack gap="xs">
        {current && (
          <div>
            <Group justify="space-between" mb={6}>
              <Text size="sm" fw={600}>
                Learning {current.name}
              </Text>
              <Button size="compact-sm" variant="default" color="red" loading={set.isPending} onClick={() => set.mutate(null)}>
                Stop
              </Button>
            </Group>
            <Bar start={data.start} points={current.points} goal={current.goal} months={current.months} name={current.name} waiting={data.waiting} />
            <Asks option={current} />
          </div>
        )}
        <Text size="sm" fw={current ? 600 : undefined}>
          {current ? 'Switch to' : full ? `${data.learning} of your players are learning a style, and that is all you have room for. Stop one, or hire a coach.` : `Choose a style to see what it asks of him. You have ${data.learning} of ${data.places} places taken${data.learning >= data.places ? ', so one your coaches chose would make way' : ''}.`}
        </Text>
        {others.map((o) => {
          const v = verdict(o.points)
          const shown = open === o.key
          return (
            <Card key={o.key} withBorder padding="xs">
              <UnstyledButton aria-expanded={shown} onClick={() => setOpen(shown ? null : o.key)} mih={32} w="100%">
                <Group justify="space-between" wrap="nowrap">
                  <Text size="sm" fw={600}>
                    {o.name}
                  </Text>
                  <Group gap="xs" wrap="nowrap">
                    <Text size="xs" c="dimmed">
                      {o.months !== null ? time(o.months) : o.goal - o.points < 0.05 ? 'Nothing to gain' : 'Over ten years'}
                    </Text>
                    <Badge variant="light" color={v.color}>
                      {v.text}
                    </Badge>
                  </Group>
                </Group>
              </UnstyledButton>
              {shown && (
                <Stack gap="xs" mt="xs">
                  <Text size="xs" c="dimmed">
                    {o.about}
                  </Text>
                  <Asks option={o} />
                  <Button disabled={full || o.goal - o.points < 0.05} loading={set.isPending} onClick={() => set.mutate(o.key, { onSuccess: () => setOpen(null) })}>
                    Train him in {o.name}
                  </Button>
                </Stack>
              )}
            </Card>
          )
        })}
        {set.error && (
          <Text c="red" size="sm">
            {set.error.message}
          </Text>
        )}
      </Stack>
    </Card>
  )
}

/** Who picks the players to train: you, or your coaches, for the style you play or one you name. */
function WhoPicks({ data }: { data: LearnersData }) {
  const set = useSetStyleCoaching()
  if (!data.can_auto) return null
  const plays = data.played?.name
  return (
    <div>
      <NativeSelect
        label="Who chooses the players"
        value={(set.isPending ? set.variables : data.auto) ?? ''}
        disabled={set.isPending}
        onChange={(e) => set.mutate(e.currentTarget.value || null)}
        data={[
          { value: '', label: 'I choose them' },
          { value: 'played', label: `My coaches, for the style I play${plays ? ` (${plays})` : ''}` },
          ...data.styles.map((s) => ({ value: s.key, label: `My coaches, for ${s.name}` })),
        ]}
      />
      {data.auto !== null && (
        <Text size="xs" c={data.auto === 'played' && !plays ? 'orange' : 'dimmed'} mt={4}>
          {data.auto === 'played' && !plays
            ? 'The way you play isn’t close to a style that asks for anything special, so there is nobody to train. Choose a style on the Tactics page, or name one here.'
            : 'They fill the free places with the players it would do most for, your best players first, now and on the 1st of each month. They never touch a player you chose, and leave anyone you stop alone until you change this. You don’t need to have hired a coach.'}
        </Text>
      )}
      {set.error && (
        <Text c="red" size="sm">
          {set.error.message}
        </Text>
      )}
    </div>
  )
}

/** On the Coaches tab: everybody who's learning a style, and how far each has come. */
export function Learners() {
  const { data } = useLearners()
  if (!data) return null
  return (
    <Card withBorder>
      <Text fw={600} mb="xs">
        Players learning a style ({data.players.length} of {data.places})
      </Text>
      <Stack gap="sm">
        <WhoPicks data={data} />
        {data.players.length === 0 && (
          <Text size="sm" c="dimmed">
            Nobody yet. {data.auto === null && 'Open one of your players, then Positions & training. '}Each coach makes room for more.
          </Text>
        )}
        {data.players.map((p: Learner) => (
          <div key={p.id}>
            <Group justify="space-between" mb={4}>
              <PlayerLink player={p} />
              <Text size="sm">
                {p.style_name}
                {p.picked && (
                  <Text span size="xs" c="dimmed">
                    {' '}
                    · coaches’ choice
                  </Text>
                )}
              </Text>
            </Group>
            <Bar start={p.start} points={p.points} goal={p.goal} months={p.months} name={p.name} waiting={p.waiting} />
          </div>
        ))}
      </Stack>
    </Card>
  )
}
