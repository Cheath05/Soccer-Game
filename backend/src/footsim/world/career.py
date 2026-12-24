"""Career flow: starting a career, advancing the calendar, playing fixtures."""

import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from sqlalchemy import Connection, Row, func, literal, or_, select, text

from footsim.core.rng import derive_rng
from footsim.match.engine.engine import MatchEngine
from footsim.match.report import MatchReport
from footsim.match.teams import BENCH_SIZE, sub_order
from footsim.persistence.schema import (
    fixture,
    game_meta,
    metadata,
    player,
    player_state,
    tactic,
)
from footsim.world.college.common import college_club_id, is_college_club
from footsim.world.college.program import crowd, crowd_scale
from footsim.world.college.season import stop_days
from footsim.world.context import World
from footsim.world.fast_sim import play_fast, set_fast_leagues, split_day
from footsim.world.finance import initialize_finances, set_budgets
from footsim.world.international import ensure_international
from footsim.world.international.common import TYPE as INTERNATIONAL
from footsim.world.international.manager import take_job
from footsim.world.managing.jobs import offer_arrived
from footsim.world.market import bid_arrived
from footsim.world.meta import CareerMeta, read_meta, write_meta
from footsim.world.mls import charge_dp_fees, start_mls
from footsim.world.offers import auto_answer, stops_for_offers
from footsim.world.overall_history import overalls_unchanged, record_season_start
from footsim.world.results import daily_recovery, record_result
from footsim.world.season import (
    after_day,
    create_season_fixtures,
    decider_for,
    refresh_ai_tactics,
    rollover,
    season_calendar,
    season_complete,
)
from footsim.world.squads import load_squad, team_sheet
from footsim.world.transfers import initialize_value_premiums

MAX_ADVANCE_DAYS = 400

# The stages of setting up a new career, in order, as the start page shows them: together they
# take about seven seconds on this Mac (most of it the AI clubs' tactics, the fixtures and the
# national teams), so the player sees which one it's on (``initialize_career``'s ``progress``).
CAREER_STEPS = ("Picking every club's tactics", "Drawing up the fixtures",
                "Calling up the national teams", "Opening the season",
                "Working out the finances", "Valuing the players")


@dataclass
class AdvanceResult:
    date: date
    stop: str  # match | season_end | offer (an AI club bid for a user's player) | limit |
    # job_offer (a club wants the user as its manager: world/managing/jobs.py) |
    # stop_day (a college coach's set day: world/college/season.py stop_days)
    fixture_id: int | None = None
    messages: list[str] = field(default_factory=list)


