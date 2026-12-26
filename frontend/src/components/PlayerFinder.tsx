import { ActionIcon, Badge, Button, Card, Chip, Collapse, Group, Loader, NumberInput, Pagination, RangeSlider, ScrollArea, SegmentedControl, Select, SimpleGrid, Slider, Stack, Switch, Table, Text, TextInput, UnstyledButton } from '@mantine/core'
import { useDebouncedCallback } from '@mantine/hooks'
import { type ReactNode, useState } from 'react'

import { type FindFilters, type FindSort, type FoundPlayer, useFindChoices, useFindPlayers, type Who } from '../api/findPlayers'
import { useCareer } from '../api/hooks'
import type { MarketPlayer } from '../api/transfers'
import { careerKind } from '../lib/career'
import { useDevice } from '../lib/device'
import { ends, extras, type Find, forWho, READY_MADE, sameFind, SORTS, START } from '../lib/finder'
import { CURRENCIES, matchesSearch, money, monthYear, nationSearchText, positionColor, ratingColor, toEuros, useCurrency, wage } from '../lib/format'
import { useRememberedState } from '../lib/remembered'
import { useUrlState } from '../lib/urlState'
import ClubLink from './ClubLink'
import LoanModal from './LoanModal'
import OfferModal from './OfferModal'
import PlayerLink from './PlayerLink'
import SavedNews from './SavedNews'
import ShortlistStar from './ShortlistStar'

const PAGE = 50
const POSITIONS = ['GK', 'CB', 'FB', 'DM', 'CM', 'AM', 'W', 'ST']
const REGIONS: Record<string, string> = { UEFA: 'Europe', CONMEBOL: 'South America', CONCACAF: 'North & Central America', CAF: 'Africa', AFC: 'Asia & Australia', OFC: 'Oceania' }
const LOAN_AGE = 23 // clubs lend their young players
const RATINGS: [number, number] = [40, 95]
const AGES: [number, number] = [15, 42]

/** Finds players anywhere in the world: a ready-made list to start from, then a country, a league,
 * a position and more, in any order. What's chosen shows at once. */
export default function PlayerFinder() {
  const { phone } = useDevice()
  const career = useCareer().data
  const start: Find = { who: career && careerKind(career) === 'college' ? 'college' : 'pro', ...START }
  const [find, setFind] = useRememberedState<Find>('find', start, 'players.find', 'visit')
  const [page, setPage] = useUrlState('page', 1)
  const { who, ...filters } = find
  const change = (next: Find) => {
    setPage(1)
    setFind(next)
  }
  const set = (patch: Partial<FindFilters>) => change({ ...find, ...patch })
  const lists = READY_MADE.filter((r) => who === 'pro' || !r.pro)
  return (
    <Stack gap="sm">
      <WhoSwitch who={who} onChange={(next) => change({ who: next, ...START, ...forWho(next, filters) })} />
      <ScrollArea type="never" aria-label="Ready-made lists">
        <Group gap={6} wrap={phone ? 'nowrap' : 'wrap'}>
          {lists.map((r) => {
            const on = sameFind(r.filters, filters)
            return (
              <Button key={r.label} size="xs" radius="xl" style={{ flexShrink: 0 }} variant={on ? 'filled' : 'default'} aria-pressed={on} onClick={() => change({ who, ...r.filters })}>
                {r.label}
              </Button>
            )
          })}
        </Group>
      </ScrollArea>
      <Filters key={who} who={who} filters={filters} set={set} clear={() => change({ who, ...START })} />
      <Results who={who} filters={filters} page={page} onPage={setPage} onSort={(sort) => set({ sort, reverse: filters.sort === sort && !filters.reverse })} empty="Nobody matches. Take a filter off to see more." />
    </Stack>
  )
}

/** The players he's saved with the star, the last first. */
export function SavedPlayers() {
  const pro = useFindChoices('pro').data?.shortlisted
  const college = useFindChoices('college').data?.shortlisted
  const [chosen, setWho] = useState<Who | null>(null)
  const [order, setOrder] = useState<{ sort: FindSort; reverse: boolean }>({ sort: 'added', reverse: false })
  const [page, setPage] = useState(1)
  if (pro === undefined || college === undefined) return <Loader />
  const who = chosen ?? (pro === 0 && college > 0 ? 'college' : 'pro')
  if (pro + college === 0) {
    return (
      <Text c="dimmed" size="sm">
        Nobody yet. Press the star (☆) beside any player, in a list or on his page, and he’s kept here until you want him.
      </Text>
    )
  }
  return (
    <Stack gap="sm">
      <SavedNews />
      {college > 0 && <WhoSwitch who={who} onChange={setWho} counts={{ pro, college }} />}
      <Results
        who={who}
        filters={{ ...order, shortlisted: true }}
        page={page}
        onPage={setPage}
        onSort={(sort) => setOrder((o) => ({ sort, reverse: o.sort === sort && !o.reverse }))}
        empty="Nobody saved here."
      />
    </Stack>
  )
}

