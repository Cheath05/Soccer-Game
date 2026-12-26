// The pages, each in a file of its own, so the game opens without reading them all first. A click
// waits for its page with the page before still showing (nothing flashes), and once the game is up
// and idle the rest are fetched too (router.tsx, preloadPages), so after a moment no click waits.

import { lazyRouteComponent } from '@tanstack/react-router'

export const CalendarPage = lazyRouteComponent(() => import('./CalendarPage'))
export const ClubPage = lazyRouteComponent(() => import('./ClubPage'))
export const CollegePage = lazyRouteComponent(() => import('./CollegePage'))
export const CupsPage = lazyRouteComponent(() => import('./CupsPage'))
export const DashboardPage = lazyRouteComponent(() => import('./DashboardPage'))
export const DraftPage = lazyRouteComponent(() => import('./DraftPage'))
export const EuropePage = lazyRouteComponent(() => import('./EuropePage'))
export const FinancesPage = lazyRouteComponent(() => import('./FinancesPage'))
export const FixturesPage = lazyRouteComponent(() => import('./FixturesPage'))
export const HallOfFamePage = lazyRouteComponent(() => import('./HallOfFamePage'))
export const InternationalPage = lazyRouteComponent(() => import('./InternationalPage'))
export const LeaguePage = lazyRouteComponent(() => import('./LeaguePage'))
export const LivePage = lazyRouteComponent(() => import('./LivePage'))
export const ManagerPage = lazyRouteComponent(() => import('./ManagerPage'))
export const MatchReportPage = lazyRouteComponent(() => import('./MatchReportPage'))
export const MatchdayPage = lazyRouteComponent(() => import('./MatchdayPage'))
export const MlsRosterPage = lazyRouteComponent(() => import('./MlsRosterPage'))
export const PlayMatchPage = lazyRouteComponent(() => import('./PlayMatchPage'))
export const PlayPage = lazyRouteComponent(() => import('./PlayPage'))
export const PlayerPage = lazyRouteComponent(() => import('./PlayerPage'))
export const PlayersPage = lazyRouteComponent(() => import('./PlayersPage'))
export const ProgramPage = lazyRouteComponent(() => import('./ProgramPage'))
export const RecruitingPage = lazyRouteComponent(() => import('./RecruitingPage'))
export const SettingsPage = lazyRouteComponent(() => import('./SettingsPage'))
export const SquadPage = lazyRouteComponent(() => import('./SquadPage'))
export const StartPage = lazyRouteComponent(() => import('./StartPage'))
export const TacticsPage = lazyRouteComponent(() => import('./TacticsPage'))
export const TransfersPage = lazyRouteComponent(() => import('./TransfersPage'))
