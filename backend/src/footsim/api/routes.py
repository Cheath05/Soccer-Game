"""REST endpoints. Thin: validation and orchestration only; logic lives in world/ and match/."""

from datetime import date
from functools import cache
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import Connection, select

from footsim import __version__
from footsim.api import calendar as calendar_view
from footsim.api import finances, queries, season_review, sim, workers
from footsim.api.auth import registry, session_for
from footsim.api.news import news_sections
from footsim.api.schemas import (
    AdvanceOut,
    BoardIn,
    CareerOut,
    ClubHistoryOut,
    ClubOverviewOut,
    ClubPlayerOut,
    ClubSearchOut,
    CollegeConferenceOption,
    CollegeProgramOption,
    CompetitionOut,
    CupOut,
    CupSummaryOut,
    CurrencyIn,
    FinancesOut,
    FixtureOut,
    LeagueOption,
    LeaguePlayoffOut,
    LineupCheckOut,
    MatchOut,
    NationOption,
    NewCareerIn,
    PlayerDetailOut,
    PlayerSearchOut,
    PlayerSeasonOut,
    SaveSlotOut,
    SeasonOut,
    SquadPlayerOut,
    StartProgressOut,
    TableOut,
    TacticsIn,
    TacticsOut,
)
from footsim.api.session import CareerSession, NoCareer
from footsim.core.build_info import build_info
from footsim.core.paths import DEFAULT_SAVES
from footsim.persistence.schema import fixture
from footsim.world import fast_sim, tactic_presets
from footsim.world.career import advance, pick_best_xi, set_user_tactic
from footsim.world.context import get_world
from footsim.world.finance import set_board_enabled
from footsim.world.meta import read_meta
from footsim.world.money import set_currency

router = APIRouter(prefix="/api")


def get_session(request: Request) -> CareerSession:
    """The signed-in account's career (the owner's when there are no accounts)."""
    return session_for(request)


Session = Annotated[CareerSession, Depends(get_session)]


@router.get("/health")
def health(request: Request) -> dict[str, str | bool | int]:
    """Liveness, where this server keeps its saves, and which build it is. The browser tests
    refuse to run unless it says the saves aren't in the default folder, where the user's own
    careers live: each test starts a career, which overwrites save slot 1. The build (version
    number such as "1.12", commit, its date, branch, and whether tracked files have changed
    since) is what the version tag in the game shows; ``package_version`` is the Python package's
    own. ``in_use`` says whether a match is being played live or a sim-to-date is running: the
    updater waits for neither (an open page doesn't count; it reconnects after a restart).
    With accounts, ``in_use`` is anyone's, and ``accounts`` says they're on (it's open to all,
    so it names no one)."""
    reg = registry(request)
    saves = reg.saves_root.resolve()
    accounts = reg.accounts is not None
    return {"status": "ok", "package_version": __version__,
            # open to anyone: with accounts on, where the saves are isn't theirs to know
            "saves_dir": "" if accounts else str(saves),
            "default_saves": saves == DEFAULT_SAVES.resolve(), "in_use": reg.in_use,
            "accounts": accounts, "players_open": sum(1 for s in reg.sessions() if s.active),
            **build_info()}


@cache
def _leagues(base_world: Path) -> list[LeagueOption]:
    return queries.world_leagues(base_world, get_world())


@router.get("/world/leagues")
def world_leagues(session: Session) -> list[LeagueOption]:
    if not session.base_world.exists():
        raise HTTPException(503, "No base world built yet: run `just build-world`.")
    return _leagues(session.base_world)


@router.get("/world/college-programs")
def college_programs() -> list[CollegeConferenceOption]:
    """The NCAA programs a new career can coach, by conference, strongest first (W9c)."""
    return [CollegeConferenceOption(
        key=key, name=c.name, short_name=c.short_name,
        programs=[CollegeProgramOption(name=t.name, school=t.school, state=t.state, tier=t.tier)
                  for t in sorted(c.teams, key=lambda t: (t.tier, t.school))])
        for key, c in sorted(get_world().defs.college.conferences.items(),
                             key=lambda kv: kv[1].short_name)]


