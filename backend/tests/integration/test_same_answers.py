"""Pages are quicker because what hasn't changed isn't worked out again, and what is asked about
one club isn't worked out for the whole world: with the same answers. Needs the built world."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir
from footsim.world.context import get_world
from footsim.world.market import _Market, season_calendar_end
from footsim.world.meta import read_meta
from footsim.world.renewals import _OwnMarket, _terms

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


@pytest.fixture(scope="module")
def game(tmp_path_factory: pytest.TempPathFactory) -> tuple[TestClient, CareerSession, int]:
    session = CareerSession(Path(tmp_path_factory.mktemp("same")) / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    league = next(lg for lg in client.get("/api/world/leagues").json() if lg["key"] == "ENG2")
    club = int(league["clubs"][0]["id"])
    client.post("/api/saves/1/new", json={"club_id": club, "manager_name": "Same"})
    return client, session, club


@contextmanager
def _queries(session: CareerSession) -> Iterator[list[str]]:
    seen: list[str] = []

    def note(_conn: object, _cursor: object, statement: str, *_rest: object) -> None:
        seen.append(statement)

    event.listen(session.engine, "before_cursor_execute", note)
    try:
        yield seen
    finally:
        event.remove(session.engine, "before_cursor_execute", note)


def test_a_page_asked_again_isnt_worked_out_again(
        game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, club = game
    pages = ["/api/career", f"/api/clubs/{club}/squad", "/api/tactics", "/api/finances",
             "/api/transfers/search?position=ST", "/api/transfers/search?position=GK"]
    first = [client.get(page) for page in pages]
    with _queries(session) as seen:
        again = [client.get(page) for page in pages]
    assert not seen
    assert [r.content for r in again] == [r.content for r in first]
    assert [r.headers["content-type"] for r in again] == ["application/json"] * len(pages)
    assert first[4].json() != first[5].json()


def test_a_change_shows_at_once(game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, club = game
    player = client.get(f"/api/clubs/{club}/squad").json()[0]["id"]
    assert client.get("/api/transfers/availability").json() == {"transfer": [], "loan": []}
    client.put(f"/api/transfers/availability/{player}", json={"status": "transfer"})  # an action
    assert client.get("/api/transfers/availability").json()["transfer"] == [player]
    path = session.engine.url.database
    assert path is not None
    with sqlite3.connect(path) as other:  # as a sim worker does, in a process of its own
        other.execute("UPDATE contract SET listed = 0 WHERE person_id = ?", (player,))
    other.close()
    assert client.get("/api/transfers/availability").json()["transfer"] == []


def test_another_career_has_its_own_answers(
        game: tuple[TestClient, CareerSession, int]) -> None:
    client, _, club = game
    client.post("/api/saves/save")
    assert client.get("/api/career").json()["manager"] == "Same"
    client.post("/api/saves/2/new", json={"club_id": club, "manager_name": "Other"})
    assert client.get("/api/career").json()["manager"] == "Other"
    client.post("/api/saves/1/load")
    assert client.get("/api/career").json()["manager"] == "Same"


def test_an_action_is_in_the_autosave_that_is_loaded_next(
        game: tuple[TestClient, CareerSession, int]) -> None:
    client, _, club = game
    player = client.get(f"/api/clubs/{club}/squad").json()[1]["id"]
    client.put(f"/api/transfers/availability/{player}", json={"status": "loan"})
    client.post("/api/saves/1/load?autosave=true")  # the autosave may still have been being made
    assert client.get("/api/transfers/availability").json()["loan"] == [player]


def test_a_club_s_own_players_ask_what_the_whole_market_says(
        game: tuple[TestClient, CareerSession, int]) -> None:
    _, session, _ = game
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        end = season_calendar_end(world, meta)
        whole = _Market(conn, world, meta, meta.current_date, end)
        clubs = list(conn.execute(text(
            "SELECT m.club_id FROM club_league_membership m JOIN competition c ON "
            "c.id = m.competition_id WHERE c.key IN ('ENG1', 'ENG4', 'MLS') ORDER BY m.club_id"
        )).scalars())[::6]
        compared = 0
        for club in clubs:
            own = _OwnMarket(conn, world, meta, meta.current_date, end, club)
            assert own.clubs == {club: whole.clubs[club]}
            for person in conn.execute(text(
                    "SELECT person_id FROM contract WHERE club_id = :c AND is_active = 1 "
                    "AND kind != 'loan'"), {"c": club}).scalars():
                if person not in whole.players.index:
                    assert person not in own.players.index
                    continue
                k, n = own.players.index[person], whole.players.index[person]
                assert _terms(own, club, k) == _terms(whole, club, n)
                assert (own.age[k], own.wage[k], own.players.overall[k]) == (
                    whole.age[n], whole.wage[n], whole.players.overall[n])
                compared += 1
        assert compared > 200
