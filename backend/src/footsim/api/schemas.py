"""API response and request models."""

from datetime import date

from pydantic import AliasChoices, BaseModel, Field

from footsim.api.news import NewsSectionOut


class ClubRef(BaseModel):
    id: int
    name: str


class ClubSearchOut(ClubRef):
    nation: str | None  # the club's country
    nation_code: str | None
    competition: str | None  # its league this season
    competition_key: str | None


class PlayerSearchOut(ClubRef):
    """A player found by name; ``club`` is None for a free agent."""

    age: int
    position: str
    overall: int
    club: ClubRef | None
    own_player: bool


class ClubOption(ClubRef):
    reputation: int
    average_overall: float


class LeagueOption(BaseModel):
    key: str
    name: str
    tier: int
    clubs: list[ClubOption]
    nation: str = ""  # the league's country code (ENG, ESP...)


class CollegeProgramOption(BaseModel):
    """An NCAA program a new career can coach (W9c)."""

    name: str  # the club's name in the game: "Indiana Hoosiers"
    school: str
    state: str
    tier: int  # 1 (a national power) to 5


class NationOption(BaseModel):
    """A national team a new career can manage without a club."""

    code: str  # FIFA's code
    name: str
    confederation: str
    rank: int  # by Elo, 1 the strongest


class CollegeConferenceOption(BaseModel):
    key: str
    name: str
    short_name: str
    programs: list[CollegeProgramOption]


class SaveSlotOut(BaseModel):
    slot: int
    has_save: bool
    has_autosave: bool
    saved_at: str | None
    club: str | None
    manager: str | None
    game_date: str | None
    active: bool


class StartProgressOut(BaseModel):
    """A new career being set up: ``step`` is stage ``done`` + 1 of ``total``."""
    step: str
    done: int
    total: int


class NewCareerIn(BaseModel):
    club_id: int | None = None  # the club to manage...
    college_program: str | None = None  # ...or an NCAA program, by name (W9c)
    college_mode: str = "classic"  # a college program's game: classic | builder (W9d)
    nation_code: str | None = None  # ...or only a national team, by FIFA code (no club)
    manager_name: str
    # The sandbox: the club's budget for transfer fees and wages to start with, up to EUR 10bn
    # (the owner puts in the cash to back it). None: the board's own budget. (Called
    # ``transfer_budget_eur`` before the budget was one: still accepted.)
    budget_eur: int | None = Field(
        default=None, ge=0, le=10_000_000_000,
        validation_alias=AliasChoices("budget_eur", "transfer_budget_eur"))
    # The manager's own savings to start with, for coaches and his skills; the best coaches then
    # come whatever his reputation. None: he earns his own.
    own_money_eur: int | None = Field(default=None, ge=0, le=10_000_000_000)
    # False: play without a board (no expectations or sacking; the budget is all the cash).
    board_enabled: bool = True
    currency: str = "USD"  # the currency money is shown and quoted in (finance.yaml)
    # The leagues given fast results instead of full simulation (world/fast_sim.py).
    fast_leagues: list[str] = []


class FixtureOut(BaseModel):
    id: int
    date: str
    competition: str
    competition_name: str
    stage: str
    round: int
    tie: str | None
    leg: int | None
    home: ClubRef
    away: ClubRef
    neutral: bool
    status: str
    home_goals: int | None
    away_goals: int | None
    extra_time: bool
    home_pens: int | None
    away_pens: int | None
    stage_name: str | None = None  # a cup round's name ("Third round"); None otherwise
    # A played second leg's aggregate over both legs (extra time in, penalties out), for its
    # home and away clubs; None on anything else, or while the first leg is unplayed.
    agg_home: int | None = None
    agg_away: int | None = None
    # A second leg's first-leg goals for its home and away clubs, once that leg is played (also
    # while this one is still to come, so a live match can add its score to them).
    leg1_home: int | None = None
    leg1_away: int | None = None


class ResultsOut(BaseModel):
    """A competition's matches on one day (api/results.py)."""

    competition: str
    name: str
    season: str
    day: str | None  # the day shown; None when the season has no matches (or none drawn yet)
    previous: str | None  # the match days either side of it
    next: str | None
    fixtures: list[FixtureOut]