function WhoSwitch({ who, onChange, counts }: { who: Who; onChange: (who: Who) => void; counts?: Record<Who, number> }) {
  const label = (key: Who, text: string) => ({ value: key, label: counts ? `${text} (${counts[key]})` : text })
  return <SegmentedControl aria-label="Which players" value={who} onChange={(v) => onChange(v as Who)} data={[label('pro', 'Professionals'), label('college', 'College')]} style={{ alignSelf: 'flex-start' }} />
}

function Filters({ who, filters: f, set, clear }: { who: Who; filters: FindFilters; set: (patch: Partial<FindFilters>) => void; clear: () => void }) {
  const { phone } = useDevice()
  const choices = useFindChoices(who).data
  const [open, setOpen] = useState(false)
  const { symbol, perEuro } = CURRENCIES[useCurrency()]
  const pro = who === 'pro'
  const more = extras(f)
  const [first, second] = ends(f.sort)

  // Regions first, then every country by name; found by its other names too ("Holland").
  const regions = Object.entries(REGIONS).filter(([key]) => choices?.countries.some((c) => c.region === key))
  const countryText = new Map((choices?.countries ?? []).map((c) => [c.key, nationSearchText(c.code ?? '', c.name)]))
  const countries = [
    { group: 'Regions', items: regions.map(([key, label]) => ({ value: `region:${key}`, label })) },
    { group: 'Countries', items: (choices?.countries ?? []).map((c) => ({ value: c.key, label: `${c.name} (${c.players})` })) },
  ]
  const from = f.region ? `region:${f.region}` : (f.country ?? null)
  const amount = (label: string, key: 'max_value_eur' | 'max_wage_eur', scale: number, unit: string) => (
    <NumberInput
      label={label}
      placeholder="Any"
      min={0}
      thousandSeparator=","
      leftSection={symbol}
      rightSection={<Text size="xs">{unit}</Text>}
      value={f[key] === undefined ? '' : Math.round(((f[key] * perEuro) / scale) * 100) / 100}
      onBlur={(e) => {
        const typed = e.currentTarget.value.replaceAll(',', '')
        set({ [key]: typed === '' ? undefined : toEuros(Number(typed) * scale) })
      }}
    />
  )
  return (
    <Card withBorder padding="sm">
      <Stack gap="sm">
        <SimpleGrid cols={{ base: 2, lg: 4 }} spacing="sm" verticalSpacing="xs">
          <NameBox value={f.name ?? ''} onChange={(name) => set({ name: name || undefined })} />
          <Select
            label="Country"
            placeholder="Anywhere"
            searchable
            clearable
            data={countries}
            value={from}
            nothingFoundMessage="No country found"
            filter={({ options, search }) =>
              options.flatMap((o) => {
                if (!('group' in o)) return []
                const items = o.items.filter((i) => matchesSearch(`${countryText.get(i.value) ?? ''} ${i.label}`, search))
                return items.length > 0 ? [{ group: o.group, items }] : []
              })
            }
            onChange={(v) => set(v?.startsWith('region:') ? { region: v.slice(7), country: undefined } : { region: undefined, country: v ?? undefined })}
          />
          <Select
            label={pro ? 'League' : 'Conference'}
            placeholder={pro ? 'Any league' : 'Any conference'}
            searchable
            clearable
            data={(choices?.leagues ?? []).map((l) => ({ value: l.key, label: l.name }))}
            value={f.league ?? null}
            nothingFoundMessage="None found"
            filter={({ options, search }) => options.filter((o) => 'label' in o && matchesSearch(o.label, search))}
            onChange={(v) => set({ league: v ?? undefined })}
          />
          <Group gap={6} align="end" wrap="nowrap">
            <Select
              label="Sort by"
              style={{ flex: 1 }}
              allowDeselect={false}
              maxDropdownHeight={420}
              data={SORTS.filter((s) => pro || !s.pro).map(({ value, label }) => ({ value, label }))}
              value={f.sort}
              onChange={(v) => v && set({ sort: v as FindSort, reverse: undefined })}
            />
            <Button variant="default" px="xs" title="Turn the order round" aria-label={f.reverse ? second : first} onClick={() => set({ reverse: !f.reverse })}>
              {phone ? '⇅' : f.reverse ? second : first}
            </Button>
          </Group>
        </SimpleGrid>
        <Group justify="space-between" gap="xs">
          <Chip.Group multiple value={f.position ?? []} onChange={(position) => set({ position })}>
            <Group gap={6} role="group" aria-label="Positions">
              {POSITIONS.map((p) => (
                <Chip key={p} value={p} size="xs">
                  {p}
                </Chip>
              ))}
            </Group>
          </Chip.Group>
          <Group gap={6}>
            {!sameFind(f, START) && (
              <Button size="xs" variant="subtle" onClick={clear}>
                Clear all
              </Button>
            )}
            <Button size="xs" variant={more ? 'light' : 'default'} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
              {`${open ? 'Fewer' : 'More'} filters${more ? ` (${more})` : ''}`}
            </Button>
          </Group>
        </Group>
        <Collapse expanded={open}>
          <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }} spacing="xl" verticalSpacing="lg" pt={4} pb="md" px={phone ? 4 : 'xs'}>
            <Range key={`o${f.min_overall}-${f.max_overall}`} label="Overall" span={RATINGS} value={[f.min_overall, f.max_overall]} onChange={([a, b]) => set({ min_overall: a, max_overall: b })} />
            <Range key={`a${f.min_age}-${f.max_age}`} label="Age" span={AGES} value={[f.min_age, f.max_age]} onChange={([a, b]) => set({ min_age: a, max_age: b })} />
            <AtLeast key={`p${f.min_potential}`} value={f.min_potential} onChange={(min_potential) => set({ min_potential })} />
            {pro && (
              <>
                <SimpleGrid key={`${f.max_value_eur}-${f.max_wage_eur}-${symbol}`} cols={2} spacing="sm">
                  {amount('Value up to', 'max_value_eur', 1e6, 'M')}
                  {amount('Weekly wage up to', 'max_wage_eur', 1e3, 'K')}
                </SimpleGrid>
                <Stack gap="xs">
                  <Switch label="For sale (transfer-listed)" checked={!!f.listed_only} onChange={(e) => set({ listed_only: e.currentTarget.checked })} />
                  <Switch label="Contract ends this season" checked={!!f.ending} onChange={(e) => set({ ending: e.currentTarget.checked })} />
                  <Switch label="Free agents" checked={!!f.free_agents} onChange={(e) => set({ free_agents: e.currentTarget.checked })} />
                </Stack>
              </>
            )}
          </SimpleGrid>
        </Collapse>
      </Stack>
    </Card>
  )
}

