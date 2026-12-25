"""The market overview: the season's biggest transfers. Skipped when the base world hasn't been
built."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


def test_overview_lists_the_biggest_transfers(tmp_path: Path) -> None:
    session = CareerSession(tmp_path / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    league = next(lg for lg in client.get("/api/world/leagues").json() if lg["key"] == "ENG1")
    client.post("/api/saves/1/new", json={"club_id": int(league["clubs"][3]["id"]),
                                          "manager_name": "Scout"})
    body = client.get("/api/market/overview").json()
    assert body["season"]
    fees = [t["fee_eur"] for t in body["biggest_transfers"]]
    assert fees == sorted(fees, reverse=True)
    assert len(fees) == min(50, body["total"])
    few = client.get("/api/market/overview", params={"limit": 5}).json()
    assert few["biggest_transfers"] == body["biggest_transfers"][:5]
    assert few["total"] == body["total"]
