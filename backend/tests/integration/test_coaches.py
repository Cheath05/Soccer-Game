"""The coaches a manager hires (world/managing/coaches.py): who comes, what they cost, what his side
learns, and what that does on the pitch and in training. Needs the built world."""

import shutil
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir
from footsim.core.rng import derive_rng
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine.engine import MatchEngine
from footsim.persistence.database import open_database
from footsim.persistence.migrations import migrate
from footsim.world import fast_sim
from footsim.world.career import initialize_career
from footsim.world.context import World, get_world
from footsim.world.managing import coaches, jobs
from footsim.world.managing import profile as pf
from footsim.world.managing.jobs import JobRefused
from footsim.world.meta import CareerMeta, read_meta
from footsim.world.squads import team_sheet

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


@pytest.fixture(scope="module")
def engine(tmp_path_factory: pytest.TempPathFactory) -> Engine:
    path = tmp_path_factory.mktemp("coaches") / "career.sqlite"
    shutil.copy(BASE_WORLD, path)
    engine = open_database(path)
    migrate(engine)
    world = get_world()
    with engine.begin() as conn:
        grimsby = int(conn.execute(text("SELECT id FROM club WHERE name = 'Grimsby Town'")
                                   ).scalar_one())
        initialize_career(conn, world, grimsby, "Sam", seed=11,
                          fast_leagues=list(fast_sim.selectable(world)))
    return engine


@pytest.fixture
def conn(engine: Engine) -> Iterator[Connection]:
    """The new career, left as it was."""
    with engine.connect() as conn, conn.begin() as change:
        yield conn
        change.rollback()


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _rich(conn: Connection, world: World, meta: CareerMeta, savings: int = 10_000_000,
          reputation: float | None = None) -> pf.Profile:
    profile = pf.load(conn, world, meta)
    assert profile is not None
    profile.savings = savings
    if reputation is not None:
        profile.reputation = reputation
    pf.save(conn, profile)
    return profile


def _hire(conn: Connection, world: World, meta: CareerMeta, reputation: float) -> coaches.Coach:
    """The best coach who'd come to a manager of ``reputation``, hired."""
    _rich(conn, world, meta, reputation=reputation)
    coach = next(c for c in coaches.market(conn, world, meta, reputation)
                 if world.defs.coaches.tiers[c.tier].reputation <= reputation and c.second)
    coaches.hire(conn, world, meta, coach.id, meta.current_date)
    return coach


def _weeks(conn: Connection, world: World, meta: CareerMeta, weeks: int) -> list[str]:
    news, day = [], meta.current_date
    for _ in range(weeks * 7):
        day += timedelta(days=1)
        news += coaches.coaches_day(conn, world, meta, day)
    return news