class CupTieOut(BaseModel):
    tie: str
    home: ClubRef  # drawn first
    away: ClubRef | None  # None: a bye, the home club is exempt
    fixtures: list[FixtureOut]  # one, or two for a two-legged tie
    winner: ClubRef | None


class CupRoundOut(BaseModel):
    index: int
    name: str
    dates: list[str]
    legs: int
    drawn: bool  # False: not drawn yet
    ties: list[CupTieOut]
    round: str | None = None  # a European qualifying round: Q1, Q2, Q3 or PO
    path: str | None = None  # and its path: champions, league or main
    games: int = 1  # a league play-off's series: best of this many games


class CupOut(BaseModel):
    key: str
    name: str
    nation: str
    season: str
    rounds: list[CupRoundOut]
    winner: ClubRef | None


class PlayoffSlotOut(BaseModel):
    """A place in a play-off's bracket, drawn or not (competitions.PlayoffDef)."""
    round: int
    tie: str
    a: str  # its sides in words: "1st", "East 4th", "Winner of Eliminator 1"
    b: str
    a_from: list[str]  # the ties the side is a winner of; several: the best or worst seed of them
    b_from: list[str]


class LeaguePlayoffOut(BaseModel):
    """A league's play-off for a season (MLS Cup, a Liguilla, the Championship's), as a cup's
    rounds: each tie's better seed first ("home"), its matches (a series' games too)."""
    key: str
    name: str
    phase: str | None = None
    title: bool = False  # its winners are the champions
    rounds: list[CupRoundOut]
    winner: ClubRef | None
    bracket: list[PlayoffSlotOut] = []


class CupSummaryOut(BaseModel):
    key: str
    name: str
    nation: str  # the country it is played in (a nation code: ENG)
    current_round: str | None  # the round being played or next to be played
    user_status: str | None  # the user's club: "In the third round", "Out", "Winners"...
    winner: ClubRef | None


class CupRunOut(BaseModel):
    """How far a club went in a cup in one season."""

    key: str
    name: str
    reached: str  # the last round it played in, or "Winners"
    won: bool
    out: bool  # knocked out (False while still in it)


class EuropeRunOut(BaseModel):
    """How far a club went in one European competition in one season."""

    key: str  # UCL | UEL | UECL
    name: str
    short_name: str
    reached: str  # "Second qualifying round", "League phase (14th)", "Semi-final", "Winners"
    won: bool
    out: bool  # knocked out, or finished outside the places that go on (False while still in it)
    position: int | None = None  # where it finished the league phase


class TrophyOut(BaseModel):
    """One kind of trophy in a club's honours: how many times, and when."""

    kind: str  # world | europe | league | cup
    key: str
    name: str
    seasons: list[str]  # oldest first: season labels, a world title's year ("2030")


class TableRowOut(BaseModel):
    position: int
    club: ClubRef
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
    zone: str | None
    form: list[str]
    outcome: str | None = None  # a finished season's: champion | promoted | playoff_winner |
    #                             playoffs | relegated
    europe: str | None = None  # the European competition its place earns (UCL, UEL, UECL)
    europe_stage: str | None = None  # league_phase | qualifying (the summer play-off round)


class EuropePlaceOut(BaseModel):
    """One of a top league's European places, for the table's key."""
    competition: str  # UCL | UEL | UECL
    name: str  # "Champions League"
    stage: str  # league_phase | qualifying
    how: str  # "1st-4th", "5th", "FA Cup winners"
    round: str = "LP"  # where it enters: LP (the league phase), PO, Q3, Q2 or Q1
    round_name: str = "League phase"  # "Second qualifying round (Champions Path)"


class TableViewOut(BaseModel):
    """A table a league can show: a phase's (Apertura), or the whole season's (key "season")."""
    key: str
    name: str


class GroupTableOut(BaseModel):
    """A conference's or zone's table: the league table's rows of its clubs, renumbered."""
    key: str
    name: str
    rows: list[TableRowOut]


class TitleOut(BaseModel):
    """A league title won this season: the champions, a phase's champions, a title play-off's
    winners (MLS Cup) or the table's own title (the Supporters' Shield)."""
    title: str
    club: ClubRef
    kind: str  # champion | award
    phase: str | None = None


