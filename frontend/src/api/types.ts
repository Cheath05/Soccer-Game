// Mirrors backend/src/footsim/api/schemas.py.

export interface Health {
  status: string
  version: string // MAJOR.MINOR ("1.12"); a server that predates version numbers sends the package's own, with no package_version
  package_version?: string
  saves_dir: string
  default_saves: boolean
  // The build the server runs. A server that predates these omits them.
  commit?: string // short hash, or "unknown"
  commit_date?: string // ISO 8601
  branch?: string
  dirty?: boolean // tracked files have changed since that commit
}

export interface ClubRef {
  id: number
  name: string
}

export interface ClubOption extends ClubRef {
  reputation: number
  average_overall: number
}

export interface LeagueOption {
  key: string
  name: string
  tier: number
  nation?: string // a nation code such as ENG; a server that predates it omits it
  clubs: ClubOption[]
}

// GET /api/world/nations (api/europe.py NationOut): a country with a league or a cup in the game, for the pickers.
export interface Nation {
  code: string // a nation code such as ENG
  name: string // the game data's spelling ("Holland"); the app shows nationName(code) when it has a name of its own
  confederation: string // UEFA, AFC, CONCACAF...
  continent: string // Europe, Asia, North America, South America, Africa, Oceania
  rank: number // 1 is listed first: UEFA's country ranking, then the other continents by their top league's money
  uefa_rank: number | null
  featured: boolean // the big five: always within one tap
}

export interface SaveSlot {
  slot: number
  has_save: boolean
  has_autosave: boolean
  saved_at: string | null
  club: string | null
  manager: string | null
  game_date: string | null
  active: boolean
}

/** A new career being set up: `step` is stage `done` + 1 of `total`. */
export interface StartProgress {
  step: string
  done: number
  total: number
}

/** A competition's matches on one day. */
export interface Results {
  competition: string
  name: string
  season: string
  day: string | null // null: the season has no matches yet
  previous: string | null // the match days either side of it
  next: string | null
  fixtures: Fixture[]
}

export interface Fixture {
  id: number
  date: string
  competition: string
  competition_name: string
  stage: string
  round: number
  tie: string | null
  leg: number | null
  home: ClubRef
  away: ClubRef
  neutral: boolean
  status: 'scheduled' | 'played'
  home_goals: number | null
  away_goals: number | null
  extra_time: boolean
  home_pens: number | null
  away_pens: number | null
  stage_name: string | null // a cup round's name
  // A played second leg's aggregate for its home and away clubs (penalties out), else null.
  agg_home: number | null
  agg_away: number | null
  // A second leg's first-leg goals for its home and away clubs, once that leg is played.
  leg1_home: number | null
  leg1_away: number | null
}

export interface Competition {
  key: string
  name: string
  tier: number
  nation?: string // a nation code such as ENG; a server that predates it omits it
}

export interface Career {
  slot: number
  date: string
  season: string
  season_end: string // the last day of the season's calendar (play-offs may run past it)
  manager: string | null
  club: ClubRef
  competition: Competition | null
  position: number | null
  next_fixture: Fixture | null
  recent: Fixture[]
  currency?: string // the currency money is shown and quoted in, kept with the career
  college?: CollegeCareer | null // a college coach's program (W9c); null for a club
  nation?: ClubRef | null // the national team he also manages (W8 I5)
  nation_only?: boolean // a national team's manager without a club: `club` is then the national team
}

// A national team a new career can manage without a club (GET /api/world/national-teams).
export interface NationOption {
  code: string // FIFA's code
  name: string
  confederation: string
  rank: number // by Elo, 1 the strongest
}

// A college coach's program (api/schemas.py CollegeCareerOut). The career's `position` is then its
// place in its conference's table.
export interface CollegeCareer {
  conference: string
  conference_name: string
  tier: number // 1 (a national power) to 5
  prestige: number // 0-100, as recruits see it (with the facilities' bonus)
  prestige_facilities?: number // the facilities' share of it (program builder)
  rpi_rank: number | null
  mode?: 'classic' | 'builder' // the program builder: money and facilities (W9d)
}

