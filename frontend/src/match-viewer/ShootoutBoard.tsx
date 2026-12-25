import { Box, Text } from '@mantine/core'

import { onPanel, sideColors } from './colors'
import type { LiveState } from './protocol'

const FIVE = 5 // kicks each to begin with

/** A side's kicks: a filled spot for one scored, a cross for one that wasn't, and rings for those to come. */
function Kicks({ scored, of }: { scored: boolean[]; of: number }) {
  return (
    <Box style={{ display: 'flex', gap: 5 }}>
      {Array.from({ length: of }, (_, k) => (
        <Box
          key={k}
          style={{
            width: 15,
            height: 15,
            borderRadius: '50%',
            display: 'grid',
            placeItems: 'center',
            fontSize: 11,
            fontWeight: 800,
            lineHeight: 1,
            color: '#fff',
            background: scored[k] === undefined ? 'transparent' : scored[k] ? '#22a35a' : '#d8383f',
            boxShadow: scored[k] === undefined ? 'inset 0 0 0 1.5px rgba(255,255,255,0.4)' : 'none',
          }}
        >
          {scored[k] === undefined ? '' : scored[k] ? '✓' : '✕'}
        </Box>
      ))}
    </Box>
  )
}

/** A penalty shootout along the bottom of the picture, as television has it: each side's kicks, the
 * score, and who's next. */
export default function ShootoutBoard({ live }: { live: LiveState }) {
  const { shootout, teams, kits } = live
  if (!shootout) return null
  const colors = sideColors(kits, onPanel)
  const by = [0, 1].map((team) => shootout.kicks.filter((k) => k[0] === team).map((k) => k[1]))
  // after five each, one more as each is needed; only the last few are shown
  const taken = Math.max(by[0].length, by[1].length)
  const from = Math.max(0, taken - 8)
  const of = Math.max(FIVE, taken) - from
  const says = shootout.winner >= 0 ? `${teams[shootout.winner].name} win on penalties` : shootout.next && `Next: ${shootout.next}`
  return (
    <Box pos="absolute" bottom={0} left={0} right={0} style={{ display: 'flex', justifyContent: 'center', padding: '0 12px 12px', pointerEvents: 'none' }}>
      <Box role="status" aria-label="Shootout" style={{ background: 'rgba(10, 17, 27, 0.86)', borderRadius: 12, boxShadow: '0 10px 32px rgba(0,0,0,0.38)', padding: '8px 14px', maxWidth: '100%', color: '#fff' }}>
        <Box style={{ display: 'grid', gridTemplateColumns: 'minmax(0, auto) auto auto', alignItems: 'center', gap: '5px 12px' }}>
          {(shootout.first === 0 ? [0, 1] : [1, 0]).map((team) => (
            <Box key={team} style={{ display: 'contents' }}>
              <Text size="sm" fw={700} truncate style={{ borderLeft: `5px solid ${colors[team]}`, paddingLeft: 8, maxWidth: 190 }}>
                {teams[team].name}
              </Text>
              <Kicks scored={by[team].slice(from)} of={of} />
              <Text fw={800} ta="right" style={{ fontVariantNumeric: 'tabular-nums' }}>
                {shootout.score[team]}
              </Text>
            </Box>
          ))}
        </Box>
        {says && (
          <Text size="xs" mt={4} style={{ color: 'rgba(255,255,255,0.75)' }}>
            {says}
          </Text>
        )}
      </Box>
    </Box>
  )
}