/** A name to look for, asked once he stops typing for a moment. */
function NameBox({ value, onChange }: { value: string; onChange: (name: string) => void }) {
  const [typed, setTyped] = useState(value)
  const [sent, setSent] = useState(value)
  if (value !== sent) {
    // changed from outside: a ready-made list, or Clear
    setSent(value)
    setTyped(value)
  }
  const ask = useDebouncedCallback((name: string) => {
    setSent(name)
    onChange(name)
  }, 300)
  const type = (name: string) => {
    setTyped(name)
    ask(name.trim())
  }
  return (
    <TextInput
      label="Name"
      placeholder="Any name"
      value={typed}
      onChange={(e) => type(e.currentTarget.value)}
      rightSection={
        typed && (
          <ActionIcon variant="subtle" color="gray" size="sm" aria-label="Clear the name" onClick={() => type('')}>
            ×
          </ActionIcon>
        )
      }
    />
  )
}

/** From one number to another; an end left where it starts doesn't narrow anything. */
function Range({ label, span: [min, max], value, onChange }: { label: string; span: [number, number]; value: [number | undefined, number | undefined]; onChange: (value: [number | undefined, number | undefined]) => void }) {
  const [now, setNow] = useState<[number, number]>([value[0] ?? min, value[1] ?? max])
  const any = now[0] === min && now[1] === max
  return (
    <div>
      <Group justify="space-between">
        <Text size="sm" fw={500}>
          {label}
        </Text>
        <Text size="sm" c="dimmed" className="fs-num">
          {any ? 'Any' : now[0] === min ? `Up to ${now[1]}` : now[1] === max ? `${now[0]} or more` : `${now[0]}–${now[1]}`}
        </Text>
      </Group>
      <RangeSlider
        mt={8}
        min={min}
        max={max}
        minRange={0}
        label={null}
        thumbFromLabel={`${label} from`}
        thumbToLabel={`${label} to`}
        value={now}
        onChange={setNow}
        onChangeEnd={([a, b]) => onChange([a === min ? undefined : a, b === max ? undefined : b])}
      />
    </div>
  )
}