// GET /api/world/college-programs: the NCAA programs a new career can coach, by conference.
export interface CollegeProgramOption {
  name: string
  school: string
  state: string
  tier: number
}
export interface CollegeConferenceOption {
  key: string
  name: string
  short_name: string
  programs: CollegeProgramOption[]
}

// A college player's place on his program (SquadPlayerOut.college).
export interface CollegePlayerInfo {
  class_year: 'Fr' | 'So' | 'Jr' | 'Sr'
  scholarship: number // a share of a full scholarship; 0 for a walk-on
  declared: boolean // declared for the MLS SuperDraft
  leaves: string // the season he leaves after, as a senior
  draft_risk?: 'likely' | 'possible' | null // the draft watch: may declare early after the College Cup
  stay_chance?: number | null // yours: his chance of agreeing to stay if asked now (null: can't ask)
  stay_answer?: 'stays' | 'leaving' | null // yours: his answer, once asked this season
}

// Sim to date (api/sim.py): the career moving on to a chosen day in the background.
export interface SimResult {
  fixture_id: number
  date: string
  home: string
  away: string
  home_goals: number
  away_goals: number
  outcome: 'W' | 'D' | 'L'
  competition: string // "La Liga", "Copa del Rey"
}

// "Sim to…" choices the server works out (GET /career/sim/targets): the user's next cup match, and so on.
export interface SimTarget {
  key: string
  label: string
  competition: string
  date: string
  fixture_id: number
  opponent: string
}

// GET /clubs/search?q=
export interface ClubSearchResult {
  id: number
  name: string
  nation: string | null
  nation_code: string | null
  competition: string | null
  competition_key: string | null
}

/** A player found by name (GET /api/players/search); `club` null: a free agent. */
export interface PlayerSearchResult {
  id: number
  name: string
  age: number
  position: string
  overall: number
  club: ClubRef | null
  own_player: boolean
}

export interface SeasonFinal {
  competition: string
  position: number
  played: number
  won: number
  drawn: number
  lost: number
  goals_for: number
  goals_against: number
  points: number
  outcome: string | null
  cups?: CupRun[] // how far the club went in each cup
  europe?: EuropeRun[] // and in each European competition
  review?: SeasonReview | null // how the season went across the game, and for the squad
  news?: string[] // the sim's other news: what the review doesn't cover
  news_sections?: NewsSection[] // the same, in sections
  college?: CollegeSeasonRecord | null // a college coach's season
  conference_champions?: ConferenceChampions[] // a college coach's summary
  national_champion?: ClubRef | null
  all_division_champion?: ClubRef | null
  class_signed?: Record<string, number> // a college coach's new class: recruits by stars
}

/** A competition's winners at a season's end: a league's champions or a cup's. (Play-off winners
 * are among the promoted clubs, not champions.) */
export interface Honour {
  kind: 'league' | 'cup'
  key: string
  name: string
  nation: string // a nation code such as ENG
  tier: number // a league's; 0 for a cup
  winner: ClubRef
}

/** A notable result of the season: a major league's champions, a cup upset. Continental titles
 * will be another kind. */
export interface Headline {
  kind: 'treble' | 'league_title' | 'cup_upset' | 'continental_title'
  text: string
  club: ClubRef
  competition: string
  nation: string
  detail: string | null
  trophies?: string[] // a Treble's three: the league, the cup, the Champions League
}

/** A club going up or down a league at the season's end. */
export interface ClubMove {
  club: ClubRef
  nation: string
  from_league: string
  to_league: string
  position: number | null // where it finished in the league it left
  via_playoffs: boolean
}

/** One of the user's players whose overall changed over the season. */
export interface Development {
  player_id: number
  name: string
  position: string
  age: number
  before: number // his overall as the season began
  after: number // and as it ended
  change: number
}

export interface Retirement {
  player_id: number
  name: string
  position: string
  age: number
  overall: number
  club: ClubRef | null
  own_player: boolean
}

export interface YouthIntake {
  player_id: number
  name: string
  position: string
  age: number
  overall: number
  potential: { low: number; high: number; label: string }
}