@router.get("/world/national-teams")
def world_national_teams() -> list[NationOption]:
    """The national teams a new career can manage without a club, the strongest (by Elo)
    first."""
    teams = sorted(get_world().defs.international.teams.values(), key=lambda t: (-t.elo, t.code))
    return [NationOption(code=t.code, name=t.name, confederation=t.confederation, rank=k)
            for k, t in enumerate(teams, start=1)]


@router.get("/saves")
def saves(session: Session) -> list[SaveSlotOut]:
    session.settle()  # an autosave being made is one of them
    result = []
    for s in session.saves.list_slots():
        meta = s.meta
        result.append(SaveSlotOut(
            slot=s.slot, has_save=s.has_save, has_autosave=s.has_autosave, saved_at=s.saved_at,
            club=meta.get("club_name"), manager=meta.get("manager_name"),
            game_date=meta.get("game_date"), active=session.slot == s.slot,
        ))
    return result


def _career(session: CareerSession) -> CareerOut:
    if session.slot is None:
        raise NoCareer("no career loaded")
    with session.read() as conn:
        return queries.career(conn, get_world(), session.slot)


def _record_club_name(session: CareerSession) -> None:
    """Keep the club name in game_meta so the load screen can show it."""
    from footsim.persistence.database import write_meta

    career = _career(session)
    write_meta(session.engine, {"club_name": career.club.name})


@router.get("/saves/starting")
def starting(session: Session) -> StartProgressOut | None:
    """How far the career being started has got (None: none is): the start page polls it
    while ``POST /saves/{slot}/new`` runs, which takes several seconds."""
    progress = session.starting
    if progress is None:
        return None
    return StartProgressOut(step=progress.step, done=progress.done, total=progress.total)


@router.post("/saves/{slot}/new")
def new_career(slot: int, body: NewCareerIn, session: Session) -> CareerOut:
    if not session.base_world.exists():
        raise HTTPException(503, "No base world built yet: run `just build-world`.")
    if sum(x is not None for x in (body.club_id, body.college_program, body.nation_code)) != 1:
        raise HTTPException(422, "pick a club, a college program or a country")
    if body.college_program is not None and body.college_program not in \
            get_world().defs.college.program_conference():
        raise HTTPException(404, "no such college program")
    if body.nation_code is not None and body.nation_code not in \
            get_world().defs.international.teams:
        raise HTTPException(404, "no such country")
    session.new_career(slot, body.club_id, body.manager_name.strip() or "Manager",
                       body.budget_eur if body.club_id is not None else None,
                       body.board_enabled and body.club_id is not None,
                       body.currency if body.currency in get_world().defs.finance.currencies
                       else "USD",
                       [k for k in body.fast_leagues if k in fast_sim.selectable(get_world())],
                       college_program=body.college_program,
                       college_mode="builder" if body.college_mode == "builder" else "classic",
                       nation_code=body.nation_code, own_money_eur=body.own_money_eur)
    _record_club_name(session)
    session.save()
    return _career(session)


@router.post("/saves/{slot}/load")
def load_career(slot: int, session: Session, autosave: bool = False) -> CareerOut:
    session.load(slot, autosave=autosave)
    return _career(session)


@router.delete("/saves/{slot}")
def delete_career(slot: int, session: Session) -> list[SaveSlotOut]:
    """Delete a slot's career for good: its save, autosave and backups."""
    if not 1 <= slot <= session.saves.slots:
        raise HTTPException(404, "no such slot")
    if session.slot == slot and session.busy:
        raise HTTPException(409, "this career is playing a match or simulating: wait for it to "
                                 "finish")
    session.delete(slot)
    return saves(session)


@router.post("/saves/save")
def save_career(session: Session) -> list[SaveSlotOut]:
    session.save()
    return saves(session)


@router.get("/career")
def get_career(session: Session) -> CareerOut:
    return _career(session)


def _not_simulating(session: CareerSession) -> None:
    if sim.running(session):
        raise HTTPException(409, "the game is simulating to a date: stop it or let it finish")


