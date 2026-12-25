import { Stack, Tabs, Title } from '@mantine/core'

import PlayerFinder, { SavedPlayers } from '../components/PlayerFinder'
import { useUrlState } from '../lib/urlState'

/** Players anywhere in the world, for a career without transfers (a club's finds them on Transfers). */
export default function PlayersPage() {
  const [tab, setTab] = useUrlState<string | null>('tab', 'find')
  return (
    <Stack>
      <Title order={2}>Players</Title>
      <Tabs value={tab} onChange={setTab} keepMounted={false}>
        <Tabs.List>
          <Tabs.Tab value="find">Find players</Tabs.Tab>
          <Tabs.Tab value="saved">Saved players</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="find" pt="md">
          <PlayerFinder />
        </Tabs.Panel>
        <Tabs.Panel value="saved" pt="md">
          <SavedPlayers />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  )
}