class TableOut(BaseModel):
    competition: str
    name: str
    season: str
    final: bool = False  # the season is over and this is its final table
    started: bool = True  # at least one match has been played
    first_match: str | None = None  # the date of its first league match
    rows: list[TableRowOut]
    # A league of phases (Apertura, Clausura): the tables it can show and the one shown.
    phases: list[TableViewOut] = []
    phase: str | None = None
    # A league of conferences or zones: each one's table (``rows`` is the whole league's).
    groups: list[GroupTableOut] = []
    titles: list[TitleOut] = []
    # A top league's European places (empty for other leagues, or a game without Europe), and
    # whether the rows' marks are where its clubs actually went (a finished season, next
    # season's entries made) rather than the places by position.
    europe_places: list[EuropePlaceOut] = []
    europe_actual: bool = False


class SeasonOut(BaseModel):
    id: int
    label: str
    current: bool
    finished: bool = True  # its league tables are final (the current season's are, from May)


class ClubSeasonOut(BaseModel):
    """A club's league season: its final position, or its position so far this season."""

    season_id: int
    season: str
    competition: "CompetitionOut"
    position: int | None  # None before the season's first match
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    points: int
    outcome: str | None  # champion | promoted | playoff_winner | playoffs | relegated
    final: bool  # False for the season in progress
    managed: bool  # the user managed the club that season
    cups: list[CupRunOut] = []
    europe: list[EuropeRunOut] = []  # its European competitions that season, top one first
    treble: bool = False  # top league, main domestic cup and the Champions League, all won
    treble_trophies: list[str] = []  # their names, when it did


class ClubHistoryOut(BaseModel):
    club: ClubRef
    seasons: list[ClubSeasonOut]  # newest first
    titles: int  # league titles won in the career so far
    promotions: int
    relegations: int
    trophies: list[TrophyOut] = []  # the honours by kind: European first, then league, then cups
    treble_seasons: list[str] = []  # the seasons it won the Treble
    european_titles: int = 0


class CompetitionOut(BaseModel):
    key: str
    name: str
    tier: int
    nation: str = ""  # the league's country code (ENG, ESP...); empty for a cup


class CollegeCareerOut(BaseModel):
    """A college coach's program (W9c): its conference, tier and standing with recruits."""

    conference: str  # its key
    conference_name: str
    tier: int  # 1 (a national power) to 5
    prestige: int  # 0-100, as recruits see it: with the facilities' bonus (program builder)
    prestige_facilities: int = 0  # the facilities' share of it
    rpi_rank: int | None  # this season's, once games are played
    mode: str = "classic"  # classic | builder (the program builder: money and facilities, W9d)


class CareerOut(BaseModel):
    slot: int
    date: str
    season: str
    season_end: str  # the last day of the season's calendar (play-offs may run past it)
    manager: str | None
    club: ClubRef
    competition: CompetitionOut | None
    position: int | None
    next_fixture: FixtureOut | None
    recent: list[FixtureOut]
    currency: str = "USD"  # money is shown and quoted in it
    college: CollegeCareerOut | None = None  # a college coach's program (W9c)
    nation: ClubRef | None = None  # the national team he also manages (W8 I5)
    # A national team's manager without a club: ``club`` is then the national team.
    nation_only: bool = False


class AdvanceOut(BaseModel):
    date: str
    stop: str
    fixture_id: int | None
    messages: list[str]
    season_final: "SeasonFinalOut | None" = None  # when it stopped at the season's end
    sections: list[NewsSectionOut] = []  # the messages in sections (api/news.py)


class SimIn(BaseModel):
    until: date | None = None  # simulate up to (not including) this day
    target: str | None = None  # or a key from GET /career/sim/targets, resolved on the server


class SimTargetOut(BaseModel):
    """A "Sim to…" choice the server works out: the user's next match in a competition."""

    key: str  # "next_cup", or "next:<competition key>"
    label: str
    competition: str  # the competition's name ("Copa del Rey"; "cups" for the any-cup choice)
    date: str  # the day the match is on; the sim stops the day before
    fixture_id: int
    opponent: str


class SimResultOut(BaseModel):
    fixture_id: int
    date: str
    home: str
    away: str
    home_goals: int
    away_goals: int
    outcome: str  # W | D | L for the user's club
    competition: str = ""  # the competition's name ("La Liga", "Copa del Rey")


