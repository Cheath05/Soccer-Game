"""MLS's off-season after a whole season (W9a follow-ups): a watch-only career played through its
first season (every league but MLS on fast results, to save time) to the rollover, then on past
the Re-Entry Draft's two stages.

- **The draft order** after a real season: the next SuperDraft's (and the Re-Entry Draft's) order
  is the reverse of the season's final table adjusted for the play-offs: the clubs that missed
  them first, then those out in each round, the MLS Cup runners-up, the champions last; worst
  table first within each. Worked out here from the season's league_final and playoff_tie rows.
- **The Re-Entry Draft:** the pool (out-of-contract MLS players of Re-Entry age and service, short
  of free agency), blocked from MLS clubs until Stage 2, the stages in that order, Stage 1
  selections signed, Stage 2 selections' rights held, the rest free after Stage 2.
Needs the built world."""

import shutil
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import Connection, text

from footsim.core.paths import data_dir
from footsim.persistence.database import open_database
from footsim.persistence.migrations import migrate
from footsim.transfers.valuation import years_old
from footsim.world import draft, draft_trades, re_entry
from footsim.world.career import advance, initialize_career
from footsim.world.context import World, get_world
from footsim.world.meta import read_meta, write_meta
from footsim.world.mls import mls_club_ids
from footsim.world.mls_market import addition_problem
from footsim.world.overall_history import player_overalls
from footsim.world.transfers import owner_contract

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


