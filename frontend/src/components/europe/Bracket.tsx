import { Box, Group, SimpleGrid, Stack, Text } from '@mantine/core'
import { type ReactNode, useMemo } from 'react'

import type { Career } from '../../api/types'
import { aggregate, europeTree, feedsText, r16Of, SHORT } from './bracketModel'
import type { BNode, BracketModel } from './bracketModel'
import BracketTree from '../BracketTree'
import { dateList, dayDate } from './shared'
import TieCard from './TieCard'

function Card({
  node,
  userId,
  open,
  onToggle,
  footer,
}: {
  node: BNode
  userId: number | undefined
  open: boolean
  onToggle: (id: string) => void
  footer?: ReactNode
}) {
  const tie = node.tie
  const mine = userId !== undefined && (node.a.club?.id === userId || node.b.club?.id === userId)
  const winnerId = tie?.winner?.id
  const next = tie && !tie.winner ? tie.fixtures.find((f) => f.status !== 'played') : undefined
  const clickable = tie !== null
  return (
    <Box
      p={5}
      role={clickable ? 'button' : undefined}
      tabIndex={clickable ? 0 : undefined}
      aria-expanded={clickable ? open : undefined}
      aria-label={`${node.title}: ${node.a.label} v ${node.b.label}`}
      onClick={clickable ? () => onToggle(node.id) : undefined}
      onKeyDown={clickable ? (e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onToggle(node.id)) : undefined}
      style={{
        border: `1px solid ${mine ? 'var(--mantine-primary-color-filled)' : 'var(--mantine-color-default-border)'}`,
        borderStyle: tie ? 'solid' : 'dashed',
        borderRadius: 'var(--mantine-radius-md)',
        background: mine ? 'var(--mantine-primary-color-light)' : 'var(--mantine-color-body)',
        cursor: clickable ? 'pointer' : undefined,
        outline: open ? '2px solid var(--mantine-primary-color-filled)' : undefined,
        outlineOffset: 1,
      }}
    >
      <Text style={{ fontSize: 10, lineHeight: 1.2, letterSpacing: 0.4 }} c="dimmed" tt="uppercase">
        {node.title}
      </Text>
      {[node.a, node.b].map((slot, i) => {
        const won = slot.club !== null && slot.club.id === winnerId
        const lost = slot.club !== null && winnerId !== undefined && !won
        const total = aggregate(tie, slot.club)
        return (
          <div key={i} style={{ display: 'grid', gridTemplateColumns: '12px minmax(0, 1fr) auto', alignItems: 'center', columnGap: 3, minHeight: 22 }}>
            <Text size="xs" c="dimmed" ta="right">
              {slot.seed ?? ''}
            </Text>
            {slot.club ? (
              <Text truncate title={slot.club.name} style={{ fontSize: 13 }} fw={won || slot.club.id === userId ? 700 : undefined} c={lost ? 'dimmed' : undefined}>
                {slot.club.name}
              </Text>
            ) : (
              <Text size="xs" c="dimmed" fs="italic" lineClamp={2} lh={1.2} title={slot.label}>
                {slot.label}
              </Text>
            )}
            <Text size="sm" fw={700} ta="right" c={lost ? 'dimmed' : undefined} style={{ minWidth: 12 }}>
              {total ?? ''}
            </Text>
          </div>
        )
      })}
      {next && (
        <Text size="xs" c="dimmed">
          Next: {dayDate(next.date)}
        </Text>
      )}
      {footer && (
        <Text size="xs" c="dimmed" lh={1.25} mt={2}>
          {footer}
        </Text>
      )}
    </Box>
  )
}

function RoundHead({ model, round }: { model: BracketModel; round: number }) {
  const info = model.info[round]
  return (
    <div>
      <Text fw={600} size="sm" lh={1.2}>
        {info?.name ?? SHORT[round]}
      </Text>
      {info && (
        <Text size="xs" c="dimmed" lh={1.25}>
          {dateList(info.dates)}
          {info.legs === 2 ? ' · two legs' : ' · one match'}
        </Text>
      )}
      {info && !info.drawn && (
        <Text size="xs" c="dimmed" fs="italic" lh={1.25}>
          Not drawn yet
        </Text>
      )}
    </div>
  )
}