class SeasonFinalOut(BaseModel):
    """How the user's club finished a league season (league_final)."""

    competition: str
    position: int
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    points: int
    outcome: str | None  # champion | promoted | playoff_winner | relegated | playoffs | None
    cups: list["CupRunOut"] = []  # how far the club went in each cup
    europe: list["EuropeRunOut"] = []  # and in each European competition
    review: "SeasonReviewOut | None" = None  # how it went everywhere else, and for the squad
    news: list[str] = []  # the other news from the sim: what the review doesn't cover
    news_sections: list[NewsSectionOut] = []  # the same, in sections (api/news.py)
    college: "CollegeSeasonRecordOut | None" = None  # a college coach's season (then
    # competition, position and the record are its conference's and its own over every game)
    conference_champions: list["ConferenceChampionsOut"] = []  # a college coach's summary
    national_champion: "ClubRef | None" = None
    all_division_champion: "ClubRef | None" = None  # the All-Division Tournament's (22 Nov)
    class_signed: dict[int, int] = {}  # a college coach's new class: recruits by stars


class SimStatusOut(BaseModel):
    running: bool
    start: str
    until: str
    date: str  # how far it has got
    results: list[SimResultOut]  # the user's matches played, in order
    messages: list[str]  # news on the way
    stop: str | None  # date | season_end | cancelled | abandoned | error
    error: str | None
    season_final: SeasonFinalOut | None = None  # when it stopped at the season's end
    sections: list[NewsSectionOut] = []  # the messages in sections (api/news.py)


class ConferenceChampionsOut(BaseModel):
    conference: str  # short name
    regular_season: ClubRef | None
    tournament: ClubRef | None


class SquadPlayerOut(BaseModel):
    id: int
    name: str
    short_name: str
    position: str
    positions: list[str]
    age: int
    nationality: str | None
    overall: int
    trend: int  # his overall lately: 1 rising, -1 falling, 0 steady
    season_start_overall: int | None = None  # his overall as this season began; None if unknown
    condition: int
    form: float
    injury: str | None
    injured_until: str | None
    suspended: int
    value_eur: int
    wage_weekly_eur: int
    contract_end: str
    height_cm: int | None
    preferred_foot: str
    appearances: int
    goals: int
    assists: int
    average_rating: float | None
    college: "CollegePlayerOut | None" = None  # a college player (W9c)


class CollegePlayerOut(BaseModel):
    """A college player's place on his program."""

    class_year: str  # Fr, So, Jr, Sr
    scholarship: float  # a share of a full scholarship; 0 for a walk-on
    declared: bool  # declared for the MLS SuperDraft
    leaves: str  # the season label he leaves after, as a senior
    # The draft watch (22 Nov): "likely" to declare early after the College Cup if it were
    # today, "possible" (next in line); None for neither.
    draft_risk: str | None = None
    # The user's own: the chance he agrees to stay if asked now (None: he can't be asked), and
    # his answer once asked this season ("stays" or "leaving").
    stay_chance: float | None = None
    stay_answer: str | None = None


class ClubPlayerOut(BaseModel):
    """A player as seen from outside his club: ability and availability, without the fitness
    and wage detail only his own club knows. The transfer fields stay empty until the
    transfer market exists."""

    id: int
    name: str
    position: str
    positions: list[str]
    age: int
    nationality: str | None
    overall: int
    trend: int  # his overall lately: 1 rising, -1 falling, 0 steady
    status: str  # available | injured | suspended
    value_eur: int
    contract_end: str
    form: float
    appearances: int
    goals: int
    transfer_status: str | None = None
    interested_clubs: list[ClubRef] = []


class ClubOverviewOut(BaseModel):
    club: ClubRef
    own_club: bool
    nation: str | None
    competition: CompetitionOut | None
    position: int | None  # None before the season starts
    points: int | None
    played: int
    reputation: int
    stadium_name: str | None
    stadium_capacity: int | None
    manager: str | None  # None until computer managers exist
    wage_bill_weekly_eur: int
    budget_eur: int  # for transfer fees and new wages this season; rounded for other clubs
    balance_eur: int  # likewise
    squad_size: int
    average_age: float
    average_overall: float
    top_players: list[ClubPlayerOut]
    recent: list[FixtureOut]  # latest first
    upcoming: list[FixtureOut]
    recent_transfers: list[str]  # its latest moves in and out, newest first, in words
    national: "NationalTeamOut | None" = None  # a national team's (W8): its page differs
    college: "CollegeSeasonRecordOut | None" = None  # a college program's season so far


