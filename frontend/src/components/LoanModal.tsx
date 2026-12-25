import { Alert, Button, Group, Modal, Select, Stack, Text } from '@mantine/core'
import { useState } from 'react'

import { type LoanLength, type MarketPlayer, type OfferResult, useAskLoan, useLoanOptions } from '../api/transfers'
import { shortDate } from '../lib/format'
import { resultColor } from '../lib/offers'

/** A choice of loan length: half a season, to the season's end, or to the end of next season. */
export function LoanLengthPicker({ options, value, onChange }: { options: { length: LoanLength; label: string; end: string; allowed: boolean }[]; value: LoanLength; onChange: (v: LoanLength) => void }) {
  return (
    <Select
      label="How long"
      size="sm"
      w={300}
      maw="100%"
      data={options.map((o) => ({ value: o.length, label: `${o.label} (to ${shortDate(o.end)} ${o.end.slice(0, 4)})`, disabled: !o.allowed }))}
      value={value}
      onChange={(v) => onChange((v ?? 'season') as LoanLength)}
      allowDeselect={false}
    />
  )
}

export default function LoanModal({ player, onClose }: { player: MarketPlayer; onClose: () => void }) {
  const ask = useAskLoan()
  const options = useLoanOptions(player.id).data ?? []
  const [share, setShare] = useState<string>('100')
  const [length, setLength] = useState<LoanLength>('season')
  const [result, setResult] = useState<OfferResult | null>(null)
  return (
    <Modal opened onClose={onClose} title={`Borrow ${player.name}`} size="sm">
      <Stack>
        <Text size="sm" c="dimmed">
          His club lends only players it can spare, and he goes where he'll play.
        </Text>
        {options.length > 0 && <LoanLengthPicker options={options} value={length} onChange={setLength} />}
        <Select
          label="You pay of his wage"
          data={[
            { value: '50', label: '50%' },
            { value: '75', label: '75%' },
            { value: '100', label: '100%' },
          ]}
          value={share}
          onChange={(v) => setShare(v ?? '100')}
          allowDeselect={false}
        />
        {result && (
          <Alert color={resultColor(result)} title={result.status === 'accepted' ? 'Done' : 'No deal'}>
            {result.message}
          </Alert>
        )}
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>
            {result?.status === 'accepted' ? 'Close' : 'Cancel'}
          </Button>
          {result?.status !== 'accepted' && (
            <Button loading={ask.isPending} onClick={() => void ask.mutateAsync({ player_id: player.id, share: Number(share) / 100, length }).then(setResult)}>
              Ask to borrow him
            </Button>
          )}
        </Group>
      </Stack>
    </Modal>
  )
}
