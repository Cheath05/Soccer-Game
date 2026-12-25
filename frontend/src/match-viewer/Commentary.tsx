// The match in words, newest first, as far as the picture has got.

import { Box, Stack, Text } from '@mantine/core'
import { memo } from 'react'

import { swatch } from './colors'
import type { FeedItem, Kit } from './protocol'

const IMPORTANT = new Set(['goal', 'red', 'yellow', 'penalty', 'sub', 'injury', 'half_time', 'full_time', 'penalties', 'shootout', 'added_time', 'period_start'])

const Line = memo(function Line({ item, colour }: { item: FeedItem; colour: string | null }) {
  return (
    <Text size="sm" fw={IMPORTANT.has(item.type) ? 700 : 400} c={item.type === 'goal' ? 'teal' : undefined}>
      <Text span c="dimmed" size="xs" style={{ fontVariantNumeric: 'tabular-nums' }}>
        {item.clock}{' '}
      </Text>
      {colour && <Box component="span" display="inline-block" w={8} h={8} mr={6} style={{ background: colour, borderRadius: 2 }} />}
      {item.text}
    </Text>
  )
})

/** ``unseenT``: a goal whose ball isn't in the net yet, which isn't told before it's seen. */
export default memo(function Commentary({ feed, kits, unseenT }: { feed: FeedItem[]; kits: [Kit, Kit]; unseenT: number | null }) {
  const colours = kits.map(swatch)
  return (
    <Stack gap={4}>
      {feed.map((f) =>
        f.type === 'goal' && unseenT !== null && Math.abs(f.t - unseenT) < 0.05 ? null : <Line key={f.n} item={f} colour={f.team === null ? null : colours[f.team]} />,
      )}
    </Stack>
  )
})