class CollegeSeasonRecordOut(BaseModel):
    """A college program's season (world/college/season.py ``team_season``)."""

    season: str
    conference: str  # short name
    conference_name: str
    conference_position: int | None  # None before its first conference game
    conference_teams: int
    conference_won: int
    conference_drawn: int
    conference_lost: int
    conference_points: int
    won: int  # every college game
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    rpi_rank: int | None
    ncaa: str | None  # how far it got in the NCAA tournament, in words
    titles: list[str]  # "regular season", "conference tournament", "national"
    # How far it got in the All-Division Tournament (22 Nov), in words; None if not in it.
    all_division: str | None = None
    tier: int
    prestige: float  # as recruits see it: with the facilities' bonus (program builder)
    prestige_facilities: float = 0.0  # the facilities' share of it
    division: int = 1  # 2 or 3 for a D-II/D-III program (W9e): no RPI, tier or prestige then


class NationalTeamOut(BaseModel):
    code: str
    confederation: str
    elo: int
    rank: int  # by Elo, worldwide


class AttributeOut(BaseModel):
    key: str
    value: int


class RoleRatingOut(BaseModel):
    key: str
    name: str
    position_group: str
    rating: int


class PositionRatingOut(BaseModel):
    """What a player rates at one of his positions: his best role there, less the familiarity
    penalty until he's natural in it (ratings/overall.py bands)."""

    position: str
    name: str
    familiarity: int  # 0-20; natural (his full rating there) from 18
    band: str  # natural | accomplished | competent | awkward | unconvincing
    full_rating: int  # his best role in this position's group: what he'd rate when natural
    rating: int  # what he rates there now
    primary: bool  # his main position (the squad's overall)


class PotentialOut(BaseModel):
    low: int
    high: int
    label: str


class HonourOut(BaseModel):
    """A competition's winners at a season's end: a league's champions or a cup's. (A play-off's
    winners are not champions: they show as promoted clubs.)"""

    kind: str  # league | cup
    key: str
    name: str
    nation: str  # the country it belongs to (a nation code: ENG)
    tier: int  # a league's; 0 for a cup
    winner: ClubRef


class HeadlineOut(BaseModel):
    """A notable result of the season, built from the database: the champions of a major
    league, a cup won by a far weaker club. Continental titles will be another kind."""

    kind: str  # treble | continental_title | league_title | cup_upset
    text: str
    club: ClubRef
    competition: str
    nation: str  # a nation code, or "" for a competition that has none
    detail: str | None = None
    trophies: list[str] = []  # a Treble's three: the league, the cup, the Champions League


class ClubMoveOut(BaseModel):
    """A club going up or down a league at the season's end."""

    club: ClubRef
    nation: str
    from_league: str
    to_league: str
    position: int | None  # where it finished in the league it left
    via_playoffs: bool = False


class DevelopmentOut(BaseModel):
    """One of the user's players whose overall changed over the season."""

    player_id: int
    name: str
    position: str
    age: int
    before: int  # his overall as the season began
    after: int  # and as it ended
    change: int


class RetirementOut(BaseModel):
    player_id: int
    name: str
    position: str
    age: int
    overall: int
    club: ClubRef | None
    own_player: bool


class YouthIntakeOut(BaseModel):
    """A youngster who joined the user's academy."""

    player_id: int
    name: str
    position: str
    age: int
    overall: int
    potential: PotentialOut  # as the club's coaches see it


class SeasonReviewOut(BaseModel):
    """The season that has just ended, across the game and for the user's squad."""

    season: str
    next_season: str | None
    honours: list[HonourOut]
    headlines: list[HeadlineOut] = []  # notable results: shown first in the other news
    promoted: list[ClubMoveOut]
    relegated: list[ClubMoveOut]
    development: list[DevelopmentOut]  # best improvement first
    development_recorded: bool  # False: the season began before the game kept the record
    development_since: str | None  # the day it began being kept, when that was after the start
    retired: list[RetirementOut]  # the user's players and the notable ones
    youth: list[YouthIntakeOut]  # the user's academy intake