/** The play-off ties, in the order of the round-of-16 ties they feed. */
function Playoff({ model, userId, selected, onSelect, career }: ViewProps) {
  const ties = [...(model.nodes[0] ?? [])].sort((x, y) => r16Of(model, x) - r16Of(model, y))
  return (
    <Stack gap="xs">
      <RoundHead model={model} round={0} />
      <SimpleGrid cols={{ base: 1, sm: 2, lg: 4 }} spacing="xs">
        {ties.map((n) => (
          <div key={n.id}>
            <Card node={n} userId={userId} open={selected === n.id} onToggle={onSelect} footer={feedsText(model, n)} />
            {selected === n.id && n.tie && <Legs node={n} model={model} userId={userId} career={career} />}
          </div>
        ))}
      </SimpleGrid>
    </Stack>
  )
}

function Legs({ node, model, userId, career }: { node: BNode; model: BracketModel; userId: number | undefined; career: Career | undefined }) {
  if (!node.tie) return null
  return (
    <Box mt={4}>
      <TieCard tie={node.tie} legs={model.info[node.round]?.legs ?? 2} userId={userId} career={career} />
    </Box>
  )
}

export interface ViewProps {
  model: BracketModel
  userId: number | undefined
  career: Career | undefined
  selected: string | null
  onSelect: (id: string) => void
}

/** The whole bracket, from the play-off to the final. Choosing a tie shows its legs under it. */
export function BracketWhole(props: ViewProps) {
  const { model, userId, career, selected, onSelect } = props
  const tree = useMemo(() => europeTree(model), [model])
  const chosen = selected ? model.nodes.flat().find((n) => n.id === selected) : undefined
  return (
    <Stack gap="md">
      <BracketTree tree={tree} byRound={<ByRound {...props} />} onOpen={onSelect} open={selected} />
      {chosen?.tie && (
        <Box maw={380}>
          <Text size="sm" fw={600} mb={4}>
            {model.info[chosen.round]?.name ?? SHORT[chosen.round]}: {chosen.a.label} v {chosen.b.label}
          </Text>
          <Legs node={chosen} model={model} userId={userId} career={career} />
        </Box>
      )}
    </Stack>
  )
}

/** The rounds one under another, each tie saying who its winner plays next. The two
 * halves are labelled; a tie opens to show its legs. */
function ByRound(props: ViewProps) {
  const { model, userId, selected, onSelect, career } = props
  return (
    <Stack gap="md">
      <Playoff {...props} />
      {[1, 2, 3, 4].map((round) => {
        const all = model.nodes[round] ?? []
        const half = all.length / 2
        return (
          <Stack key={round} gap="xs" aria-label={model.info[round]?.name}>
            <RoundHead model={model} round={round} />
            {all.map((n, idx) => (
              <div key={n.id}>
                {round <= 2 && half >= 1 && (idx === 0 || idx === half) && (
                  <Text size="xs" c="dimmed" fw={600} mb={4} mt={idx === 0 ? 0 : 6}>
                    {idx === 0 ? 'Top half of the bracket' : 'Bottom half of the bracket'}
                  </Text>
                )}
                <Card node={n} userId={userId} open={selected === n.id} onToggle={onSelect} footer={feedsText(model, n)} />
                {selected === n.id && n.tie && <Legs node={n} model={model} userId={userId} career={career} />}
              </div>
            ))}
          </Stack>
        )
      })}
    </Stack>
  )
}

export function PathLine({ path }: { path: string[] }) {
  if (!path.length) return null
  return (
    <Group gap={6} mb="xs" align="baseline">
      <Text size="xs" fw={700}>
        Your path
      </Text>
      <Text size="xs" c="dimmed">
        {path.join('  →  ')}
      </Text>
    </Group>
  )
}