export interface SeasonReview {
  season: string
  next_season: string | null
  honours: Honour[]
  headlines?: Headline[] // notable results, shown first in the other news
  promoted: ClubMove[]
  relegated: ClubMove[]
  development: Development[] // best improvement first
  development_recorded: boolean // false: the season began before the game kept the record
  development_since: string | null // the day it began being kept, when that was after the start
  retired: Retirement[]
  youth: YouthIntake[]
}

export interface SimStatus {
  running: boolean
  start: string
  until: string
  date: string // how far it has got
  results: SimResult[]
  messages: string[]
  stop: 'date' | 'season_end' | 'offer' | 'job_offer' | 'cancelled' | 'abandoned' | 'error' | null
  error: string | null
  season_final?: SeasonFinal | null // when it stopped at the season's end
  sections?: NewsSection[] // the messages in sections
}

export interface AdvanceResult {
  date: string
  stop: 'match' | 'season_end' | 'offer' | 'job_offer' | 'limit' | 'stop_day' // stop_day: a college coach's set day
  fixture_id: number | null
  messages: string[]
  season_final?: SeasonFinal | null // when it stopped at the season's end
  sections?: NewsSection[] // the messages in sections
}

// The news after a Continue or a sim, in sections (api/news.py).
export interface NewsSection {
  title: string
  items: string[]
}

export interface ConferenceChampions {
  conference: string
  regular_season: ClubRef | null
  tournament: ClubRef | null
}

export interface TableRow {
  position: number
  club: ClubRef
  played: number
  won: number
  drawn: number
  lost: number
  goals_for: number
  goals_against: number
  goal_difference: number
  points: number
  zone: 'champion' | 'promotion' | 'playoff' | 'relegation' | null
  form: string[]
  outcome: Outcome | null // a finished season's
  europe?: EuropeKey | null // the European competition the club is marked for
  europe_stage?: 'league_phase' | 'qualifying' | null // qualifying: one of the summer qualifying rounds
}

export type EuropeKey = 'UCL' | 'UEL' | 'UECL'

export interface EuropePlace {
  competition: EuropeKey
  name: string // "Champions League"
  stage: 'league_phase' | 'qualifying'
  how: string // "1st–4th", "FA Cup winners"
  round?: QualifyingRound | 'LP' // where the place starts (a server that predates qualifying rounds omits it)
  round_name?: string // "League phase", "Play-off round (Main Path)", "Second qualifying round (Champions Path)"
}

export type QualifyingRound = 'Q1' | 'Q2' | 'Q3' | 'PO'
export type QualifyingPath = 'champions' | 'league' | 'main'

export interface Table {
  competition: string
  name: string
  season: string
  final: boolean // the season is over and this is its final table
  started?: boolean // a match has been played (a server that predates it omits it)
  first_match?: string | null // the date of its first league match
  rows: TableRow[]
  europe_places?: EuropePlace[] // empty below the top tier and without Europe
  europe_actual?: boolean // the marks show where clubs actually went the next season
  phases?: TableView[] // a league of phases (Apertura, Clausura, and "season")
  phase?: string | null // the one shown
  groups?: GroupTable[] // a league of conferences or zones: each one's table
  titles?: LeagueTitle[] // this season's titles won so far
}

export interface TableView {
  key: string
  name: string
}

export interface GroupTable {
  key: string
  name: string
  rows: TableRow[]
}

export interface LeagueTitle {
  title: string
  club: ClubRef
  kind: 'champion' | 'award'
  phase: string | null
}

/** A league's play-off (MLS Cup, a Liguilla, the Championship's) in a cup's shape: each tie's
 * better seed is "home"; a series' games are its fixtures. */
export interface LeaguePlayoff {
  key: string
  name: string
  phase: string | null
  title: boolean
  rounds: CupRound[]
  winner: ClubRef | null
  // Every place in the bracket, drawn or not: its sides in words, and the ties they come from.
  bracket?: { round: number; tie: string; a: string; b: string; a_from: string[]; b_from: string[] }[]
}

export type Outcome = 'champion' | 'promoted' | 'playoff_winner' | 'playoffs' | 'relegated' | 'table_title'

