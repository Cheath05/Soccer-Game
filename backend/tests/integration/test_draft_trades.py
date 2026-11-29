"""Trading SuperDraft picks (W9a follow-up, world/draft_trades.py): a new career with the user at
Atlanta United trades picks for GAM and a player, within MLS's rules; the AI clubs turn down poor
offers and won't give up their best players; AI clubs trade picks among themselves on their days;
a traded pick is made by its new owner. Needs the built world."""

import shutil
from datetime import date
from typing import Any

import pytest
from sqlalchemy import Connection, text

from footsim.core.paths import data_dir
from footsim.persistence.database import open_database
from footsim.persistence.migrations import migrate
from footsim.world import draft, draft_trades
from footsim.world.career import initialize_career
from footsim.world.context import World, get_world
from footsim.world.draft_trades import PickRef, Side, TradeRefused
from footsim.world.meta import read_meta
from footsim.world.mls import gam_held, mls_club_ids
from footsim.world.transfers import owner_contract

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")


def _club(conn: Connection, name: str) -> int:
    return int(conn.execute(text("SELECT id FROM club WHERE name = :n"), {"n": name}).scalar_one())


@pytest.fixture(scope="module")
def career(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    world = get_world()
    path = tmp_path_factory.mktemp("trades") / "career.sqlite"
    shutil.copy(BASE_WORLD, path)
    engine = open_database(path)
    migrate(engine)
    with engine.begin() as conn:
        atlanta = _club(conn, "Atlanta United")
        initialize_career(conn, world, atlanta, "Test", seed=21)
    return {"engine": engine, "world": world, "atlanta": atlanta}


def _partner(conn: Connection, world: World, user: int) -> int:
    meta = read_meta(conn)
    order = draft.draft_order(conn, world, meta, meta.season_id)
    return next(c for c in order if c != user)  # the club with the first pick (not the user)


def test_each_club_owns_its_picks_for_two_drafts(career: dict[str, Any]) -> None:
    world: World = career["world"]
    with career["engine"].connect() as conn:
        meta = read_meta(conn)
        mine = draft_trades.owned_picks(conn, world, meta, career["atlanta"])
        rounds = world.defs.mls.superdraft.rounds
        assert len(mine) == rounds * (world.defs.mls.pick_trades.seasons_ahead + 1)
        assert {p.original_club_id for p in mine} == {career["atlanta"]}
        value = draft_trades.Valuer(conn, world, meta, meta.current_date)
        order = draft.draft_order(conn, world, meta, meta.season_id)
        first, last = (PickRef(meta.season_id, 1, order[0]), PickRef(meta.season_id, 1, order[-1]))
        assert value.pick(first) > value.pick(last) > value.pick(
            PickRef(meta.season_id, 2, order[0]))
        later = value.pick(PickRef(meta.season_id + 1, 1, order[0]))
        assert value.pick(last) < later < value.pick(first)


def test_a_poor_offer_is_turned_down(career: dict[str, Any]) -> None:
    world: World = career["world"]
    atlanta = career["atlanta"]
    with career["engine"].begin() as conn:
        meta = read_meta(conn)
        other = _partner(conn, world, atlanta)
        theirs = PickRef(meta.season_id, 1, other)
        with pytest.raises(TradeRefused, match="turn it down"):
            draft_trades.propose(conn, world, meta, other, Side(gam=100_00), Side([theirs]),
                                 meta.current_date)
        with pytest.raises(TradeRefused, match="don't own"):
            draft_trades.propose(conn, world, meta, other, Side([theirs]), Side(gam=100_00),
                                 meta.current_date)
        with pytest.raises(TradeRefused, match="draft pick"):
            draft_trades.propose(conn, world, meta, other, Side(gam=100_00),
                                 Side(gam=200_00), meta.current_date)
        assert draft_trades.owner(conn, theirs) == other


def test_gam_for_a_pick(career: dict[str, Any]) -> None:
    world: World = career["world"]
    atlanta = career["atlanta"]
    with career["engine"].begin() as conn:
        meta = read_meta(conn)
        other = _partner(conn, world, atlanta)
        theirs = PickRef(meta.season_id, 1, other)
        value = draft_trades.Valuer(conn, world, meta, meta.current_date)
        price = round(value.pick(theirs) * 1.2)
        assert draft_trades.gam_available(conn, atlanta, meta.season_id) >= price
        mine_before = gam_held(conn, atlanta, meta.season_id)
        theirs_before = gam_held(conn, other, meta.season_id)
        news = draft_trades.propose(conn, world, meta, other, Side(gam=price), Side([theirs]),
                                    meta.current_date)
        assert news.startswith("Trade:")
        assert draft_trades.owner(conn, theirs) == atlanta
        assert gam_held(conn, atlanta, meta.season_id) == mine_before - price
        assert gam_held(conn, other, meta.season_id) == theirs_before + price
        ledger = conn.execute(text(
            "SELECT club_id, amount_cents FROM mls_gam WHERE kind = 'pick_trade' AND ref_id IN "
            "(:a, :b) ORDER BY id DESC LIMIT 2"), {"a": atlanta, "b": other}).all()
        assert sorted(int(r.amount_cents) for r in ledger) == [-price, price]
        # The draft's order: Atlanta makes that club's first pick, via it.
        picks = draft.picks(conn, world, meta, meta.season_id)
        first = next(p for p in picks if p.round == 1 and p.original_club_id == other)
        assert first.club_id == atlanta and first.via == other
        assert sum(1 for p in picks if p.club_id == atlanta) == world.defs.mls.superdraft.rounds + 1
        log = draft_trades.trade_log(conn, meta.season_id)
        assert log and log[0]["by_user"]


def test_a_pick_for_a_player(career: dict[str, Any]) -> None:
    world: World = career["world"]
    atlanta = career["atlanta"]
    with career["engine"].begin() as conn:
        meta = read_meta(conn)
        day = meta.current_date
        clubs = sorted(mls_club_ids(conn, world, meta.season_id) - {atlanta})
        mine = PickRef(meta.season_id + 1, 1, atlanta)
        # Their best player isn't for trading.
        other = clubs[0]
        best = sorted(draft_trades.protected(conn, world, other, day))[0]
        with pytest.raises(TradeRefused, match="best players"):
            draft_trades.propose(conn, world, meta, other, Side([mine]), Side(player_id=best), day)
        # A cheap squad player of some club, for next season's first-round pick.
        value = draft_trades.Valuer(conn, world, meta, day)
        made = None
        for other in clubs:
            keep = draft_trades.protected(conn, world, other, day)
            ids = [int(r.person_id) for r in conn.execute(text(
                "SELECT person_id FROM contract WHERE club_id = :c AND is_active = 1 "
                "AND kind = 'player' ORDER BY person_id"), {"c": other})]
            value.prime(ids)
            cheap = [p for p in ids if p not in keep and 0 < value.player(p) < value.pick(mine)]
            for pid in cheap:
                try:
                    made = draft_trades.propose(conn, world, meta, other, Side([mine]),
                                                Side(player_id=pid), day)
                except TradeRefused:
                    continue
                contract = owner_contract(conn, pid)
                assert contract is not None and int(contract.club_id) == atlanta
                assert draft_trades.owner(conn, mine) == other
                break
            if made:
                break
        assert made is not None, "no club would trade a squad player for a first-round pick"


def test_ai_clubs_trade_picks_among_themselves(career: dict[str, Any]) -> None:
    world: World = career["world"]
    atlanta = career["atlanta"]
    with career["engine"].begin() as conn:
        meta = read_meta(conn)
        before = len(draft_trades.trade_log(conn))
        clubs = mls_club_ids(conn, world, meta.season_id)
        total = sum(gam_held(conn, c, meta.season_id) for c in clubs)
        day = date(meta.current_date.year, 8, 20)  # one of ai_dates, in the summer window
        draft_trades.ai_trade_day(conn, world, meta, day)
        log = draft_trades.trade_log(conn)
        assert len(log) > before
        assert all(not e["by_user"] and atlanta not in (e["a"], e["b"])
                   for e in log[:len(log) - before])
        assert sum(gam_held(conn, c, meta.season_id) for c in clubs) == total  # GAM only moves
        # Every pick still has exactly one owner.
        picks = draft.picks(conn, world, meta, meta.season_id)
        assert len({(p.round, p.original_club_id) for p in picks}) == len(picks) == 30 * 3
        assert draft_trades.ai_trade_day(conn, world, meta, date(day.year, 8, 21)) == []