@router.post("/career/advance")
def advance_career(session: Session) -> AdvanceOut:
    _not_simulating(session)
    world = get_world()
    result = workers.simulate(session, advance)
    session.autosave()
    final = None
    with session.read() as conn:
        meta = read_meta(conn)
        user = meta.user_club_id
        if result.stop == "season_end" and user is not None:
            final = season_review.season_final(conn, world, user, result.messages)
        team = meta.user_teams[0] if meta.user_teams else None  # without a club, his country
        club = queries._club_names(conn).get(team) if team is not None else None
    return AdvanceOut(date=result.date.isoformat(), stop=result.stop,
                      fixture_id=result.fixture_id, messages=result.messages,
                      season_final=final, sections=news_sections(result.messages, club))


@router.get("/finances")
def club_finances(session: Session) -> FinancesOut:
    """The user's club's money: balance, budget, wages against what the income supports, a
    month's money at today's rates and its recent changes, the one-off transactions and (when
    the board is on) the board's view."""
    with session.read() as conn:
        try:
            return finances.finances(conn, get_world())
        except finances.NoClub as exc:
            raise HTTPException(404, "no club of your own with finances") from exc


@router.put("/career/board")
def put_board(body: BoardIn, session: Session) -> FinancesOut:
    """Turn the user's board on or off. The budget is worked out again at once: all the club's
    cash without a board, the board's plan with one."""
    _not_simulating(session)
    world = get_world()
    with session.write() as conn:
        meta = read_meta(conn)
        if meta.user_club_id is None:
            raise HTTPException(404, "watching only: no club of your own")
        set_board_enabled(conn, world, meta, body.enabled)
    session.autosave()
    with session.read() as conn:
        return finances.finances(conn, world)


@router.put("/career/currency")
def put_currency(body: CurrencyIn, session: Session) -> CareerOut:
    """The currency the career's money is shown and quoted in. Prices quoted from now on are
    round figures in it; news already written keeps its figures."""
    _not_simulating(session)
    world = get_world()
    if body.currency not in world.defs.finance.currencies:
        raise HTTPException(422, f"unknown currency {body.currency}")
    with session.write() as conn:
        set_currency(conn, world, body.currency)
    session.autosave()
    return _career(session)


@router.get("/competitions")
def competitions(session: Session) -> list[CompetitionOut]:
    with session.read() as conn:
        return queries.competitions(conn, get_world())


@router.get("/competitions/{key}/table")
def competition_table(key: str, session: Session, season: int | None = None,
                      phase: str | None = None) -> TableOut:
    """``phase``: a league of phases' table to show (a phase key, or "season" for the whole
    season's); by default the phase under way."""
    with session.read() as conn:
        return queries.table(conn, get_world(), key, season, phase)


@router.get("/competitions/{key}/playoffs")
def competition_playoffs(key: str, session: Session,
                         season: int | None = None) -> list[LeaguePlayoffOut]:
    """A league's play-offs for a season (MLS Cup, a Liguilla, the Championship's)."""
    if key not in get_world().defs.leagues:
        raise HTTPException(404, f"no league {key}")
    with session.read() as conn:
        return queries.league_playoffs(conn, get_world(), key, season)


@router.get("/seasons")
def seasons(session: Session) -> list[SeasonOut]:
    """Every season of the career so far, newest first."""
    with session.read() as conn:
        return queries.seasons(conn)


@router.get("/cups")
def cups(session: Session) -> list[CupSummaryOut]:
    """This season's cups."""
    with session.read() as conn:
        return queries.cups(conn, get_world())


@router.get("/cups/{key}")
def cup(key: str, session: Session, season: int | None = None) -> CupOut:
    """A cup's rounds and ties, this season or ``season``."""
    if key not in get_world().defs.cups:
        raise HTTPException(404, "no such cup")
    with session.read() as conn:
        return queries.cup(conn, get_world(), key, season)


@router.get("/competitions/{key}/fixtures")
def competition_fixtures(key: str, session: Session) -> list[FixtureOut]:
    with session.read() as conn:
        return queries.fixtures(conn, competition_key=key)


@router.get("/clubs/search")
def club_search(session: Session, q: str = "") -> list[ClubSearchOut]:
    """Find a club by a few letters of its name, with its country and league."""
    with session.read() as conn:
        return queries.search_clubs(conn, q[:60])


@router.get("/clubs/{club_id}")
def club_profile(club_id: int, session: Session) -> ClubOverviewOut:
    with session.read() as conn:
        try:
            return queries.club_overview(conn, get_world(), club_id)
        except queries.ClubNotFound as exc:
            raise HTTPException(404, "club not found") from exc


