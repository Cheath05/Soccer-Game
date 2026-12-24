import { Button, Card, Group, Progress, SimpleGrid, Stack, Text } from '@mantine/core'

import { type Manager, useStartCourse } from '../../api/manager'
import { longDate, money } from '../../lib/format'
import { payDaysTo } from './savings'

/** The four coaching skills, each with the course to its next level. */
export default function Skills({ me }: { me: Manager }) {
  const start = useStartCourse()
  return (
    <Stack gap="sm">
      <SimpleGrid cols={{ base: 1, sm: 2 }}>
        {me.skills.map((skill) => {
          const learning = me.course?.skill === skill.key
          const short = skill.cost_eur !== null && skill.cost_eur > me.savings_eur
          const wait = short ? payDaysTo(me, skill.cost_eur!) : null
          return (
            <Card key={skill.key} withBorder>
              <Group justify="space-between" align="baseline">
                <Text fw={700}>{skill.name}</Text>
                <Text className="fs-num" size="lg">
                  {skill.level}
                  <Text span size="sm" c="dimmed">
                    {' '}
                    / {skill.levels}
                  </Text>
                </Text>
              </Group>
              <Progress mt={6} value={(100 * skill.level) / skill.levels} aria-label={`${skill.name} level`} />
              <Text size="sm" c="dimmed" mt="xs">
                {skill.does}
              </Text>
              <Text size="sm" mt={4}>
                {skill.now}
              </Text>
              <Group justify="space-between" mt="sm" gap="xs" style={{ marginTop: 'auto', paddingTop: 12 }}>
                {learning && me.course ? (
                  <Text size="sm" c="var(--fs-accent-text)">
                    On the course until {longDate(me.course.done)}
                  </Text>
                ) : skill.cost_eur === null ? (
                  <Text size="sm">Nothing left to learn</Text>
                ) : (
                  <>
                    <Text size="sm" c="dimmed" style={{ flex: 1 }}>
                      Next: {skill.next}
                      {wait !== null && ` You can afford it in ${wait === 1 ? 'a month' : `about ${wait} months`}.`}
                    </Text>
                    <Button
                      size="sm"
                      variant={short ? 'default' : 'filled'}
                      disabled={short || me.course !== null}
                      loading={start.isPending && start.variables === skill.key}
                      onClick={() => start.mutate(skill.key)}
                    >
                      {money(skill.cost_eur)} · {skill.weeks} weeks
                    </Button>
                  </>
                )}
              </Group>
            </Card>
          )
        })}
      </SimpleGrid>
      {start.error && <Text c="red">{start.error.message}</Text>}
    </Stack>
  )
}