export interface Season {
  id: number
  label: string
  current: boolean
  finished?: boolean // its league tables are final (a server that predates it omits it)
}

/** A club's league season: its final position, or its position so far this season. */
export interface ClubSeason {
  season_id: number
  season: string
  competition: Competition
  position: number | null
  played: number
  won: number
  drawn: number
  lost: number
  goals_for: number
  goals_against: number
  points: number
  outcome: Outcome | null
  final: boolean
  managed: boolean
  cups: CupRun[]
  europe: EuropeRun[] // its European competitions that season, the top one first
  treble: boolean // top league, main domestic cup and the Champions League, all won
  treble_trophies: string[] // their names, when it did
}

export interface ClubHistory {
  club: ClubRef
  seasons: ClubSeason[] // newest first
  titles: number
  promotions: number
  relegations: number
  trophies: Trophy[] // the honours by trophy: world titles first, then European, league titles, cups
  treble_seasons: string[]
  european_titles: number
}

export interface SquadPlayer {
  id: number
  name: string
  short_name: string
  position: string
  positions: string[]
  age: number
  nationality: string | null
  overall: number
  trend: number // his overall lately: 1 rising, -1 falling, 0 steady
  season_start_overall?: number | null // his overall as this season began; null if not recorded
  condition: number
  form: number
  injury: string | null
  injured_until: string | null
  suspended: number
  value_eur: number
  wage_weekly_eur: number
  contract_end: string
  height_cm: number | null
  preferred_foot: string
  appearances: number
  goals: number
  assists: number
  average_rating: number | null
  college?: CollegePlayerInfo | null // a college player (W9c)
}

/** Another club's player, seen from outside: no fitness or wage detail. */
export interface ClubPlayer {
  id: number
  name: string
  position: string
  positions: string[]
  age: number
  nationality: string | null
  overall: number
  trend: number // his overall lately: 1 rising, -1 falling, 0 steady
  status: 'available' | 'injured' | 'suspended'
  value_eur: number
  contract_end: string
  form: number
  appearances: number
  goals: number
  transfer_status: string | null // for the transfer market (not yet in the game)
  interested_clubs: ClubRef[]
}

export interface ClubOverview {
  club: ClubRef
  own_club: boolean
  nation: string | null
  competition: Competition | null
  position: number | null
  points: number | null
  played: number
  reputation: number
  stadium_name: string | null
  stadium_capacity: number | null
  manager: string | null
  wage_bill_weekly_eur: number
  budget_eur: number // for transfer fees and new wages this season; rounded for other clubs
  balance_eur: number
  squad_size: number
  average_age: number
  average_overall: number
  top_players: ClubPlayer[]
  recent: Fixture[]
  upcoming: Fixture[]
  recent_transfers: string[]
  national?: NationalTeam | null // a national team's page
  college?: CollegeSeasonRecord | null // a college program's season so far
}

export type FamiliarityBand = 'natural' | 'accomplished' | 'competent' | 'awkward' | 'unconvincing'

/** His rating in one position: primary first, then best rating. */
export interface PositionRating {
  position: string
  name: string
  familiarity: number // 0-20
  band: FamiliarityBand
  full_rating: number // what he'd rate there if natural
  rating: number // now, after the familiarity penalty
  primary: boolean
}

export interface PlayerDetail extends Omit<SquadPlayer, 'condition' | 'wage_weekly_eur'> {
  condition: number | null // only for the user's own players
  wage_weekly_eur: number | null // only for the user's own players
  club: ClubRef | null
  weight_kg: number | null
  weak_foot: number
  skill_moves: number
  attributes: Record<string, { key: string; value: number }[]>
  face: Record<string, number>
  face_key: string[] // the headline ratings that count most towards his overall
  roles: { key: string; name: string; position_group: string; rating: number }[]
  familiarity: Record<string, number>
  position_ratings: PositionRating[]
  potential: { low: number; high: number; label: string }
  traits: string[]
  own_player: boolean
  trains_with_you?: boolean // his club's or his national squad's: he trains positions with you
  retired?: boolean
  international?: InternationalCareer | null // his national team (W8)
  shortlisted?: boolean // on the user's shortlist (Transfers)
}

