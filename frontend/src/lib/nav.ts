import type { NavIcon } from '../components/NavIcons'

// The menus: one for each kind of career, each in its own words. The computer's sidebar, the
// phone's tab bar and its More sheet are all drawn from here (components/Layout.tsx,
// components/PhoneNav.tsx), so they can't differ.
//
// A menu is groups of items. An item with `pages` is one entry for several pages that belong
// together: it opens the first, and the pages are tabs above the content (components/SectionTabs.tsx).

export type CareerKind = 'club' | 'college' | 'nation'

/** What decides which entries show. */
export interface NavContext {
  kind: CareerKind
  /** The user's own club or program: OWN_CLUB opens its page. */
  clubId: number
  /** The club plays in MLS, with its roster rules and the SuperDraft. */
  mls: boolean
  /** The game has the European competitions. */
  europe: boolean
  /** The manager has a country as well as a club. */
  country: boolean
}

export interface NavPage {
  to: string
  label: string
  /** For a route whose `?tab=` holds several of the menu's pages: the tab this one opens, and the
   * tabs it stands for ('' is no tab in the address). */
  tab?: string
  tabs?: string[]
  /** Other routes that light this entry up. */
  also?: string[]
  when?: (c: NavContext) => boolean
}

export interface NavItem extends NavPage {
  icon: NavIcon
  /** One of the phone's four tabs; the rest are under More. */
  phoneTab?: boolean
  pages?: NavPage[]
}

export interface NavGroup {
  label: string | null
  items: NavItem[]
}

export interface NavMenu {
  /** The kind of career, as the menu's heading says it. */
  title: string
  icon: NavIcon
  groups: NavGroup[]
}

/** The user's own club's page: its id goes in when the menu is resolved. */
export const OWN_CLUB = '/clubs/own'

const HOME: NavItem = { to: '/', label: 'Home', icon: 'home', phoneTab: true, also: ['/matchday'] }
// The manager's own career: pay, coaching skills and other jobs.
const MY_CAREER: NavItem = { to: '/manager', label: 'My career', icon: 'career' }

const TACTICS: NavItem = { to: '/tactics', label: 'Tactics', icon: 'tactics', phoneTab: true }
// A country managed alongside a club or a program.
const MY_COUNTRY: NavItem = { to: '/international', tab: 'mine', tabs: ['mine'], label: 'My country', icon: 'europe', when: (c) => c.country }
const SCHEDULE: NavItem = {
  to: '/calendar',
  label: 'Schedule',
  icon: 'calendar',
  also: ['/match'],
  pages: [
    { to: '/calendar', label: 'Calendar' },
    { to: '/fixtures', label: 'Fixtures' },
    { to: '/play', label: 'Play as a player' },
  ],
}
// The clubs' game, for a career outside it.
const WORLD_FOOTBALL: NavPage[] = [
  { to: '/league', label: 'Leagues' },
  { to: '/cups', label: 'Cups' },
  { to: '/europe', label: 'Europe', when: (c) => c.europe },
]
// Players anywhere, for a career without a Transfers page (which has the same search).
const PLAYERS: NavItem = { to: '/players', label: 'Find players', icon: 'search' }
const HALL_OF_FAME: NavPage = { to: '/hall-of-fame', label: 'Hall of fame' }

