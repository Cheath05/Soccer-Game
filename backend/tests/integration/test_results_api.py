"""Results a match day at a time (api/results.py), for a competition of any kind from any career: a
college coach sees the leagues, the cups and Europe, and college soccer by conference."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    saves: Path = tmp_path_factory.mktemp("results")
    found = TestClient(create_app(session=CareerSession(saves, BASE_WORLD), frontend=None))
    made = found.post("/api/saves/1/new", json={
        "college_program": "Wake Forest Demon Deacons", "manager_name": "T"})
    assert made.status_code == 200, made.text
    return found


@pytest.mark.parametrize("key", ["ENG1", "UCL", "NCAA", "NCAA3", "DFB_POKAL"])
def test_the_arrows_walk_through_the_season(client: TestClient, key: str) -> None:
    first = client.get(f"/api/competitions/{key}/results").json()
    assert first["previous"] is None and first["fixtures"]  # nothing played: the first to come
    seen, page = [first["day"]], first
    while page["next"] and len(seen) < 5:
        page = client.get(f"/api/competitions/{key}/results", params={"day": page["next"]}).json()
        assert page["previous"] == seen[-1]
        assert all(f["date"] == page["day"] and f["competition"] == key
                   for f in page["fixtures"])
        seen.append(page["day"])
    assert seen == sorted(set(seen))
    # A day without a match shows the one before.
    between = date.fromisoformat(seen[0]).replace(year=2030).isoformat()
    last = client.get(f"/api/competitions/{key}/results", params={"day": between}).json()
    assert last["next"] is None and last["fixtures"]


def test_one_conference(client: TestClient) -> None:
    acc = next(c for c in client.get("/api/college/conferences").json() if c["key"] == "ACC")
    members = {r["club"]["id"] for r in acc["rows"]}
    found = client.get("/api/competitions/NCAA/results", params={"conference": "ACC"}).json()
    assert found["fixtures"]
    assert all({f["home"]["id"], f["away"]["id"]} & members for f in found["fixtures"])


def test_what_isnt_there(client: TestClient) -> None:
    assert client.get("/api/competitions/NONE/results").status_code == 404
    assert client.get("/api/competitions/ENG1/results", params={"season_id": 99}
                      ).status_code == 404
