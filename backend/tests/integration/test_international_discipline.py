"""Discipline in competitive internationals (world/international/discipline.py). A watch-only
career (every league on fast results) takes Wales's job; made-up qualifiers, finals matches and
friendlies are recorded through results.record_result with bookings: two yellows ban a player
from the next qualifier, a red by its reason; the ban keeps him out of Wales's competitive
matches, not its friendlies, and is served by them; yellows start again at the finals, where the
quarter-finals wipe them; a ban carries from the qualifiers into the finals; club bans neither
count nor keep him out, and international ones leave his club's alone; another nation's match
books its players the same. The squad picker's API shows the bans. Needs the built world."""

import shutil
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir
from footsim.match.report import (
    RED_DOGSO,
    RED_SECOND_YELLOW,
    RED_STRAIGHT,
    MatchEvent,
    MatchReport,
    PlayerLine,
)
from footsim.persistence.database import open_database
from footsim.persistence.migrations import migrate
from footsim.world import fast_sim
from footsim.world.career import initialize_career
from footsim.world.context import World, get_world
from footsim.world.international import discipline, manager
from footsim.world.international.windows import FRIENDLY, competition_id
from footsim.world.meta import read_meta
from footsim.world.results import record_result
from footsim.world.squads import load_squad

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")
CODE = "WAL"
QUALIFIER = "WCQ:UEFA-G"  # a 2030 qualifiers stage
COMPETITIONS = {"WCQ:": ("WCQ", "World Cup 2030 qualifiers"), "WCF:": ("WC", "FIFA World Cup 2030"),
                FRIENDLY: (FRIENDLY, "International friendlies")}


@pytest.fixture
def career(tmp_path: Path) -> Iterator[tuple[Engine, World, int, int]]:
    """Wales (the user's) and another nation (an AI's)."""
    world = get_world()
    path = tmp_path / "career.sqlite"
    shutil.copy(BASE_WORLD, path)
    engine = open_database(path)
    migrate(engine)
    with engine.begin() as conn:
        initialize_career(conn, world, None, None, seed=41,
                          fast_leagues=list(fast_sim.selectable(world)))
        meta = read_meta(conn)
        wales = manager.take_job(conn, world, meta, CODE, meta.current_date)
        other = int(conn.execute(text(
            "SELECT club_id FROM national_team WHERE code = 'SCO'")).scalar_one())
        # Scotland's squad, so its players have lines to book.
        from footsim.world.international.teams import pick_squads

        pick_squads(conn, world, meta, meta.current_date, {"SCO"})
    yield engine, world, wales, other
    engine.dispose()


def _fixture(conn: Connection, home: int, away: int, stage: str, day: date) -> int:
    key, name = next(v for k, v in COMPETITIONS.items() if stage.startswith(k))
    comp = competition_id(conn, key, name, key)
    meta = read_meta(conn)
    return int(conn.execute(text(
        "INSERT INTO fixture (season_id, competition_id, stage, round, date, home_club_id, "
        "away_club_id, neutral, status) VALUES (:s, :c, :st, 1, :d, :h, :a, 0, 'scheduled')"),
        {"s": meta.season_id, "c": comp, "st": stage, "d": day.isoformat(), "h": home,
         "a": away}).lastrowid)


def _squad(conn: Connection, club: int) -> list[int]:
    return [int(r[0]) for r in conn.execute(text(
        "SELECT player_id FROM national_squad WHERE club_id = :c ORDER BY player_id"),
        {"c": club})]


def _play(conn: Connection, fixture_id: int, home: int, away: int, day: date,
          yellows: tuple[int, ...] = (), reds: dict[int, str] | None = None) -> None:
    """Record a 0-0 with these bookings; every player's club is his national team's."""
    reds = reds or {}
    report = MatchReport(home, away)
    squads = {pid: home for pid in _squad(conn, home)} | {pid: away for pid in _squad(conn, away)}
    for pid in [*yellows, *reds]:
        report.players[pid] = PlayerLine(pid, squads[pid], True, minutes=90,
                                         yellow=int(pid in yellows), red=int(pid in reds))
    report.events = [MatchEvent(80, "red", squads[pid], pid, detail=why)
                     for pid, why in reds.items()]
    record_result(conn, fixture_id, report, day, "test")


def _available(conn: Connection, club: int, day: date) -> dict[int, bool]:
    return {p.player_id: p.available for p in load_squad(conn, club, day)}