/** A player's season in one competition (or, on a total row, in all of them). */
export interface PlayerSeasonLine {
  club: ClubRef | null // null on a total row
  competition_key: string
  competition: string
  appearances: number // starts and substitute appearances
  starts: number
  minutes: number
  goals: number
  assists: number
  average_rating: number | null
  yellow: number
  red: number
  school?: boolean // a college season: the club is a school
}

export interface PlayerSeason {
  season_id: number
  season: string
  lines: PlayerSeasonLine[]
  total: PlayerSeasonLine
}

export interface MatchEvent {
  minute: number
  label: string
  period: number | null
  second: number | null
  type: string
  club_id: number
  player: string | null
  other_player: string | null
  detail: string | null
}

export interface PlayerLine {
  player_id: number
  name: string
  started: boolean
  minutes: number
  goals: number
  assists: number
  shots: number
  shots_on_target: number
  passes: number
  passes_completed: number
  tackles: number
  interceptions: number
  saves: number
  yellow: number
  red: number
  rating: number
}

export type TeamStats = Record<string, number>

export interface MatchReport {
  fixture: Fixture
  events: MatchEvent[]
  home_lines: PlayerLine[]
  away_lines: PlayerLine[]
  stats: { home: TeamStats; away: TeamStats } | null
  fast_result?: boolean // a league not fully simulated: score, scorers and line-ups only
}

export interface FormationSlot {
  id: string
  position: string
  x: number
  y: number
  default_role: string
}

export interface Formation {
  key: string
  name: string
  slots: FormationSlot[]
}

export interface RoleOption {
  key: string
  name: string
  group: string
  description: string
}

export interface InstructionOption {
  key: string
  label: string
  options: string[]
  default: string
}

/** Why a starter rates what he does in his slot: kind is role, position or condition; delta is in rating points. */
export interface RatingAdjustment {
  kind: string
  label: string
  delta: number
}

/** A starter (slot set), a substitute or a reserve. A starter's rating is his slot rating; overall plus adjustments make it. */
export interface SheetEntry {
  slot: string | null
  position: string
  role: string
  player_id: number
  name: string
  number: number
  rating: number
  condition: number
  overall: number
  best_position: string
  positions: string[]
  familiarity: number
  position_fit: 'natural' | 'adjusted' | 'out'
  role_name: string
  adjustments: RatingAdjustment[]
  available: boolean
}

/** Something about the eleven worth a look before kick-off (GET /api/tactics/checks): a player you
 * picked who can't play (`swap` has his place), or a starter who is tired or out of position
 * (`swap` could come in). */
export interface LineupCheck {
  kind: 'out' | 'tired' | 'position'
  slot: string
  position: string
  player_id: number
  name: string
  rating: number | null // in that position; null: he can't play
  condition: number
  swap: { player_id: number; name: string; rating: number; condition: number } | null
}

/** A way of playing: the team instructions it is, and how well it suits the starting eleven. */
export interface PlayingStyle {
  key: string
  name: string
  about: string
  risk: string
  instructions: Record<string, string>
  verdict: 'good' | 'fair' | 'poor'
  needs: { name: string; points: number }[] // better or worse than usual for a side this good
  known: number // 0-1: how well the side knows it, from the manager's coaches
}

export interface Tactics {
  formation: string
  roles: Record<string, string>
  lineup: Record<string, number> | null
  instructions: Record<string, string>
  starters: SheetEntry[]
  bench: SheetEntry[]
  reserves: SheetEntry[]
  bench_chosen: boolean
  bench_size: number
  formations: Formation[]
  roles_by_group: Record<string, RoleOption[]>
  instruction_options: InstructionOption[]
  styles: PlayingStyle[]
  style: string | null // the one the instructions are now, if they're one
}

export interface TacticsUpdate {
  formation: string
  roles: Record<string, string>
  lineup: Record<string, number> | null
  instructions: Record<string, string>
}

export interface CupTie {
  tie: string
  home: ClubRef // drawn first
  away: ClubRef | null // null: a bye
  fixtures: Fixture[]
  winner: ClubRef | null
}