def initialize_career(conn: Connection, world: World, club_id: int | None,
                      manager_name: str | None, seed: int | None = None,
                      board_enabled: bool = True, fast_leagues: list[str] | None = None,
                      college_program: str | None = None, college_mode: str = "classic",
                      nation_code: str | None = None,
                      progress: Callable[[int], None] | None = None) -> None:
    """Turn a freshly cloned base world into a career for ``club_id`` (None: watch only), or
    for the NCAA program named ``college_program`` (W9c: a college coach's career; its club is
    made with the college world, so it has no id in the base world). ``nation_code``: the
    national team he manages (with ``club_id`` None, his only team), made with the national
    teams, so also without an id in the base world.

    Each career gets its own random seed (unless one is given), so two careers from the
    same world play out differently; within a career everything stays reproducible. The user
    may play without a board (``board_enabled`` False): no expectations, and their budget is
    all their cash. ``progress`` is told the index in ``CAREER_STEPS`` of each stage as it
    starts."""
    step = progress or (lambda _: None)
    metadata.create_all(conn)  # worlds built before a schema addition get the new tables
    base = {k: json.loads(v) for k, v in conn.execute(select(game_meta.c.key, game_meta.c.value))}
    calendar_key = base["calendar"]
    start = world.defs.calendars[calendar_key].season_start
    career_seed = seed if seed is not None else secrets.randbits(31)
    meta = CareerMeta(world_seed=career_seed, current_date=start, season_id=1,
                      base_calendar=calendar_key, user_club_id=club_id,
                      manager_name=manager_name, board_enabled=board_enabled)
    if fast_leagues:
        set_fast_leagues(world, meta, fast_leagues)
    if college_program is not None:
        meta.college_mode = college_mode  # classic, or the program builder (W9d)
    write_meta(conn, meta)
    conn.execute(player_state.insert().from_select(
        ["player_id", "condition", "form", "suspended_matches", "season_yellows"],
        select(player.c.person_id, literal(100.0), literal(6.5), literal(0), literal(0)),
    ))
    step(0)
    refresh_ai_tactics(conn, world, meta, start)
    step(1)
    create_season_fixtures(conn, world, meta, 1)
    if college_program is not None:
        meta.user_club_id = college_club_id(conn, college_program)
        meta.board_enabled = False  # a college program has no ledger, so no board
        write_meta(conn, meta)
        # D-II and D-III (W9e) come with a college coach's career, now its school is known.
        from footsim.world.college.lower import create_lower_fixtures

        create_lower_fixtures(conn, world, meta, 1, start)
    step(2)
    ensure_international(conn, world, meta, start)  # national teams (W8), before the finances
    if nation_code is not None:
        if meta.user_club_id is None:
            meta.board_enabled = False  # no club, so no board
        take_job(conn, world, meta, nation_code, start)
    # MLS's clubs start under its roster rules, their wages set to fit them, before their
    # finances are worked out from those wages (world/mls.py).
    step(3)
    start_mls(conn, world, meta, start)
    # From here on nobody's attributes, positions or retirement change, so the season's first
    # overalls, the boards' squad strengths and the market values share one working-out.
    with overalls_unchanged(conn):
        record_season_start(conn, world, 1, start)
        step(4)
        initialize_finances(conn, world, meta, start)
        charged = charge_dp_fees(conn, world, meta, start)  # a third DP's fee, from the cash...
        if charged:  # ...that the season's budget is planned on
            set_budgets(conn, world, meta, set(charged))
        step(5)
        initialize_value_premiums(conn, world, start)  # after the leagues have their clubs


def _user_fixture(conn: Connection, meta: CareerMeta, day: date) -> Row[Any] | None:
    """The user's match on ``day``: his club's or his national team's (one at a time)."""
    teams = meta.user_teams
    if not teams:
        return None
    return conn.execute(select(fixture).where(
        fixture.c.date == day.isoformat(), fixture.c.status == "scheduled",
        or_(fixture.c.home_club_id.in_(teams), fixture.c.away_club_id.in_(teams)),
    ).order_by(fixture.c.id)).first()


def next_user_fixture(conn: Connection, meta: CareerMeta) -> Row[Any] | None:
    teams = meta.user_teams
    if not teams:
        return None
    return conn.execute(select(fixture).where(
        fixture.c.status == "scheduled",
        or_(fixture.c.home_club_id.in_(teams), fixture.c.away_club_id.in_(teams)),
    ).order_by(fixture.c.date, fixture.c.id)).first()


def play_fixture(conn: Connection, world: World, meta: CareerMeta, fx: Row[Any], day: date,
                 sim: str = "quick") -> MatchReport:
    home = team_sheet(conn, world, fx.home_club_id, day)
    away = team_sheet(conn, world, fx.away_club_id, day)
    rng = derive_rng(meta.seed, "match", fx.id)
    report = world.quick.play(home, away, rng, neutral=bool(fx.neutral),
                              decider=decider_for(conn, world, fx),
                              crowd=crowd_scale(world, crowd(conn, world, fx)))
    record_result(conn, fx.id, report, day, sim, discipline=not is_international(conn, fx))
    return report


def is_international(conn: Connection, fx: Row[Any]) -> bool:
    """A national-team fixture: its cards don't count towards club bans."""
    return conn.execute(text("SELECT 1 FROM competition WHERE id = :c AND type = :t"),
                        {"c": fx.competition_id, "t": INTERNATIONAL}).first() is not None