function AtLeast({ value, onChange }: { value: number | undefined; onChange: (value: number | undefined) => void }) {
  const [now, setNow] = useState(value ?? RATINGS[0])
  return (
    <div>
      <Group justify="space-between">
        <Text size="sm" fw={500}>
          Could reach
        </Text>
        <Text size="sm" c="dimmed" className="fs-num">
          {now === RATINGS[0] ? 'Any' : `${now} or more`}
        </Text>
      </Group>
      <Slider mt={8} min={RATINGS[0]} max={RATINGS[1]} label={null} thumbLabel="Potential at least" value={now} onChange={setNow} onChangeEnd={(v) => onChange(v === RATINGS[0] ? undefined : v)} />
    </div>
  )
}

interface Column {
  sort: FindSort
  label: string
  cell: (p: FoundPlayer) => ReactNode
  numeric?: boolean
  /** Only on a wide screen, unless it's what they're in order of. */
  wide?: boolean
}

const dash = <Text span c="dimmed">–</Text>
const potential = (p: FoundPlayer) => (p.potential_low === p.potential_high ? `${p.potential_high}` : `${p.potential_low}–${p.potential_high}`)
const SEASON: Partial<Record<FindSort, Column>> = {
  apps: { sort: 'apps', label: 'Played', numeric: true, cell: (p) => p.apps },
  goals: { sort: 'goals', label: 'Goals', numeric: true, cell: (p) => p.goals },
  assists: { sort: 'assists', label: 'Assists', numeric: true, cell: (p) => p.assists },
  rating: { sort: 'rating', label: 'Rating', numeric: true, cell: (p) => p.rating?.toFixed(2) ?? dash },
}
const POTENTIAL: Column = { sort: 'potential', label: 'Potential', numeric: true, cell: potential }
const VALUE: Column = { sort: 'value', label: 'Value', numeric: true, cell: (p) => (p.value_eur === null ? dash : money(p.value_eur)) }
const WAGE: Column = { sort: 'wage', label: 'Wage', numeric: true, wide: true, cell: (p) => (p.wage_eur === null ? dash : wage(p.wage_eur)) }
const CONTRACT: Column = { sort: 'contract', label: 'Contract', wide: true, cell: (p) => (p.contract_end ? monthYear(p.contract_end) : dash) }

