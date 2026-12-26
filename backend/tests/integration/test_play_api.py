"""Playing a match as one of your own players (api/play.py): who can be played, the match over the
WebSocket, and that the career never hears of it. Needs the built world."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


@pytest.fixture(scope="module")
def career(tmp_path_factory: pytest.TempPathFactory) -> tuple[CareerSession, TestClient]:
    session = CareerSession(tmp_path_factory.mktemp("play") / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    made = client.post("/api/saves/1/new", json={"manager_name": "Player", "club_id": 1})
    assert made.status_code == 200, made.text
    return session, client


def _written(session: CareerSession) -> list[int]:
    with session.read() as conn:
        return [int(conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() or 0)
                for table in ("fixture", "match_event", "news")
                if conn.execute(text("SELECT 1 FROM sqlite_master WHERE name = :t"),
                                {"t": table}).first()]


def test_a_match_as_one_man(career: tuple[CareerSession, TestClient]) -> None:
    session, client = career
    found = client.get("/api/play").json()
    assert found["club"]["id"] == 1 and not found["under_way"]
    assert len(found["men"]) > 11 and found["opponents"][0]["id"] != 1
    assert all(man["position"] != "GK" for man in found["men"])
    before = _written(session)
    sub = next(man for man in found["men"] if not man["starts"])
    made = client.post("/api/play", json={
        "player_id": sub["player_id"], "opponent_id": found["opponents"][0]["id"],
        "plays": "moments", "tempo": "fast", "assist": {"passing": "semi"}})
    assert made.status_code == 200, made.text
    assert not session.busy  # the career isn't held up by it
    with client.websocket_connect("/api/play/live") as ws:
        first = ws.receive_json()
        me = first["own"]["player"]
        assert next(p for p in first["lineup"] if p["index"] == me)["player_id"] == sub["player_id"]
        ws.send_json({"type": "resume"})
        stages = set()
        for _ in range(400):
            message = ws.receive_json()
            assert message["type"] != "error", message
            stages.add(message["own"]["stage"])
            if message["own"]["stage"] == "on":
                break
        assert "on" in stages and session.trial.session.moment == 1
        playing = session.trial.session
        assert playing.tempo > 1.5 and playing.engine.own.help.passing == "semi"
        ws.send_json({"type": "assist", "shooting": "manual"})
        ws.send_json({"type": "pad", "x": 1, "y": 0, "sprint": True, "did": []})
        ws.send_json({"type": "pad", "x": "nonsense", "y": 0, "cmd_id": 7})
        refused = next(m for m in (ws.receive_json() for _ in range(40)) if m["type"] == "error")
        assert refused["cmd_id"] == 7 and playing.engine.own.help.shooting == "manual"
        ws.send_json({"type": "finish"})
        last = next(m for m in (ws.receive_json() for _ in range(40)) if m["type"] == "end")
        assert last["stats"]
    assert session.trial is None and _written(session) == before
    with client.websocket_connect("/api/play/live") as ws:
        assert "over" in ws.receive_json()["message"]


@pytest.mark.parametrize("who", [{"college_program": "Indiana Hoosiers"},
                                 {"nation_code": "USA"}])
def test_every_kind_of_career_can(tmp_path: Path, who: dict[str, str]) -> None:
    session = CareerSession(tmp_path / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    made = client.post("/api/saves/1/new", json={"manager_name": "Player", **who})
    assert made.status_code == 200, made.text
    found = client.get("/api/play").json()
    assert len(found["men"]) >= 10 and found["opponents"], found["club"]
    made = client.post("/api/play", json={"player_id": found["men"][0]["player_id"],
                                          "opponent_id": found["opponents"][0]["id"]})
    assert made.status_code == 200, made.text
    with client.websocket_connect("/api/play/live") as ws:
        assert ws.receive_json()["own"]["plays"] == "full"


def test_what_cant_be_played(career: tuple[CareerSession, TestClient]) -> None:
    session, client = career
    found = client.get("/api/play").json()
    him, them = found["men"][0]["player_id"], found["opponents"][0]["id"]
    keeper = next(p["player_id"] for p in client.get("/api/tactics").json()["starters"]
                  if p["position"] == "GK")
    for body, code in (({"player_id": keeper, "opponent_id": them}, 422),
                       ({"player_id": -1, "opponent_id": them}, 404),
                       ({"player_id": him, "opponent_id": 1}, 422),
                       ({"player_id": him, "opponent_id": 10**9}, 404)):
        assert client.post("/api/play", json=body).status_code == code
    assert client.post("/api/play", json={"player_id": him, "opponent_id": them,
                                          "plays": "full", "minutes": 4}).status_code == 200
    assert client.get("/api/play").json()["under_way"]
    assert client.delete("/api/play").status_code == 200 and session.trial is None
