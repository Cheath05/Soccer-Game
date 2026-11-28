"""Clubs approaching a manager who has only a country (world/international/club_offers.py). A
country-only career (Wales, every league on fast results): the chance a club approaches grows
with the country's results, within its bounds; over a few years of check days clubs approach,
the same ones on the same days when it's run again, with reputations about his; an offer runs
out after its days; taking one makes the club his and keeps the country, and then no more come;
declining drops it. Then the API: My country lists the offers, and taking one ends the
country-only career. Needs the built world."""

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
from footsim.world.career import initialize_career
from footsim.world.context import World, get_world
from footsim.world.international import club_offers
from footsim.world.meta import read_meta

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")
CODE = "WAL"


@pytest.fixture
def career(tmp_path: Path) -> Iterator[tuple[Engine, World]]:
    world = get_world()
    path = tmp_path / "career.sqlite"
    shutil.copy(BASE_WORLD, path)
    engine = open_database(path)
    migrate(engine)
    with engine.begin() as conn:
        initialize_career(conn, world, None, "Tester", seed=53,
                          fast_leagues=list(fast_sim.selectable(world)), nation_code=CODE)
    yield engine, world
    engine.dispose()


def _check_days(world: World, start: date, months: int) -> list[date]:
    day = world.defs.international.rules.club_offers.check_day
    first = date(start.year, start.month, day)
    return [date(first.year + (first.month - 1 + k) // 12, (first.month - 1 + k) % 12 + 1, day)
            for k in range(1, months + 1)]


def _run(conn: Connection, world: World, days: list[date]) -> list[tuple[date, int]]:
    """club_offers_day on each day; the offers made, (day, club)."""
    meta = read_meta(conn)
    made: list[tuple[date, int]] = []
    for day in days:
        before = {o.club_id for o in club_offers.offers(conn)}
        club_offers.club_offers_day(conn, world, meta, day)
        made += [(day, o.club_id) for o in club_offers.offers(conn) if o.club_id not in before]
    return made


def test_the_chance_follows_the_results(career: tuple[Engine, World],
                                        monkeypatch: pytest.MonkeyPatch) -> None:
    engine, world = career
    spec = world.defs.international.rules.club_offers
    seen = {}
    with engine.connect() as conn:
        meta = read_meta(conn)
        for ppg in (0.0, 1.0, spec.neutral_ppg, 2.0, 3.0):
            monkeypatch.setattr(club_offers, "points_a_game", lambda *_, p=ppg: p)
            seen[ppg] = club_offers.standing(conn, world, meta, meta.current_date)
    chances = [s.chance for s in seen.values()]
    assert chances == sorted(chances) and chances[0] < chances[-1]
    assert all(spec.min_chance <= c <= spec.max_chance for c in chances)
    assert seen[spec.neutral_ppg].chance == pytest.approx(spec.base_chance)
    reputations = [s.reputation for s in seen.values()]
    assert reputations == sorted(reputations) and reputations[0] < reputations[-1]


def test_clubs_approach_now_and_then(career: tuple[Engine, World]) -> None:
    engine, world = career
    spec = world.defs.international.rules.club_offers
    with engine.connect() as conn:
        trans = conn.begin()
        meta = read_meta(conn)
        days = _check_days(world, meta.current_date, 48)
        made = _run(conn, world, days)
        trans.rollback()
        trans = conn.begin()
        assert _run(conn, world, days) == made  # the same draws by the day
        reputation = club_offers.standing(conn, world, meta, meta.current_date).reputation
        clubs = {int(r.id): int(r.reputation) for r in conn.execute(text(
            "SELECT id, reputation FROM club"))}
        trans.rollback()
    # Now and then: some months, not most (4 years at 3-40% a month).
    assert 1 <= len(made) <= 30, made
    # Clubs about his standing (results don't move in this test: no matches are played).
    for _, club in made:
        assert abs(clubs[club] - reputation) <= 4 * spec.club_noise + spec.club_spread


def test_an_offer_runs_out_is_declined_or_taken(career: tuple[Engine, World]) -> None:
    engine, world = career
    with engine.begin() as conn:
        meta = read_meta(conn)
        nation = meta.user_nation_id
        days = _check_days(world, meta.current_date, 120)
        made = _run(conn, world, days[:1]) or []
        k = 1
        while not made:
            made = _run(conn, world, days[k:k + 1])
            k += 1
        day, club = made[0]
        offer = next(o for o in club_offers.offers(conn) if o.club_id == club)
        assert offer.until == day + timedelta(
            days=world.defs.international.rules.club_offers.open_days)
        # It runs out after its last day.
        club_offers.club_offers_day(conn, world, meta, offer.until - timedelta(days=1))
        assert club in {o.club_id for o in club_offers.offers(conn)}
        club_offers.club_offers_day(conn, world, meta, offer.until)
        assert club not in {o.club_id for o in club_offers.offers(conn)}
        with pytest.raises(club_offers.OfferRefused):
            club_offers.accept(conn, world, meta, club, offer.until + timedelta(days=1))
        # Declined.
        club_offers._save(conn, [offer])
        club_offers.decline(conn, club)
        assert club_offers.offers(conn) == []
        with pytest.raises(club_offers.OfferRefused):
            club_offers.decline(conn, club)
        # Taken: the club is his, the country too; no more offers.
        club_offers._save(conn, [offer])
        club_offers.accept(conn, world, meta, club, day)
        meta = read_meta(conn)
        assert meta.user_club_id == club and meta.user_nation_id == nation
        assert club_offers.offers(conn) == []
        assert _run(conn, world, days[k:]) == []
        with pytest.raises(club_offers.OfferRefused):
            club_offers.accept(conn, world, meta, club, day)


def test_the_api(tmp_path: Path) -> None:
    session = CareerSession(tmp_path / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    fast = [lg["key"] for lg in client.get("/api/world/simulation").json()]
    career = client.post("/api/saves/1/new", json={"nation_code": CODE, "manager_name": "Tester",
                                                   "fast_leagues": fast}).json()
    assert career["nation_only"]
    assert client.get("/api/international/my-team").json()["club_offers"] == []
    with session.write() as conn:
        meta = read_meta(conn)
        club = int(conn.execute(text(
            "SELECT m.club_id FROM club_league_membership m JOIN competition c "
            "ON c.id = m.competition_id WHERE c.key = 'ENG2' ORDER BY m.club_id LIMIT 1"
        )).scalar_one())
        club_offers._save(conn, [club_offers.Offer(club, meta.current_date,
                                                   meta.current_date + timedelta(days=21))])
    offers = client.get("/api/international/my-team").json()["club_offers"]
    assert [o["club"]["id"] for o in offers] == [club] and offers[0]["league"]
    assert client.post("/api/international/club-offers/999999").status_code == 409
    taken = client.post(f"/api/international/club-offers/{club}")
    assert taken.status_code == 200, taken.text
    assert taken.json()["club_offers"] == [] and taken.json()["code"] == CODE
    career = client.get("/api/career").json()
    assert not career["nation_only"] and career["club"]["id"] == club
    assert career["nation"]["id"] == taken.json()["team"]["id"]
    assert career["competition"] is not None
    # His club's pages work.
    assert client.get(f"/api/clubs/{club}/squad").status_code == 200
    assert client.get("/api/finances").status_code == 200
