import type { OfferResult } from '../api/transfers'

/** The colour of an answer to an offer: yes, a counter-offer, or no. */
export function resultColor(result: OfferResult): string {
  return result.status === 'accepted' ? 'green' : result.status === 'countered' ? 'yellow' : 'red'
}
