import { Box, Text, Transition } from '@mantine/core'

import { onPanel, sideColors } from './colors'
import type { GoalInfo } from './protocol'
import type { LiveState } from './protocol'

// Along the bottom of the picture once the ball is in the net (MatchView says when, from the same
// clock that draws the ball) and until play moves on: who scored, who made it, and the new score.
// The picture itself shouts GOAL.
export default function GoalBanner({ goal, live }: { goal: GoalInfo | null; live: LiveState | null }) {
  // Keep the last goal while the card fades out.
  return (
    <Transition mounted={goal !== null} transition="slide-up" duration={220} timingFunction="ease-out">
      {(style) =>
        goal && live ? (
          <Box pos="absolute" bottom={0} left={0} right={0} style={{ ...style, display: 'flex', justifyContent: 'center', padding: '0 12px 12px', pointerEvents: 'none' }}>
            <Box
              role="status"
              aria-label="Goal"
              style={{
                background: 'rgba(10, 17, 27, 0.86)',
                borderRadius: 12,
                borderLeft: `7px solid ${sideColors(live.kits, onPanel)[goal.team]}`,
                boxShadow: '0 10px 32px rgba(0,0,0,0.38)',
                padding: '9px 20px 10px 14px',
                minWidth: 250,
                maxWidth: '100%',
                color: '#fff',
              }}
            >
              <Text fw={800} style={{ fontSize: 'clamp(1.05rem, 3vw, 1.35rem)', lineHeight: 1.2 }}>
                {goal.own_goal ? `Own goal: ${goal.scorer ?? '?'}` : (goal.scorer ?? '?')}
                {goal.penalty ? ' (penalty)' : ''}
                {goal.clock && (
                  <Text span fw={600} ml={8} style={{ fontSize: '0.8em', color: 'rgba(255,255,255,0.7)', fontVariantNumeric: 'tabular-nums' }}>
                    {goal.clock}
                  </Text>
                )}
              </Text>
              <Text size="sm" style={{ color: 'rgba(255,255,255,0.75)', fontVariantNumeric: 'tabular-nums' }}>
                {goal.assist && `Assist: ${goal.assist} · `}
                {live.teams[0].name} {goal.score[0]}–{goal.score[1]} {live.teams[1].name}
              </Text>
            </Box>
          </Box>
        ) : (
          <></>
        )
      }
    </Transition>
  )
}
