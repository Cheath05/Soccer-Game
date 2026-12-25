import { ActionIcon, Button } from '@mantine/core'

import { useSetShortlisted } from '../api/transfers'

/** A star that saves a player for later (Saved players) or takes him off: a small one for a list, or a
 * button with its name for his page. */
export default function ShortlistStar({ playerId, name, on: saved, labelled = false }: { playerId: number; name: string; on: boolean; labelled?: boolean }) {
  const set = useSetShortlisted()
  const on = set.isPending ? set.variables.shortlisted : saved // at once, not when it's been saved
  const label = on ? `Take ${name} off your saved players` : `Save ${name} for later`
  const press = () => set.mutate({ playerId, shortlisted: !on })
  const title = set.error?.message ?? label
  const star = (
    <span aria-hidden style={{ fontSize: 17, lineHeight: 1, color: on ? 'var(--mantine-color-yellow-5)' : undefined }}>
      {on ? '★' : '☆'}
    </span>
  )
  if (labelled) {
    return (
      <Button variant="default" size="sm" leftSection={star} aria-pressed={on} title={title} disabled={set.isPending} onClick={press}>
        {on ? 'Saved' : 'Save for later'}
      </Button>
    )
  }
  return (
    <ActionIcon variant="subtle" color="gray" size={30} aria-label={label} aria-pressed={on} title={title} disabled={set.isPending} onClick={press}>
      {star}
    </ActionIcon>
  )
}
