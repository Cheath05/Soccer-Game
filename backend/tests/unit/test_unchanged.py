"""What is kept of a career is dropped as soon as anyone changes it (api/unchanged.py)."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from footsim.api import unchanged
from footsim.api.unchanged import Watch, from_career


@pytest.fixture
def career(tmp_path: Path) -> Iterator[tuple[Watch, sqlite3.Connection]]:
    path = tmp_path / "working.sqlite"
    writer = sqlite3.connect(path)
    writer.execute("PRAGMA journal_mode = WAL")
    writer.execute("CREATE TABLE goals (n INTEGER)")
    writer.commit()
    watch = Watch(path)
    yield watch, writer
    watch.close()
    writer.close()


def test_kept_until_somebody_commits(career: tuple[Watch, sqlite3.Connection]) -> None:
    watch, writer = career
    version, kept = watch.get("table")
    assert kept is None
    watch.keep("table", "Arsenal top", version)
    assert watch.get("table") == (version, "Arsenal top")
    writer.execute("INSERT INTO goals VALUES (1)")
    assert watch.get("table") == (version, "Arsenal top")  # not yet: nobody else can see it
    writer.commit()
    assert watch.get("table")[1] is None
    assert watch.version() != version


def test_an_answer_begun_before_a_change_isnt_kept(
        career: tuple[Watch, sqlite3.Connection]) -> None:
    watch, writer = career
    version = watch.version()
    writer.execute("INSERT INTO goals VALUES (1)")
    writer.commit()
    watch.keep("table", "half before, half after", version)
    assert watch.get("table")[1] is None


def test_letting_go_of_the_file_forgets(career: tuple[Watch, sqlite3.Connection]) -> None:
    watch, _ = career
    version = watch.version()
    watch.keep("table", "Arsenal top", version)
    watch.rest()
    assert watch.get("table")[1] is None  # it could have changed with nobody watching
    watch.keep("table", "an answer from before the rest", version)
    assert watch.get("table")[1] is None
    watch.close()
    watch.keep("table", "after the end", watch.version())
    assert watch.get("table")[1] is None


def test_no_more_than_so_much_is_kept(career: tuple[Watch, sqlite3.Connection],
                                      monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(unchanged, "MOST", 10)
    watch, _ = career
    version = watch.version()
    watch.keep("a", "a", version, 6)
    watch.keep("b", "b", version, 6)
    assert watch.get("a")[1] == "a" and watch.get("b")[1] is None


def test_only_the_careers_own_pages() -> None:
    for path in ("/api/career", "/api/clubs/7/squad", "/api/tactics", "/api/career/sim/targets",
                 "/api/club/hall-of-fame", "/api/world/nations"):
        assert from_career(path), path
    for path in ("/api/health", "/api/saves", "/api/saves/starting", "/api/career/sim",
                 "/api/auth/me", "/api/changelog", "/api/world/leagues", "/squad"):
        assert not from_career(path), path
