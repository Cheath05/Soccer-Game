"""The sandbox in a career under way: money for the club's transfers and the manager's coaches,
and coaches who work for him whatever his reputation. Needs the built world."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


def _start(folder: Path, body: dict[str, object]) -> TestClient:
    client = TestClient(create_app(session=CareerSession(folder / "saves", BASE_WORLD),
                                   frontend=None))
    made = client.post("/api/saves/1/new", json={"manager_name": "Rich", **body})
    assert made.status_code == 200, made.text
    return client


def test_a_small_club_and_its_manager_get_rich(tmp_path: Path) -> None:
    probe = TestClient(create_app(session=CareerSession(tmp_path / "x", BASE_WORLD),
                                  frontend=None))
    clubs = next(lg for lg in probe.get("/api/world/leagues").json()
                 if lg["key"] == "ENG4")["clubs"]
    client = _start(tmp_path, {"club_id": min(clubs, key=lambda c: c["reputation"])["id"]})
    before, money = client.get("/api/settings/sandbox").json(), client.get("/api/finances").json()
    assert before["club_for"] == "transfers" and not before["any_coach"]
    assert before["full_rides"] is None

    def best_coach() -> dict[str, Any]:
        market = client.get("/api/manager/coaches").json()["market"]
        return dict(max(market, key=lambda c: c["tier"]))

    best = best_coach()
    assert not best["would_come"]
    assert client.post("/api/manager/coaches", json={"coach_id": best["id"]}).status_code == 409

    after = client.post("/api/settings/sandbox", json={
        "club_eur": 100_000_000, "own_eur": 10_000_000, "any_coach": True}).json()
    assert after == {**before, "club_eur": before["club_eur"] + 100_000_000,
                     "own_eur": before["own_eur"] + 10_000_000, "any_coach": True}
    best = best_coach()  # the list is another, with the best on it
    assert best["tier"] == 4 and best["would_come"]
    now = client.get("/api/finances").json()
    assert now["budget_eur"] == money["budget_eur"] + 100_000_000
    assert now["balance_eur"] == money["balance_eur"] + 100_000_000
    hired = client.post("/api/manager/coaches", json={"coach_id": best["id"]})
    assert hired.status_code == 200 and hired.json()["hired"][0]["id"] == best["id"]
    assert client.get("/api/settings/sandbox").json()["own_eur"] == (
        after["own_eur"] - best["fee_eur"])
    # Turned off again, coaches choose their manager as before; the one he has stays.
    client.post("/api/settings/sandbox", json={"any_coach": False})
    staff = client.get("/api/manager/coaches").json()
    assert len(staff["hired"]) == 1 and not all(c["would_come"] for c in staff["market"])
    assert client.post("/api/settings/sandbox", json={"full_rides": True}).status_code == 409
    assert client.post("/api/settings/sandbox", json={"club_eur": -5}).status_code == 422


def test_a_program_that_builds_gets_money_for_it(tmp_path: Path) -> None:
    client = _start(tmp_path, {"college_program": "Wake Forest Demon Deacons",
                               "college_mode": "builder"})
    before = client.get("/api/program").json()
    box = client.post("/api/settings/sandbox", json={"club_eur": 20_000_000}).json()
    assert box["club_for"] == "program" and box["full_rides"] is None
    after = client.get("/api/program").json()
    assert after["balance_eur"] == before["balance_eur"] + 20_000_000 == box["club_eur"]
    given = [line["amount_eur"] for line in after["season"] if line["kind"] == "donation"]
    assert given == [20_000_000]