class PlayerSeasonLineOut(BaseModel):
    """A player's season in one competition (or, on a total row, in all of them)."""

    club: ClubRef | None  # None on a total row
    competition_key: str
    competition: str
    appearances: int  # starts and substitute appearances
    starts: int
    minutes: int
    goals: int
    assists: int
    average_rating: float | None
    yellow: int
    red: int
    school: bool = False  # a college season (the club is a school)



class PlayerSeasonOut(BaseModel):
    season_id: int
    season: str
    lines: list[PlayerSeasonLineOut]  # one per competition
    total: PlayerSeasonLineOut


class InternationalCareerOut(BaseModel):
    team: ClubRef  # his national team
    caps: int  # international matches played
    goals: int
    in_squad: bool  # in its current squad
    home_based: bool  # a made-up home-based player: his club is outside the game's leagues


class PlayerDetailOut(SquadPlayerOut):
    # Only a player's own club knows his fitness and wage: None for everyone else's.
    condition: int | None  # type: ignore[assignment]
    wage_weekly_eur: int | None  # type: ignore[assignment]
    club: ClubRef | None
    weight_kg: int | None
    weak_foot: int
    skill_moves: int
    attributes: dict[str, list[AttributeOut]]
    face: dict[str, int]
    face_key: list[str]  # the headline ratings that count most towards his overall
    roles: list[RoleRatingOut]
    familiarity: dict[str, int]
    position_ratings: list[PositionRatingOut]  # every position he knows at all, best first
    potential: PotentialOut
    traits: list[str]
    own_player: bool
    retired: bool = False
    international: InternationalCareerOut | None = None  # his national team (W8), if any
    # He trains positions with the user: his club's, or his national team's squad (22 Nov).
    trains_with_you: bool = False
    shortlisted: bool = False  # on the user's shortlist (Transfers)


class MatchEventOut(BaseModel):
    minute: int
    label: str  # how the time is written: 23' or 45+2'
    period: int | None
    second: int | None
    type: str
    club_id: int
    player: str | None
    other_player: str | None
    detail: str | None


class PlayerLineOut(BaseModel):
    player_id: int
    name: str
    started: bool
    minutes: int
    goals: int
    assists: int
    shots: int
    shots_on_target: int
    passes: int
    passes_completed: int
    tackles: int
    interceptions: int
    saves: int
    yellow: int
    red: int
    rating: float


class MatchOut(BaseModel):
    fixture: FixtureOut
    events: list[MatchEventOut]
    home_lines: list[PlayerLineOut]
    away_lines: list[PlayerLineOut]
    stats: dict[str, dict[str, float]] | None
    # A fast result (world/fast_sim.py): its league isn't fully simulated, so the match has only
    # its score, scorers, substitutions and line-ups.
    fast_result: bool = False


class SlotOut(BaseModel):
    id: str
    position: str
    x: float
    y: float
    default_role: str


class FormationOut(BaseModel):
    key: str
    name: str
    slots: list[SlotOut]


class RoleOut(BaseModel):
    key: str
    name: str
    group: str
    description: str


class InstructionOut(BaseModel):
    key: str
    label: str
    options: list[str]
    default: str


class RatingAdjustmentOut(BaseModel):
    """One reason a player rates differently in his slot from his overall: his role there
    (``role``), his familiarity with the position (``position``) or his condition
    (``condition``). ``delta`` is in rating points (negative: he is worse for it)."""

    kind: str
    label: str
    delta: int


class SheetEntryOut(BaseModel):
    """A starter, a substitute or a reserve. For a starter ``rating`` is his rating in the slot:
    his role overall there, times his familiarity with the position, times his condition; the
    ``adjustments`` take ``overall`` (his best, as the squad shows it) to it."""

    slot: str | None  # the pitch slot; None for a substitute or a reserve
    position: str  # the slot's position, or his own for a substitute or a reserve
    role: str
    player_id: int
    name: str
    number: int  # 0 for a reserve (no shirt number is given until he is picked)
    rating: int
    condition: int
    overall: int = 0
    best_position: str = ""
    positions: list[str] = []  # where he is at home (familiarity 15 or more)
    familiarity: int = 20  # with the slot's position, 0-20
    position_fit: str = "natural"  # natural | adjusted (amber) | out (red)
    role_name: str = ""
    adjustments: list[RatingAdjustmentOut] = []
    available: bool = True


