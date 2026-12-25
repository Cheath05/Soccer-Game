import { Link } from '@tanstack/react-router'

import { rememberPlayerList } from '../lib/playerList'

/** A player's name that opens his page. The click stays on the link, so it also works inside rows that open something else.
 * `list`: the ids of the list he's in, as shown, which Previous and Next on his page then walk. */
export default function PlayerLink({ player, label, list }: { player: { id: number; name: string }; label?: string; list?: number[] }) {
  return (
    <Link
      to="/players/$playerId"
      params={{ playerId: String(player.id) }}
      onClick={(e) => {
        e.stopPropagation()
        if (list) rememberPlayerList(list)
      }}
      style={{ color: 'inherit', textDecoration: 'none' }}
      onMouseEnter={(e) => (e.currentTarget.style.textDecoration = 'underline')}
      onMouseLeave={(e) => (e.currentTarget.style.textDecoration = 'none')}
    >
      {label ?? player.name}
    </Link>
  )
}
