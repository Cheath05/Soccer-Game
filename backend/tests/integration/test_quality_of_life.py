"""Small conveniences: finding a player by name, the shortlist, and the checks on the eleven
before kick-off.

Skipped when the base world hasn't been built (it needs the locally downloaded EA FC 27 file,
which isn't in the repository)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from footsim.api.app import create_app
from footsim.api.queries import _fold
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
needs_world = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")

Game = tuple[TestClient, CareerSession, int]


@pytest.fixture(scope="module")
def game(tmp_path_factory: pytest.TempPathFactory) -> Game:
    session = CareerSession(tmp_path_factory.mktemp("qol") / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    league = next(lg for lg in client.get("/api/world/leagues").json() if lg["key"] == "ENG1")
    club_id = int(league["clubs"][3]["id"])
    client.post("/api/saves/1/new", json={"club_id": club_id, "manager_name": "Tester"})
    return client, session, club_id


def test_letters_are_compared_as_people_type_them() -> None:
    assert _fold("Ødegaard") == "odegaard"
    assert _fold("Gijón") == "gijon"
    assert _fold("Łukasz") == "lukasz"


@needs_world
def test_a_player_is_found_by_name_wherever_he_plays(game: Game) -> None:
    client, _, club_id = game
    mine = client.get(f"/api/clubs/{club_id}/squad").json()[0]
    found = client.get("/api/players/search", params={"q": mine["name"].upper()}).json()
    assert found[0]["id"] == mine["id"] and found[0]["own_player"]
    assert found[0]["overall"] == mine["overall"] and found[0]["position"] == mine["position"]
    some = client.get("/api/players/search", params={"q": "sil"}).json()
    assert 1 < len(some) <= 8 and len({p["id"] for p in some}) == len(some)
    assert client.get("/api/players/search", params={"q": "s"}).json() == []
    assert client.get("/api/players/search", params={"q": "zzqqx"}).json() == []


@needs_world
def test_the_shortlist_keeps_players_until_they_are_taken_off(game: Game) -> None:
    client, _, _ = game

    def saved() -> list[dict[str, Any]]:
        return client.get("/api/market/players", params={"shortlisted": True, "sort": "added"}
                          ).json()["players"]

    assert saved() == []
    first, second = client.get("/api/market/players", params={"min_overall": 80}
                               ).json()["players"][:2]
    for p in (first, second):
        assert not p["shortlisted"]
        assert client.put(f"/api/transfers/shortlist/{p['id']}",
                          json={"shortlisted": True}).status_code == 200
    listed = saved()
    assert [p["id"] for p in listed] == [second["id"], first["id"]]  # the last added first
    assert listed[1] == {**first, "shortlisted": True}
    assert client.get(f"/api/players/{first['id']}").json()["shortlisted"]
    client.put(f"/api/transfers/shortlist/{first['id']}", json={"shortlisted": False})
    assert [p["id"] for p in saved()] == [second["id"]]
    assert client.put("/api/transfers/shortlist/999999999",
                      json={"shortlisted": True}).status_code == 404


@needs_world
def test_the_checks_name_the_tired_the_injured_and_the_misplaced(game: Game) -> None:
    client, session, _ = game
    client.post("/api/tactics/best")
    tactics = client.get("/api/tactics").json()
    assert client.get("/api/tactics/checks").json() == []
    slots = {s["slot"]: s["player_id"] for s in tactics["starters"]}
    # A striker and a centre-back change places, and one other starter is tired.
    striker = next(s for s in tactics["starters"] if s["position"] == "ST")
    back = next(s for s in tactics["starters"] if s["position"] == "CB")
    keeper = next(s for s in tactics["starters"] if s["position"] == "GK")
    other = next(s for s in tactics["starters"] if s not in (striker, back, keeper))
    slots[striker["slot"]], slots[back["slot"]] = back["player_id"], striker["player_id"]
    client.put("/api/tactics", json={"formation": tactics["formation"], "roles": tactics["roles"],
                                     "lineup": slots, "instructions": tactics["instructions"]})
    with session.write() as conn:
        conn.execute(text("UPDATE player_state SET condition = 60 WHERE player_id = :p"),
                     {"p": keeper["player_id"]})
        conn.execute(text("UPDATE player_state SET injured_until = '2030-01-01', "
                          "injury = 'Knee' WHERE player_id = :p"), {"p": other["player_id"]})
    checks = {c["player_id"]: c for c in client.get("/api/tactics/checks").json()}
    assert checks[keeper["player_id"]]["kind"] == "tired"
    assert checks[back["player_id"]]["kind"] == checks[striker["player_id"]]["kind"] == "position"
    out = checks[other["player_id"]]
    after = client.get("/api/tactics").json()
    stand_in = next(s for s in after["starters"] if s["slot"] == other["slot"])
    assert out["kind"] == "out" and out["swap"]["player_id"] == stand_in["player_id"]
    # Whoever could come in isn't playing already, and is named once.
    ins = [c["swap"]["player_id"] for c in checks.values() if c["kind"] != "out" and c["swap"]]
    assert ins and len(set(ins)) == len(ins)
    assert not set(ins) & {s["player_id"] for s in after["starters"]}
    swap = checks[keeper["player_id"]]["swap"]
    # Taking the advice gives the rating it promised, and settles it.
    lineup = {s["slot"]: s["player_id"] for s in after["starters"]}
    lineup[keeper["slot"]] = swap["player_id"]
    done = client.put("/api/tactics", json={
        "formation": tactics["formation"], "roles": tactics["roles"], "lineup": lineup,
        "instructions": tactics["instructions"]}).json()
    now = next(s for s in done["starters"] if s["slot"] == keeper["slot"])
    assert now["player_id"] == swap["player_id"] and now["rating"] == swap["rating"]
    assert keeper["player_id"] not in {
        c["player_id"] for c in client.get("/api/tactics/checks").json()}
