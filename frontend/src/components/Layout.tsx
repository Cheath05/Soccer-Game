import { AppShell, Box, Button, Center, Group, Loader, Menu, Modal, ScrollArea, Stack, Text, Title } from '@mantine/core'
import { useDisclosure } from '@mantine/hooks'
import { Outlet, useNavigate, useRouterState } from '@tanstack/react-router'
import { Suspense, useEffect, useState } from 'react'

import { ApiError } from '../api/client'
import { MLS_LEAGUE } from '../api/americas'
import { useAdvance, useCareer, useEuropeList, useSaveGame } from '../api/hooks'
import type { NewsSection, SeasonFinal } from '../api/types'
import { careerKind } from '../lib/career'
import { useDevice } from '../lib/device'
import { CURRENCIES, type Currency, competitionNation, longDate, setCurrency, shownCurrency, useCurrency } from '../lib/format'
import { MENUS, type ShownPage, UTILITIES, resolveMenu } from '../lib/nav'
import { useShortcut } from '../lib/shortcuts'
import { AccountFooter } from './AuthGate'
import ClubSearch from './ClubSearch'
import { Crest } from './Crest'
import NewsSections from './NewsSections'
import { ICONS } from './NavIcons'
import { MoreSheet, TabBar } from './PhoneNav'
import SeasonSummary from './SeasonSummary'
import SectionTabs from './SectionTabs'
import Sidebar from './Sidebar'
import SimToDate, { SimWindows } from './SimToDate'
import VersionTag from './VersionTag'
import { StartPage } from '../pages/later'

