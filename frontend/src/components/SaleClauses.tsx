// Clauses in a sale (the 12 Oct backlog): a sell-on percentage of the next fee, and a buy-back
// for a set fee lasting a number of seasons. The editor is what the user writes into a sale of
// one of their players (lib/clauses.ts has the draft and the text).
import { Group, NumberInput, Select, Switch, Text } from '@mantine/core'

import type { ClauseList } from '../api/transfers'
import type { ClauseDraft } from '../lib/clauses'
import { CURRENCIES, money, useCurrency } from '../lib/format'

export function ClauseEditor({ draft, onChange, rules, feeEur }: { draft: ClauseDraft; onChange: (d: ClauseDraft) => void; rules: ClauseList['rules'] | undefined; feeEur: number }) {
  const { symbol, perEuro } = CURRENCIES[useCurrency()]
  const max = rules?.sell_on_max ?? 50
  const step = rules?.sell_on_step ?? 5
  const maxYears = rules?.buy_back_max_years ?? 3
  const sellOn = Array.from({ length: Math.floor(max / step) + 1 }, (_, i) => i * step)
  const lowest = feeEur * (rules?.buy_back_min_ratio ?? 1)
  return (
    <Group gap="sm" align="end" wrap="wrap">
      <Select
        size="xs"
        w={120}
        label="Sell-on"
        data={sellOn.map((p) => ({ value: String(p), label: p === 0 ? 'None' : `${p}%` }))}
        value={String(draft.sellOn)}
        onChange={(v) => onChange({ ...draft, sellOn: Number(v ?? 0) })}
        allowDeselect={false}
      />
      <Switch
        size="xs"
        label="Buy-back"
        checked={draft.buyBack}
        onChange={(e) => {
          const on = e.currentTarget.checked
          const start = Math.ceil(((lowest * 1.5 * perEuro) / 1e6) * 10) / 10
          onChange({ ...draft, buyBack: on, buyBackShown: on && draft.buyBackShown === '' ? start : draft.buyBackShown })
        }}
      />
      {draft.buyBack && (
        <>
          <NumberInput
            size="xs"
            w={110}
            label="For"
            decimalScale={2}
            min={0}
            value={draft.buyBackShown}
            onChange={(v) => onChange({ ...draft, buyBackShown: v })}
            rightSection={<Text size="xs">{symbol}M</Text>}
          />
          <Select
            size="xs"
            w={120}
            label="Lasting"
            data={Array.from({ length: maxYears }, (_, i) => ({ value: String(i + 1), label: i === 0 ? '1 season' : `${i + 1} seasons` }))}
            value={String(draft.years)}
            onChange={(v) => onChange({ ...draft, years: Number(v ?? 1) })}
            allowDeselect={false}
          />
        </>
      )}
      {draft.buyBack && lowest > 0 && (
        <Text size="xs" c="dimmed">
          At least {money(lowest)}
        </Text>
      )}
    </Group>
  )
}