def test_yellows_and_reds_ban_from_competitive_matches(
        career: tuple[Engine, World, int, int]) -> None:
    engine, _, wales, other = career
    with engine.begin() as conn:
        day = read_meta(conn).current_date + timedelta(days=30)
        a, b, c, d = _squad(conn, wales)[:4]
        suspended_before = dict(conn.execute(text(
            "SELECT player_id, suspended_matches FROM player_state WHERE player_id IN "
            f"({a}, {b}, {c}, {d})")).all())
        _play(conn, _fixture(conn, wales, other, QUALIFIER, day), wales, other, day,
              yellows=(a,), reds={b: RED_STRAIGHT, c: RED_SECOND_YELLOW, d: RED_DOGSO})
        assert discipline.standings(conn, wales)[a] == discipline.Standing(1, 0)
        day += timedelta(days=3)
        _play(conn, _fixture(conn, other, wales, QUALIFIER, day), other, wales, day,
              yellows=(a,))
        # b, c and d served a match there; a's second yellow is a ban.
        book = discipline.standings(conn, wales)
        assert book[a] == discipline.Standing(2, 1)
        assert book[b] == discipline.Standing(0, 2)
        assert c not in book and d not in book
        # Their clubs' bans are untouched.
        assert dict(conn.execute(text(
            "SELECT player_id, suspended_matches FROM player_state WHERE player_id IN "
            f"({a}, {b}, {c}, {d})")).all()) == suspended_before

        # Out of the next qualifier, not of a friendly before it.
        friendly_day, next_day = day + timedelta(days=20), day + timedelta(days=23)
        friendly = _fixture(conn, wales, other, FRIENDLY, friendly_day)
        _fixture(conn, wales, other, QUALIFIER, next_day)
        seen = _available(conn, wales, friendly_day)
        assert seen[a] and seen[b]
        _play(conn, friendly, wales, other, friendly_day, yellows=(c,))  # books no one
        assert c not in discipline.standings(conn, wales)
        seen = _available(conn, wales, next_day)
        assert not seen[a] and not seen[b] and seen[c]


def test_club_bans_dont_keep_a_player_out_of_his_country(
        career: tuple[Engine, World, int, int]) -> None:
    engine, _, wales, other = career
    with engine.begin() as conn:
        day = read_meta(conn).current_date + timedelta(days=30)
        player = _squad(conn, wales)[0]
        conn.execute(text("UPDATE player_state SET suspended_matches = 3 WHERE player_id = :p"),
                     {"p": player})
        _fixture(conn, wales, other, QUALIFIER, day)
        assert _available(conn, wales, day)[player]


def test_yellows_start_again_at_the_finals_and_bans_carry(
        career: tuple[Engine, World, int, int]) -> None:
    engine, _, wales, other = career
    with engine.begin() as conn:
        day = read_meta(conn).current_date + timedelta(days=30)
        a, b = _squad(conn, wales)[:2]
        _play(conn, _fixture(conn, wales, other, QUALIFIER, day), wales, other, day,
              yellows=(a,), reds={b: RED_SECOND_YELLOW})
        day += timedelta(days=60)
        finals = _fixture(conn, wales, other, "WCF:G", day)
        assert not _available(conn, wales, day)[b]  # the qualifiers' ban carries
        _play(conn, finals, wales, other, day, yellows=(a,))
        assert discipline.standings(conn, wales)[a] == discipline.Standing(1, 0)
        assert b not in discipline.standings(conn, wales)  # served at the finals
        # The quarter-finals wipe the yellows (a second one there still bans).
        day += timedelta(days=10)
        _play(conn, _fixture(conn, wales, other, "WCF:QF", day), wales, other, day,
              yellows=(a, b))
        book = discipline.standings(conn, wales)
        assert book[a] == discipline.Standing(0, 1) and b not in book


def test_other_nations_are_booked_too(career: tuple[Engine, World, int, int]) -> None:
    engine, _, wales, other = career
    with engine.begin() as conn:
        day = read_meta(conn).current_date + timedelta(days=30)
        scot = _squad(conn, other)[0]
        _play(conn, _fixture(conn, other, wales, QUALIFIER, day), other, wales, day,
              reds={scot: RED_STRAIGHT})
        assert discipline.standings(conn, other)[scot] == discipline.Standing(0, 3)
        assert scot not in discipline.standings(conn, wales)
        _fixture(conn, other, wales, QUALIFIER, day + timedelta(days=3))
        assert not _available(conn, other, day + timedelta(days=3))[scot]


def test_the_squad_picker_shows_the_bans(tmp_path: Path) -> None:
    session = CareerSession(tmp_path / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    fast = [lg["key"] for lg in client.get("/api/world/simulation").json()]
    client.post("/api/saves/1/new", json={"nation_code": CODE, "manager_name": "Tester",
                                          "fast_leagues": fast})
    with session.write() as conn:
        wales = read_meta(conn).user_nation_id
        assert wales is not None
        other = int(conn.execute(text(
            "SELECT club_id FROM national_team WHERE code = 'SCO'")).scalar_one())
        day = read_meta(conn).current_date + timedelta(days=5)
        a, b = _squad(conn, wales)[:2]
        _play(conn, _fixture(conn, wales, other, QUALIFIER, day), wales, other, day,
              yellows=(a,), reds={b: RED_STRAIGHT})
        _fixture(conn, wales, other, QUALIFIER, day + timedelta(days=3))
    mine = client.get("/api/international/my-team").json()
    players = {p["id"]: p for p in mine["players"]}
    assert players[a]["yellows"] == 1 and players[a]["banned"] == 0
    assert players[b]["banned"] == 3
    assert mine["yellows_for_ban"] == 2
    with session.read() as conn:
        assert mine["next_competitive"] == discipline.next_is_competitive(
            conn, wales, read_meta(conn).current_date)
