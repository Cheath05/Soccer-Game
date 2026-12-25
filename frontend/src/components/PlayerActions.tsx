import { Button, Group } from '@mantine/core'
import { type ReactNode, useState } from 'react'

import { useCareer } from '../api/hooks'
import { type Expiring, type MarketPlayer, useExpiring } from '../api/transfers'
import type { PlayerDetail } from '../api/types'
import { careerKind } from '../lib/career'
import LoanModal from './LoanModal'
import OfferModal from './OfferModal'
import RenewModal from './RenewModal'
import ShortlistStar from './ShortlistStar'

const LOAN_AGE = 23 // clubs lend their young players (as on Transfers)

/** What a club's manager can do about a player from his page: sign him, borrow him or keep an eye
 * on him; or, for his own, renew a contract that's ending. `children`: other actions. */
export default function PlayerActions({ player: p, children }: { player: PlayerDetail; children?: ReactNode }) {
  const career = useCareer().data
  const club = !!career && careerKind(career) === 'club'
  // College players and those who play at home for clubs outside the game aren't on the market.
  const market = club && !p.own_player && !p.retired && !p.college && !p.international?.home_based
  const ending = club && p.own_player && !p.college && p.contract_end <= career.season_end
  const contract = useExpiring(ending).data?.find((e) => e.player_id === p.id)
  const [offering, setOffering] = useState<MarketPlayer | null>(null)
  const [borrowing, setBorrowing] = useState<MarketPlayer | null>(null)
  const [renewing, setRenewing] = useState<Expiring | null>(null) // kept as he was: signed, he's no longer on the list

  const target: MarketPlayer = {
    id: p.id,
    name: p.name,
    age: p.age,
    position: p.position,
    overall: p.overall,
    club: p.club,
  }
  const saves = !p.own_player && !p.retired && !p.international?.home_based // in any kind of career
  if (!saves && !(ending && contract) && !children) return null
  return (
    <Group gap="xs">
      {market && (
        <>
          <Button size="sm" onClick={() => setOffering(target)}>
            {p.club ? 'Make an offer' : 'Offer a contract'}
          </Button>
          {p.club && p.age <= LOAN_AGE && (
            <Button size="sm" variant="light" onClick={() => setBorrowing(target)}>
              Borrow
            </Button>
          )}
        </>
      )}
      {saves && <ShortlistStar labelled playerId={p.id} name={p.name} on={!!p.shortlisted} />}
      {ending && contract && (
        <Button size="sm" onClick={() => setRenewing(contract)}>
          Renew contract
        </Button>
      )}
      {children}
      {offering && <OfferModal player={offering} onClose={() => setOffering(null)} />}
      {borrowing && <LoanModal player={borrowing} onClose={() => setBorrowing(null)} />}
      {renewing && <RenewModal player={renewing} onClose={() => setRenewing(null)} />}
    </Group>
  )
}
