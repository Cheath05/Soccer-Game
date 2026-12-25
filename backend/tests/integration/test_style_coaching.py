"""The user's coaches choose who learns a style (world/style_coaching.py).

Skipped when the base world hasn't been built (it needs the locally downloaded EA FC 27 file,
which isn't in the repository)."""

import json
from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir
from footsim.world import style_coaching as sc
from footsim.world import style_training as st
from footsim.world.context import World, get_world
from footsim.world.meta import CareerMeta, read_meta
from footsim.world.training import TrainingRefused

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


@pytest.fixture(scope="module")
def session(tmp_path_factory: pytest.TempPathFactory) -> CareerSession:
    session = CareerSession(tmp_path_factory.mktemp("coaching") / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    league = next(x for x in client.get("/api/world/leagues").json() if x["key"] == "ENG4")
    club = next(c for c in league["clubs"] if "Grimsby" in c["name"])
    assert client.post("/api/saves/1/new", json={
        "club_id": club["id"], "manager_name": "Coach"}).status_code == 200
    return session


@pytest.fixture
def conn(session: CareerSession) -> Iterator[Connection]:
    engine = session._engine
    assert engine is not None
    with engine.connect() as conn:
        yield conn
        conn.rollback()


def _learning(conn: Connection) -> dict[int, str]:
    return {pid: m.style for pid, m in st.load(conn).items() if m.style is not None}


def _play(conn: Connection, world: World, meta: CareerMeta, style: str) -> None:
    conn.execute(text("INSERT INTO tactic (club_id, formation, roles, instructions) "
                      "VALUES (:c, '4-4-2', '{}', :i) ON CONFLICT(club_id) DO UPDATE SET "
                      "instructions = :i"),
                 {"c": meta.user_club_id,
                  "i": json.dumps(dict(world.defs.styles[style].instructions))})


def test_they_fill_the_places_with_those_it_does_most_for(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    assert sc.pick(conn, world, meta, meta.current_date) == []  # off
    sc.choose(conn, world, meta, "gegenpress", meta.current_date)
    picked = _learning(conn)
    assert len(picked) == st.places(conn, world) and set(picked.values()) == {"gegenpress"}
    style = world.defs.styles["gegenpress"]
    assert all(m.picked for pid, m in st.load(conn).items() if pid in picked)
    for man in st.men(conn, world, list(picked), meta.current_date).values():
        view = st.outlook(world, man, style, st.Learner(), 0.0)
        assert view.months is not None and view.goal - view.fit >= 1
    again = dict(picked)
    assert sc.pick(conn, world, meta, date(2026, 9, 1)) == []  # full
    assert _learning(conn) == again


def test_they_follow_the_way_his_side_plays(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    _play(conn, world, meta, "balanced")
    sc.choose(conn, world, meta, sc.PLAYED, meta.current_date)
    assert not _learning(conn)  # it asks nothing of anybody
    _play(conn, world, meta, "direct")
    (news,) = sc.pick(conn, world, meta, date(2026, 8, 1))
    assert "Your coaches have started" in news and news.endswith("on Direct.")
    mine = next(iter(_learning(conn)))
    st.set_style(conn, world, meta, mine, None, date(2026, 8, 2))
    st.set_style(conn, world, meta, mine, "low_block" if st.asks(
        world.defs.styles["low_block"], st.men(conn, world, [mine], meta.current_date)[mine].group)
        else "tiki_taka", date(2026, 8, 2))
    his = _learning(conn)[mine]
    _play(conn, world, meta, "gegenpress")
    sc.pick(conn, world, meta, date(2026, 9, 1))
    now = _learning(conn)
    assert now.pop(mine) == his  # the user's own choice stays
    assert now and set(now.values()) == {"gegenpress"}
    _play(conn, world, meta, "balanced")
    sc.pick(conn, world, meta, date(2026, 10, 1))
    assert _learning(conn) == {mine: his}  # nothing to train them for now
    # Far from every style: a match gives him nothing for any, so there's none to train for.
    conn.execute(text("UPDATE tactic SET instructions = :i WHERE club_id = :c"), {
        "c": meta.user_club_id, "i": json.dumps({
            "mentality": "attacking", "pressing": "low", "line": "high", "width": "narrow",
            "tempo": "slow", "passing": "direct"})})
    assert sc.played(conn, world, meta) is None


def test_what_he_chose_isnt_undone(conn: Connection, world: World) -> None:
    """A man who has finished the style he chose isn't started on theirs."""
    meta = read_meta(conn)
    sc.choose(conn, world, meta, "gegenpress", meta.current_date)
    theirs = next(iter(_learning(conn)))
    st.set_style(conn, world, meta, theirs, None, meta.current_date)
    sc.choose(conn, world, meta, None, meta.current_date)
    st.set_style(conn, world, meta, theirs, "direct", meta.current_date)
    learners = st.load(conn)
    asked = world.defs.styles["direct"]
    man = st.men(conn, world, [theirs], meta.current_date)[theirs]
    learners[theirs].gained = dict.fromkeys(st.asks(asked, man.group), 99)  # no more to gain
    st.save(conn, learners)
    sc.write_key(conn, sc.KEY, "gegenpress")
    st.train_styles(conn, world, meta, date(2026, 9, 1))
    assert theirs not in _learning(conn)
    sc.pick(conn, world, meta, date(2026, 9, 1))
    assert theirs not in _learning(conn)


def test_his_choices_come_first_when_a_coach_goes(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    room = st.places(conn, world)
    squad = [m.id for m in st.men(conn, world, [int(r.person_id) for r in conn.execute(text(
        "SELECT person_id FROM contract WHERE club_id = :c AND is_active = 1"),
        {"c": meta.user_club_id})], meta.current_date).values()
        if st.asks(world.defs.styles["tiki_taka"], m.group)]
    learners = {pid: st.Learner("tiki_taka", "2026-06-01", picked=True)
                for pid in squad[:room + 1]}
    his, another = squad[room + 1:room + 3]
    learners[his] = st.Learner("tiki_taka", "2026-06-20")
    st.save(conn, learners)
    assert st.working(conn, world, meta, learners)[0] == his
    st.set_style(conn, world, meta, another, "tiki_taka", meta.current_date)
    now = st.load(conn)
    assert len(_learning(conn)) == room and {his, another} <= set(_learning(conn))
    assert set(st.working(conn, world, meta, now)) == set(_learning(conn))


def test_nobody_about_to_leave(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    conn.execute(text("UPDATE contract SET end_date = :d WHERE club_id = :c"),
                 {"d": "2026-08-01", "c": meta.user_club_id})
    sc.choose(conn, world, meta, "tiki_taka", meta.current_date)
    style, men = world.defs.styles["tiki_taka"], st.men(
        conn, world, list(_learning(conn)), meta.current_date)
    assert all((st.outlook(world, m, style, st.Learner(), 0.0).months or 0) <= 1
               for m in men.values())


def test_they_leave_alone_a_man_he_stopped(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    sc.choose(conn, world, meta, "gegenpress", meta.current_date)
    stopped = next(iter(_learning(conn)))
    st.set_style(conn, world, meta, stopped, None, meta.current_date)
    sc.pick(conn, world, meta, date(2026, 9, 1))
    assert stopped not in _learning(conn)
    assert len(_learning(conn)) == st.places(conn, world)
    before = _learning(conn)
    sc.choose(conn, world, meta, None, meta.current_date)  # off: they carry on
    assert _learning(conn) == before
    with pytest.raises(TrainingRefused):
        sc.choose(conn, world, meta, "balanced", meta.current_date)


def test_his_own_choice_takes_one_of_their_places(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    sc.choose(conn, world, meta, "gegenpress", meta.current_date)
    theirs = _learning(conn)
    squad = [int(r.person_id) for r in conn.execute(text(
        "SELECT person_id FROM contract WHERE club_id = :c AND is_active = 1"),
        {"c": meta.user_club_id})]
    his = [m for m in st.men(conn, world, squad, meta.current_date).values()
           if m.id not in theirs and st.asks(world.defs.styles["tiki_taka"], m.group)]
    room = st.places(conn, world)
    for n, man in enumerate(his[:room], start=1):
        st.set_style(conn, world, meta, man.id, "tiki_taka", meta.current_date)
        now = _learning(conn)
        assert len(now) == room and list(now.values()).count("tiki_taka") == n
    with pytest.raises(TrainingRefused, match="all you have room for"):
        st.set_style(conn, world, meta, his[room].id, "tiki_taka", meta.current_date)


def test_it_runs_with_the_months(conn: Connection, world: World) -> None:
    """The places are kept full as players finish, and nobody is picked for nothing."""
    meta = read_meta(conn)
    sc.choose(conn, world, meta, "gegenpress", meta.current_date)
    first, seen = set(_learning(conn)), set()
    for month in range(24):
        day = date(2026 + (7 + month) // 12, (7 + month) % 12 + 1, 1)
        st.train_styles(conn, world, meta, day)
        sc.pick(conn, world, meta, day)
        seen |= set(_learning(conn))
    assert seen > first


def test_the_setting(session: CareerSession) -> None:
    client = TestClient(create_app(session=session, frontend=None))
    view = client.get("/api/style-training").json()
    assert view["auto"] is None and view["can_auto"] and len(view["styles"]) == 6
    assert client.put("/api/style-training", json={"auto": "nonsense"}).status_code == 409
    view = client.put("/api/style-training", json={"auto": "tiki_taka"}).json()
    assert view["auto"] == "tiki_taka" and len(view["players"]) == view["places"]
    assert all(p["picked"] for p in view["players"])
    assert client.put("/api/style-training", json={"auto": None}).json()["auto"] is None
