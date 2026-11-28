"""Starting a career works every player's overall out once for its last stages
(world/overall_history.overalls_unchanged), and gets the same numbers as working them out each
time.

Skipped when the base world hasn't been built (it needs the locally downloaded EA FC 27 file,
which isn't in the repository)."""

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Connection, Engine

from footsim.core.paths import data_dir
from footsim.persistence.database import open_database
from footsim.persistence.migrations import migrate
from footsim.world import overall_history
from footsim.world.career import initialize_career
from footsim.world.context import get_world
from footsim.world.overall_history import overalls_unchanged, player_overalls

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


@pytest.fixture(scope="module")
def career(tmp_path_factory: pytest.TempPathFactory) -> Engine:
    path = Path(tmp_path_factory.mktemp("shared-overalls")) / "career.sqlite"
    shutil.copy(BASE_WORLD, path)
    engine = open_database(path)
    migrate(engine)
    with engine.begin() as conn:
        initialize_career(conn, get_world(), None, None, seed=11)
    return engine


@pytest.fixture
def conn(career: Engine) -> Iterator[Connection]:
    with career.connect() as connection:
        yield connection


def test_every_players_overall_is_worked_out_once_inside(
        conn: Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    world = get_world()
    fresh = player_overalls(conn, world)
    calls: list[object] = []
    work = overall_history._player_overalls

    def counted(*args: object) -> dict[int, int]:
        calls.append(args[2])
        return work(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(overall_history, "_player_overalls", counted)
    some = sorted(fresh)[:5]
    with overalls_unchanged(conn):
        first = player_overalls(conn, world)
        first[some[0]] = -1  # a caller's copy: changing it changes nobody else's
        assert player_overalls(conn, world) == fresh
        assert player_overalls(conn, world, some) == {p: fresh[p] for p in some}
    assert calls == [None, some]  # everyone once; a list of players is still asked for
    assert player_overalls(conn, world) == fresh
    assert calls == [None, some, None]  # outside, worked out again