class LineupSwapOut(BaseModel):
    """Who could come in for a starter: his rating in the starter's slot, and his condition."""

    player_id: int
    name: str
    rating: int
    condition: int


class LineupCheckOut(BaseModel):
    """Something about the eleven worth a look before kick-off. ``kind``: ``out`` (a player the
    user picked can't play; ``swap`` is whoever has his place), ``tired`` or ``position`` (a
    starter who is tired or out of position; ``swap`` is who could come in, if anybody)."""

    kind: str
    slot: str
    position: str
    player_id: int
    name: str
    rating: int | None  # his rating in the slot (None: he can't play)
    condition: int
    swap: LineupSwapOut | None


class StyleNeedOut(BaseModel):
    name: str  # e.g. "pace up front"
    points: float  # better (or worse) at it than usual for a side this good


class StyleOut(BaseModel):
    """A way of playing: the instructions it is, and how well it suits the starting eleven."""

    key: str
    name: str
    about: str
    risk: str
    instructions: dict[str, str]
    verdict: str  # good, fair or poor
    needs: list[StyleNeedOut]
    known: float = 0.0  # 0-1: how well the side knows it, from the manager's coaches


class TacticsOut(BaseModel):
    formation: str
    roles: dict[str, str]
    lineup: dict[str, int] | None
    instructions: dict[str, str]
    starters: list[SheetEntryOut]
    bench: list[SheetEntryOut]
    reserves: list[SheetEntryOut] = []
    bench_chosen: bool = False  # the user has picked the bench (else it is picked automatically)
    bench_size: int = 9
    formations: list[FormationOut]
    roles_by_group: dict[str, list[RoleOut]]
    instruction_options: list[InstructionOut]
    styles: list[StyleOut] = []
    style: str | None = None  # the one these instructions are, if they're one


class TacticsIn(BaseModel):
    formation: str
    roles: dict[str, str]
    lineup: dict[str, int] | None
    instructions: dict[str, str]


class MonthlyOut(BaseModel):
    """A month of the club's recurring money at today's rates: income positive, costs negative,
    and the profit their sum."""

    tv_eur: int  # its share of its league's TV money
    commercial_eur: int  # commercial and matchday
    wages_eur: int
    running_eur: int  # running costs
    profit_eur: int


class ChangeOut(BaseModel):
    """A part of the month that changed from one settlement to the next: what a month of it was
    before and after (signed: a cost is negative). ``date`` is the settlement it first showed
    in."""

    date: str
    label: str
    before_eur: int
    after_eur: int


class TransactionOut(BaseModel):
    """One-off money: the opening balance, a transfer, prize money, a parachute payment, the
    owner's investment."""

    date: str
    kind: str
    label: str
    amount_eur: int
    player: ClubRef | None = None  # a transfer's player (id and name), for a link


class BoardOut(BaseModel):
    """The board's view (display only): where it expects the club to finish, where it is, and
    how confident it is (0-100)."""

    target: int | None
    position: int | None
    played: int
    league_size: int | None
    confidence: int | None
    mood: str


class FinancesOut(BaseModel):
    """The user's club's money (W3-4). Amounts in euros; the page converts for display."""

    club: ClubRef
    season: str
    league: str | None
    balance_eur: int
    budget_eur: int  # for transfer fees and new wages this season
    wage_bill_weekly_eur: int
    wage_capacity_weekly_eur: int  # the weekly wage bill the club's income supports
    # the weekly wages the budget could still pay for the rest of the season (wages scale
    # with the budget: a signing's cost is his fee and his wage for the weeks left)
    wage_room_weekly_eur: int
    monthly: MonthlyOut
    season_profit_so_far_eur: int  # the months settled this season
    changes: list[ChangeOut]  # notable changes in the month's parts, the latest first
    transactions: list[TransactionOut]  # one-off money, the latest first
    board_enabled: bool
    board: BoardOut | None  # None when the board is off


class CurrencyIn(BaseModel):
    currency: str


class BoardIn(BaseModel):
    """Turn the user's board on or off."""

    enabled: bool