def agent_match(conn: Connection, world: World, meta: CareerMeta, fx: Row[Any], day: date,
                record: bool) -> MatchEngine:
    """The watchable agent-based engine, set up for fixture ``fx``."""
    home = team_sheet(conn, world, fx.home_club_id, day)
    away = team_sheet(conn, world, fx.away_club_id, day)
    rng = derive_rng(meta.seed, "live-match", fx.id)
    # Computer-controlled sides adjust their tactics during the match; the user's side is
    # the user's to manage (he can hand it to the assistant while watching).
    ai_manager = (fx.home_club_id not in meta.user_teams, fx.away_club_id not in meta.user_teams)
    return MatchEngine(world.defs, home, away, rng, neutral=bool(fx.neutral),
                       decider=decider_for(conn, world, fx), record=record,
                       ai_manager=ai_manager,
                       crowd=crowd_scale(world, crowd(conn, world, fx)))


def play_user_instant(conn: Connection, world: World, meta: CareerMeta, fx: Row[Any],
                      day: date) -> MatchReport:
    """The user's match without watching: the same agent engine, run headless."""
    engine = agent_match(conn, world, meta, fx, day, record=False)
    engine.run()
    report = engine.report()
    record_result(conn, fx.id, report, day, "instant",
                  discipline=not is_international(conn, fx))
    return report


def _play_day(conn: Connection, world: World, meta: CareerMeta, day: date) -> None:
    games = [fx for fx in conn.execute(select(fixture).where(
        fixture.c.date == day.isoformat(), fixture.c.status == "scheduled",
    ).order_by(fixture.c.id)).all()
        if fx.home_club_id not in meta.user_teams and fx.away_club_id not in meta.user_teams]
    # The leagues the user switched off full simulation get fast results (world/fast_sim.py),
    # after the fully simulated matches; with none switched off, every match is played here.
    real, fast = split_day(conn, world, meta, games)
    for fx in real:
        play_fixture(conn, world, meta, fx, day)
    play_fast(conn, world, meta, fast, day)


def advance(conn: Connection, world: World, max_days: int = MAX_ADVANCE_DAYS) -> AdvanceResult:
    """Simulate day by day until the user's next match day or the end of the season."""
    meta = read_meta(conn)
    day = meta.current_date
    messages: list[str] = []
    # A college coach stops on the season's set days too (world/college/season.py stop_days).
    stops = (stop_days(conn, world, meta) if meta.user_club_id is not None
             and is_college_club(conn, meta.user_club_id) else set())
    for _ in range(max_days):
        _play_day(conn, world, meta, day)
        user_fx = _user_fixture(conn, meta, day)
        if user_fx is not None:
            meta.current_date = day
            write_meta(conn, meta)
            return AdvanceResult(day, "match", user_fx.id, messages)
        messages += after_day(conn, world, meta, day)
        calendar = season_calendar(world, meta, meta.season_id)
        if day >= calendar.season_end and season_complete(conn, meta.season_id):
            messages += rollover(conn, world, meta)
            day += timedelta(days=1)
            daily_recovery(conn, day)
            meta.current_date = day
            write_meta(conn, meta)
            return AdvanceResult(day, "season_end", None, messages)
        # Bids for the user's players: answered by their rules, or a stop (world/offers.py).
        messages += auto_answer(conn, world, meta, day)
        day += timedelta(days=1)
        daily_recovery(conn, day)
        meta.current_date = day
        write_meta(conn, meta)
        if stops_for_offers(meta) and bid_arrived(conn, meta, day - timedelta(days=1)):
            return AdvanceResult(day, "offer", None, messages)
        if offer_arrived(conn, day - timedelta(days=1)):
            return AdvanceResult(day, "job_offer", None, messages)
        if day - timedelta(days=1) in stops:
            return AdvanceResult(day, "stop_day", None, messages)
    return AdvanceResult(day, "limit", None, messages)


