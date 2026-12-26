import { Button, Card, Group, Text, Textarea, Title } from '@mantine/core'
import { useRef, useState } from 'react'

import { asText, useClearProblems, useProblems } from '../api/problems'

/** What has gone wrong in the game, as text to copy or share with whoever can fix it. */
export default function ProblemsCard({ quiet = false }: { quiet?: boolean }) {
  const problems = useProblems().data ?? []
  const clear = useClearProblems()
  const box = useRef<HTMLTextAreaElement>(null)
  const [copied, setCopied] = useState(false)
  if (quiet && problems.length === 0) return null
  const text = asText(problems)

  // The app's pages may not be let near the clipboard: selecting the text and copying it always works.
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
    } catch {
      box.current?.focus()
      box.current?.select()
      setCopied(document.execCommand('copy'))
    }
  }

  return (
    <Card withBorder padding="md" component="section" aria-label="Problems">
      <Title order={4} mb={4}>
        Problems
      </Title>
      {problems.length === 0 ? (
        <Text size="sm" c="dimmed">
          Nothing has gone wrong. If something does, the details appear here for you to send on.
        </Text>
      ) : (
        <>
          <Text size="sm" c="dimmed" mb="sm">
            {problems.length === 1 ? 'Something went wrong' : `${problems.length} things went wrong`} in the game. Send this on to have it looked at. It stays on this device until you do.
          </Text>
          <Textarea ref={box} readOnly autosize minRows={4} maxRows={12} value={text} aria-label="Details of the problems" styles={{ input: { fontFamily: 'var(--mantine-font-family-monospace)', fontSize: 'max(16px, var(--mantine-font-size-xs))' } }} />
          <Group mt="sm">
            <Button onClick={() => void copy()}>{copied ? 'Copied' : 'Copy the details'}</Button>
            {'share' in navigator && (
              <Button variant="default" onClick={() => void navigator.share({ title: 'Footsim problems', text }).catch(() => undefined)}>
                Share…
              </Button>
            )}
            <Button variant="subtle" color="gray" loading={clear.isPending} onClick={() => clear.mutate(undefined, { onSuccess: () => setCopied(false) })}>
              Clear
            </Button>
          </Group>
        </>
      )}
    </Card>
  )
}