export const MENUS: Record<CareerKind, NavMenu> = {
  club: {
    title: 'Club manager',
    icon: 'club',
    groups: [
      { label: null, items: [HOME, MY_CAREER] },
      {
        label: 'Team',
        items: [
          {
            to: '/squad',
            label: 'Squad',
            icon: 'squad',
            phoneTab: true,
            pages: [
              { to: '/squad', label: 'Squad' },
              { to: '/mls-roster', label: 'MLS roster', when: (c) => c.mls },
            ],
          },
          TACTICS,
          {
            to: '/transfers',
            label: 'Transfers',
            icon: 'transfers',
            phoneTab: true,
            pages: [
              { to: '/transfers', label: 'Transfers' },
              { to: '/draft', label: 'SuperDraft', when: (c) => c.mls },
            ],
          },
          MY_COUNTRY,
        ],
      },
      {
        label: 'Season',
        items: [
          SCHEDULE,
          {
            to: '/league',
            label: 'Competitions',
            icon: 'cups',
            pages: [
              { to: '/league', label: 'League' },
              { to: '/cups', label: 'Cups' },
              { to: '/europe', label: 'Europe', when: (c) => c.europe },
              { to: '/international', label: 'International' },
              { to: '/college', label: 'College', also: ['/draft'] },
            ],
          },
        ],
      },
      {
        label: 'Club',
        items: [
          { to: '/finances', label: 'Finances', icon: 'finances' },
          { to: OWN_CLUB, label: 'Club & history', icon: 'club', pages: [{ to: OWN_CLUB, label: 'Club page' }, HALL_OF_FAME] },
        ],
      },
    ],
  },
  college: {
    title: 'College coach',
    icon: 'college',
    groups: [
      { label: null, items: [HOME, MY_CAREER] },
      {
        label: 'Team',
        items: [
          { to: '/recruiting', label: 'Recruiting', icon: 'recruiting', phoneTab: true },
          { to: '/squad', label: 'Roster', icon: 'squad', phoneTab: true },
          TACTICS,
          {
            to: '/program',
            label: 'Program',
            icon: 'program',
            pages: [{ to: '/program', label: 'Money & facilities' }, { to: OWN_CLUB, label: 'Team history' }, HALL_OF_FAME],
          },
        ],
      },
      {
        label: 'NCAA season',
        items: [
          SCHEDULE,
          {
            to: '/college',
            tab: 'tables',
            tabs: ['', 'tables', 'results'],
            label: 'Conference',
            icon: 'league',
            pages: [
              { to: '/college', tab: 'tables', tabs: ['', 'tables'], label: 'Tables' },
              { to: '/college', tab: 'results', tabs: ['results'], label: 'Results' },
            ],
          },
          {
            to: '/college',
            tab: 'rpi',
            tabs: ['rpi', 'ncaa', 'adt', 'draft'],
            label: 'Rankings & NCAAs',
            icon: 'cups',
            pages: [
              { to: '/college', tab: 'rpi', tabs: ['rpi'], label: 'National rankings' },
              { to: '/college', tab: 'ncaa', tabs: ['ncaa'], label: 'NCAA tournament' },
              { to: '/college', tab: 'adt', tabs: ['adt'], label: 'All-Division' },
              { to: '/college', tab: 'draft', tabs: ['draft'], label: 'Draft pool', also: ['/draft'] },
            ],
          },
        ],
      },
      { label: 'Beyond college', items: [PLAYERS, MY_COUNTRY, { to: '/league', label: 'World football', icon: 'europe', pages: [...WORLD_FOOTBALL, { to: '/international', label: 'International' }] }] },
    ],
  },
  nation: {
    title: 'National team',
    icon: 'europe',
    groups: [
      { label: null, items: [HOME, MY_CAREER] },
      {
        label: 'Team',
        items: [{ to: '/international', tab: 'mine', tabs: ['', 'mine'], label: 'Squad', icon: 'squad', phoneTab: true }, TACTICS],
      },
      {
        label: 'International',
        items: [
          { ...SCHEDULE, phoneTab: true },
          {
            to: '/international',
            tab: 'wc',
            tabs: ['wc', 'cwc'],
            label: 'World Cup',
            icon: 'cups',
            pages: [
              { to: '/international', tab: 'wc', tabs: ['wc'], label: 'World Cup' },
              { to: '/international', tab: 'cwc', tabs: ['cwc'], label: 'Club World Cup' },
            ],
          },
          { to: '/international', tab: 'ranking', tabs: ['ranking'], label: 'World rankings', icon: 'rankings' },
        ],
      },
      { label: 'Clubs', items: [PLAYERS, { to: '/league', label: 'Club football', icon: 'league', pages: [...WORLD_FOOTBALL, { to: '/college', label: 'College', also: ['/draft'] }] }] },
    ],
  },
}

/** What isn't about football: at the foot of every menu, with Help. */
export const UTILITIES: NavItem[] = [
  { to: '/settings', label: 'Settings', icon: 'settings' },
  { to: '/start', label: 'Save / Load', icon: 'saves' },
]

/** An entry as shown for this career, here and now. */
export interface ShownPage {
  to: string
  search: { tab: string } | undefined
  label: string
  active: boolean
}
export interface ShownItem extends ShownPage {
  icon: NavIcon
  phoneTab: boolean
  /** Its pages, when there is more than one to choose from. */
  pages: ShownPage[]
}
export interface ShownGroup {
  label: string | null
  items: ShownItem[]
}

const under = (route: string, path: string) => path === route || (route !== '/' && path.startsWith(`${route}/`))

/** A career's menu: the entries that apply to it, with the one for this address marked. At most
 * one item is active (the first that fits). */
export function resolveMenu(c: NavContext, path: string, tab: string): ShownGroup[] {
  const route = (p: NavPage) => (p.to === OWN_CLUB ? `/clubs/${c.clubId}` : p.to)
  const here = (p: NavPage) => under(route(p), path) && (!p.tabs || p.tabs.includes(tab))
  const near = (p: NavPage) => !!p.also?.some((to) => under(to, path))
  const shows = (p: NavPage) => !p.when || p.when(c)
  const page = (p: NavPage, active: boolean): ShownPage => ({ to: route(p), search: p.tab ? { tab: p.tab } : undefined, label: p.label, active })

  const groups = MENUS[c.kind].groups.map((g) => ({ label: g.label, items: g.items.filter(shows) })).filter((g) => g.items.length > 0)
  const items = groups.flatMap((g) => g.items)
  const parts = (i: NavItem): NavPage[] => [i, ...(i.pages ?? []).filter(shows)]
  // A page of its own beats one that is only nearby (the SuperDraft, for an MLS club, is under Transfers).
  const current = items.find((i) => parts(i).some(here)) ?? items.find((i) => parts(i).some(near))
  return groups.map((g) => ({
    label: g.label,
    items: g.items.map((i) => {
      const pages = (i.pages ?? []).filter(shows)
      // Only the current entry's tabs are marked: a manager's country is under International's address.
      return { ...page(i, i === current), icon: i.icon, phoneTab: !!i.phoneTab, pages: pages.length > 1 ? pages.map((p) => page(p, i === current && here(p))) : [] }
    }),
  }))
}
