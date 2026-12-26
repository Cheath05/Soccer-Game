"""What goes wrong is kept for the player to send on, without his name or his folders."""

from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from footsim.api import find_players
from footsim.api.app import create_app
from footsim.api.problem_log import KEPT, note, note_error, problems_file
from footsim.api.session import CareerSession


@pytest.fixture
def session(tmp_path: Path) -> CareerSession:
    return CareerSession(tmp_path / "saves", tmp_path / "world.sqlite")


def _raised(fail: Callable[[], object]) -> Exception:
    try:
        fail()
    except Exception as exc:  # noqa: BLE001
        return exc
    raise AssertionError("it didn't fail")


def test_an_unforeseen_failure_is_kept(session: CareerSession, monkeypatch: pytest.MonkeyPatch
                                       ) -> None:
    app = create_app(session=session, frontend=None)

    @app.get("/api/broken/{number}")
    def broken(number: int) -> None:
        raise KeyError(f"no such thing in /Users/someone.else/games/saves/slot_1/{number}.db")

    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/api/problems").json() == []
    for _ in range(2):
        answer = client.get("/api/broken/7")
        assert answer.status_code == 500 and "Settings" in answer.json()["detail"]
    (kept,) = client.get("/api/problems").json()
    assert kept["times"] == 2 and kept["doing"] == "GET /api/broken/7 (/api/broken/{number})"
    assert kept["error"].startswith("KeyError") and "7.db" in kept["error"]
    assert "someone.else" not in str(kept) and str(Path.home()) not in str(kept)
    assert any("broken" in place for place in kept["trace"])
    assert client.delete("/api/problems").json() == []
    assert client.get("/api/problems").json() == []
    # What was foreseen (no career loaded) is an answer, not a problem.
    assert client.get("/api/career").status_code == 409
    assert client.get("/api/problems").json() == []


def test_a_page_s_own_and_only_the_latest(session: CareerSession) -> None:
    client = TestClient(create_app(session=session, frontend=None))
    kept = client.post("/api/problems", json={"doing": "/squad", "error": "TypeError: x"}).json()
    assert [p["error"] for p in kept] == ["TypeError: x"]
    assert client.post("/api/problems", json={"doing": "/", "error": "x" * 3000}
                       ).status_code == 422
    for n in range(KEPT + 5):
        note(session, "testing", f"number {n}", [])
    errors = [p["error"] for p in client.get("/api/problems").json()]
    assert len(errors) == KEPT and errors[0] == f"number {KEPT + 4}"


def test_noting_never_fails(session: CareerSession) -> None:
    """It runs when something has already gone wrong, a full or broken disk among them."""
    file = problems_file(session)
    file.parent.mkdir(parents=True)
    file.write_text("{not a list")
    note_error(session, "testing", _raised(lambda: 1 // 0))
    assert "ZeroDivisionError" in file.read_text()
    file.unlink()
    file.mkdir()  # nothing can be written there
    note_error(session, "testing", _raised(lambda: 1 // 0))


def test_the_game_s_own_code_is_named(session: CareerSession) -> None:
    client = TestClient(create_app(session=session, frontend=None))
    note_error(session, "testing", _raised(lambda: find_players.saved_updates(session)))
    (kept,) = client.get("/api/problems").json()
    assert any(place.startswith("api/find_players.py:") for place in kept["trace"])