def test_every_style_is_on_the_market_and_it_stays_the_same_all_month(
        conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    found = coaches.market(conn, world, meta, 30.0)
    assert {c.style for c in found} == {s.key for s in world.defs.styles.values() if s.needs}
    assert all(c.second != c.style for c in found)
    start = meta.current_date
    meta.current_date = start.replace(day=28)
    assert found == coaches.market(conn, world, meta, 30.0)
    meta.current_date = start + timedelta(days=40)
    assert found != coaches.market(conn, world, meta, 30.0)
    meta.current_date = start
    tiers = [c.tier for c in coaches.market(conn, world, meta, 90.0)]
    assert np.mean(tiers) > np.mean([c.tier for c in found])  # a big name attracts better ones


def test_hiring_costs_a_fee_and_then_monthly_pay(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    coach = _hire(conn, world, meta, 60.0)
    profile = pf.load(conn, world, meta)
    assert profile is not None
    after = 10_000_000 - coaches.signing_fee(world, coach)
    assert profile.savings == after
    first = (meta.current_date.replace(day=1) + timedelta(days=32)).replace(day=1)
    coaches.coaches_day(conn, world, meta, first)
    profile = pf.load(conn, world, meta)
    days = (first - meta.current_date).days  # only for those he worked
    owed = round(coach.pay / 12 * days / (first - timedelta(days=1)).day)
    assert profile is not None and profile.savings == after - owed


def test_a_coach_hired_on_the_first_isnt_paid_that_night(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    meta.current_date = date(2026, 9, 1)
    coach = _hire(conn, world, meta, 60.0)
    _rich(conn, world, meta, savings=0)
    assert not coaches.coaches_day(conn, world, meta, meta.current_date)
    assert [c.id for c in coaches.load(conn).hired] == [coach.id]
    coaches.coaches_day(conn, world, meta, date(2026, 10, 1))  # a month's work, and no money
    assert not coaches.load(conn).hired


def test_who_wont_come(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    _rich(conn, world, meta, savings=0, reputation=30.0)
    found = coaches.market(conn, world, meta, 30.0)
    top = coaches.best_tier(world, 30.0)
    better = next(c for c in found if c.tier > top)
    with pytest.raises(JobRefused, match="reputation"):
        coaches.hire(conn, world, meta, better.id, meta.current_date)
    with pytest.raises(JobRefused, match="afford"):
        coaches.hire(conn, world, meta, next(c for c in found if c.tier <= top).id,
                     meta.current_date)
    _rich(conn, world, meta, reputation=30.0)
    for coach in [c for c in found if c.tier <= top][:world.defs.coaches.staff]:
        coaches.hire(conn, world, meta, coach.id, meta.current_date)
    with pytest.raises(JobRefused, match="let one go"):
        coaches.hire(conn, world, meta, [c for c in found if c.tier <= top][-1].id,
                     meta.current_date)


def test_a_coach_he_cant_pay_leaves(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    coach = _hire(conn, world, meta, 60.0)
    _rich(conn, world, meta, savings=0)
    first = (meta.current_date.replace(day=1) + timedelta(days=32)).replace(day=1)
    news = coaches.coaches_day(conn, world, meta, first)
    assert any(coach.name in line for line in news) and not coaches.load(conn).hired


def test_a_side_learns_his_styles_and_forgets_them(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    coach = _hire(conn, world, meta, 90.0)
    tier = world.defs.coaches.tiers[coach.tier]
    assert coach.second is not None and meta.user_club_id is not None
    _weeks(conn, world, meta, 2)
    early = coaches.load(conn).known
    assert 0 < early[coach.second] < early[coach.style] < tier.known[0]
    _weeks(conn, world, meta, tier.weeks)
    known = coaches.load(conn).known
    assert known == pytest.approx({coach.style: tier.known[0], coach.second: tier.known[1]})
    sheet = team_sheet(conn, world, meta.user_club_id, meta.current_date)
    assert sheet.drills == known
    other = int(conn.execute(text("SELECT id FROM club WHERE id != :c LIMIT 1"),
                             {"c": meta.user_club_id}).scalar_one())
    assert not team_sheet(conn, world, other, meta.current_date).drills
    coaches.let_go(conn, world, meta, coach.id, meta.current_date)
    _weeks(conn, world, meta, 3)
    assert coaches.load(conn).known[coach.style] < known[coach.style]


def test_a_new_club_starts_from_nothing_with_his_coaches(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    coach = _hire(conn, world, meta, 90.0)
    _weeks(conn, world, meta, 4)
    before = coaches.load(conn).known[coach.style]
    old = meta.user_club_id
    assert old is not None
    millwall = int(conn.execute(text("SELECT id FROM club WHERE name = 'Millwall'")).scalar_one())
    jobs.take_club(conn, world, meta, millwall, meta.current_date)
    for club in (old, millwall):  # nobody keeps what he taught, from that moment
        assert not team_sheet(conn, world, club, meta.current_date).drills
    _weeks(conn, world, meta, 1)
    staff = coaches.load(conn)
    assert [c.id for c in staff.hired] == [coach.id] and staff.known[coach.style] < before


def test_a_side_that_knows_its_style_thinks_quicker_while_it_plays_it(
        conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    assert meta.user_club_id is not None
    home, away = (team_sheet(conn, world, c, meta.current_date) for c in (
        meta.user_club_id, meta.user_club_id))
    style, worth = world.defs.styles["tiki_taka"], world.defs.coaches.drilled
    home.instructions.update(style.instructions)
    home.drills = {"tiki_taka": 1.0}
    engine = MatchEngine(world.defs, home, away, derive_rng(1, "drill"), record=False)
    plain = MatchEngine(world.defs, replace(home, drills={}), away, derive_rng(1, "drill"),
                        record=False)

    def more(i: int) -> float:
        assert (engine.attr[i] == plain.attr[i]).all()  # no better at anything
        return engine.judges(i, "decisions") - plain.judges(i, "decisions")

    assert more(5) == pytest.approx(worth) and more(16) == 0
    for side in (engine, plain):
        side.set_instruction(0, "width", "wide")
    assert more(5) == pytest.approx(worth * world.defs.tactics.sure.close[0])
    for side in (engine, plain):
        side.set_instruction(0, "width", style.instructions["width"])
    assert more(5) == pytest.approx(worth)


def test_he_trains_the_men_his_style_leans_on(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    coach = _hire(conn, world, meta, 90.0)
    assert meta.user_club_id is not None
    ids = pf.own_players(conn, meta.user_club_id)
    ids.append(int(conn.execute(text(
        "SELECT person_id FROM contract WHERE is_active = 1 AND club_id != :c LIMIT 1"),
        {"c": meta.user_club_id}).scalar_one()))
    need = world.defs.styles[coach.style].needs[0]
    done = coaches.training(conn, world, meta, ids, [need.who[0]] * len(ids))
    assert done is not None
    assert done.factor[0] == pytest.approx(1 + world.defs.coaches.tiers[coach.tier].growth)
    assert done.focus[0].sum() == pytest.approx(world.defs.coaches.focus)
    assert done.focus[0, ATTR_INDEX[next(iter(need.ratings))]] > 0
    assert done.factor[-1] == 1 and not done.focus[-1].any()  # another club's


def test_the_page_hires_and_lets_go(tmp_path: Path) -> None:
    session = CareerSession(tmp_path / "saves", BASE_WORLD)
    with TestClient(create_app(session)) as client:
        with open_database(BASE_WORLD).connect() as base:
            grimsby = int(base.execute(text("SELECT id FROM club WHERE name = 'Grimsby Town'")
                                       ).scalar_one())
        session.new_career(1, grimsby, "Sam")
        page = client.get("/api/manager/coaches").json()
        assert not page["hired"] and page["places"] == 2 and not page["known"]
        with session.write() as conn:
            _rich(conn, get_world(), read_meta(conn), savings=500_000)
        coach = next(c for c in page["market"] if c["would_come"] and c["second"])
        page = client.post("/api/manager/coaches", json={"coach_id": coach["id"]}).json()
        assert [c["id"] for c in page["hired"]] == [coach["id"]]
        assert page["savings_eur"] == 500_000 - coach["fee_eur"]
        assert {k["style"] for k in page["known"]} == {coach["style"], coach["second"]}
        assert coach["id"] not in [c["id"] for c in page["market"]]
        assert client.post("/api/manager/coaches", json={"coach_id": "x"}).status_code == 409
        styles = client.get("/api/tactics").json()["styles"]
        assert all(s["known"] == 0 for s in styles)  # nothing learned yet
        page = client.delete(f"/api/manager/coaches/{coach['id']}").json()
        assert not page["hired"]


def test_with_only_a_country_they_teach_it_and_train_nobody(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    nation = int(conn.execute(text("SELECT id FROM club WHERE id IN (SELECT club_id FROM tactic) "
                                   "AND id != :c LIMIT 1"), {"c": meta.user_club_id}).scalar_one())
    coach = _hire(conn, world, meta, 60.0)
    meta.user_club_id, meta.user_nation_id = None, nation
    _weeks(conn, world, meta, 2)
    staff = coaches.load(conn)
    assert staff.team == nation and staff.known[coach.style] > 0
    assert coaches.training(conn, world, meta, [1], []) is None
