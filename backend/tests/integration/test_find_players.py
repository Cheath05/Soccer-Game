"""Finding players: anyone in the world, narrowed and put in any order, a page at a time; the
professionals or college's, in either kind of career; and the ones saved for later. Needs the
built world."""

from itertools import pairwise
from typing import Any

import pytest
from fastapi.testclient import TestClient

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")
SORTS = {  # what each order goes by, and whether the highest comes first
    "overall": ("overall", True), "value": ("value_eur", True), "wage": ("wage_eur", True),
    "age": ("age", False), "contract": ("contract_end", False), "goals": ("goals", True)}


@pytest.fixture(scope="module")
def coach(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """A college coach, whose career has both kinds of player."""
    session = CareerSession(tmp_path_factory.mktemp("find") / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    made = client.post("/api/saves/1/new", json={
        "college_program": "Indiana Hoosiers", "manager_name": "Scout",
        "own_money_eur": 3_000_000})
    assert made.status_code == 200, made.text
    return client


def _find(client: TestClient, **params: Any) -> tuple[int, list[dict[str, Any]]]:
    answer = client.get("/api/market/players", params=params)
    assert answer.status_code == 200, answer.text
    return answer.json()["total"], answer.json()["players"]


def _choice(client: TestClient, kind: str, name: str, who: str = "pro") -> dict[str, Any]:
    found = client.get("/api/market/players/choices", params={"who": who}).json()[kind]
    return next(c for c in found if c["name"] == name)


def test_every_order_and_its_other_end(coach: TestClient) -> None:
    for sort, (field, highest) in SORTS.items():
        total, first = _find(coach, sort=sort, limit=100)
        _, last = _find(coach, sort=sort, limit=100, reverse=True)
        assert total > 20_000 and len(first) == len(last) == 100
        for players, falling in ((first, highest), (last, not highest)):
            values = [p[field] for p in players]
            assert values == sorted(values, reverse=falling), sort
    for sort in ("name", "country", "club", "league", "position", "potential", "growth",
                 "assists", "apps", "rating", "added"):
        assert _find(coach, sort=sort, limit=5)[0] == total, sort


def test_the_pages_follow_on(coach: TestClient) -> None:
    _, both = _find(coach, limit=40)
    pages = [_find(coach, limit=20, offset=at)[1] for at in (0, 20)]
    assert pages[0] + pages[1] == both
    assert len({p["id"] for p in both}) == 40
    assert _find(coach, offset=10_000_000)[1] == []


def test_a_country_under_all_its_names(coach: TestClient) -> None:
    """The data has some countries under two names: they are one here, by the usual one."""
    choices = coach.get("/api/market/players/choices").json()["countries"]
    assert len({c["name"] for c in choices}) == len(choices)
    for name, region in (("Netherlands", "UEFA"), ("Ivory Coast", "CAF")):
        choice = _choice(coach, "countries", name)
        assert choice["region"] == region
        total, found = _find(coach, country=choice["key"], limit=100)
        assert total == choice["players"] and {p["country"] for p in found} == {name}
    in_region = sum(c["players"] for c in choices if c["region"] == "CONMEBOL")
    assert _find(coach, region="CONMEBOL")[0] == in_region


def test_filters_narrow_together(coach: TestClient) -> None:
    league = _choice(coach, "leagues", "Premier League")
    total, found = _find(coach, league=league["key"], position=["ST", "W"], min_overall=75,
                         max_age=25, min_potential=85, max_value_eur=150_000_000, limit=100)
    assert 0 < total < 100 and len(found) == total
    for p in found:
        assert p["league"] == "Premier League" and p["position"] in ("ST", "W")
        assert p["overall"] >= 75 and p["age"] <= 25 and p["potential_high"] >= 85
        assert "pa_hidden" not in p and p["potential_low"] <= p["potential_high"] <= 99
    _, prospects = _find(coach, sort="potential", max_age=21, limit=100)
    middles = [p["potential_low"] + p["potential_high"] for p in prospects]
    assert middles == sorted(middles, reverse=True)
    _, named = _find(coach, name="mbappe")
    assert any("Mbapp" in p["name"] for p in named)


def test_the_range_is_the_one_on_his_page(coach: TestClient) -> None:
    for who in ("pro", "college"):
        for p in _find(coach, who=who, sort="growth", limit=3)[1]:
            page = coach.get(f"/api/players/{p['id']}").json()
            assert (page["potential"]["low"], page["potential"]["high"]) == (
                p["potential_low"], p["potential_high"])
            assert page["overall"] == p["overall"]


def test_college_players_have_no_price(coach: TestClient) -> None:
    total, found = _find(coach, who="college", limit=100)
    assert total > 10_000
    assert all(p["value_eur"] is None and p["wage_eur"] is None and p["club"] for p in found)
    for a, b in pairwise(found):
        assert a["overall"] >= b["overall"]
    assert _find(coach, who="college", sort="value")[0] == total  # nothing to go by: still there
    mine = _find(coach, who="college", mine=True)[0]
    assert mine > total  # his own left out unless asked for


def test_saved_for_later_in_a_college_career(coach: TestClient) -> None:
    pro = _find(coach)[1][0]
    student = _find(coach, who="college")[1][0]
    for p in (pro, student):
        assert coach.put(f"/api/transfers/shortlist/{p['id']}", json={"shortlisted": True}
                         ).status_code == 200
    for who, p in (("pro", pro), ("college", student)):
        assert _find(coach, who=who, shortlisted=True, sort="added") == (
            1, [{**p, "shortlisted": True}])
        assert coach.get("/api/market/players/choices", params={"who": who}
                         ).json()["shortlisted"] == 1


def test_a_sandbox_from_the_start(coach: TestClient) -> None:
    """His own money given on the start page, with coaches who'd work for anyone; and in a classic
    college career, scholarships for everyone."""
    box = coach.get("/api/settings/sandbox").json()
    assert box["own_eur"] >= 3_000_000 and box["any_coach"]
    assert box["club_for"] is None and box["full_rides"] is False
    assert all(c["would_come"] for c in coach.get("/api/manager/coaches").json()["market"])
    refused = coach.post("/api/settings/sandbox", json={"club_eur": 5})
    assert refused.status_code == 409  # a classic program has no money
    assert coach.post("/api/settings/sandbox", json={"full_rides": True}).json()["full_rides"]
    assert coach.get("/api/recruiting").json()["funding"] == 28.0
    coach.post("/api/settings/sandbox", json={"full_rides": False})
    assert coach.get("/api/recruiting").json()["funding"] < 28.0
