import { Button, Card, Group, Text, Title } from '@mantine/core'
import { Link } from '@tanstack/react-router'

/** In place of a page that broke. What broke is kept (main.tsx), for Settings to show. */
export default function PageBroke({ reset }: { reset: () => void }) {
  return (
    <Card withBorder padding="lg" m="md" role="alert">
      <Title order={3}>This page broke</Title>
      <Text my="sm">Your career is safe. What went wrong has been noted: Settings, Problems has the details to send on.</Text>
      <Group>
        <Button onClick={reset}>Try again</Button>
        <Button variant="default" component={Link} to="/settings" onClick={reset}>
          Settings
        </Button>
      </Group>
    </Card>
  )
}
