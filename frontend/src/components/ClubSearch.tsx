import { Select } from '@mantine/core'
import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { useCareer, useClubSearch } from '../api/hooks'
import { usePlayerSearch } from '../api/players'
import { useDevice } from '../lib/device'
import { type Recent, careerKey, recents } from '../lib/recent'

const CLUBS = 5 // with the players found too, the list stays short enough to see whole

/** Finds any club or player by a few letters of the name (accents ignored) and opens the page. The
 * server does the matching. Before anything is typed it offers the last ones looked at. */
export default function ClubSearch({ w, onPick }: { w?: number | string; onPick?: () => void }) {
  const navigate = useNavigate()
  const career = useCareer().data
  const { phone } = useDevice()
  const [query, setQuery] = useState('')
  const [lately, setLately] = useState<Recent[]>([])
  const typed = query.trim().length >= 2
  const clubs = useClubSearch(query)
  const players = usePlayerSearch(query)
  const found: { group: string; items: Recent[] }[] = typed
    ? [
        {
          group: 'Clubs',
          items: (clubs.data ?? []).slice(0, CLUBS).map((c) => ({ kind: 'club', id: c.id, name: c.name, detail: [c.competition, c.nation].filter(Boolean).join(' · ') })),
        },
        {
          group: 'Players',
          items: (players.data ?? []).map((p) => ({ kind: 'player', id: p.id, name: p.name, detail: `${p.position} ${p.overall} · ${p.age}y · ${p.club?.name ?? 'Free agent'}` })),
        },
      ]
    : [{ group: 'Looked at lately', items: query ? [] : lately }]
  const shown = found.filter((g) => g.items.length > 0)
  const value = (r: Recent) => `${r.kind}:${r.id}`
  const details = new Map(shown.flatMap((g) => g.items.map((r) => [value(r), r.detail])))
  return (
    <Select
      aria-label="Find a club or a player"
      placeholder="Find a club or player…"
      data-find // the / key goes to it (Layout)
      w={w}
      searchable
      clearable
      value={null}
      searchValue={query}
      onSearchChange={setQuery}
      onDropdownOpen={() => career && setLately(recents(careerKey(career)))}
      maxDropdownHeight={360}
      // On a phone it's part of the More sheet, and slides up with it.
      comboboxProps={phone ? { withinPortal: false, middlewares: { flip: false } } : { width: 280, position: 'bottom-end' }}
      data={shown.map((g) => ({ group: g.group, items: g.items.map((r) => ({ value: value(r), label: r.name })) }))}
      filter={({ options }) => options}
      nothingFoundMessage={typed && !clubs.isFetching && !players.isFetching ? 'Nobody by that name' : null}
      renderOption={({ option }) => (
        <div>
          <div>{option.label}</div>
          {details.get(option.value) && <div style={{ fontSize: 'var(--mantine-font-size-xs)', opacity: 0.65 }}>{details.get(option.value)}</div>}
        </div>
      )}
      onChange={(picked) => {
        if (!picked) return
        const [kind, id] = picked.split(':')
        setQuery('')
        onPick?.()
        if (kind === 'club') void navigate({ to: '/clubs/$clubId', params: { clubId: id } })
        else void navigate({ to: '/players/$playerId', params: { playerId: id } })
      }}
    />
  )
}
