import { ActionIcon, Button, Menu, Text } from '@mantine/core'

import { clipText, type Clip, type Clips } from './clips'
import type { FeedItem } from './protocol'

const again = (
  <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.200" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 5a7 7 0 1 1-6.600 4.700" />
    <path d="M4.200 4.500v5.200h5.200" />
  </svg>
)

/** The button beside the sound's: a menu of what there is to see again. */
export function WatchAgain({ clips, feed, size, onWatch }: { clips: Clips; feed: FeedItem[]; size: number; onWatch: (clip: Clip) => void }) {
  const list = [clips.goal, clips.chance].filter((c) => c !== null)
  return (
    <Menu position="top" withinPortal shadow="md" zIndex={320}>
      <Menu.Target>
        <ActionIcon variant="default" radius="xl" size={size} aria-label="Watch again" disabled={!list.length} title={list.length ? 'Watch again' : 'Watch again: the last goal and the last big chance, once there is one'}>
          {again}
        </ActionIcon>
      </Menu.Target>
      <Menu.Dropdown>
        <Menu.Label>Watch again, in slow motion</Menu.Label>
        {list.map((clip) => (
          <Menu.Item key={clip.kind} py={size > 40 ? 12 : undefined} onClick={() => onWatch(clip)}>
            {clipText(clip, feed)}
          </Menu.Item>
        ))}
      </Menu.Dropdown>
    </Menu>
  )
}

/** Offered over the picture for a little while after a goal or a big chance. */
export function AgainOffer({ clip, big, onWatch }: { clip: Clip; big: boolean; onWatch: (clip: Clip) => void }) {
  return (
    <div className="fs-live-again">
      <Button radius="xl" h={big ? 44 : 36} leftSection={again} color="dark" onClick={() => onWatch(clip)}>
        {clip.kind === 'goal' ? 'See the goal again' : 'See that again'}
      </Button>
    </div>
  )
}

/** In place of the match's controls while a replay is on: the match waits where it was. */
export function ReplayBar({ clips, showing, feed, big, onWatch, onBack }: { clips: Clips; showing: Clip; feed: FeedItem[]; big: boolean; onWatch: (clip: Clip) => void; onBack: () => void }) {
  const other = [clips.goal, clips.chance].find((c) => c && c !== showing)
  const h = big ? 44 : 34
  return (
    <div className="fs-live-controls" role="group" aria-label="Replay">
      <Button radius="xl" h={h} onClick={onBack}>
        Back to the match
      </Button>
      {other && (
        <Button radius="xl" h={h} variant="default" onClick={() => onWatch(other)}>
          {clipText(other, feed)}
        </Button>
      )}
      {!big && (
        <Text size="sm" c="dimmed">
          The match waits where it was.
        </Text>
      )}
    </div>
  )
}
