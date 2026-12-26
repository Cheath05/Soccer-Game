import { Card, Text, UnstyledButton } from '@mantine/core'
import { useEffect, useState } from 'react'

import { useReadUpdates, useSavedUpdates } from '../api/findPlayers'
import { shortDate } from '../lib/format'
import PlayerLink from './PlayerLink'

const SHOWN = 4
const sentence = (text: string) => text[0].toUpperCase() + text.slice(1)

/** What has become of the saved players lately: put up for sale, moved, out of contract. Looking at it
 * takes it off Home. */
export default function SavedNews() {
  const updates = useSavedUpdates().data
  const { mutate: read } = useReadUpdates()
  const [all, setAll] = useState(false)
  const [fresh, setFresh] = useState(0) // those new to him when he came here
  const unread = updates?.unread ?? 0
  if (unread > fresh) setFresh(unread)
  useEffect(() => {
    if (unread > 0) read()
  }, [unread, read])
  if (!updates || updates.lines.length === 0) return null
  const lines = all ? updates.lines : updates.lines.slice(0, Math.max(SHOWN, fresh))
  return (
    <Card component="section" aria-label="News of your saved players" withBorder padding="md">
      <div className="fs-panel-head">
        <h2>News of them</h2>
        {fresh > 0 && <span className="fs-count">{fresh} new</span>}
      </div>
      {lines.map((u, i) => (
        <Text key={`${u.day}-${u.player_id}-${i}`} size="sm" fw={i < fresh ? 600 : undefined} py={4}>
          <Text span size="sm" c="dimmed" mr="xs">
            {shortDate(u.day)}
          </Text>
          {u.player_id !== null ? <PlayerLink player={{ id: u.player_id, name: sentence(u.text) }} /> : sentence(u.text)}
        </Text>
      ))}
      {updates.lines.length > lines.length && (
        <UnstyledButton className="fs-todo-more" onClick={() => setAll(true)}>
          {updates.lines.length - lines.length} older
        </UnstyledButton>
      )}
    </Card>
  )
}
