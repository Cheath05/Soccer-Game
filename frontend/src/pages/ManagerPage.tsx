import { Badge, Card, SimpleGrid, Stack, Tabs, Text, Title } from '@mantine/core'

import { useManager } from '../api/manager'
import Coaches from '../components/manager/Coaches'
import JobMarket from '../components/manager/JobMarket'
import Offers from '../components/manager/Offers'
import Record from '../components/manager/Record'
import Skills from '../components/manager/Skills'
import { money, useCurrency } from '../lib/format'
import { useUrlState } from '../lib/urlState'

function Figure({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div>
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text fw={700} size="xl" className="fs-num">
        {value}
      </Text>
      <Text size="xs" c="dimmed">
        {note}
      </Text>
    </div>
  )
}

/** The manager's own career: what he earns, what he's learned with it, and where he could go. */
export default function ManagerPage() {
  useCurrency() // re-render in a newly chosen currency
  const { data: me, error } = useManager()
  const [tab, setTab] = useUrlState('tab', 'skills')
  if (error) return <Text c="dimmed">No career to show: {error.message}</Text>
  if (!me) return null
  const reach = me.vacancies.filter((v) => v.chance >= 0.1).length
  const pay = me.salary_eur + me.nation_salary_eur

  return (
    <Stack>
      <div>
        <Title order={2}>My career</Title>
        <Text c="dimmed">{[me.name, me.club?.club.name, me.nation?.name].filter(Boolean).join(' · ')}</Text>
      </div>
      <Offers me={me} />
      <Card withBorder padding="md">
        <SimpleGrid cols={3} spacing="sm">
          <Figure label="Reputation" value={`${me.reputation}`} note={me.club ? `Club: ${me.club.reputation}` : 'Out of 99'} />
          <Figure label="Salary a year" value={money(pay)} note={me.contract_until ? `Until summer ${me.contract_until}` : 'From your country'} />
          <Figure label="Savings" value={money(me.savings_eur)} note="Pays for courses and coaches" />
        </SimpleGrid>
      </Card>
      <Tabs value={tab} onChange={(v) => setTab(v ?? 'skills')} keepMounted={false}>
        <Tabs.List mb="md">
          <Tabs.Tab value="skills">Coaching skills</Tabs.Tab>
          <Tabs.Tab value="coaches">Coaches</Tabs.Tab>
          <Tabs.Tab value="jobs" rightSection={reach > 0 ? <Badge size="sm" variant="light">{reach}</Badge> : undefined}>
            Job market
          </Tabs.Tab>
          <Tabs.Tab value="record">Record</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="skills">
          <Skills me={me} />
        </Tabs.Panel>
        <Tabs.Panel value="coaches">
          <Coaches />
        </Tabs.Panel>
        <Tabs.Panel value="jobs">
          <JobMarket me={me} />
        </Tabs.Panel>
        <Tabs.Panel value="record">
          <Record me={me} />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  )
}
