import { useState } from 'react'

import { type Expiring, useRenew } from '../api/transfers'
import { CURRENCIES, toEuros, useCurrency } from './format'

/** The terms being put to a player whose contract is ending: the length, and the wage (thousands
 * a week in the money shown), which follows the length until one is typed. */
export function useRenewal(e: Expiring) {
  const { perEuro, symbol } = CURRENCIES[useCurrency()]
  const renewal = useRenew()
  const [years, setYears] = useState(e.years)
  const [typed, setTyped] = useState<number | string | null>(null)
  const asks = e.asks_by_years?.[String(years)] ?? e.asks_eur
  const wage = typed ?? Math.round((asks * perEuro) / 100) / 10
  return {
    symbol,
    years,
    lengths: Array.from({ length: e.max_years ?? 5 }, (_, i) => ({ value: String(i + 1), label: i === 0 ? '1 year' : `${i + 1} years` })),
    asks, // what he asks for that length, in euros
    wage,
    pending: renewal.isPending,
    setYears: (n: number) => {
      setYears(n)
      setTyped(null)
    },
    setWage: setTyped,
    /** Resolves to the news, or fails with the reason he turned it down. */
    send: () => renewal.mutateAsync({ playerId: e.player_id, years, wage_eur: toEuros(Number(wage) * 1e3) }).then((r) => r.message),
  }
}