@pytest.fixture(scope="module")
def offseason(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    world = get_world()
    path = tmp_path_factory.mktemp("offseason") / "career.sqlite"
    shutil.copy(BASE_WORLD, path)
    engine = open_database(path)
    migrate(engine)
    fast = sorted(k for k in world.defs.leagues if k != world.defs.mls.league)
    with engine.begin() as conn:
        initialize_career(conn, world, None, None, seed=13, fast_leagues=fast)
    for _ in range(60):
        with engine.begin() as conn:
            if advance(conn, world, max_days=31).stop == "season_end":
                break
    out: dict[str, Any] = {"engine": engine, "world": world}
    with engine.connect() as conn:
        meta = read_meta(conn)
        assert meta.season_id == 2, "the first season didn't end"
        out["order"] = draft.draft_order(conn, world, meta, 2)
        out["expected"] = _expected_order(conn, world)
        out["pool"] = re_entry.find_pool(conn, world, meta)
    stage1, stage2 = None, None
    with engine.begin() as conn:
        stage1, stage2 = re_entry.stage_dates(conn, world, 2)
        start = read_meta(conn).current_date
        news = advance(conn, world, max_days=(stage1 - start).days).messages
        meta = read_meta(conn)
        assert meta.current_date == stage1  # the day before Stage 1 has been played
        out["before_stage1"] = re_entry.season_state(conn, 2)
        # The user takes the club with the first pick and lists, for Stage 2, the pool's weakest
        # player (whom no AI club would take in Stage 1).
        user = out["order"][0]
        meta.user_club_id = user
        meta.offer_mode = "wait"  # a bid for one of its players mustn't stop the days
        write_meta(conn, meta)
        overall = player_overalls(conn, world, [e.player_id for e in out["pool"]])
        weakest = min(out["pool"], key=lambda e: (overall.get(e.player_id, 0), e.player_id))
        re_entry.set_list(conn, meta, 2, [weakest.player_id])
        out["user"], out["listed"] = user, weakest.player_id
        out["blocked"] = {e.player_id: addition_problem(
            conn, world, meta, out["order"][0], e.player_id, max(e.wage, 100_00), stage1)
            for e in out["pool"] if owner_contract(conn, e.player_id) is None}
    with engine.begin() as conn:
        news += advance(conn, world, max_days=(stage2 - stage1).days + 1).messages
        out["after"] = re_entry.season_state(conn, 2)
        out["stage2"] = stage2
    out["news"] = news
    return out


def _expected_order(conn: Connection, world: World) -> list[int]:
    league = world.defs.leagues[world.defs.mls.league]
    assert league.title_playoff is not None
    comp = int(conn.execute(text("SELECT id FROM competition WHERE key = :k"),
                            {"k": league.key}).scalar_one())
    position = {int(r.club_id): int(r.position) for r in conn.execute(text(
        "SELECT club_id, position FROM league_final WHERE competition_id = :c AND season_id = 1"),
        {"c": comp})}
    ties = conn.execute(text(
        "SELECT round, club_a_id, club_b_id, winner_club_id FROM playoff_tie "
        "WHERE season_id = 1 AND playoff_key = :k"), {"k": league.title_playoff.key}).all()
    final = len(league.title_playoff.rounds) - 1
    assert any(t.round == final and t.winner_club_id is not None for t in ties), "no MLS Cup"
    out_in: dict[int, int] = {}  # the play-off round a club went out in (0: the first)
    champion = None
    for t in ties:
        for club in (t.club_a_id, t.club_b_id):
            if club is not None and t.winner_club_id != club:
                out_in[int(club)] = int(t.round)
        if t.round == final:
            champion = int(t.winner_club_id)
    assert champion is not None

    def group(club: int) -> int:  # missed them, out in round 0, 1, ..., the champions
        if club == champion:
            return final + 2
        return out_in[club] + 1 if club in out_in else 0

    return sorted(position, key=lambda c: (group(c), -position[c]))


def test_the_draft_order_after_a_whole_season(offseason: dict[str, Any]) -> None:
    order, expected = offseason["order"], offseason["expected"]
    assert len(order) == 30 and order == expected
    # The champions pick last; a club that missed the play-offs first.
    engine, world = offseason["engine"], offseason["world"]
    with engine.connect() as conn:
        meta = read_meta(conn)
        # Every round's places in that order (a pick traded since is made by its new owner).
        picks = draft.picks(conn, world, meta, 2)
        assert all([p.original_club_id for p in picks if p.round == k] == order
                   for k in range(1, world.defs.mls.superdraft.rounds + 1))
        assert all(p.club_id == draft_trades.owner(conn, draft_trades.PickRef(
            2, p.round, p.original_club_id)) for p in picks)
        missed = {int(r.club_id) for r in conn.execute(text(
            "SELECT f.club_id FROM league_final f JOIN competition c ON c.id = f.competition_id "
            "WHERE c.key = :k AND f.season_id = 1 AND f.outcome IS NULL"),
            {"k": world.defs.mls.league})}
        assert missed and order[0] in missed
        assert set(order[:len(missed)]) == missed


def test_the_re_entry_pool(offseason: dict[str, Any]) -> None:
    engine, world = offseason["engine"], offseason["world"]
    r = world.defs.mls.re_entry
    pool = offseason["pool"]
    assert pool, "nobody out of contract qualified"
    with engine.connect() as conn:
        stage1, _ = re_entry.stage_dates(conn, world, 2)
        clubs = mls_club_ids(conn, world, 1)
        for e in pool:
            assert e.club_id in clubs
            birth = conn.execute(text("SELECT birth_date FROM person WHERE id = :p"),
                                 {"p": e.player_id}).scalar_one()
            age = years_old(birth, stage1)
            assert age >= r.min_age and e.mls_seasons >= r.min_mls_seasons
            assert not (age >= r.free_agency_min_age
                        and e.mls_seasons >= r.free_agency_min_seasons)
            expired = conn.execute(text(
                "SELECT 1 FROM transfer WHERE player_id = :p AND kind = 'expired' "
                "AND season_id = 1 AND from_club_id = :c"),
                {"p": e.player_id, "c": e.club_id}).first()
            assert expired is not None
    # Until Stage 2, no MLS club signs them but through the draft.
    blocked = offseason["blocked"]
    assert blocked and all(v is not None and "Re-Entry Draft" in v for v in blocked.values())
    before = offseason["before_stage1"]
    assert before is not None and before["stages"] == [] and before["picks"] == []


def test_the_stages(offseason: dict[str, Any]) -> None:
    engine, world = offseason["engine"], offseason["world"]
    after = offseason["after"]
    assert after is not None and after["stages"] == [1, 2]
    picks = after["picks"]
    assert [p["pick"] for p in picks] == list(range(1, len(picks) + 1))
    assert len({p["player_id"] for p in picks}) == len(picks)
    assert [p["stage"] for p in picks] == sorted(p["stage"] for p in picks)
    order = offseason["order"]
    with engine.connect() as conn:
        meta = read_meta(conn)
        for stage in (1, 2):
            clubs = [p["club_id"] for p in picks if p["stage"] == stage]
            # The first round of each stage follows the order (a club that passed is done).
            seen = list(dict.fromkeys(clubs))
            assert seen == [c for c in order if c in seen]
        for p in picks:
            if p["stage"] == 1:
                assert p["signed"]
            if p["signed"]:  # he joined the club that selected him (he may have moved on since)
                assert conn.execute(text(
                    "SELECT 1 FROM transfer WHERE player_id = :p AND to_club_id = :c AND "
                    "kind = 'free' AND season_id = 2"),
                    {"p": int(p["player_id"]), "c": int(p["club_id"])}).first() is not None
            if p["stage"] == 2:
                holder = re_entry.rights_holder(conn, int(p["player_id"]), meta.season_id)
                assert holder == int(p["club_id"])
        # After Stage 2 the rest are free agents anyone may sign: the block has lifted.
        taken = {int(p["player_id"]) for p in picks}
        rest = [int(e["player_id"]) for e in after["pool"] if int(e["player_id"]) not in taken]
        for pid in rest:
            assert re_entry.blocked(conn, world, meta, pid) is None
    assert offseason["stage2"] + timedelta(days=1) <= read_meta(
        engine.connect()).current_date


def test_the_users_list(offseason: dict[str, Any]) -> None:
    """The user's club, first on the clock, takes the player it listed for Stage 2: it holds his
    rights, unsigned until it signs him."""
    engine, world = offseason["engine"], offseason["world"]
    picks = offseason["after"]["picks"]
    user, listed = offseason["user"], offseason["listed"]
    if any(p["player_id"] == listed and p["stage"] == 1 for p in picks):
        pytest.skip("an AI club took him in Stage 1")
    first = next(p for p in picks if p["stage"] == 2)
    assert (first["club_id"], first["player_id"], first["signed"]) == (user, listed, False)
    assert sum(1 for p in picks if p["club_id"] == user) == 1  # nothing beyond its list
    with engine.begin() as conn:
        meta = read_meta(conn)
        assert re_entry.rights_holder(conn, listed, meta.season_id) == user
        other = next(c for c in offseason["order"] if c != user)
        problem = addition_problem(conn, world, meta, other, listed, 200_000, meta.current_date)
        assert problem is not None and "rights" in problem