/** The players found, a page of them. A heading puts them in its order; pressed again, the other way. */
function Results({ who, filters, page, onPage, onSort, empty }: { who: Who; filters: FindFilters; page: number; onPage: (page: number) => void; onSort: (sort: FindSort) => void; empty: string }) {
  const { phone } = useDevice()
  const career = useCareer().data
  useCurrency() // the amounts again in a newly chosen currency
  const found = useFindPlayers(who, filters, (page - 1) * PAGE, PAGE)
  const [buying, setBuying] = useState<MarketPlayer | null>(null)
  const [borrowing, setBorrowing] = useState<MarketPlayer | null>(null)
  if (found.error) return <Text c="red">{found.error.message}</Text>
  if (!found.data) return <Loader />
  const { total, players } = found.data
  if (total === 0) return <Text c="dimmed">{empty}</Text>

  const pro = who === 'pro'
  const club = !!career && careerKind(career) === 'club' && pro
  const list = players.map((p) => p.id)
  const pages = Math.ceil(total / PAGE)
  const season = SEASON[filters.sort] ?? SEASON.goals!
  // A phone has room for one more thing than who he is and how good: what they're in order of.
  const shown = { potential: POTENTIAL, growth: POTENTIAL, wage: WAGE, contract: CONTRACT, ...SEASON }[filters.sort as string] ?? (pro ? VALUE : POTENTIAL)
  const columns: Column[] = phone ? [shown] : [POTENTIAL, ...(pro ? [VALUE, WAGE, CONTRACT] : []), season]
  const heading = (sort: FindSort, label: string) => (
    <UnstyledButton fw={600} fz="sm" onClick={() => onSort(sort)} aria-label={`Sort by ${label.toLowerCase()}`} style={{ whiteSpace: 'nowrap' }}>
      {label}
      {filters.sort === sort ? (ends(sort)[filters.reverse ? 1 : 0].match(/Highest|Latest|Oldest|Z to A/) ? ' ▾' : ' ▴') : ''}
    </UnstyledButton>
  )
  const from = (page - 1) * PAGE
  return (
    <Stack gap="xs" style={{ opacity: found.isPlaceholderData ? 0.6 : 1, transition: 'opacity 120ms' }}>
      <Text size="sm" c="dimmed" className="fs-num">
        {pages > 1 ? `${(from + 1).toLocaleString()}–${(from + players.length).toLocaleString()} of ` : ''}
        {total.toLocaleString()} {total === 1 ? 'player' : 'players'}
      </Text>
      <Table.ScrollContainer minWidth={phone ? 0 : 700}>
        <Table highlightOnHover striped horizontalSpacing={phone ? 6 : 'xs'}>
          <Table.Thead>
            <Table.Tr>
              <Table.Th w={36} p={0} aria-label="Saved" />
              <Table.Th>{heading('name', 'Player')}</Table.Th>
              {!phone && <Table.Th>{heading('position', 'Pos')}</Table.Th>}
              {!phone && <Table.Th ta="right">{heading('age', 'Age')}</Table.Th>}
              <Table.Th ta="right">{heading('overall', 'OVR')}</Table.Th>
              {!phone && <Table.Th>{heading('country', 'Country')}</Table.Th>}
              {!phone && <Table.Th>{heading('club', 'Club')}</Table.Th>}
              {columns.map((c) => (
                <Table.Th key={c.sort} ta={c.numeric ? 'right' : undefined} visibleFrom={c.wide && !phone && filters.sort !== c.sort ? 'lg' : undefined}>
                  {heading(c.sort, c.label)}
                </Table.Th>
              ))}
              {club && <Table.Th />}
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {players.map((p) => (
              <Table.Tr key={p.id} fw={p.yours ? 700 : undefined}>
                <Table.Td p={0}>
                  <ShortlistStar playerId={p.id} name={p.name} on={p.shortlisted} />
                </Table.Td>
                <Table.Td>
                  <PlayerLink player={p} list={list} />
                  {p.listed && (
                    <Badge ml={6} size="xs" color="orange" variant="light">
                      for sale
                    </Badge>
                  )}
                  {phone && (
                    <Text size="xs" c="dimmed">
                      {[p.position, `${p.age}y`, p.country, p.club?.name ?? 'Free agent'].filter(Boolean).join(' · ')}
                    </Text>
                  )}
                </Table.Td>
                {!phone && (
                  <Table.Td>
                    <Badge size="sm" variant="light" color={positionColor(p.position)} miw={36} px={6}>
                      {p.position}
                    </Badge>
                  </Table.Td>
                )}
                {!phone && <Table.Td ta="right">{p.age}</Table.Td>}
                <Table.Td ta="right" fw={700} c={ratingColor(p.overall)}>
                  {p.overall}
                </Table.Td>
                {!phone && <Table.Td>{p.country ?? dash}</Table.Td>}
                {!phone && (
                  <Table.Td>
                    {p.club ? <ClubLink club={p.club} /> : <Text size="sm" c="dimmed">Free agent</Text>}
                    {p.league && (
                      <Text size="xs" c="dimmed">
                        {p.league}
                      </Text>
                    )}
                  </Table.Td>
                )}
                {columns.map((c) => (
                  <Table.Td key={c.sort} ta={c.numeric ? 'right' : undefined} style={{ whiteSpace: 'nowrap' }} className="fs-num" visibleFrom={c.wide && !phone && filters.sort !== c.sort ? 'lg' : undefined}>
                    {c.cell(p)}
                  </Table.Td>
                ))}
                {club && (
                  <Table.Td>
                    {!p.yours && (
                      <Group gap={4} wrap={phone ? 'wrap' : 'nowrap'} justify="flex-end">
                        <Button size="compact-sm" variant="light" onClick={() => setBuying(p)}>
                          {p.club ? 'Offer' : 'Sign'}
                        </Button>
                        {!phone && p.club && p.age <= LOAN_AGE && (
                          <Button size="compact-sm" variant="subtle" onClick={() => setBorrowing(p)}>
                            Loan
                          </Button>
                        )}
                      </Group>
                    )}
                  </Table.Td>
                )}
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>
      {pages > 1 && (
        <Group justify="center">
          <Pagination total={pages} value={Math.min(page, pages)} onChange={onPage} siblings={phone ? 0 : 1} size={phone ? 'sm' : 'md'} getControlProps={(control) => ({ 'aria-label': `${control} page` })} />
        </Group>
      )}
      {buying && <OfferModal player={buying} onClose={() => setBuying(null)} />}
      {borrowing && <LoanModal player={borrowing} onClose={() => setBorrowing(null)} />}
    </Stack>
  )
}
