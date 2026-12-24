import { Badge, Group, Stack, Text, UnstyledButton } from '@mantine/core'

import type { PlayingStyle } from '../api/types'

const VERDICTS = {
  good: { label: 'Suits your side', color: 'teal' },
  fair: { label: 'Workable', color: 'gray' },
  poor: { label: 'Doesn’t suit', color: 'orange' },
} as const

/** "good at passing and pace up front; short of stamina", or nothing if they're no different from most. */
function because(style: PlayingStyle): string {
  const list = (some: PlayingStyle['needs']) => some.map((n) => n.name).join(', ')
  const good = list(style.needs.filter((n) => n.points >= 1.5))
  const poor = list(style.needs.filter((n) => n.points <= -1.5))
  return [good && `Good for your level: ${good}.`, poor && `Short of: ${poor}.`].filter(Boolean).join(' ')
}

/** The ways of playing, how well each one suits the eleven picked, and why. Picking one sets the team
 * instructions; ``current`` is the one they are now, if they're one. */
export default function StylePicker({ styles, current, onPick }: { styles: PlayingStyle[]; current: string | null; onPick: (style: PlayingStyle) => void }) {
  return (
    <Stack gap={6} role="radiogroup" aria-label="Playing style">
      {styles.map((style) => {
        const on = style.key === current
        const verdict = VERDICTS[style.verdict]
        return (
          <UnstyledButton
            key={style.key}
            role="radio"
            aria-checked={on}
            onClick={() => !on && onPick(style)}
            px="sm"
            py={8}
            style={{ borderRadius: 10, border: `1px solid ${on ? 'var(--mantine-primary-color-filled)' : 'var(--mantine-color-default-border)'}`, background: on ? 'var(--mantine-primary-color-light)' : undefined }}
          >
            <Group justify="space-between" wrap="nowrap" gap="xs">
              <Text size="sm" fw={600}>
                {style.name}
              </Text>
              {style.needs.length > 0 && (
                <Badge size="sm" variant="light" color={verdict.color} style={{ flex: 'none' }}>
                  {verdict.label}
                </Badge>
              )}
            </Group>
            <Text size="xs" c="dimmed">
              {style.about}
              {on && style.risk && ` ${style.risk}`}
            </Text>
            {style.known > 0 && (
              <Text size="xs" mt={2} c="var(--fs-accent-text)">
                Your side knows it {Math.round(100 * style.known)}%
              </Text>
            )}
            {because(style) && (
              <Text size="xs" mt={2}>
                {because(style)}
              </Text>
            )}
          </UnstyledButton>
        )
      })}
    </Stack>
  )
}
