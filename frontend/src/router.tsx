import { createRootRoute, createRoute, createRouter, lazyRouteComponent } from '@tanstack/react-router'

import Layout from './components/Layout'
import PageBroke from './components/PageBroke'
import {
  CalendarPage,
  ClubPage,
  CollegePage,
  CupsPage,
  DashboardPage,
  DraftPage,
  EuropePage,
  FinancesPage,
  FixturesPage,
  HallOfFamePage,
  InternationalPage,
  LeaguePage,
  LivePage,
  ManagerPage,
  MatchReportPage,
  MatchdayPage,
  MlsRosterPage,
  PlayMatchPage,
  PlayPage,
  PlayerPage,
  PlayersPage,
  ProgramPage,
  RecruitingPage,
  SettingsPage,
  SquadPage,
  StartPage,
  TacticsPage,
  TransfersPage,
} from './pages/later'

// The start page takes the whole window, so Layout shows it in place of the rest and this shows
// nothing: it only has the click wait for the page's code, as any other page's does.
const startPage = lazyRouteComponent(async () => {
  await StartPage.preload?.()
  return { default: () => null }
})

const rootRoute = createRootRoute({ component: Layout })

const routes = [
  createRoute({ getParentRoute: () => rootRoute, path: '/', component: DashboardPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/start', component: startPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/squad', component: SquadPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/players', component: PlayersPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/players/$playerId', component: PlayerPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/clubs/$clubId', component: ClubPage }),
  createRoute({
    getParentRoute: () => rootRoute,
    path: '/tactics',
    component: TacticsPage,
    // ?team=nation opens the national team's tactic (W8 I5)
    validateSearch: (search: Record<string, unknown>): { team?: 'nation' } => (search.team === 'nation' ? { team: 'nation' } : {}),
  }),
  createRoute({ getParentRoute: () => rootRoute, path: '/finances', component: FinancesPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/transfers', component: TransfersPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/calendar', component: CalendarPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/fixtures', component: FixturesPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/league', component: LeaguePage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/cups', component: CupsPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/draft', component: DraftPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/europe', component: EuropePage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/mls-roster', component: MlsRosterPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/college', component: CollegePage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/recruiting', component: RecruitingPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/program', component: ProgramPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/hall-of-fame', component: HallOfFamePage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/settings', component: SettingsPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/international', component: InternationalPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/manager', component: ManagerPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/matchday', component: MatchdayPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/match/$fixtureId', component: MatchReportPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/live/$fixtureId', component: LivePage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/play', component: PlayPage }),
  createRoute({
    getParentRoute: () => rootRoute,
    path: '/play/match',
    component: PlayMatchPage,
    // ?n= says which match it is: the light and the wear on the pitch go by it
    validateSearch: (search: Record<string, unknown>): { n?: number } => (typeof search.n === 'number' ? { n: search.n } : {}),
  }),
]

export const router = createRouter({ routeTree: rootRoute.addChildren(routes), defaultErrorComponent: PageBroke })

// The page being opened is wanted whatever the server answers first (who's playing, which career).
for (const route of router.getMatchedRoutes(window.location.pathname)[0]) void router.loadRouteChunk(route)

/** Fetch every page's code, one at a time and only while the browser has nothing better to do: from
 * then on a page opens at once, even if the server can't be reached (or has been updated). */
export async function preloadPages(): Promise<void> {
  for (const route of routes) {
    await idle()
    await router.loadRouteChunk(route)
  }
}

// Safari has no requestIdleCallback: a short pause between two pages lets everything else in.
function idle(): Promise<void> {
  return new Promise((resolve) => {
    if ('requestIdleCallback' in window) window.requestIdleCallback(() => resolve(), { timeout: 1000 })
    else setTimeout(resolve, 30)
  })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}