export default function Layout() {
  const [opened, { toggle, close }] = useDisclosure()
  const { phone } = useDevice()
  const career = useCareer()
  const advance = useAdvance()
  // Europe is among the competitions only for a game that has it.
  const hasEurope = useEuropeList(career.data !== undefined).data?.enabled === true
  const saveGame = useSaveGame()
  const navigate = useNavigate()
  const path = useRouterState({ select: (s) => s.location.pathname })
  const tab = useRouterState({ select: (s) => String((s.location.search as Record<string, unknown>).tab ?? '') })
  const currency = useCurrency() // pages re-render in a newly chosen currency
  const [messages, setMessages] = useState<string[]>([])
  const [sections, setSections] = useState<NewsSection[]>([])
  // How the season went, when Continue ran on to its end.
  const [seasonFinal, setSeasonFinal] = useState<SeasonFinal | null>(null)
  const [saved, setSaved] = useState(false)
  // Keys: C for the button in the header, / for the search. (A live match has the screen to itself.)
  const watching = path.startsWith('/live/')
  useShortcut('c', () => document.querySelector<HTMLElement>('[data-continue]')?.click(), { when: !watching })
  useShortcut('/', () => [...document.querySelectorAll<HTMLElement>('[data-find]')].find((box) => box.getClientRects().length > 0)?.focus(), { when: !watching })
  // The career keeps its currency (its prices are quoted in it): show money in it once loaded.
  const careerCurrency = career.data?.currency
  useEffect(() => {
    if (careerCurrency && careerCurrency in CURRENCIES && careerCurrency !== shownCurrency()) {
      setCurrency(careerCurrency as Currency)
    }
  }, [careerCurrency])

  const loading = (
    <Center h="100vh">
      <Loader />
    </Center>
  )
  if (career.isPending) return loading
  const noCareer = career.error instanceof ApiError && career.error.status === 409
  if (noCareer || path === '/start' || !career.data) {
    return (
      <Suspense fallback={loading}>
        <StartPage hasCareer={!noCareer && !!career.data} error={noCareer ? null : career.error} />
      </Suspense>
    )
  }

  const data = career.data
  const kind = careerKind(data)
  const groups = resolveMenu(
    { kind, clubId: data.club.id, mls: data.competition?.key === MLS_LEAGUE, europe: hasEurope, country: kind !== 'nation' && !!data.nation },
    path,
    tab,
  )
  const items = groups.flatMap((g) => g.items)
  const section = items.find((i) => i.active && i.pages.length > 0)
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
  const go = (page: Pick<ShownPage, 'to' | 'search'>) => {
    close()
    void navigate({ to: page.to, search: (page.search ?? {}) as never })
  }
  const tabs = items.filter((i) => i.phoneTab)
  // The tab bar's own pages aren't repeated under More.
  const more = groups.map((g) => ({ ...g, items: g.items.filter((i) => !i.phoneTab) })).filter((g) => g.items.length > 0)
  // What the club plays in, under its name.
  const subtitle = [data.college?.conference_name ?? data.competition?.name ?? (kind === 'nation' ? 'National team' : null), data.season].filter(Boolean).join(' · ')

  const onSave = () => saveGame.mutate(undefined, { onSuccess: () => { setSaved(true); setTimeout(() => setSaved(false), 1500) } })

  return (
    <AppShell
      data-career={kind}
      header={{ height: 'calc(60px + env(safe-area-inset-top))' }}
      navbar={{ width: 224, breakpoint: 'sm', collapsed: { mobile: true } }}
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
              data-continue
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
          <Group gap="sm" wrap="nowrap" miw={0}>
            <Crest name={data.club.name} size={38} mine />
            <div style={{ minWidth: 0 }}>
              <Title order={4} lh={1.1} lineClamp={1}>
                {data.club.name}
              </Title>
              <Text size="xs" c="dimmed" truncate>
                {subtitle}
              </Text>
            </div>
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
            <Button size="sm" color={matchToday ? 'orange' : 'teal'} loading={advance.isPending} onClick={onContinue} data-continue title="Or press C">
              {matchToday ? 'Match day' : 'Continue'}
            </Button>
          </Group>
        </Group>
        )}
      </AppShell.Header>
      {!phone && (
        <AppShell.Navbar p="sm">
          <Sidebar
            menu={MENUS[kind]}
            groups={groups}
            top={
              <Box hiddenFrom="md" mb="xs">
                <ClubSearch />
              </Box>
            }
          />
        </AppShell.Navbar>
      )}
      <AppShell.Main pb={tabBar ? 'calc(var(--app-shell-footer-offset, 0rem) + var(--app-shell-padding) + env(safe-area-inset-bottom))' : undefined}>
        {advance.error && (
          <Text c="red" mb="sm">
            {advance.error.message}
          </Text>
        )}
        {section && <SectionTabs item={section} />}
        <Outlet key={currency} />
      </AppShell.Main>
      {tabBar && (
        <AppShell.Footer>
          <TabBar items={tabs} moreActive={opened || path === '/settings' || more.some((g) => g.items.some((i) => i.active))} onPick={go} onMore={toggle} />
        </AppShell.Footer>
      )}
      {phone && (
        <MoreSheet
          opened={opened}
          onClose={close}
          title={MENUS[kind].title}
          groups={more}
          onPick={go}
          header={<ClubSearch onPick={close} />}
          footer={
            <>
              <AccountFooter />
              <VersionTag
                help={(openHelp) => (
                  <div className="fs-more-utilities">
                    {UTILITIES.map((u) => (
                      <button key={u.to} type="button" className="fs-more-page" data-active={path === u.to || undefined} onClick={() => go({ to: u.to, search: undefined })}>
                        {ICONS[u.icon]}
                        {u.label}
                      </button>
                    ))}
                    <button type="button" className="fs-more-page" aria-haspopup="dialog" onClick={openHelp}>
                      {ICONS.help}
                      Help
                    </button>
                  </div>
                )}
              />
            </>
          }
        />
      )}
      <SimWindows career={data} />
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
            <Button data-autofocus onClick={() => setSeasonFinal(null)}>OK</Button>
          </Stack>
        )}
      </Modal>
      <Modal opened={messages.length > 0} onClose={() => setMessages([])} title="News" centered size="lg" scrollAreaComponent={ScrollArea.Autosize}>
        <Stack>
          <NewsSections sections={sections} messages={messages} />
          <Button data-autofocus onClick={() => setMessages([])}>OK</Button>
        </Stack>
      </Modal>
    </AppShell>
  )
}
