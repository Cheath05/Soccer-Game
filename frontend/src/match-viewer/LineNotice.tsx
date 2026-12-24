import { Button, Text } from '@mantine/core'

import type { LinkState } from './link'

// Over the picture while the page has no line to the match. It waits on the server, paused.
export default function LineNotice({ link, again }: { link: LinkState; again: () => void }) {
  if (link === 'open' || link === 'closed') return null
  return (
    <div className="fs-live-line" role="status">
      <Text fw={700}>
        {link === 'lost' ? 'Lost the connection. Trying again…' : link === 'down' ? "Couldn't get back to the match. It's waiting where it was." : 'This match is being watched in another tab or window.'}
      </Text>
      {link !== 'lost' && (
        <Button radius="xl" h={44} onClick={again}>
          {link === 'down' ? 'Try again' : 'Watch here'}
        </Button>
      )}
    </div>
  )
}
