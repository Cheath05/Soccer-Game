"""The manager's own career (world/managing): pay, courses, what the skills do, applying for jobs
and moving, from a League Two club to an NCAA program and back. Every league is on fast results,
to be quick. Needs the built world."""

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
from footsim.persistence.database import open_database
from footsim.persistence.migrations import migrate
from footsim.world import fast_sim
from footsim.world.career import advance, initialize_career
from footsim.world.college import coach
from footsim.world.college import recruiting as rc
from footsim.world.college.common import is_college_club
from footsim.world.context import World, get_world
from footsim.world.managing import jobs
from footsim.world.managing import profile as pf
from footsim.world.managing.profile import Offer, Vacancy
from footsim.world.market import player_terms
from footsim.world.meta import CareerMeta, read_meta, write_meta

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


def _club(conn: Connection, name: str) -> int:
    return int(conn.execute(text("SELECT id FROM club WHERE name = :n"), {"n": name}).scalar_one())


@pytest.fixture(scope="module")
def engine(tmp_path_factory: pytest.TempPathFactory) -> Engine:
    path = tmp_path_factory.mktemp("managing") / "career.sqlite"
    shutil.copy(BASE_WORLD, path)
    engine = open_database(path)
    migrate(engine)
    world = get_world()
    with engine.begin() as conn:
        initialize_career(conn, world, _club(conn, "Grimsby Town"), "Sam", seed=11,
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


def _load(conn: Connection, world: World) -> tuple[CareerMeta, pf.Profile]:
    meta = read_meta(conn)
    profile = pf.load(conn, world, meta)
    assert profile is not None
    return meta, profile


def _program(conn: Connection) -> int:
    return int(conn.execute(text("SELECT club_id FROM college_team ORDER BY prestige DESC, "
                                 "club_id LIMIT 1")).scalar_one())


def test_he_starts_at_his_clubs_standing_with_pay_to_match(conn: Connection, world: World) -> None:
    meta, me = _load(conn, world)
    assert meta.user_club_id is not None
    assert me.reputation == pf.club_reputation(conn, meta.user_club_id)
    big = pf.pay_for(conn, world, _club(conn, "Liverpool"), me.reputation)
    assert 60_000 < me.salary < 200_000 and big > 20 * me.salary
    assert set(me.skills.values()) == {1} and me.savings == 0


def test_pay_buys_a_course_that_ends_with_a_level(conn: Connection, world: World) -> None:
    meta, me = _load(conn, world)
    pf.save(conn, me)
    rules = world.defs.manager.skills
    with pytest.raises(jobs.JobRefused, match="afford"):
        jobs.start_course(conn, world, meta, "training", meta.current_date)
    months = 0
    day = date(2026, 8, 1)
    while _load(conn, world)[1].savings < rules.cost(1):
        jobs.manager_day(conn, world, meta, day)
        day, months = (day + timedelta(days=32)).replace(day=1), months + 1
    assert months <= 3  # even in League Two the first course comes soon
    before = _load(conn, world)[1].savings
    jobs.start_course(conn, world, meta, "training", day)
    with pytest.raises(jobs.JobRefused, match="one at a time"):
        jobs.start_course(conn, world, meta, "people", day)
    assert _load(conn, world)[1].savings == before - rules.cost(1)
    ends = day + timedelta(weeks=rules.course_weeks(1))
    assert not any("course" in n for n in jobs.manager_day(conn, world, meta,
                                                           ends - timedelta(days=1)))
    assert any("level 2" in n for n in jobs.manager_day(conn, world, meta, ends))
    assert _load(conn, world)[1].skills["training"] == 2


def test_each_skill_does_something(conn: Connection, world: World) -> None:
    meta, me = _load(conn, world)
    assert meta.user_club_id is not None
    assert pf.growth_factors(conn, world, meta) == {}
    target = int(conn.execute(text(
        "SELECT person_id FROM contract WHERE club_id != :c AND is_active = 1 AND kind = 'pro' "
        "ORDER BY person_id LIMIT 1"), {"c": meta.user_club_id}).scalar() or conn.execute(text(
            "SELECT person_id FROM playing WHERE club_id = :c ORDER BY person_id LIMIT 1"),
            {"c": _club(conn, "Millwall")}).scalar_one())
    asked = player_terms(conn, world, meta, meta.current_date, target).wage_eur
    me.skills = dict.fromkeys(pf.SKILLS, 10)
    pf.save(conn, me)
    factors = pf.growth_factors(conn, world, meta)
    mine = {int(r[0]) for r in conn.execute(text(
        "SELECT person_id FROM contract WHERE club_id = :c AND is_active = 1 AND kind != 'loan'"),
        {"c": meta.user_club_id})}
    assert set(factors) == mine and min(factors.values()) > 1.1
    assert min(pf.position_factors(conn, world, meta).values()) > 1.5
    assert pf.academy_bonus(conn, world, meta)[1] >= 3
    assert pf.stay_bonus(conn, world, meta) > 0.1 and pf.sharper(conn, world, meta) > 0.2
    assert player_terms(conn, world, meta, meta.current_date, target).wage_eur < asked


def test_a_better_known_manager_gets_better_jobs(conn: Connection, world: World) -> None:
    meta, me = _load(conn, world)
    near, far = _club(conn, "Millwall"), _club(conn, "Liverpool")
    assert jobs.chance(conn, world, meta, me, far) < 0.01
    before = jobs.chance(conn, world, meta, me, near)
    me.skills = dict.fromkeys(pf.SKILLS, 5)
    skilled = jobs.chance(conn, world, meta, me, near)
    me.reputation = 85
    assert before < skilled < jobs.chance(conn, world, meta, me, near)
    me.until_season = meta.season_id
    free = jobs.chance(conn, world, meta, me, far)
    me.until_season = meta.season_id + 3  # tied down for longer, he's harder to hire
    assert 0.4 < jobs.chance(conn, world, meta, me, far) < free


def test_an_application_is_answered_and_a_reload_changes_nothing(conn: Connection,
                                                                 world: World) -> None:
    meta, me = _load(conn, world)
    day = meta.current_date
    club = _club(conn, "Millwall")
    with pytest.raises(jobs.JobRefused, match="isn't open"):
        jobs.apply_for(conn, world, meta, club, day)
    me.reputation = 80
    me.vacancies = [Vacancy(club, day.isoformat(), (day + timedelta(days=30)).isoformat(), True)]
    pf.save(conn, me)
    jobs.apply_for(conn, world, meta, club, day)
    applied = pf.to_json(_load(conn, world)[1])
    seen = []
    for _ in range(2):
        pf.save(conn, pf._from_json(applied))
        for k in range(1, world.defs.manager.jobs.answer_days[1] + 1):
            jobs.manager_day(conn, world, meta, day + timedelta(days=k))
        seen.append(pf.to_json(_load(conn, world)[1])["offers"])
    assert seen[0] == seen[1] and [o["club_id"] for o in seen[0]] == [club]
    offer = _load(conn, world)[1].offers[0]
    assert jobs.offer_arrived(conn, date.fromisoformat(offer.made))
    said = jobs.ask_for_more(conn, world, meta, club, 10, date.fromisoformat(offer.made))
    with pytest.raises(jobs.JobRefused):
        jobs.ask_for_more(conn, world, meta, club, 10, date.fromisoformat(offer.made))
    after = _load(conn, world)[1].offers
    assert ("agree" in said) == bool(after and after[0].salary > offer.salary)


def _join(conn: Connection, world: World, club: int, day: date) -> CareerMeta:
    meta, me = _load(conn, world)
    me.offers = [Offer(club, 90_000, 2, day.isoformat(), (day + timedelta(days=9)).isoformat())]
    pf.save(conn, me)
    jobs.sign(conn, world, meta, club, day)
    return read_meta(conn)


def test_moving_to_the_ncaa_and_back(conn: Connection, world: World) -> None:
    meta = read_meta(conn)
    grimsby = meta.user_club_id
    meta.asking_prices = {1: 5}
    write_meta(conn, meta)
    program = _program(conn)
    meta = _join(conn, world, program, date(2026, 7, 20))
    assert meta.user_club_id == program and is_college_club(conn, program)
    assert not meta.board_enabled and meta.asking_prices == {}
    summary = coach.recruits(conn, world, meta)
    assert summary  # his class to recruit
    me = _load(conn, world)[1]
    board = rc.load_board(conn, world, meta, meta.season_id + 1, meta.current_date)
    me.skills["recruiting"] = 6
    pf.save(conn, me)
    better = rc.load_board(conn, world, meta, meta.season_id + 1, meta.current_date)
    assert better.programs[program].prestige == pytest.approx(
        board.programs[program].prestige + 5 * world.defs.manager.skills.recruiting.prestige)
    # The college season stops for its days as for any coach's, and his old club plays on.
    result = advance(conn, world)
    assert result.stop in ("match", "stop_day", "job_offer")
    if result.stop == "match":
        fx = conn.execute(text("SELECT home_club_id, away_club_id FROM fixture WHERE id = :i"),
                          {"i": result.fixture_id}).one()
        assert program in (fx.home_club_id, fx.away_club_id)
    assert grimsby is not None
    millwall = _club(conn, "Millwall")
    meta = _join(conn, world, millwall, read_meta(conn).current_date)
    assert meta.user_club_id == millwall and meta.board_enabled
    me = _load(conn, world)[1]
    assert [s.club_id for s in me.spells] == [grimsby, program, millwall]
    assert [s.end is None for s in me.spells] == [False, False, True]
    assert advance(conn, world).date > meta.current_date


def test_without_a_board_the_cash_is_his_only_where_he_works(conn: Connection,
                                                             world: World) -> None:
    from footsim.world.finance import set_board_enabled

    def money(club: int) -> tuple[int, int]:
        r = conn.execute(text("SELECT transfer_budget_cents, balance_cents FROM club_finance "
                              "WHERE club_id = :c"), {"c": club}).one()
        return int(r[0]), int(r[1])

    meta = read_meta(conn)
    old = meta.user_club_id
    assert old is not None
    planned = money(old)[0]  # what the board allowed
    set_board_enabled(conn, world, meta, False)
    new = _club(conn, "Millwall")
    assert money(old)[0] == max(0, money(old)[1])
    meta = _join(conn, world, new, meta.current_date)
    assert not meta.board_enabled
    assert money(new)[0] == max(0, money(new)[1])
    assert money(old)[0] == planned  # back to a board's plan


def test_a_country_pays_for_his_name_and_the_days_he_had(conn: Connection, world: World) -> None:
    from footsim.world.international.manager import take_job

    meta, me = _load(conn, world)
    pf.save(conn, me)
    jobs.manager_day(conn, world, meta, date(2026, 7, 2))
    take_job(conn, world, meta, "ESP", date(2026, 7, 2))
    meta = read_meta(conn)
    full = pf.nation_pay(conn, world, meta, me.reputation)
    assert 0 < full < me.salary  # not Spain's millions
    jobs.manager_day(conn, world, meta, date(2026, 7, 31))
    jobs.manager_day(conn, world, meta, date(2026, 8, 1))
    paid = _load(conn, world)[1].ledger[-1]
    assert "Spain" in paid.what and paid.amount == round(full / 12 / 31)


def test_he_leaves_nothing_of_his_behind(conn: Connection, world: World) -> None:
    program = _program(conn)
    _join(conn, world, program, date(2026, 7, 20))
    conn.execute(text("UPDATE tactic SET instructions = :i, roles = :r WHERE club_id = :c"),
                 {"i": '{"tempo": "mine"}', "r": '{"GK": "mine"}', "c": program})
    learner = int(conn.execute(text("SELECT person_id FROM contract WHERE club_id = :c AND "
                                    "is_active = 1 LIMIT 1"), {"c": program}).scalar_one())
    conn.execute(text("INSERT INTO position_training VALUES (:p, 'LB', 0, '2026-07-20')"),
                 {"p": learner})
    _join(conn, world, _club(conn, "Millwall"), date(2026, 7, 21))
    left = conn.execute(text("SELECT instructions, roles FROM tactic WHERE club_id = :c"),
                        {"c": program}).one()
    assert "mine" not in left.instructions + left.roles
    assert conn.execute(text("SELECT COUNT(*) FROM position_training")).scalar_one() == 0


def test_a_season_counts_for_whoever_managed_it(conn: Connection, world: World) -> None:
    meta, me = _load(conn, world)
    clubs = [meta.user_club_id, _club(conn, "Millwall")]
    for club in clubs:  # ten matches each, as if played
        ids = [r[0] for r in conn.execute(text(
            "SELECT id FROM fixture WHERE home_club_id = :c ORDER BY date LIMIT 10"),
            {"c": club})]
        for k, i in enumerate(ids):
            conn.execute(text("UPDATE fixture SET status = 'played', date = :d WHERE id = :i"),
                         {"d": date(2026, 9, 1 + k).isoformat(), "i": i})
    first, second = clubs
    assert first is not None and second is not None
    stay = pf.Spell(first, "2026-07-01", "2026-09-09")
    assert jobs._share(conn, stay, meta.season_id) == pytest.approx(0.8)
    late = pf.Spell(second, "2026-09-11")
    assert jobs._share(conn, late, meta.season_id) == 0  # no credit for another man's season


def test_no_means_no_and_a_new_deal_never_ends_sooner(conn: Connection, world: World) -> None:
    meta, me = _load(conn, world)
    day, club = meta.current_date, _club(conn, "Millwall")
    until = (day + timedelta(days=9)).isoformat()
    me.vacancies = [Vacancy(club, day.isoformat(), until, True)]
    me.offers = [Offer(club, 90_000, 2, day.isoformat(), until)]
    pf.save(conn, me)
    jobs.decline(conn, world, meta, club, day)
    with pytest.raises(jobs.JobRefused, match="agree"):
        jobs.apply_for(conn, world, meta, club, day)
    me = _load(conn, world)[1]
    assert meta.user_club_id is not None
    before = me.until_season
    me.offers = [Offer(meta.user_club_id, 150_000, 1, day.isoformat(), until, renewal=True)]
    pf.save(conn, me)
    jobs.sign(conn, world, meta, meta.user_club_id, day)
    me = _load(conn, world)[1]
    assert me.salary == 150_000 and me.until_season == before and len(me.spells) == 1


def test_vacancies_open_where_boards_have_lost_faith_and_are_filled(conn: Connection,
                                                                    world: World) -> None:
    meta, me = _load(conn, world)
    pf.save(conn, me)
    opened, sacked = 0, 0
    day = date(2026, 10, 1)
    conn.execute(text("UPDATE club_finance SET board_confidence = 10 WHERE club_id IN (SELECT "
                      "club_id FROM club_finance WHERE club_id != :c ORDER BY club_id LIMIT 30)"),
                 {"c": meta.user_club_id})
    me.opened = True
    pf.save(conn, me)
    jobs.manager_day(conn, world, meta, day)
    now = _load(conn, world)[1].vacancies
    opened, sacked = len(now), sum(v.sacked for v in now)
    assert 1 <= sacked <= 20 and opened <= world.defs.manager.jobs.max_open
    assert meta.user_club_id not in {v.club_id for v in now}
    jobs.manager_day(conn, world, meta, day + timedelta(
        days=world.defs.manager.jobs.open_days + 1))
    assert not _load(conn, world)[1].vacancies
    for v in now:
        if v.sacked:  # the new man starts with a clean slate
            assert conn.execute(text("SELECT board_confidence FROM club_finance WHERE "
                                     "club_id = :c"), {"c": v.club_id}).scalar_one() >= 60


def test_the_api(tmp_path: Path) -> None:
    session = CareerSession(tmp_path / "saves", BASE_WORLD)
    client = TestClient(create_app(session))
    with client:
        with open_database(BASE_WORLD).connect() as base:
            grimsby = _club(base, "Grimsby Town")
        session.new_career(1, grimsby, "Sam")
        body = client.get("/api/manager").json()
        assert body["club"]["club"]["name"] == "Grimsby Town" and len(body["skills"]) == 4
        assert client.post("/api/manager/course", json={"skill": "people"}).status_code == 409
        assert client.post("/api/manager/applications", json={"club_id": 1}).status_code == 409
        with session.write() as conn:
            world = get_world()
            meta, me = _load(conn, world)
            day = meta.current_date.isoformat()
            club = _club(conn, "Millwall")
            me.vacancies = [Vacancy(club, day, "2026-09-01", False)]
            me.offers = [Offer(club, 300_000, 2, day, "2026-09-01")]
            me.savings = 50_000
            pf.save(conn, me)
        body = client.get("/api/manager").json()
        assert body["vacancies"][0]["club"]["name"] == "Millwall"
        assert body["offers"][0]["salary_eur"] == 300_000
        body = client.post("/api/manager/course", json={"skill": "people"}).json()
        assert body["course"]["skill"] == "people"
        body = client.post(f"/api/manager/offers/{club}").json()
        assert body["club"]["club"]["name"] == "Millwall" and body["salary_eur"] == 300_000
        assert [s["club"]["name"] for s in body["spells"]] == ["Millwall", "Grimsby Town"]
        assert client.get("/api/career").json()["club"]["name"] == "Millwall"
        for page in ("squad", "finances", "tactics", "career/history"):
            assert client.get(f"/api/{page}").status_code in (200, 404)
