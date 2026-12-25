import { Alert, Button, Group, Modal, NumberInput, Select, Stack, Text } from '@mantine/core'
import { useState } from 'react'

import type { Expiring } from '../api/transfers'
import { monthYear, wage } from '../lib/format'
import { useRenewal } from '../lib/renewal'

/** A new contract for one of your players whose own is ending, from his page. */
export default function RenewModal({ player: e, onClose }: { player: Expiring; onClose: () => void }) {
  const r = useRenewal(e)
  const [answer, setAnswer] = useState<{ ok: boolean; text: string } | null>(null)
  return (
    <Modal opened onClose={onClose} title={`Renew ${e.name}`} size="sm" centered>
      <Stack>
        <Text size="sm">
          On {wage(e.wage_eur)} until {monthYear(e.end_date)}. {e.willing ? `He wants ${e.years} ${e.years === 1 ? 'year' : 'years'} at ${wage(e.asks_eur)}.` : 'He won’t sign a new contract.'}
        </Text>
        {e.willing && !answer?.ok && (
          <Group align="flex-end" gap="sm">
            <Select label="Length" w={110} data={r.lengths} value={String(r.years)} onChange={(v) => v && r.setYears(Number(v))} allowDeselect={false} />
            <NumberInput label="Weekly wage" w={130} min={0} decimalScale={1} value={r.wage} onChange={r.setWage} rightSection={<Text size="xs">{r.symbol}K</Text>} />
            {r.years !== e.years && (
              <Text size="xs" c="dimmed" pb={8}>
                He asks {wage(r.asks)} for {r.years} {r.years === 1 ? 'year' : 'years'}
              </Text>
            )}
          </Group>
        )}
        {answer && <Alert color={answer.ok ? 'green' : 'red'}>{answer.text}</Alert>}
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>
            {answer?.ok || !e.willing ? 'Close' : 'Cancel'}
          </Button>
          {e.willing && !answer?.ok && (
            <Button
              loading={r.pending}
              onClick={() =>
                void r.send().then(
                  (text) => setAnswer({ ok: true, text }),
                  (error: Error) => setAnswer({ ok: false, text: error.message }),
                )
              }
            >
              Renew
            </Button>
          )}
        </Group>
      </Stack>
    </Modal>
  )
}
