import { AppShell, Badge, Box, Button, Center, Group, Loader, Menu, Modal, NavLink, ScrollArea, Stack, Text, Title } from '@mantine/core'
import { useDisclosure } from '@mantine/hooks'
import { Outlet, useNavigate, useRouterState } from '@tanstack/react-router'
import { useEffect, useState } from 'react'

import { ApiError } from '../api/client'
import { MLS_LEAGUE } from '../api/americas'
import { useAdvance, useCareer, useEuropeList, useSaveGame } from '../api/hooks'
import type { NewsSection, SeasonFinal } from '../api/types'
import { useDevice } from '../lib/device'
import { CURRENCIES, type Currency, competitionNation, longDate, setCurrency, shownCurrency, useCurrency } from '../lib/format'
import { AccountFooter } from './AuthGate'
import ClubSearch from './ClubSearch'
import { Crest, MoreSheet, type NavItem, TabBar } from './PhoneNav'
import NewsSections from './NewsSections'
import SeasonSummary from './SeasonSummary'
import SimToDate from './SimToDate'
import VersionTag from './VersionTag'
import StartPage from '../pages/StartPage'

const NAV = [
  { to: '/', label: 'Dashboard' },
  { to: '/squad', label: 'Squad' },
  { to: '/recruiting', label: 'Recruiting' },
  { to: '/program', label: 'Program' },
  { to: '/mls-roster', label: 'MLS roster' },
  { to: '/manager', label: 'My career' },
  { to: '/tactics', label: 'Tactics' },
  { to: '/transfers', label: 'Transfers' },
  { to: '/finances', label: 'Finances' },
  { to: '/calendar', label: 'Calendar' },
  { to: '/fixtures', label: 'Fixtures' },
  { to: '/league', label: 'League' },
  { to: '/cups', label: 'Cups' },
  { to: '/draft', label: 'Draft' },
  { to: '/europe', label: 'Europe' },
  { to: '/international', label: 'International' },
  { to: '/college', label: 'College' },
  { to: '/hall-of-fame', label: 'Hall of fame' },
  { to: '/settings', label: 'Settings' },
  { to: '/start', label: 'Save / Load' },
] as const

// What a college coach's menu leaves out: a program has no transfers, money, professional league
// or cups.
const COLLEGE_HIDES = ['/transfers', '/finances', '/league', '/cups']
// What a national team's manager without a club sees: no squad, transfers, money, leagues or cups.
const NATION_SHOWS = ['/', '/tactics', '/calendar', '/fixtures', '/international', '/settings', '/start']

