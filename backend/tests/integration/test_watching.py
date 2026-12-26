"""News of the players saved for later: what becomes of each is told once, in the day's news, on the
Saved players page and on Home, in a club's career and a college one. Needs the built world."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from footsim.api.app import create_app
from footsim.api.news import WATCHED, news_sections
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir
from footsim.world.context import get_world
from footsim.world.meta import read_meta
from footsim.world.watching import saved_day
from footsim.world.windows import club_window_nation, next_window_start

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")
DAY = date(2026, 9, 10)
CLUB = 1


def _career(folder: str, tmp: pytest.TempPathFactory, start: dict[str, object]
            ) -> tuple[CareerSession, TestClient]:
    session = CareerSession(tmp.mktemp(folder) / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    made = client.post("/api/saves/1/new", json={"manager_name": "Watcher"} | start)
    assert made.status_code == 200, made.text
    return session, client


def _save(client: TestClient, *ids: int) -> None:
    for i in ids:
        assert client.put(f"/api/transfers/shortlist/{i}", json={"shortlisted": True}
                          ).status_code == 200


def _day(conn: Connection, day: date) -> list[str]:
    return saved_day(conn, get_world(), read_meta(conn), day)


def test_what_becomes_of_them(tmp_path_factory: pytest.TempPathFactory) -> None:
    session, client = _career("club", tmp_path_factory, {"club_id": CLUB})
    with session.read() as conn:
        rows = conn.execute(text(
            "SELECT k.person_id, k.club_id FROM contract k WHERE k.is_active = 1 AND k.listed = 0 "
            "AND k.kind = 'player' AND k.end_date > '2028-01-01' AND k.club_id != "
            "(SELECT json_extract(value, '$') FROM game_meta WHERE key = 'user_club_id') "
            "ORDER BY k.person_id LIMIT 4")).all()
    sold, moved, ending, freed = (int(r[0]) for r in rows)
    _save(client, sold, moved, ending, freed)
    with session.write() as conn:
        assert _day(conn, DAY) == []  # only noted, the first day
        assert _day(conn, DAY + timedelta(days=1)) == []
        conn.execute(text("UPDATE contract SET listed = 1 WHERE person_id = :p"), {"p": sold})
        conn.execute(text("UPDATE contract SET club_id = :c WHERE person_id = :p"),
                     {"c": rows[0][1], "p": moved})
        conn.execute(text("UPDATE contract SET end_date = :d WHERE person_id = :p"),
                     {"d": (DAY + timedelta(days=100)).isoformat(), "p": ending})
        conn.execute(text("UPDATE contract SET is_active = 0 WHERE person_id = :p"),
                     {"p": freed})
        news = _day(conn, DAY + timedelta(days=2))
        assert [part in line for part, line in zip(
            ("put up for sale", "has joined", "runs out on 19 December", "free to sign"), news,
            strict=True)] == [True] * 4
        assert _day(conn, DAY + timedelta(days=3)) == []  # each of them once
        # Taken off the list and put back on it a month later: he knows.
        conn.execute(text("UPDATE contract SET listed = 0 WHERE person_id = :p"), {"p": sold})
        assert _day(conn, DAY + timedelta(days=4)) == []
        conn.execute(text("UPDATE contract SET listed = 1 WHERE person_id = :p"), {"p": sold})
        assert _day(conn, DAY + timedelta(days=34)) == []
        conn.execute(text("UPDATE contract SET club_id = :c WHERE person_id = :p"),
                     {"c": CLUB, "p": ending})  # he signed this one himself
        assert _day(conn, DAY + timedelta(days=35)) == []
        # The day the window opens, with who can be had.
        meta = read_meta(conn)
        assert meta.user_club_id is not None
        opens = next_window_start(get_world(), club_window_nation(
            conn, meta.user_club_id, meta.season_id), meta.season_id, DAY)
        assert opens is not None
        (window,) = _day(conn, opens)
        assert "transfer window is open until" in window
        assert "up for sale" in window and "free to sign" in window
    (section,) = news_sections(news, None)
    assert section.title == WATCHED and len(section.items) == 4
    updates = client.get("/api/market/saved/updates").json()
    assert updates["unread"] == 5 and len(updates["lines"]) == 5
    assert updates["lines"][0]["player_id"] is None
    assert updates["lines"][1]["player_id"] == sold
    assert client.put("/api/market/saved/updates/read").json() == updates | {"unread": 0}
    assert client.get("/api/market/saved/updates").json()["unread"] == 0


def test_in_a_college_career(tmp_path_factory: pytest.TempPathFactory) -> None:
    """A lower-division player he likes enters the portal; and no word of transfer windows."""
    session, client = _career("college", tmp_path_factory,
                              {"college_program": "Indiana Hoosiers"})
    with session.read() as conn:
        student = int(conn.execute(text("SELECT MIN(player_id) FROM lower_player")).scalar_one())
    _save(client, student)
    with session.write() as conn:
        assert _day(conn, DAY) == []
        copied = conn.execute(text("SELECT * FROM recruit LIMIT 1")).mappings().one()
        row = dict(copied) | {"id": 10_000_000, "player_id": student, "source": "portal",
                              "status": "open"}
        conn.execute(text(f"INSERT INTO recruit ({', '.join(row)}) "
                          f"VALUES ({', '.join(':' + k for k in row)})"), row)
        (line,) = _day(conn, DAY + timedelta(days=1))
        assert "has entered the transfer portal" in line
        for n in range(2, 160):
            assert _day(conn, DAY + timedelta(days=n)) == []