export interface CupRound {
  index: number
  name: string
  dates: string[]
  legs: number
  drawn: boolean
  ties: CupTie[]
  round?: QualifyingRound | null // a European qualifying round
  path?: QualifyingPath | null // and its path
  games?: number // a league play-off's series: best of this many
}

export interface Cup {
  key: string
  name: string
  nation?: string // a nation code such as ENG; a server that predates it omits it (and had only England's cups)
  season: string
  rounds: CupRound[]
  winner: ClubRef | null
}

export interface CupSummary {
  key: string
  name: string
  nation?: string // the country it is played in, as on Cup
  current_round: string | null
  user_status: string | null
  winner: ClubRef | null
}

/** How far a club went in one European competition in a season. */
export interface EuropeRun {
  key: string // UCL | UEL | UECL
  name: string
  short_name: string
  reached: string // "Second qualifying round", "League phase (14th)", "Semi-final", "Winners"
  won: boolean
  out: boolean
  position: number | null
}

/** A kind of trophy in a club's honours, and the seasons it was won. */
export interface Trophy {
  kind: 'world' | 'europe' | 'league' | 'cup' // world: the World Cup, the Club World Cup
  key: string
  name: string
  seasons: string[] // oldest first (a world title's year: "2030")
}

export interface CupRun {
  key: string
  name: string
  reached: string
  won: boolean
  out: boolean
}

/** A month of the club's recurring money at today's rates: income positive, costs negative, and
 * the profit their sum. */
export interface Monthly {
  tv_eur: number // its share of its league's TV money
  commercial_eur: number // commercial and matchday
  wages_eur: number
  running_eur: number
  profit_eur: number
}

/** A part of the month that changed from one settlement to the next (a month's worth each; a
 * cost is negative). `date` is the settlement it first showed in. */
export interface FinanceChange {
  date: string
  label: string
  before_eur: number
  after_eur: number
}

/** One-off money: the opening balance, a transfer, prize money, a parachute payment. */
export interface Transaction {
  date: string
  kind: string
  label: string
  amount_eur: number
  player: { id: number; name: string } | null // the transfer's player
}

export interface Board {
  target: number | null
  position: number | null
  played: number
  league_size: number | null
  confidence: number | null
  mood: string
}

export interface Finances {
  club: ClubRef
  season: string
  league: string | null
  balance_eur: number
  budget_eur: number // for transfer fees and new wages this season
  wage_bill_weekly_eur: number
  wage_capacity_weekly_eur: number // the weekly wage bill the club's income supports
  wage_room_weekly_eur: number // what the budget could still pay a week, to the season's end
  monthly: Monthly
  season_profit_so_far_eur: number
  changes: FinanceChange[] // the latest first
  transactions: Transaction[] // the latest first
  board_enabled: boolean
  board: Board | null // null when the board is off
}

// GET /api/calendar: the user's fixtures, window days and breaks in a date range.
export interface CalendarData {
  start: string
  end: string
  today: string
  season_start: string
  season_end: string
  fixtures: Fixture[]
  window_days: string[]
  international_breaks: { start: string; end: string }[]
}

// GET /api/changelog: the patch notes under the version tag (data/changelog.yaml).
export interface ChangelogEntry {
  version: string // MAJOR.MINOR ("1.53"), the version the change shipped in
  date: string // ISO date of the update
  title: string
  changes: string[] // plain-language bullets
}

export interface Changelog {
  version: string // the version this server runs ("unknown" without git)
  entries: ChangelogEntry[] // newest first
}

// The European competitions (api/europe.py).
export interface EuropeSummary {
  key: string // UCL, UEL or UECL
  name: string
  short_name: string
  stage: string | null // what is under way or next: "League phase, matchday 3 of 8", "Won by X"
  user_status: string | null // your club: "In the league phase: 5th", "Out in the round of 16", "Winners"
  winner: ClubRef | null
}

export interface EuropeList {
  enabled: boolean // whether this game has the European competitions
  competitions: EuropeSummary[] // in rank order: Champions, Europa, Conference
}