@dataclass
class SimStep:
    """One step of simulating towards a date (``sim_step``)."""

    date: date
    stop: str | None  # why it ends here: "date", "season_end", "offer" or "job_offer"; None: go on
    fixture_id: int | None = None  # the user's match played in this step
    messages: list[str] = field(default_factory=list)


def sim_step(conn: Connection, world: World, until: date) -> SimStep:
    """Move the career towards ``until`` (sim to date): play the user's match today as Instant
    would, if there is one, or else advance to his next match day or to ``until``, whichever
    comes first. Days before ``until`` are played; ``until`` itself is left to the user, so a
    match on that day can still be watched. The season's end also stops it."""
    meta = read_meta(conn)
    day = meta.current_date
    if day >= until:
        return SimStep(day, "date")
    user_fx = _user_fixture(conn, meta, day)
    if user_fx is not None:
        play_user_instant(conn, world, meta, user_fx, day)
        return SimStep(day, None, user_fx.id)
    result = advance(conn, world, max_days=(until - day).days)
    stop = {"match": None, "season_end": "season_end", "offer": "offer",
            "job_offer": "job_offer", "stop_day": None}.get(result.stop, "date")
    return SimStep(result.date, stop, messages=result.messages)


def set_user_tactic(conn: Connection, world: World, formation: str, roles: dict[str, str],
                    lineup: dict[str, int] | None, instructions: dict[str, str],
                    club_id: int | None = None) -> None:
    """The tactic of the user's club, or of ``club_id`` (his national team, I5)."""
    meta = read_meta(conn)
    if formation not in world.defs.formations:
        raise ValueError(f"unknown formation {formation}")
    for slot, role in roles.items():
        if role not in world.defs.roles:
            raise ValueError(f"unknown role {role} for slot {slot}")
    if lineup:
        slots = {slot.id for slot in world.defs.formations[formation].slots}
        for key in lineup:
            if key not in slots and sub_order(key) is None:
                raise ValueError(f"unknown line-up place {key}")
            if sub_order(key) is not None and not 1 <= (sub_order(key) or 0) <= BENCH_SIZE:
                raise ValueError(f"the bench has {BENCH_SIZE} places, not {key}")
        if len(set(lineup.values())) != len(lineup):
            raise ValueError("a player can only be in one place")
    conn.execute(text("""
        INSERT INTO tactic (club_id, formation, roles, lineup, instructions)
        VALUES (:club, :formation, :roles, :lineup, :instructions)
        ON CONFLICT(club_id) DO UPDATE SET formation = excluded.formation,
            roles = excluded.roles, lineup = excluded.lineup, instructions = excluded.instructions
    """), {"club": club_id or meta.user_club_id, "formation": formation,
           "roles": json.dumps(roles),
           "lineup": json.dumps(lineup) if lineup else None,
           "instructions": json.dumps(instructions)})


def pick_best_xi(conn: Connection, world: World, club_id: int | None = None) -> None:
    """"Pick best XI and bench": the line-up goes back to the automatic pick, and every slot's
    role becomes the one its best player rates highest in (the formation and instructions
    stay). For the user's club, or ``club_id`` (his national team, W8 I5)."""
    meta = read_meta(conn)
    team = club_id or meta.user_club_id
    if team is None:
        raise ValueError("no club to manage")
    row = conn.execute(select(tactic).where(tactic.c.club_id == team)).first()
    formation = row.formation if row is not None else "4-3-3"
    instructions = json.loads(row.instructions) if row is not None else {}
    squad = load_squad(conn, team, meta.current_date)
    roles = world.picker.best_roles(squad, world.defs.formations[formation])
    set_user_tactic(conn, world, formation, roles, None, instructions, club_id=club_id)


def scheduled_count(conn: Connection, season_id: int) -> int:
    return int(conn.execute(select(func.count()).select_from(fixture).where(
        fixture.c.season_id == season_id, fixture.c.status == "scheduled")).scalar_one())
