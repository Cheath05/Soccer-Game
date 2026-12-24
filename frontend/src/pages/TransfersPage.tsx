import { Alert, Anchor, Badge, Button, Card, Collapse, Group, Modal, NumberInput, SegmentedControl, Select, Stack, Switch, Table, Tabs, Text, TextInput, Title } from '@mantine/core'
import type { ComboboxParsedItem, OptionsFilter } from '@mantine/core'
import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { useCareer, useNations, useSquad, useWorldLeagues } from '../api/hooks'
import {
  type Bid,
  type LoanLength,
  type MarketPlayer,
  type OfferResult,
  type SearchFilters,
  useAnswerBid,
  useAskLoan,
  useBids,
  useBuyBack,
  useClauseQuote,
  useClauses,
  useLoanOptions,
  useExpiring,
  type AvailabilityStatus,
  useAvailability,
  useLoans,
  useMarketSearch,
  useRenew,
  useSetAvailability,
  useTransferHistory,
} from '../api/transfers'
import PlayerLink from '../components/PlayerLink'
import ClubLink from '../components/ClubLink'
import OfferModal from '../components/OfferModal'
import { ClauseEditor } from '../components/SaleClauses'
import { type ClauseDraft, NO_DRAFT, draftClauses } from '../lib/clauses'
import MarketOverview from '../components/MarketOverview'
import { useDevice } from '../lib/device'
import { useUrlState } from '../lib/urlState'
import { CURRENCIES, groupByNation, matchesSearch, money, monthYear, nationSearchText, shortDate, toEuros, useCurrency, wage } from '../lib/format'

const POSITIONS = ['GK', 'CB', 'FB', 'DM', 'CM', 'AM', 'W', 'ST']

function resultColor(result: OfferResult): string {
  return result.status === 'accepted' ? 'green' : result.status === 'countered' ? 'yellow' : 'red'
}