export type EuropeZone = 'round_of_16' | 'playoff' | 'out'

export interface EuropeTableRow extends Omit<TableRow, 'zone' | 'outcome' | 'europe' | 'europe_stage'> {
  zone: EuropeZone
  outcome?: Outcome | null
}

export interface EuropeMatchday {
  round: number // 1..8 (or 1..6)
  dates: string[]
  fixtures: Fixture[]
}

export interface EuropeLeaguePhase {
  drawn: boolean
  final: boolean // every matchday played: the table is the final one
  matches: number // each club's
  to_round_of_16: number // the places going straight through
  to_playoff: [number, number] // the places going into the knockout play-off
  table: EuropeTableRow[]
  matchdays: EuropeMatchday[]
}

export interface EuropeEntry {
  club: ClubRef
  nation: string // a nation code such as ENG
  how: string // how it got its place: "4th in the Premier League", "FA Cup winners"
  stage: 'league_phase' | 'qualifying' | 'out' // out: knocked out in qualifying
  pot: number | null // set at the draw
  position: number | null
  round?: QualifyingRound | 'LP' | null // where it is now
  path?: QualifyingPath | null
  entered?: string | null // where it started: "Champions League second qualifying round (Champions Path)"
  came_from?: string | null // "From the Champions League third qualifying round (League Path)"
}

export interface Europe {
  key: string
  name: string
  short_name: string
  season: string
  qualifying: CupRound // the latest qualifying round drawn
  qualifying_rounds?: CupRound[] // every qualifying round and path, first round first
  league_phase: EuropeLeaguePhase
  knockout: CupRound[] // play-off, round of 16, quarter-finals, semi-finals, final
  entries: EuropeEntry[]
  winner: ClubRef | null
}

// GET /api/europe/rankings
export interface CountryCoefficient {
  rank: number
  nation: string
  name: string
  seasons: number[] // five seasons, oldest first
  total: number
}

export interface ClubCoefficient {
  rank: number
  club: ClubRef
  nation: string
  coefficient: number
}

export interface EuropeRankings {
  season_labels: string[]
  in_progress: boolean // the last season is still being played
  countries: CountryCoefficient[]
  clubs: ClubCoefficient[]
}

/** MLS's SuperDraft (GET /api/draft). */
export interface DraftProspect {
  player_id: number
  name: string
  college: ClubRef
  class_year: string
  age: number
  position: string
  overall: number
  potential_low: number // the user's scouts' view, a band
  potential_high: number
  ga: boolean // Generation adidas
  board_rank: number | null
}

export interface DraftPick {
  pick: number
  round: number
  club: ClubRef
  player_id: number | null
  name: string | null
  position: string | null
  college: string | null
  signed: boolean
  mine: boolean
  via?: ClubRef | null // a traded pick: the club whose place in the order it is
}

export interface Draft {
  season: string
  date: string
  made: boolean
  in_mls: boolean
  rounds: number
  picks: DraftPick[]
  prospects: DraftProspect[]
  board: number[]
}

// GET /api/world/simulation (api/simulation.py SimLeagueOut): a league that can be given fast results.
export interface SimLeague {
  key: string
  name: string
  nation: string // a nation code such as ENG
  tier: number
}

// GET/PUT /api/settings/simulation: the leagues given fast results; the user's league is always fully simulated.
export interface SimulationSettings {
  fast: string[]
  user_league: string | null
}

// GET/PUT /api/settings/offers (api/simulation.py OfferRulesOut): bids for your players while the game moves on.
export type OfferMode = 'stop' | 'wait' | 'auto'
export interface OfferRules {
  mode: OfferMode
  value_pct: number | null // "auto": sell a player without an asking price at this % of his value; null: not for sale
  loans: 'accept' | 'reject'
  asking_prices: Record<string, number> // by player id, in EUR
}

