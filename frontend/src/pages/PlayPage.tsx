import { Alert, Button, Card, Group, SegmentedControl, Select, Stack, Text, Title } from '@mantine/core'
import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { ButtonGuide } from '../play/Buttons'
import { ASSISTS, assists, HOW, keepAssists } from '../play/assists'
import { lastChoice, usePlayOptions, useStartPlaying } from '../play/api'
import { padName, useController } from '../play/useController'

/** Play a match yourself, as one of your own players: who, against whom, and how much of it. */
export default function PlayPage() {
  const { data, error } = usePlayOptions()
  const start = useStartPlaying()
  const navigate = useNavigate()
  const pad = useController()
  const [picked, setPicked] = useState(lastChoice)
  const [help, setHelp] = useState(assists)
  if (error) return <Alert color="red">{error.message}</Alert>
  if (!data) return null
  const { men, opponents, halves } = data
  // who was picked last time, if he's still here. Otherwise the best of the attackers
  const best = [...men].filter((m) => m.starts).sort((a, b) => Number(/ST|CF|LW|RW|CAM/.test(b.position)) - Number(/ST|CF|LW|RW|CAM/.test(a.position)) || b.rating - a.rating)[0] ?? men[0]
  const him = men.find((m) => m.player_id === picked.player_id) ?? best
  const them = opponents.find((o) => o.id === picked.opponent_id) ?? opponents[0]
  const plays = picked.plays ?? 'full'
  const minutes = halves.includes(picked.minutes ?? 0) ? picked.minutes! : data.usual
  const tempo = picked.tempo ?? data.tempo
  const open = (n: number) => void navigate({ to: '/play/match', search: { n } })
  const label = (m: (typeof men)[number]) => `${m.position} · ${m.name} (${m.rating})`

  return (
    <Stack>
      <Title order={2}>Play as one of your players</Title>
      <Text c="dimmed" maw={640}>
        One match with a controller in your hands. You play one man; the other twenty-one play themselves. It’s a friendly: nothing in your career changes, whatever happens in it.
      </Text>
      {data.under_way && (
        <Alert color="teal" title="You have a match under way">
          <Button size="sm" onClick={() => open(1)}>
            Back to the match
          </Button>
        </Alert>
      )}
      <Card withBorder padding="lg">
        <Stack>
          <Group grow preventGrowOverflow={false} align="flex-start">
            <Select
              label="Play as"
              searchable
              allowDeselect={false}
              miw={240}
              data={[
                { group: 'Starting', items: men.filter((m) => m.starts).map((m) => ({ value: String(m.player_id), label: label(m) })) },
                { group: 'On the bench', items: men.filter((m) => !m.starts).map((m) => ({ value: String(m.player_id), label: label(m) })) },
              ]}
              value={him ? String(him.player_id) : null}
              onChange={(v) => setPicked({ ...picked, player_id: Number(v) })}
            />
            <Select
              label="Against"
              searchable
              allowDeselect={false}
              miw={240}
              data={opponents.map((o) => ({ value: String(o.id), label: o.name }))}
              value={them ? String(them.id) : null}
              onChange={(v) => setPicked({ ...picked, opponent_id: Number(v) })}
            />
          </Group>
          <div>
            <SegmentedControl
              fullWidth
              aria-label="How much of the match"
              value={plays}
              onChange={(v) => setPicked({ ...picked, plays: v as typeof plays })}
              data={[
                { value: 'full', label: 'Full match' },
                { value: 'moments', label: 'Your moments' },
              ]}
            />
            <Text size="sm" c="dimmed" mt={6}>
              {plays === 'full'
                ? 'You play from the first whistle to the last. The clock runs fast, so a half of 45 minutes goes by in the time you pick below.'
                : 'The match skips from one of your chances, or one you have to stop, to the next. It takes about ten minutes.'}
            </Text>
          </div>
          {plays === 'full' && (
            <Select
              label="Half length"
              description="Real minutes with the ball in play. Throw-ins, corners and the rest are cut short"
              allowDeselect={false}
              maw={300}
              data={halves.map((m) => ({ value: String(m), label: `${m} minutes` }))}
              value={String(minutes)}
              onChange={(v) => setPicked({ ...picked, minutes: Number(v) })}
            />
          )}
          <div>
            <Text size="sm" fw={500} mb={4}>
              Game speed
            </Text>
            <SegmentedControl
              aria-label="Game speed"
              value={tempo}
              onChange={(v) => setPicked({ ...picked, tempo: v as typeof tempo })}
              data={[
                { value: 'slow', label: 'Slow' },
                { value: 'normal', label: 'Normal' },
                { value: 'fast', label: 'Fast' },
              ]}
            />
          </div>
          <Group align="flex-start" gap="lg">
            {ASSISTS.map(({ what, label, choices, says }) => (
              <div key={what} style={{ flex: '1 1 240px' }}>
                <Text size="sm" fw={500} mb={4}>
                  {label} help
                </Text>
                <SegmentedControl
                  fullWidth
                  aria-label={`${label} help`}
                  value={help[what]}
                  onChange={(v) => {
                    const to = { ...help, [what]: v }
                    setHelp(to)
                    keepAssists(to)
                  }}
                  data={choices.map((c) => ({ value: c, label: HOW[c] }))}
                />
                <Text size="sm" c="dimmed" mt={4}>
                  {says[help[what]]}
                </Text>
              </div>
            ))}
          </Group>
          <Text size="sm" c={pad ? 'teal' : 'dimmed'} role="status">
            {pad ? `${padName(pad)} connected.` : 'No controller yet. Connect it over Bluetooth in your device’s settings, then press any button on it. A keyboard works too.'}
          </Text>
          {start.error && <Alert color="red">{start.error.message}</Alert>}
          <Button
            size="lg"
            color="teal"
            loading={start.isPending}
            disabled={!him || !them}
            onClick={() => him && them && start.mutate({ player_id: him.player_id, opponent_id: them.id, plays, minutes, tempo }, { onSuccess: ({ seed }) => open(seed) })}
          >
            Play
          </Button>
        </Stack>
      </Card>
      <Card withBorder padding="lg">
        <Title order={4} mb="sm">
          The buttons
        </Title>
        <ButtonGuide keys={false} />
      </Card>
    </Stack>
  )
}
