import { Alert, Button, Card, Group, Stack, Text } from '@mantine/core'

import { useSaveTactics, useUndoTactics } from '../api/hooks'
import { useLineupChecks } from '../api/players'
import type { LineupCheck, Tactics, TacticsTeam } from '../api/types'
import { fullLineup, swapInto } from '../lib/lineup'
import { useUndoCount } from '../lib/tacticsUndo'

function what(c: LineupCheck): string {
  if (c.kind === 'out') return `${c.name} can’t play`
  if (c.kind === 'tired') return `${c.name} is tired (${c.condition}%)`
  return `${c.name} is out of position`
}

function detail(c: LineupCheck): string {
  if (c.kind === 'out') return `${c.swap?.name} takes his place at ${c.position}.`
  if (!c.swap) return c.kind === 'tired' ? `Nobody fit can play ${c.position}.` : `Nobody left would do better at ${c.position}.`
  return `${c.position} ${c.rating} now. ${c.swap.name} would be ${c.swap.rating}, at ${c.swap.condition}%.`
}

/** Before kick-off: who in the eleven is tired, out of position or missing, and the change that puts
 * it right, a tap away. Nothing shows when there's nothing to put right. */
export default function LineupChecks({ team, tactics: t, undoFrom }: { team: TacticsTeam; tactics: Tactics; undoFrom: number }) {
  const checks = useLineupChecks(team).data ?? []
  const save = useSaveTactics(team)
  const undo = useUndoTactics(team)
  const changed = useUndoCount(team) > undoFrom // made here, not on the Tactics page before
  const swaps = checks.filter((c) => c.kind !== 'out' && c.swap)
  const make = (list: LineupCheck[]) =>
    save.mutate({
      formation: t.formation,
      roles: t.roles,
      instructions: t.instructions,
      lineup: list.reduce((lineup, c) => swapInto(lineup, c.swap!.player_id, c.slot), fullLineup(t)),
    })
  if (checks.length === 0 && !changed) return null
  const busy = save.isPending || undo.isPending
  return (
    <Card withBorder component="section" aria-label="Before kick-off">
      <Group justify="space-between" wrap="nowrap" mb={checks.length > 0 ? 'xs' : 0}>
        <Text className="fs-num" fz={20} tt="uppercase">
          {checks.length > 0 ? 'Before kick-off' : 'Ready to go'}
        </Text>
        <Group gap="xs" wrap="nowrap">
          {changed && (
            <Button size="xs" variant="subtle" disabled={busy} onClick={() => undo.mutate()}>
              Undo
            </Button>
          )}
          {swaps.length > 1 && (
            <Button size="xs" variant="light" disabled={busy} onClick={() => make(swaps)}>
              Make all {swaps.length}
            </Button>
          )}
        </Group>
      </Group>
      <Stack gap="sm">
        {checks.map((c) => (
          <Group key={`${c.kind}-${c.player_id}`} justify="space-between" wrap="nowrap" gap="sm">
            <div style={{ minWidth: 0 }}>
              <Text size="sm" fw={600}>
                {what(c)}
              </Text>
              <Text size="xs" c="dimmed">
                {detail(c)}
              </Text>
            </div>
            {c.kind !== 'out' && c.swap && (
              <Button size="xs" variant="default" disabled={busy} onClick={() => make([c])} aria-label={`Play ${c.swap.name} instead of ${c.name}`} style={{ flexShrink: 0 }}>
                Swap
              </Button>
            )}
          </Group>
        ))}
      </Stack>
      {(save.error ?? undo.error) && (
        <Alert color="red" mt="sm">
          {(save.error ?? undo.error)?.message}
        </Alert>
      )}
    </Card>
  )
}