@router.get("/clubs/{club_id}/players")
def club_players(club_id: int, session: Session) -> list[ClubPlayerOut]:
    """Any club's squad, as seen from outside it."""
    with session.read() as conn:
        try:
            return queries.club_players(conn, get_world(), club_id)
        except queries.ClubNotFound as exc:
            raise HTTPException(404, "club not found") from exc


@router.get("/clubs/{club_id}/squad")
def club_squad(club_id: int, session: Session) -> list[SquadPlayerOut]:
    """The user's own squad in full (fitness, wages): other clubs are browsed via /players."""
    with session.read() as conn:
        if club_id != read_meta(conn).user_club_id:
            raise HTTPException(403, "only your own club's squad details are available")
        return queries.squad(conn, get_world(), club_id)


@router.get("/clubs/{club_id}/history")
def club_history(club_id: int, session: Session) -> ClubHistoryOut:
    """A club's league seasons in this career, newest first."""
    with session.read() as conn:
        try:
            return queries.club_history(conn, get_world(), club_id)
        except queries.ClubNotFound as exc:
            raise HTTPException(404, "club not found") from exc


@router.get("/calendar")
def calendar_range(session: Session, start: Annotated[date, Query(alias="from")],
                   to: date) -> calendar_view.CalendarOut:
    """The user's fixtures, window days and breaks from ``from`` to ``to``."""
    if to < start or (to - start).days > calendar_view.MAX_RANGE_DAYS:
        raise HTTPException(422, "a range of at most 400 days, ending after it starts")
    if session.slot is None:
        raise NoCareer("no career loaded")
    with session.read() as conn:
        return calendar_view.calendar(conn, get_world(), start, to)


@router.get("/clubs/{club_id}/fixtures")
def club_fixtures(club_id: int, session: Session, season: int | None = None) -> list[FixtureOut]:
    """A club's fixtures and results in every competition, this season or ``season``."""
    with session.read() as conn:
        return queries.fixtures(conn, club_id=club_id, season_id=season)


@router.get("/players/search")
def player_search(session: Session, q: str = "") -> list[PlayerSearchOut]:
    """Find a player anywhere by a few letters of his name."""
    with session.read() as conn:
        return queries.search_players(conn, get_world(), q[:60])


@router.get("/players/{player_id}")
def player(player_id: int, session: Session) -> PlayerDetailOut:
    with session.read() as conn:
        try:
            return queries.player_detail(conn, get_world(), player_id)
        except KeyError as exc:
            raise HTTPException(404, "player not found") from exc


@router.get("/players/{player_id}/seasons")
def player_seasons(player_id: int, session: Session) -> list[PlayerSeasonOut]:
    """A player's record in each season and competition, the current season first."""
    with session.read() as conn:
        try:
            return queries.player_seasons(conn, get_world(), player_id)
        except KeyError as exc:
            raise HTTPException(404, "player not found") from exc


@router.post("/players/{player_id}/release")
def release_player(player_id: int, session: Session) -> PlayerDetailOut:
    """Release one of the user's players: his contract ends and he becomes a free agent."""
    _not_simulating(session)
    if session.live_matches:
        raise HTTPException(409, "finish the match being played first")
    with session.write() as conn:
        try:
            queries.release_player(conn, get_world(), player_id, read_meta(conn).current_date)
        except KeyError as exc:
            raise HTTPException(400, "not one of your players") from exc
        except queries.SquadTooSmall as exc:
            raise HTTPException(409, f"{exc} There are no transfers yet to replace him.") from exc
    session.autosave()
    with session.read() as conn:
        return queries.player_detail(conn, get_world(), player_id)


@router.get("/fixtures/{fixture_id}")
def match(fixture_id: int, session: Session) -> MatchOut:
    with session.read() as conn:
        return queries.match_detail(conn, fixture_id)


