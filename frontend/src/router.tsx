import { createRootRoute, createRoute, createRouter } from '@tanstack/react-router'

import Layout from './components/Layout'
import CalendarPage from './pages/CalendarPage'
import CollegePage from './pages/CollegePage'
import ProgramPage from './pages/ProgramPage'
import HallOfFamePage from './pages/HallOfFamePage'
import RecruitingPage from './pages/RecruitingPage'
import ClubPage from './pages/ClubPage'
import CupsPage from './pages/CupsPage'
import DraftPage from './pages/DraftPage'
import DashboardPage from './pages/DashboardPage'
import EuropePage from './pages/EuropePage'
import FinancesPage from './pages/FinancesPage'
import FixturesPage from './pages/FixturesPage'
import InternationalPage from './pages/InternationalPage'
import LeaguePage from './pages/LeaguePage'
import LivePage from './pages/LivePage'
import ManagerPage from './pages/ManagerPage'
import MatchdayPage from './pages/MatchdayPage'
import MatchReportPage from './pages/MatchReportPage'
import MlsRosterPage from './pages/MlsRosterPage'
import PlayerPage from './pages/PlayerPage'
import SettingsPage from './pages/SettingsPage'
import SquadPage from './pages/SquadPage'
import TacticsPage from './pages/TacticsPage'
import TransfersPage from './pages/TransfersPage'

const rootRoute = createRootRoute({ component: Layout })

const routes = [
  createRoute({ getParentRoute: () => rootRoute, path: '/', component: DashboardPage }),
  createRoute({ getParentRoute: () => rootRoute, path: '/start', component: () => null }),
  createRoute({ getParentRoute: () => rootRoute, path: '/squad', component: SquadPage }),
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
]

export const router = createRouter({ routeTree: rootRoute.addChildren(routes) })

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}
