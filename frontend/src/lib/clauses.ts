// Clauses in a sale: a sell-on and a buy-back (components/SaleClauses.tsx edits them).
import type { ClausesIn, SaleClauses } from '../api/transfers'
import { money, toEuros } from './format'

export function describeClauses(c: SaleClauses | undefined): string | null {
  if (!c) return null
  const parts: string[] = []
  if (c.sell_on_percent > 0) parts.push(`a ${c.sell_on_percent}% sell-on`)
  if (c.buy_back_until) parts.push(`a buy-back for ${money(c.buy_back_eur)} until ${new Date(`${c.buy_back_until}T12:00:00`).toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })}`)
  return parts.length ? parts.join(' and ') : null
}

export interface ClauseDraft {
  sellOn: number
  buyBack: boolean
  buyBackShown: number | string // in millions of the shown currency
  years: number
}

export const NO_DRAFT: ClauseDraft = { sellOn: 0, buyBack: false, buyBackShown: '', years: 1 }

/** The draft as the server takes it (euros). */
export function draftClauses(d: ClauseDraft): ClausesIn {
  const buyBack = d.buyBack && d.buyBackShown !== '' && Number(d.buyBackShown) > 0
  return {
    sell_on_percent: d.sellOn,
    buy_back_eur: buyBack ? toEuros(Number(d.buyBackShown) * 1e6) : 0,
    buy_back_years: buyBack ? d.years : 0,
  }
}