@router.post("/fixtures/{fixture_id}/play")
def play_now(fixture_id: int, session: Session) -> MatchOut:
    """Instant result for the user's match of the day."""
    _not_simulating(session)
    if fixture_id in session.live_matches:
        raise HTTPException(409, "this match is being played live: finish it in the match view")
    with session.lock:  # checked and played as one write
        with session.read() as conn:
            meta = read_meta(conn)
            fx = conn.execute(select(fixture).where(fixture.c.id == fixture_id)).first()
        if fx is None or fx.status != "scheduled":
            raise HTTPException(400, "fixture is not waiting to be played")
        if fx.home_club_id not in meta.user_teams and fx.away_club_id not in meta.user_teams:
            raise HTTPException(400, "not your match")
        if fx.date != meta.current_date.isoformat():
            raise HTTPException(400, "this match isn't today")
        workers.simulate(session, workers.play_today, fixture_id)
    session.autosave()
    with session.read() as conn:
        return queries.match_detail(conn, fixture_id)


class PresetOut(BaseModel):
    id: int
    name: str
    formation: str
    with_lineup: bool
    saved: str


class PresetIn(BaseModel):
    name: str
    with_lineup: bool = False


def _presets(session: CareerSession) -> list[PresetOut]:
    with session.read() as conn:
        return [PresetOut(**vars(p)) for p in tactic_presets.presets(conn, read_meta(conn))]


@router.get("/tactics/presets")
def get_presets(session: Session) -> list[PresetOut]:
    """The user's saved tactics."""
    return _presets(session)


@router.post("/tactics/presets")
def save_preset(body: PresetIn, session: Session) -> list[PresetOut]:
    """Save the tactic now under a name (replacing one saved under that name)."""
    try:
        with session.write() as conn:
            meta = read_meta(conn)
            tactic_presets.save_preset(conn, meta, body.name, body.with_lineup,
                                       meta.current_date)
    except tactic_presets.PresetRefused as exc:
        raise HTTPException(400, str(exc)) from exc
    session.autosave()
    return _presets(session)


@router.post("/tactics/presets/{preset_id}/load")
def load_preset(preset_id: int, session: Session) -> TacticsOut:
    """Make a saved tactic the club's tactic."""
    world = get_world()
    try:
        with session.write() as conn:
            tactic_presets.load_preset(conn, world, read_meta(conn), preset_id)
    except tactic_presets.PresetRefused as exc:
        raise HTTPException(400, str(exc)) from exc
    session.autosave()
    with session.read() as conn:
        return queries.tactics(conn, world)


@router.delete("/tactics/presets/{preset_id}")
def delete_preset(preset_id: int, session: Session) -> list[PresetOut]:
    with session.write() as conn:
        tactic_presets.delete_preset(conn, read_meta(conn), preset_id)
    session.autosave()
    return _presets(session)


def _tactic_team(conn: Connection, team: str) -> int | None:
    """``team`` "nation": the national team the user manages (I5); else his club (None), or
    his national team when he has no club."""
    meta = read_meta(conn)
    if team != "nation" and meta.user_club_id is not None:
        return None
    nation = meta.user_nation_id
    if nation is None:
        raise HTTPException(404, "you don't manage a national team")
    return nation


@router.get("/tactics")
def get_tactics(session: Session, team: str = "club") -> TacticsOut:
    with session.read() as conn:
        return queries.tactics(conn, get_world(), club_id=_tactic_team(conn, team))


@router.get("/tactics/checks")
def tactics_checks(session: Session, team: str = "club") -> list[LineupCheckOut]:
    """What's worth putting right in the eleven before kick-off, and who could come in."""
    with session.read() as conn:
        return queries.lineup_checks(conn, get_world(), club_id=_tactic_team(conn, team))


@router.post("/tactics/best")
def best_tactics(session: Session, team: str = "club") -> TacticsOut:
    """Pick the best XI and bench, each player in the role he rates highest in."""
    world = get_world()
    try:
        with session.write() as conn:
            club_id = _tactic_team(conn, team)
            pick_best_xi(conn, world, club_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    with session.read() as conn:
        return queries.tactics(conn, world, club_id=club_id)


@router.put("/tactics")
def put_tactics(body: TacticsIn, session: Session, team: str = "club") -> TacticsOut:
    world = get_world()
    try:
        with session.write() as conn:
            club_id = _tactic_team(conn, team)
            set_user_tactic(conn, world, body.formation, body.roles, body.lineup,
                            body.instructions, club_id=club_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    with session.read() as conn:
        return queries.tactics(conn, world, club_id=club_id)