export default function Layout() {
  const [opened, { toggle, close }] = useDisclosure()
  const { phone } = useDevice()
  const career = useCareer()
  const advance = useAdvance()
  // Europe is in the menu only for a game that has the European competitions.
  const hasEurope = useEuropeList(career.data !== undefined).data?.enabled === true
  // The SuperDraft is in the menu for an MLS club's manager.
  const inMls = career.data?.competition?.key === MLS_LEAGUE
  const saveGame = useSaveGame()
  const navigate = useNavigate()
  const path = useRouterState({ select: (s) => s.location.pathname })
  const currency = useCurrency() // pages re-render in a newly chosen currency
  const [messages, setMessages] = useState<string[]>([])
  const [sections, setSections] = useState<NewsSection[]>([])
  // How the season went, when Continue ran on to its end.
  const [seasonFinal, setSeasonFinal] = useState<SeasonFinal | null>(null)
  const [saved, setSaved] = useState(false)
  // The career keeps its currency (its prices are quoted in it): show money in it once loaded.
  const careerCurrency = career.data?.currency
  useEffect(() => {
    if (careerCurrency && careerCurrency in CURRENCIES && careerCurrency !== shownCurrency()) {
      setCurrency(careerCurrency as Currency)
    }
  }, [careerCurrency])

  if (career.isPending) {
    return (
      <Center h="100vh">
        <Loader />
      </Center>
    )
  }
  const noCareer = career.error instanceof ApiError && career.error.status === 409
  if (noCareer || path === '/start' || !career.data) {
    return <StartPage hasCareer={!noCareer && !!career.data} error={noCareer ? null : career.error} />
  }

  const data = career.data
  // MLS's roster rules are on a page of their own for a club in MLS.
  const isMls = data.competition?.key === MLS_LEAGUE
  // A college coach (W9c) has no transfers, money, professional league, cups or Europe.
  const isCollege = !!data.college
  const isNation = !!data.nation_only
  const shown = (to: string) =>
    (!isNation || NATION_SHOWS.includes(to)) &&
    (to !== '/europe' || (hasEurope && !isCollege)) &&
    (to !== '/draft' || inMls) &&
    (to !== '/mls-roster' || isMls) &&
    (to !== '/recruiting' || isCollege) &&
    (to !== '/program' || isCollege) &&
    !(isCollege && COLLEGE_HIDES.includes(to))
  const matchToday = data.next_fixture?.date === data.date

  const onContinue = () => {
    if (matchToday) {
      void navigate({ to: '/matchday' })
      return
    }
    advance.mutate(undefined, {
      onSuccess: (result) => {
        if (result.stop === 'season_end' && result.season_final) setSeasonFinal(result.season_final)
        else if (result.messages.length) {
          setMessages(result.messages)
          setSections(result.sections ?? [])
        }
        // A match day: stay on this page; the button turns into "Match day" for when you're ready.
        if (result.stop === 'offer') void navigate({ to: '/transfers' })
        if (result.stop === 'job_offer') void navigate({ to: '/manager' })
      },
    })
  }

  // A live match has the whole screen: its own controls sit where the tab bar would.
  const tabBar = phone && !path.startsWith('/live/')
  const at = (to: string) => (to === '/' ? path === '/' : path.startsWith(to))
  const go = (to: string) => {
    close()
    void navigate({ to })
  }
  const clubPath = `/clubs/${data.club.id}`
  const tabs: NavItem[] = [
    { to: '/', label: 'Home', icon: 'home', active: at('/') },
    { to: '/squad', label: 'Squad', icon: 'squad', active: at('/squad') },
    { to: '/tactics', label: 'Tactics', icon: 'tactics', active: at('/tactics') },
    isCollege
      ? { to: '/recruiting', label: 'Recruiting', icon: 'recruiting', active: at('/recruiting') }
      : { to: '/transfers', label: 'Transfers', icon: 'transfers', active: at('/transfers') },
  ]
  if (isNation) {
    // A country's manager: its call-ups (International) for the squad, its fixtures for transfers.
    tabs[1] = { to: '/international', label: 'Country', icon: 'squad', active: at('/international') }
    tabs[3] = { to: '/fixtures', label: 'Fixtures', icon: 'fixtures', active: at('/fixtures') }
  }
  const allMore: NavItem[] = [
    { to: '/league', label: 'League', icon: 'league', active: at('/league') },
    { to: '/fixtures', label: 'Fixtures', icon: 'fixtures', active: at('/fixtures') },
    { to: '/calendar', label: 'Calendar', icon: 'calendar', active: at('/calendar') },
    { to: '/cups', label: 'Cups', icon: 'cups', active: at('/cups') },
    ...(inMls ? [{ to: '/draft', label: 'Draft', icon: 'league', active: at('/draft') } as NavItem] : []),
    ...(hasEurope ? [{ to: '/europe', label: 'Europe', icon: 'europe', active: at('/europe') } as NavItem] : []),
    ...(isMls ? [{ to: '/mls-roster', label: 'MLS roster', icon: 'roster', active: at('/mls-roster') } as NavItem] : []),
    { to: '/international', label: 'International', icon: 'europe', active: at('/international') },
    { to: '/college', label: 'College', icon: 'college', active: at('/college') },
    { to: '/program', label: 'Program', icon: 'finances', active: at('/program') },
    { to: '/finances', label: 'Finances', icon: 'finances', active: at('/finances') },
    { to: clubPath, label: 'Club', icon: 'club', active: at(clubPath) },
    { to: '/hall-of-fame', label: 'Hall of fame', icon: 'cups', active: at('/hall-of-fame') },
    { to: '/settings', label: 'Settings', icon: 'settings', active: at('/settings') },
    { to: '/start', label: 'Save / Load', icon: 'saves', active: false },
  ]
  // The tab bar's own pages aren't repeated under More.
  const more = allMore.filter((m) => shown(m.to) && !tabs.some((t) => t.to === m.to))

  const onSave = () => saveGame.mutate(undefined, { onSuccess: () => { setSaved(true); setTimeout(() => setSaved(false), 1500) } })

  return (
    <AppShell
      header={{ height: 'calc(60px + env(safe-area-inset-top))' }}
      navbar={{ width: 210, breakpoint: 'sm', collapsed: { mobile: true } }}
      footer={tabBar ? { height: 58 } : undefined} // the tab bar (--fs-tabbar); Mantine adds the home indicator's inset
      padding={phone ? 'sm' : 'md'}
    >
      {/* Standalone on an iPhone (viewport-fit=cover) the header must clear the notch and the landscape insets. */}
      <AppShell.Header style={{ paddingTop: 'env(safe-area-inset-top)', paddingInline: 'env(safe-area-inset-left) env(safe-area-inset-right)' }}>
        {phone ? (
          <Group h="100%" px="xs" gap={6} wrap="nowrap">
            <Box pl={4} style={{ lineHeight: 0 }}>
              <Crest name={data.club.name} size={38} mine />
            </Box>
            <div style={{ flex: 1, minWidth: 0 }}>
              <Title order={4} fz={20} lh={1.1} lineClamp={1}>
                {data.club.name}
              </Title>
              <Text size="xs" c="dimmed" truncate>
                {longDate(data.date)}
              </Text>
            </div>
            <Button
              size="md"
              h={44}
              px={18}
              color={matchToday ? 'orange' : 'teal'}
              loading={advance.isPending}
              onClick={onContinue}
              style={{ flexShrink: 0 }}
            >
              {matchToday ? 'Match day' : 'Continue'}
            </Button>
            <SimToDate
              career={data}
              matchToday={matchToday}
              compact
              extraItems={
                <Menu.Item disabled={saveGame.isPending} onClick={onSave}>
                  {saveGame.isPending ? 'Saving…' : saved ? 'Saved' : 'Save'}
                </Menu.Item>
              }
            />
          </Group>
        ) : (
        <Group h="100%" px="md" justify="space-between" wrap="nowrap">
          <Group gap="sm" wrap="nowrap">
            <div>
              <Title order={4}>{data.club.name}</Title>
            </div>
            <Badge variant="light" visibleFrom="sm">
              {data.season}
            </Badge>
          </Group>
          <Group gap="sm" wrap="nowrap">
            <Box visibleFrom="md">
              <ClubSearch w={200} />
            </Box>
            <Text size="sm" fw={500} visibleFrom="xs">
              {longDate(data.date)}
            </Text>
            <Button variant="default" size="sm" loading={saveGame.isPending} onClick={onSave}>
              {saved ? 'Saved' : 'Save'}
            </Button>
            <SimToDate career={data} matchToday={matchToday} />
            <Button size="sm" color={matchToday ? 'orange' : 'teal'} loading={advance.isPending} onClick={onContinue}>
              {matchToday ? 'Match day' : 'Continue'}
            </Button>
          </Group>
        </Group>
        )}
      </AppShell.Header>
      <AppShell.Navbar p="sm">
        <Box hiddenFrom="md" mb="xs">
          <ClubSearch onPick={close} />
        </Box>
        {NAV.filter((item) => shown(item.to)).map((item) => (
          <div key={item.to}>
            {item.to === '/start' && data && !isNation && (
              <NavLink
                mih={phone ? 44 : undefined}
                label="Club & history"
                active={path === `/clubs/${data.club.id}`}
                onClick={() => {
                  close()
                  void navigate({ to: '/clubs/$clubId', params: { clubId: String(data.club.id) } })
                }}
              />
            )}
            <NavLink
              mih={phone ? 44 : undefined}
              label={item.label}
              active={item.to === '/' ? path === '/' : path.startsWith(item.to)}
              onClick={() => {
                close()
                void navigate({ to: item.to })
              }}
            />
          </div>
        ))}
        {matchToday && (
          <NavLink
            mih={phone ? 44 : undefined}
            label="Match day"
            color="orange"
            active={path === '/matchday'}
            onClick={() => {
              close()
              void navigate({ to: '/matchday' })
            }}
          />
        )}
        <AppShell.Section mt="auto" pt="sm" px="sm">
          <AccountFooter />
          <VersionTag />
        </AppShell.Section>
      </AppShell.Navbar>
      <AppShell.Main pb={tabBar ? 'calc(var(--app-shell-footer-offset, 0rem) + var(--app-shell-padding) + env(safe-area-inset-bottom))' : undefined}>
        {advance.error && (
          <Text c="red" mb="sm">
            {advance.error.message}
          </Text>
        )}
        <Outlet key={currency} />
      </AppShell.Main>
      {tabBar && (
        <AppShell.Footer>
          <TabBar items={tabs} moreActive={opened || more.some((m) => m.active)} onPick={go} onMore={toggle} />
        </AppShell.Footer>
      )}
      {phone && (
        <MoreSheet
          opened={opened}
          onClose={close}
          items={more}
          onPick={go}
          header={<ClubSearch onPick={close} />}
          footer={
            <Group justify="space-between" align="center">
              <AccountFooter />
              <VersionTag />
            </Group>
          }
        />
      )}
      <Modal
        opened={seasonFinal !== null}
        onClose={() => setSeasonFinal(null)}
        title="Season summary"
        centered
        size="lg"
        scrollAreaComponent={ScrollArea.Autosize}
      >
        {seasonFinal && (
          <Stack>
            <SeasonSummary
              final={seasonFinal}
              userClubId={data.club.id}
              userNation={data.competition ? competitionNation(data.competition) : undefined}
              onNavigate={() => setSeasonFinal(null)}
            />
            <Button onClick={() => setSeasonFinal(null)}>OK</Button>
          </Stack>
        )}
      </Modal>
      <Modal opened={messages.length > 0} onClose={() => setMessages([])} title="News" centered size="lg" scrollAreaComponent={ScrollArea.Autosize}>
        <Stack>
          <NewsSections sections={sections} messages={messages} />
          <Button onClick={() => setMessages([])}>OK</Button>
        </Stack>
      </Modal>
    </AppShell>
  )
}