// GET /api/international (api/international.py): the national teams by Elo and the latest results.
export interface RankedTeam {
  rank: number
  team: ClubRef
  code: string // FIFA's code
  confederation: string // UEFA, CONMEBOL, CONCACAF, AFC, CAF, OFC
  elo: number
  change: number // since the career began
}
export interface InternationalOverview {
  teams: RankedTeam[]
  results: Fixture[]
}
// A player's national team (PlayerDetail.international).
// ClubOverview.national: a national team's page (W8).
export interface NationalTeam {
  code: string
  confederation: string
  elo: number
  rank: number
}
export interface InternationalCareer {
  team: ClubRef
  caps: number
  goals: number
  in_squad: boolean
  home_based: boolean // a made-up player whose club is outside the game's leagues
}

// GET /api/international/qualifiers[?year=]: a World Cup's qualifiers (the current or next one's).
export interface QualifierGroupRow {
  team: ClubRef
  played: number
  points: number
  gd: number
  gf: number
}
export interface QualifierStage {
  key: string
  name: string
  confederation: string
  starts: string // "YYYY-MM": its first window
  drawn: boolean
  qualified_ranks: number[] | null
  groups: { name: string; rows: QualifierGroupRow[] }[]
  ties: { tie: string; name: string; fixtures: Fixture[] }[]
}
export interface Qualifiers {
  cycle: number
  stages: QualifierStage[]
  qualified: { team: ClubRef; how: string }[]
}

// GET /api/international/club-world-cup: the next (or current) Club World Cup.
export interface ClubWorldCupView {
  year: number
  draw: string
  host: string
  entrants: { team: ClubRef; confederation: string; how: string }[]
  groups: { name: string; rows: QualifierGroupRow[] }[]
  rounds: { name: string; fixtures: Fixture[] }[]
}

// ClubOverview.college: a college program's season (world/college/season.py team_season).
export interface CollegeSeasonRecord {
  season: string
  conference: string
  conference_name: string
  conference_position: number | null
  conference_teams: number
  conference_won: number
  conference_drawn: number
  conference_lost: number
  conference_points: number
  won: number
  drawn: number
  lost: number
  goals_for: number
  goals_against: number
  rpi_rank: number | null
  ncaa: string | null
  titles: string[]
  tier: number
  prestige: number // as recruits see it (with the facilities' bonus)
  prestige_facilities?: number
  division?: number // 2 or 3 for a D-II/D-III program
  all_division?: string | null // its All-Division Tournament run, in words; null if not in it
}

// GET /api/international/world-cup[?year=]: a World Cup's finals (the current, just played or next
// one's; empty before the draw).
export interface WorldCupFinals {
  year: number
  draw: string
  groups: { name: string; rows: QualifierGroupRow[] }[]
  rounds: { name: string; fixtures: Fixture[] }[]
  champion: ClubRef | null
}

// The user as a national team's manager (W8 I5, api/international.py MyNationOut).
export type TacticsTeam = 'club' | 'nation'
export interface CallUp {
  id: number
  name: string
  position: string
  age: number
  overall: number
  club: ClubRef | null // null: a made-up home-based player
  injured: boolean
  selected: boolean
  banned?: number // competitive internationals left to serve
  yellows?: number // his yellows in the competition he was last booked in
}
// A club wanting a manager who has only a country.
export interface ClubOffer {
  club: ClubRef
  league: string | null
  reputation: number
  until: string // the last day it can be taken (ISO)
}
export interface MyNation {
  team: ClubRef | null // null: no national team job
  code: string | null
  squad_size: number // the most he can call up
  players: CallUp[] // the eligible players, the best first
  fixtures: Fixture[] // the team's next matches
  recent?: Fixture[] // its latest results, the latest first
  world_cup?: string | null // where it stands for the next World Cup, in words
  next_competitive?: boolean // its next match is a competitive one: its bans count for it
  yellows_for_ban?: number
  club_offers?: ClubOffer[] // clubs wanting him, while he has only a country
}

// GET /api/international/history: every World Cup and Club World Cup final played, latest first.
export interface PastFinal {
  year: number
  hosts: string[]
  champion: ClubRef
  runner_up: ClubRef
  score: string // the champion's goals first: "2-1", "1-1 (4-3 pens)", "2-1 aet"
  fixture_id: number
  third: ClubRef | null
}

export interface CupHistory {
  world_cup: PastFinal[]
  club_world_cup: PastFinal[]
}
