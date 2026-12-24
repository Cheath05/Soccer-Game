import { Button, Collapse, Group, Stack } from '@mantine/core'
import { type ReactNode, useState } from 'react'

/** A row of one country's competitions, and a button that opens the choice of country: most visits
 * are to your own country's, so the rest of the world isn't in the way. `open`: another country is
 * already chosen. */
export default function OtherCountries({ open, countries, children }: { open: boolean; countries: ReactNode; children: ReactNode }) {
  const [chosen, setChosen] = useState<boolean | null>(null)
  const shown = chosen ?? open
  return (
    <Stack gap="xs">
      <Group gap="sm" wrap="nowrap">
        {children}
        {countries && (
          <Button variant="subtle" size="sm" px="sm" style={{ flexShrink: 0 }} aria-expanded={shown} onClick={() => setChosen(!shown)}>
            {shown ? 'Hide countries' : 'Other countries'}
          </Button>
        )}
      </Group>
      <Collapse expanded={shown}>{countries}</Collapse>
    </Stack>
  )
}
