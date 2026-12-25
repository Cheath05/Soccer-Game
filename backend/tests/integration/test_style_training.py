"""Training a player to play a style: points move into what it asks, and out of what it doesn't
(world/style_training.py).

Skipped when the base world hasn't been built (it needs the locally downloaded EA FC 27 file,
which isn't in the repository)."""

from collections.abc import Iterator
from datetime import date

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir
from footsim.defs.positions import PositionGroup
from footsim.domain.attributes import ATTR_INDEX, ATTRIBUTES
from footsim.world import style_training as st
from footsim.world.context import World, get_world
from footsim.world.managing import coaches, jobs
from footsim.world.managing import profile as pf
from footsim.world.meta import CareerMeta, read_meta
from footsim.world.training import TrainingRefused

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


@pytest.fixture(scope="module")
def session(tmp_path_factory: pytest.TempPathFactory) -> CareerSession:
    session = CareerSession(tmp_path_factory.mktemp("styles") / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    league = next(x for x in client.get("/api/world/leagues").json() if x["key"] == "ENG4")
    club = next(c for c in league["clubs"] if "Grimsby" in c["name"])
    assert client.post("/api/saves/1/new", json={
        "club_id": club["id"], "manager_name": "Coach"}).status_code == 200
    return session


@pytest.fixture
def conn(session: CareerSession) -> Iterator[Connection]:
    """A career at Grimsby, put back as it was after each test."""
    engine = session._engine
    assert engine is not None
    with engine.connect() as conn:
        yield conn
        conn.rollback()


def _squad(conn: Connection, world: World, meta: CareerMeta) -> list[st.Man]:
    assert meta.user_club_id is not None
    return sorted(st.men(conn, world, pf.own_players(conn, meta.user_club_id),
                         meta.current_date).values(), key=lambda m: m.age)


def _one(conn: Connection, world: World, pid: int, day: date) -> st.Man:
    return st.men(conn, world, [pid], day)[pid]


def _months(conn: Connection, world: World, meta: CareerMeta, n: int) -> list[str]:
    news = []
    for month in range(n):
        years, month = divmod(meta.current_date.month + month, 12)
        news += st.train_styles(conn, world, meta,
                                date(meta.current_date.year + years, month + 1, 1))
    return news


def test_he_comes_to_suit_it_and_is_no_better_a_player(conn: Connection, world: World) -> None:
    meta, style = read_meta(conn), world.defs.styles["gegenpress"]
    man = next(m for m in _squad(conn, world, meta) if m.group is PositionGroup.CM)
    asked = st.asks(style, man.group)
    before = st.outlook(world, man, style, st.Learner(), 0.0)
    assert before.months is not None and before.goal > before.fit
    st.set_style(conn, world, meta, man.id, "gegenpress", meta.current_date)
    news = _months(conn, world, meta, 3 * before.months)
    after = _one(conn, world, man.id, meta.current_date)
    assert any(f"{man.name} has learned to play Gegenpress" in n for n in news)
    assert st.load(conn)[man.id].style is None  # done
    assert st.suits(after, asked) == pytest.approx(before.goal, abs=0.8)
    assert abs(after.overall - man.overall) < 1.0
    moved = after.attrs - man.attrs
    rules = world.defs.development.style_training
    assert (moved[[ATTR_INDEX[name] for name in asked]] >= 0).all()
    assert moved.max() <= rules.most and -rules.loses_most <= moved.min() < 0
    assert (moved[[ATTR_INDEX[name] for name in rules.natural]] == 0).all()
    assert abs(moved.sum()) <= 0.4 * moved[moved > 0].sum()  # a point elsewhere for each
    # Starting again takes no rating further than its limit.
    st.set_style(conn, world, meta, man.id, "tiki_taka", meta.current_date)
    _months(conn, world, meta, 60)
    assert max(st.load(conn)[man.id].gained.values()) <= rules.most


def test_nobody_is_made_a_sprinter(conn: Connection, world: World) -> None:
    meta, style = read_meta(conn), world.defs.styles["counter"]
    man = min((m for m in _squad(conn, world, meta) if m.group is PositionGroup.ST),
              key=lambda m: st.suits(m, st.asks(style, m.group)))  # the slowest, near enough
    st.set_style(conn, world, meta, man.id, "counter", meta.current_date)
    _months(conn, world, meta, 60)
    after = _one(conn, world, man.id, meta.current_date)
    for name in ("sprint_speed", "acceleration"):
        assert name in st.asks(style, man.group)
        k = ATTR_INDEX[name]
        assert 0 <= after.attrs[k] - man.attrs[k] <= 2


def test_the_young_and_the_taught_learn_faster(world: World) -> None:
    assert st.pace(world, 19, 0) > st.pace(world, 27, 0) > st.pace(world, 33, 0)
    assert st.pace(world, 24, 1.0) > st.pace(world, 24, 0)


def test_only_so_many_learn_at_once_and_coaches_make_room(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    squad = [m for m in _squad(conn, world, meta)
             if m.group in (PositionGroup.CM, PositionGroup.CB)]
    room = st.places(conn, world)
    for man in squad[:room]:
        st.set_style(conn, world, meta, man.id, "tiki_taka", meta.current_date)
    with pytest.raises(TrainingRefused, match="all you have room for"):
        st.set_style(conn, world, meta, squad[room].id, "tiki_taka", meta.current_date)
    st.set_style(conn, world, meta, squad[0].id, "low_block", meta.current_date)  # a change of mind
    profile = pf.load(conn, world, meta)
    assert profile is not None
    profile.savings, profile.reputation = 10_000_000, 60.0
    pf.save(conn, profile)
    coaches.hire(conn, world, meta, coaches.market(conn, world, meta, 60.0)[0].id,
                 meta.current_date)
    assert st.places(conn, world) == room + world.defs.development.style_training.per_coach
    st.set_style(conn, world, meta, squad[room].id, "tiki_taka", meta.current_date)


def test_what_he_gains_as_he_develops_goes_there(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    man = next(m for m in _squad(conn, world, meta) if m.group is PositionGroup.CM)
    later = date(2026, 9, 1)

    def focus(day: date = later) -> st.FloatArray | None:
        return st.focus(conn, world, meta, day, [man.id, 1], [man.group, PositionGroup.GK], None)

    assert focus() is None
    st.set_style(conn, world, meta, man.id, "gegenpress", meta.current_date)
    assert focus(meta.current_date) is None  # not on the day he starts
    found = focus()
    assert found is not None and not found[1].any()
    assert found[0].sum() == pytest.approx(world.defs.development.style_training.focus)
    assert found[0].argmax() == ATTR_INDEX["stamina"]
    # Not to what a man is born with, whatever the style.
    striker = st.asks(world.defs.styles["counter"], PositionGroup.ST)
    assert "sprint_speed" in striker
    st.set_style(conn, world, meta, man.id, "counter", meta.current_date)
    found = st.focus(conn, world, meta, later, [man.id], [PositionGroup.ST], None)
    assert found is not None and found[0].sum() == pytest.approx(0.6)
    assert found[0][ATTR_INDEX["sprint_speed"]] == 0


def test_nobody_is_stuck(conn: Connection, world: World) -> None:
    """Out of points to lose, he's done, and doesn't hold his place for good."""
    meta = read_meta(conn)
    man = next(m for m in _squad(conn, world, meta) if m.group is PositionGroup.CB)
    st.set_style(conn, world, meta, man.id, "low_block", meta.current_date)
    learners = st.load(conn)
    asked = st.asks(world.defs.styles["low_block"], man.group)
    rules = world.defs.development.style_training
    learners[man.id].gained = {name: -rules.loses_most for name in ATTRIBUTES if name not in asked}
    st.save(conn, learners)
    (news,) = _months(conn, world, meta, 1)
    assert "has gone as far as he can in learning Low block" in news
    assert st.load(conn)[man.id].style is None
    with pytest.raises(TrainingRefused, match="as well as training can make him"):
        st.set_style(conn, world, meta, man.id, "low_block", meta.current_date)


def test_the_last_to_start_wait_when_a_coach_goes(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    room = st.places(conn, world)
    squad = [m for m in _squad(conn, world, meta)
             if m.group in (PositionGroup.CM, PositionGroup.CB)]
    learners = {m.id: st.Learner("tiki_taka", f"2026-06-{k + 1:02d}")
                for k, m in enumerate(squad[:room + 1])}
    st.save(conn, learners)
    assert st.working(conn, world, meta, learners) == [m.id for m in squad[:room]]
    news = " ".join(_months(conn, world, meta, 6))
    last = squad[room]
    assert f"{last.name} is waiting to learn Tiki-taka" in news
    assert not st.load(conn)[last.id].gained


def test_it_ends_when_he_goes_or_the_manager_does(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    one, two = [m for m in _squad(conn, world, meta) if m.group is PositionGroup.CB][:2]
    for man in (one, two):
        st.set_style(conn, world, meta, man.id, "low_block", meta.current_date)
    conn.execute(text("UPDATE contract SET is_active = 0 WHERE person_id = :p"), {"p": one.id})
    news = _months(conn, world, meta, 1)
    assert f"{one.name} no longer trains with you" in news[0]
    assert st.load(conn)[one.id].style is None and st.load(conn)[two.id].style is not None
    millwall = int(conn.execute(text("SELECT id FROM club WHERE name = 'Millwall'")).scalar_one())
    jobs.take_club(conn, world, meta, millwall, meta.current_date)
    assert st.load(conn)[two.id].style is None


def test_his_national_squad_goes_on_when_he_changes_clubs(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    picked, club_man = [m for m in _squad(conn, world, meta) if m.group is PositionGroup.CB][:2]
    meta.user_nation_id = int(conn.execute(text(
        "SELECT club_id FROM national_squad LIMIT 1")).scalar_one())
    conn.execute(text("UPDATE national_squad SET player_id = :p WHERE rowid = (SELECT rowid FROM "
                      "national_squad WHERE club_id = :c LIMIT 1)"),
                 {"p": picked.id, "c": meta.user_nation_id})
    for man in (picked, club_man):
        st.set_style(conn, world, meta, man.id, "low_block", meta.current_date)
    meta.user_club_id = int(conn.execute(text(
        "SELECT id FROM club WHERE name = 'Millwall'")).scalar_one())
    st.stop_gone(conn, meta)
    assert st.load(conn)[picked.id].style is not None and st.load(conn)[club_man.id].style is None


def test_the_day_he_starts_isnt_a_months_work(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    man = next(m for m in _squad(conn, world, meta) if m.group is PositionGroup.CM)
    first = date(2026, 9, 1)
    st.set_style(conn, world, meta, man.id, "gegenpress", first)
    assert st.train_styles(conn, world, meta, first) == []
    assert not st.load(conn)[man.id].gained


def test_a_month_is_the_same_every_time(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    man = next(m for m in _squad(conn, world, meta) if m.group is PositionGroup.CM)
    st.set_style(conn, world, meta, man.id, "gegenpress", meta.current_date)
    found = []
    for _ in range(2):
        with conn.begin_nested() as undo:
            _months(conn, world, meta, 6)
            found.append(_one(conn, world, man.id, meta.current_date).attrs)
            undo.rollback()
    assert np.array_equal(*found)


def test_the_page(session: CareerSession, world: World) -> None:
    client = TestClient(create_app(session=session, frontend=None))
    with session.read() as conn:
        squad = _squad(conn, world, read_meta(conn))
    man = next(m for m in squad if m.group is PositionGroup.CM)
    url = f"/api/players/{man.id}/style-training"
    view = client.get(url).json()
    assert view["style"] is None and view["places"] == 3 and view["learning"] == 0
    assert {o["key"] for o in view["options"]} == {"tiki_taka", "gegenpress", "counter",
                                                   "low_block", "direct"}  # wing play: not him
    assert client.put(url, json={"style": "wing_play"}).status_code == 409
    assert client.put(url, json={"style": "nonsense"}).status_code == 409
    assert client.put(url, json={"style": "direct"}).json()["style"] == "direct"
    listed = client.get("/api/style-training").json()
    assert [p["id"] for p in listed["players"]] == [man.id]
    assert client.put(url, json={"style": None}).json()["learning"] == 0
    keeper = next(m for m in squad if m.group is PositionGroup.GK)
    assert client.get(f"/api/players/{keeper.id}/style-training").json()["options"] == []
    other = client.get("/api/clubs/1/players").json()[0]["id"]
    assert client.put(f"/api/players/{other}/style-training",
                      json={"style": "direct"}).status_code == 409