/** A choice of loan length: half a season, to the season's end, or to the end of next season. */
function LoanLengthPicker({ options, value, onChange }: { options: { length: LoanLength; label: string; end: string; allowed: boolean }[]; value: LoanLength; onChange: (v: LoanLength) => void }) {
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

function LoanModal({ player, onClose }: { player: MarketPlayer; onClose: () => void }) {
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

function SearchTab() {
  const { phone } = useDevice()
  const [filtersOpen, setFiltersOpen] = useState(false)
  const currency = useCurrency()
  const { symbol } = CURRENCIES[currency]
  const leagues = useWorldLeagues().data ?? []
  // The league box lists leagues under their country (the big five first, then the server's
  // ranking) and finds one by its own name or its country's.
  const countries = groupByNation(leagues, useNations().data)
  const leagueData = countries.map((c) => ({ group: c.name, items: c.leagues.map((l) => ({ value: l.key, label: l.name })) }))
  const countryText = new Map(countries.map((c) => [c.name, nationSearchText(c.code, c.name)]))
  const leagueFilter: OptionsFilter = ({ options, search }) => {
    const found: ComboboxParsedItem[] = []
    for (const item of options) {
      if (!('group' in item)) continue
      const items = item.items.filter((l) => matchesSearch(`${countryText.get(String(item.group)) ?? ''} ${l.label}`, search))
      if (items.length > 0) found.push({ group: item.group, items })
    }
    return found
  }
  const navigate = useNavigate()
  // In the URL, so Back from a player's page brings the same form and the same results.
  const [form, setForm] = useUrlState<SearchFilters & { max_value_shown?: number }>('form', { min_overall: 60, max_overall: 99, max_age: 35 })
  const [filters, setFilters] = useUrlState<SearchFilters | null>('search', null)
  const [target, setTarget] = useState<MarketPlayer | null>(null)
  const [borrow, setBorrow] = useState<MarketPlayer | null>(null)
  const results = useMarketSearch(filters)
  const runSearch = () => {
    const { max_value_shown, ...rest } = form
    setFilters({ ...rest, max_value_eur: max_value_shown === undefined ? undefined : toEuros(max_value_shown * 1e6) })
    setFiltersOpen(false)
  }
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }))

  return (
    <Stack>
      <Card withBorder>
        {phone && (
          <Group justify="space-between" mb={filtersOpen ? 'sm' : 0}>
            <Button variant="default" onClick={() => setFiltersOpen((o) => !o)}>
              {filtersOpen ? 'Hide filters' : 'Filters'}
            </Button>
            <Button onClick={runSearch}>Search</Button>
          </Group>
        )}
        <Collapse expanded={!phone || filtersOpen}>
        <Group align="end" wrap="wrap">
          <TextInput label="Name" value={form.name ?? ''} onChange={(e) => set({ name: e.currentTarget.value })} w={160} />
          <Select label="Position" data={POSITIONS} value={form.position ?? null} onChange={(v) => set({ position: v ?? undefined })} clearable w={110} />
          <NumberInput label="Overall from" value={form.min_overall} onChange={(v) => set({ min_overall: Number(v) || 0 })} w={110} />
          <NumberInput label="to" value={form.max_overall} onChange={(v) => set({ max_overall: Number(v) || 99 })} w={80} />
          <NumberInput label="Age up to" value={form.max_age} onChange={(v) => set({ max_age: Number(v) || 45 })} w={100} />
          <NumberInput label={`Value up to (${symbol}M)`} value={form.max_value_shown ?? ''} onChange={(v) => set({ max_value_shown: v === '' ? undefined : Number(v) })} w={150} />
          <Select
            label="League"
            data={leagueData}
            filter={leagueFilter}
            nothingFoundMessage="No league found"
            value={form.league ?? null}
            onChange={(v) => set({ league: v ?? undefined })}
            clearable
            searchable
            w={190}
          />
          <Switch label="Free agents" checked={!!form.free_agents} onChange={(e) => set({ free_agents: e.currentTarget.checked })} />
          <Switch label="Listed only" checked={!!form.listed_only} onChange={(e) => set({ listed_only: e.currentTarget.checked })} />
          {!phone && <Button onClick={runSearch}>Search</Button>}
        </Group>
        </Collapse>
      </Card>
      {!filters && (
        <Text c="dimmed" size="sm">
          Say who you’re after, then Search. The best players come first.
        </Text>
      )}
      {results.isFetching && <Text c="dimmed">Searching…</Text>}
      {results.data && results.data.length === 0 && <Text c="dimmed">Nobody matches.</Text>}
      {results.data && results.data.length > 0 && (
        <Table.ScrollContainer minWidth={phone ? 0 : 760}>
          <Table highlightOnHover striped>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Player</Table.Th>
                <Table.Th>Pos</Table.Th>
                <Table.Th ta="right" visibleFrom="sm">Age</Table.Th>
                <Table.Th ta="right">OVR</Table.Th>
                <Table.Th visibleFrom="sm">Club</Table.Th>
                <Table.Th ta="right">Value</Table.Th>
                <Table.Th visibleFrom="sm">Contract</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {results.data.map((p) => (
                <Table.Tr key={p.id}>
                  <Table.Td>
                    <Anchor size="sm" onClick={() => void navigate({ to: '/players/$playerId', params: { playerId: String(p.id) } })}>
                      {p.name}
                    </Anchor>
                    {p.listed && (
                      <Badge ml={6} size="xs" color="orange" variant="light">
                        listed
                      </Badge>
                    )}
                    <Text size="xs" c="dimmed" hiddenFrom="sm">
                      {p.age}y · {p.club?.name ?? 'Free agent'}
                    </Text>
                  </Table.Td>
                  <Table.Td>{p.position}</Table.Td>
                  <Table.Td ta="right" visibleFrom="sm">{p.age}</Table.Td>
                  <Table.Td ta="right" fw={700}>
                    {p.overall}
                  </Table.Td>
                  <Table.Td visibleFrom="sm">{p.club ? <ClubLink club={p.club} /> : <Text size="sm" c="dimmed">Free agent</Text>}</Table.Td>
                  <Table.Td ta="right">{money(p.value_eur)}</Table.Td>
                  <Table.Td visibleFrom="sm">{p.contract_end ? monthYear(p.contract_end) : '–'}</Table.Td>
                  <Table.Td>
                    <Group gap={4} wrap={phone ? 'wrap' : 'nowrap'}>
                      <Button size="xs" variant="light" onClick={() => setTarget(p)}>
                        {p.club ? 'Offer' : 'Sign'}
                      </Button>
                      {p.club && p.age <= 23 && (
                        <Button size="xs" variant="subtle" onClick={() => setBorrow(p)}>
                          Loan
                        </Button>
                      )}
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      )}
      {target && <OfferModal player={target} onClose={() => setTarget(null)} />}
      {borrow && <LoanModal player={borrow} onClose={() => setBorrow(null)} />}
    </Stack>
  )
}

function BidCard({ bid: b, onAnswer }: { bid: Bid; onAnswer: (r: OfferResult) => void }) {
  const { symbol } = CURRENCIES[useCurrency()]
  const answer = useAnswerBid()
  const rules = useClauses().data?.rules
  const [counter, setCounter] = useState<number | string>('')
  const [showClauses, setShowClauses] = useState(false)
  const [draft, setDraft] = useState<ClauseDraft>(NO_DRAFT)
  const options = b.loan_options ?? []
  const asked = options.find((o) => o.end === b.loan_end)?.length ?? 'season'
  const [length, setLength] = useState<LoanLength>(asked)
  const clauses = draftClauses(draft)
  const withClauses = b.kind === 'transfer' && showClauses && (draft.sellOn > 0 || (clauses.buy_back_years ?? 0) > 0)
  const counterEur = counter === '' ? undefined : toEuros(Number(counter) * 1e6)
  const quote = useClauseQuote(withClauses ? b.id : null, clauses).data
  const send = (action: 'accept' | 'reject' | 'counter', fee_eur?: number) =>
    void answer.mutateAsync({ id: b.id, action, fee_eur, clauses: withClauses ? clauses : undefined, loan_length: b.kind === 'loan' ? length : undefined }).then(onAnswer)
  return (
    <Card withBorder>
      <Stack gap="xs">
        <Group justify="space-between" wrap="wrap">
          <div>
            <Text fw={600}>
              <ClubLink club={b.bidder} /> want {b.player.name}
              {b.kind === 'loan' ? ' on loan' : ''}
            </Text>
            <Text size="sm" c="dimmed">
              {b.kind === 'loan'
                ? `until ${b.loan_end ? `${shortDate(b.loan_end)} ${b.loan_end.slice(0, 4)}` : 'the end of the season'} · they pay ${wage(b.wage_eur)} of his wage`
                : `${money(b.fee_eur)} · he'd earn ${wage(b.wage_eur)} for ${b.years} ${b.years === 1 ? 'year' : 'years'}`}
              {` · answer by ${shortDate(b.expires)}`}
            </Text>
          </div>
          <Group gap="xs" align="end">
            <Button color="green" size="xs" loading={answer.isPending} disabled={withClauses && quote?.too_much} onClick={() => send('accept')}>
              {withClauses && quote ? `Accept ${money(quote.fee_eur)}` : 'Accept'}
            </Button>
            <Button color="red" variant="light" size="xs" onClick={() => send('reject')}>
              Reject
            </Button>
            {b.kind !== 'loan' && (
              <>
                <NumberInput size="xs" w={120} placeholder={`${symbol}M`} decimalScale={2} value={counter} onChange={setCounter} />
                <Button size="xs" variant="default" disabled={counterEur === undefined} onClick={() => send('counter', counterEur)}>
                  Counter
                </Button>
              </>
            )}
          </Group>
        </Group>
        {b.kind === 'loan' && options.length > 0 && (
          <Group gap="xs" align="end">
            <LoanLengthPicker options={options} value={length} onChange={setLength} />
            {length !== asked && (
              <Text size="xs" c="dimmed" mb={6}>
                They asked for {options.find((o) => o.length === asked)?.label.toLowerCase()}
              </Text>
            )}
          </Group>
        )}
        {b.kind === 'transfer' && (
          <>
            <Switch size="xs" label="Add clauses (sell-on, buy-back)" checked={showClauses} onChange={(e) => setShowClauses(e.currentTarget.checked)} />
            {showClauses && (
              <Stack gap={4}>
                <ClauseEditor draft={draft} onChange={setDraft} rules={rules} feeEur={counterEur ?? b.fee_eur} />
                {withClauses && quote && (
                  <Text size="xs" c={quote.too_much || quote.problem ? 'red' : 'dimmed'}>
                    {quote.problem ??
                      (quote.too_much
                        ? "That's too many strings: they'd walk away. Ask for less."
                        : `With these clauses they'd pay ${money(quote.fee_eur)} (${Math.round(quote.discount * 100)}% less). A counter is weighed the same way.`)}
                  </Text>
                )}
              </Stack>
            )}
          </>
        )}
      </Stack>
    </Card>
  )
}

function BidsTab() {
  const bids = useBids().data ?? []
  const [last, setLast] = useState<OfferResult | null>(null)
  return (
    <Stack>
      {last && (
        <Alert color={resultColor(last)} withCloseButton onClose={() => setLast(null)}>
          {last.message}
        </Alert>
      )}
      {bids.length === 0 && <Text c="dimmed">No offers for your players right now. Clubs bid during transfer windows.</Text>}
      {bids.map((b) => (
        <BidCard key={b.id} bid={b} onAnswer={setLast} />
      ))}
    </Stack>
  )
}

function ClausesCard() {
  const data = useClauses().data
  const buyBack = useBuyBack()
  const [note, setNote] = useState<OfferResult | null>(null)
  const clauses = data?.clauses ?? []
  if (clauses.length === 0 && !note) return null
  const until = (iso: string | null) => (iso ? `until ${shortDate(iso)} ${iso.slice(0, 4)}` : '')
  return (
    <Card withBorder>
      <Text fw={600}>Clauses</Text>
      <Text size="xs" c="dimmed" mb="xs">
        A sell-on pays its holder a share of the fee when the player is sold on. A buy-back lets its holder take him back for its fee, during a window.
      </Text>
      {note && (
        <Alert color={resultColor(note)} withCloseButton onClose={() => setNote(null)} mb="xs">
          {note.message}
        </Alert>
      )}
      <Stack gap={6}>
        {clauses.map((c) => (
          <Group key={c.id} justify="space-between" wrap="wrap">
            <Text size="sm">
              <PlayerLink player={c.player} />{' '}
              {c.yours ? (
                <>
                  at <ClubLink club={c.buyer} />: your {c.kind === 'sell_on' ? `${c.percent}% sell-on` : `buy-back for ${money(c.fee_eur ?? 0)} ${until(c.until)}`}
                </>
              ) : (
                <>
                  : <ClubLink club={c.holder} /> {c.kind === 'sell_on' ? `get ${c.percent}% when you sell him` : `can buy him back for ${money(c.fee_eur ?? 0)} ${until(c.until)}`}
                </>
              )}
            </Text>
            {c.yours && c.kind === 'buy_back' && (
              <Button
                size="compact-xs"
                disabled={!data?.window_open}
                title={data?.window_open ? undefined : 'Your transfer window is closed'}
                loading={buyBack.isPending}
                onClick={() => void buyBack.mutateAsync(c.id).then(setNote)}
              >
                Buy him back
              </Button>
            )}
          </Group>
        ))}
      </Stack>
    </Card>
  )
}

function SellTab() {
  const { phone } = useDevice()
  const career = useCareer().data
  const squad = useSquad(career?.club.id).data ?? []
  const availability = useAvailability().data
  const setAvailability = useSetAvailability()
  const names = new Map(squad.map((p) => [p.id, p.name]))
  const statusOf = (id: number): AvailabilityStatus => (availability?.transfer.includes(id) ? 'transfer' : availability?.loan.includes(id) ? 'loan' : 'none')
  const lists: { title: string; hint: string; ids: number[] }[] = [
    { title: 'Transfer list', hint: 'Clubs bid to buy these players.', ids: availability?.transfer ?? [] },
    { title: 'Loan list', hint: 'Clubs that need cover ask to borrow these players; you choose how long when you accept.', ids: availability?.loan ?? [] },
  ]
  const loans = useLoans().data ?? []
  return (
    <Stack>
      <ClausesCard />
      {loans.length > 0 && (
        <Card withBorder>
          <Text fw={600} mb="xs">
            Loans
          </Text>
          <Table.ScrollContainer minWidth={phone ? 0 : 500}>
          <Table>
            <Table.Tbody>
              {loans.map((l) => (
                <Table.Tr key={l.player.id}>
                  <Table.Td>{l.player.name}</Table.Td>
                  <Table.Td>{l.yours_out ? <>at <ClubLink club={l.borrower} /></> : <>from <ClubLink club={l.parent} /></>}</Table.Td>
                  <Table.Td>until {shortDate(l.end)} {l.end.slice(0, 4)}</Table.Td>
                  <Table.Td ta="right">{wage(l.wage_eur)} paid by {l.yours_out ? 'them' : 'you'}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          </Table.ScrollContainer>
        </Card>
      )}
      {lists.map((l) => (
        <Card withBorder key={l.title}>
          <Text fw={600}>{l.title}</Text>
          <Text size="xs" c="dimmed" mb="xs">
            {l.hint} Offers arrive under &ldquo;Offers for your players&rdquo; over the following days while the window is open.
          </Text>
          {l.ids.length === 0 && (
            <Text size="sm" c="dimmed">
              Nobody.
            </Text>
          )}
          {l.ids.map((id) => (
            <Group key={id} justify="space-between">
              <Text size="sm">
                <PlayerLink player={{ id, name: names.get(id) ?? `Player ${id}` }} />
              </Text>
              <Button size="compact-xs" variant="default" loading={setAvailability.isPending} onClick={() => setAvailability.mutate({ playerId: id, status: 'none' })}>
                Remove
              </Button>
            </Group>
          ))}
        </Card>
      ))}
      <Table.ScrollContainer minWidth={0}>
      <Table striped>
        <Table.Tbody>
          {squad.map((p) => (
            <Table.Tr key={p.id}>
              <Table.Td>
                <PlayerLink player={p} />
              </Table.Td>
              <Table.Td visibleFrom="sm">{p.position}</Table.Td>
              <Table.Td ta="right">{p.overall}</Table.Td>
              <Table.Td ta="right" visibleFrom="sm">{money(p.value_eur)}</Table.Td>
              <Table.Td>
                <SegmentedControl
                  size="xs"
                  value={statusOf(p.id)}
                  disabled={!availability}
                  onChange={(v) => setAvailability.mutate({ playerId: p.id, status: v as AvailabilityStatus })}
                  data={[
                    { value: 'none', label: 'Not for sale' },
                    { value: 'transfer', label: 'Transfer' },
                    { value: 'loan', label: 'Loan' },
                  ]}
                />
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      </Table.ScrollContainer>
    </Stack>
  )
}

function ContractsTab() {
  const { phone } = useDevice()
  const currency = useCurrency()
  const { symbol, perEuro } = CURRENCIES[currency]
  const expiring = useExpiring().data ?? []
  const renewal = useRenew()
  const [wages, setWages] = useState<Record<number, number | string>>({})
  const [lengths, setLengths] = useState<Record<number, number>>({})
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null)
  return (
    <Stack>
      <Text size="sm" c="dimmed">
        These players' contracts end on 30 June. Renew the ones you want to keep, for the length you choose; the others leave as free agents. Each asks a higher wage the further
        the length is from the one he wants, and older players won't sign long deals.
      </Text>
      {note && (
        <Alert color={note.ok ? 'green' : 'red'} withCloseButton onClose={() => setNote(null)}>
          {note.text}
        </Alert>
      )}
      {expiring.length === 0 && <Text c="dimmed">No contracts end this season.</Text>}
      <Table.ScrollContainer minWidth={phone ? 0 : 640}>
      <Table striped>
        <Table.Tbody>
          {expiring.map((e) => {
            const years = lengths[e.player_id] ?? e.years
            const asks = e.asks_by_years?.[String(years)] ?? e.asks_eur
            const shown = wages[e.player_id] ?? Math.round((asks * perEuro) / 100) / 10
            const most = e.max_years ?? 5
            return (
              <Table.Tr key={e.player_id}>
                <Table.Td>
                  {e.name}
                  <Text size="xs" c="dimmed" hiddenFrom="sm">
                    {e.age}y · now {wage(e.wage_eur)}
                  </Text>
                </Table.Td>
                <Table.Td ta="right" visibleFrom="sm">{e.age}</Table.Td>
                <Table.Td ta="right" fw={700}>
                  {e.overall}
                </Table.Td>
                <Table.Td visibleFrom="sm">now {wage(e.wage_eur)}</Table.Td>
                <Table.Td>
                  {e.willing ? (
                    <>
                      wants {e.years} {e.years === 1 ? 'year' : 'years'} at {wage(e.asks_eur)}
                      {years !== e.years && (
                        <Text size="xs" c="dimmed">
                          {years} {years === 1 ? 'year' : 'years'}: {wage(asks)}
                        </Text>
                      )}
                    </>
                  ) : (
                    <Text c="red" size="sm">won't sign</Text>
                  )}
                </Table.Td>
                <Table.Td>
                  <Group gap="xs" wrap="nowrap">
                    <Select
                      size="xs"
                      w={phone ? 76 : 92}
                      aria-label="Contract length"
                      disabled={!e.willing}
                      data={Array.from({ length: most }, (_, i) => ({ value: String(i + 1), label: i === 0 ? '1 year' : `${i + 1} years` }))}
                      value={String(years)}
                      onChange={(v) => {
                        setLengths({ ...lengths, [e.player_id]: Number(v ?? e.years) })
                        const { [e.player_id]: _typed, ...rest } = wages
                        setWages(rest) // the wage follows the length, unless typed again
                      }}
                      allowDeselect={false}
                    />
                    <NumberInput size="xs" w={phone ? 84 : 110} decimalScale={1} disabled={!e.willing} value={shown} onChange={(v) => setWages({ ...wages, [e.player_id]: v })} rightSection={<Text size="xs">{symbol}K</Text>} />
                    <Button
                      size="xs"
                      disabled={!e.willing}
                      loading={renewal.isPending}
                      onClick={() =>
                        void renewal
                          .mutateAsync({ playerId: e.player_id, years, wage_eur: toEuros(Number(shown) * 1e3) })
                          .then((r) => setNote({ ok: true, text: r.message }), (err: Error) => setNote({ ok: false, text: err.message }))
                      }
                    >
                      Renew
                    </Button>
                  </Group>
                </Table.Td>
              </Table.Tr>
            )
          })}
        </Table.Tbody>
      </Table>
      </Table.ScrollContainer>
    </Stack>
  )
}

function HistoryTab() {
  const { phone } = useDevice()
  const [mine, setMine] = useState(true)
  const rows = useTransferHistory(mine).data ?? []
  return (
    <Stack>
      <Switch label="Only your club's" checked={mine} onChange={(e) => setMine(e.currentTarget.checked)} />
      {rows.length === 0 && <Text c="dimmed">No moves yet.</Text>}
      <Table.ScrollContainer minWidth={phone ? 0 : 500}>
      <Table striped>
        <Table.Tbody>
          {rows.map((r, i) => (
            <Table.Tr key={`${r.date}-${r.player.id}-${i}`} fw={r.yours ? 600 : undefined}>
              <Table.Td w={90} c="dimmed">
                {shortDate(r.date)}
              </Table.Td>
              <Table.Td>{r.player.name}</Table.Td>
              <Table.Td visibleFrom="sm">{r.from_club ? <ClubLink club={r.from_club} /> : 'Free agent'}</Table.Td>
              <Table.Td>→ {r.to_club ? <ClubLink club={r.to_club} /> : 'released'}</Table.Td>
              <Table.Td ta="right">{r.kind === 'transfer' ? money(r.fee_eur) : r.kind === 'free' ? 'free' : ''}</Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      </Table.ScrollContainer>
    </Stack>
  )
}

export default function TransfersPage() {
  const bids = useBids().data ?? []
  const [tab, setTab] = useUrlState<string | null>('tab', null)
  return (
    <Stack>
      <Title order={2}>Transfers</Title>
      <Tabs value={tab ?? (bids.length ? 'bids' : 'search')} onChange={setTab} keepMounted={false}>
        <Tabs.List style={{ flexWrap: 'nowrap', overflowX: 'auto', overflowY: 'hidden' }}>
          <Tabs.Tab value="search">Find players</Tabs.Tab>
          <Tabs.Tab value="bids" rightSection={bids.length ? <Badge size="xs" color="orange">{bids.length}</Badge> : undefined}>
            Offers for your players
          </Tabs.Tab>
          <Tabs.Tab value="market">Market overview</Tabs.Tab>
          <Tabs.Tab value="sell">Sell</Tabs.Tab>
          <Tabs.Tab value="contracts">Contracts</Tabs.Tab>
          <Tabs.Tab value="history">History</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="search" pt="md">
          <SearchTab />
        </Tabs.Panel>
        <Tabs.Panel value="bids" pt="md">
          <BidsTab />
        </Tabs.Panel>
        <Tabs.Panel value="market" pt="md">
          <MarketOverview />
        </Tabs.Panel>
        <Tabs.Panel value="sell" pt="md">
          <SellTab />
        </Tabs.Panel>
        <Tabs.Panel value="contracts" pt="md">
          <ContractsTab />
        </Tabs.Panel>
        <Tabs.Panel value="history" pt="md">
          <HistoryTab />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  )
}
