"""More control of transfers (the user's 12 Oct backlog): clauses in a sale (sell-on and
buy-back), a loan's length, and a renewal's length. The money of every clause goes through the
ledger, and AI clubs honour and use clauses as the user does.

Skipped when the base world hasn't been built (it needs the locally downloaded EA FC 27 file,
which isn't in the repository)."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from footsim.api.app import create_app
from footsim.api.session import CareerSession
from footsim.core.paths import data_dir
from footsim.transfers.decisions import clause_discount, max_contract_years, wage_for_length
from footsim.world.clauses import NO_CLAUSES, Clauses, ai_seller_clauses
from footsim.world.context import get_world
from footsim.world.market import _Market, season_calendar_end
from footsim.world.meta import read_meta
from footsim.world.renewals import settle_expiring
from footsim.world.transfers import Move, MoveRefused, complete_move, senior_squad, validate_move

BASE_WORLD = data_dir() / "worlds" / "base-2026-27.sqlite"
pytestmark = pytest.mark.skipif(not BASE_WORLD.exists(), reason="base world not built")
UNTIL = date(2028, 6, 30)


@pytest.fixture
def game(tmp_path: Path) -> tuple[TestClient, CareerSession, int]:
    session = CareerSession(tmp_path / "saves", BASE_WORLD)
    client = TestClient(create_app(session=session, frontend=None))
    league = next(lg for lg in client.get("/api/world/leagues").json() if lg["key"] == "ENG1")
    club_id = int(league["clubs"][3]["id"])
    client.post("/api/saves/1/new", json={"club_id": club_id, "manager_name": "Dealer"})
    return client, session, club_id


def _club(conn: Connection, key: str, index: int, other_than: int = 0) -> int:
    return int(conn.execute(text(
        "SELECT m.club_id FROM club_league_membership m JOIN competition c ON c.id = "
        "m.competition_id WHERE c.key = :k AND m.club_id != :o ORDER BY m.club_id LIMIT 1 "
        "OFFSET :i"), {"k": key, "i": index, "o": other_than}).scalar_one())


def _player(conn: Connection, club_id: int, nth: int = 0) -> tuple[int, int]:
    """One of a club's players, cheapest first: (id, wage cents)."""
    row = conn.execute(text(
        "SELECT person_id, wage_weekly_cents FROM contract WHERE club_id = :c AND is_active = 1 "
        "AND kind = 'player' ORDER BY wage_weekly_cents, person_id LIMIT 1 OFFSET :n"),
        {"c": club_id, "n": nth}).one()
    return int(row.person_id), int(row.wage_weekly_cents)


def _make_room(conn: Connection, club_id: int, keep: int) -> None:
    """Release a club's cheapest players (never ``keep``) until it can sign one more: a squad
    can start a career at the limit."""
    world = get_world()
    meta = read_meta(conn)
    limit = world.defs.lifecycle.squads.max_players
    while len(senior_squad(conn, world, club_id, meta.current_date)) + 1 > limit:
        player = conn.execute(text(
            "SELECT person_id FROM contract WHERE club_id = :c AND is_active = 1 AND "
            "kind = 'player' AND person_id != :k ORDER BY wage_weekly_cents, person_id LIMIT 1"),
            {"c": club_id, "k": keep}).scalar_one()
        complete_move(conn, world, meta, Move(player, None), meta.current_date)


def _balances(conn: Connection, *clubs: int) -> dict[int, int]:
    return {c: int(conn.execute(text("SELECT balance_cents FROM club_finance WHERE club_id = :c"),
                                {"c": c}).scalar_one()) for c in clubs}


def _ledger_matches(conn: Connection) -> bool:
    """Every club's balance is the sum of its ledger."""
    return conn.execute(text(
        "SELECT COUNT(*) FROM club_finance f WHERE f.balance_cents != (SELECT COALESCE(SUM("
        "amount_cents), 0) FROM finance_ledger l WHERE l.club_id = f.club_id)")).scalar_one() == 0


def _sell(conn: Connection, player: int, buyer: int, fee: int, wage: int,
          clauses: Clauses = NO_CLAUSES) -> list[str]:
    world = get_world()
    meta = read_meta(conn)
    return complete_move(conn, world, meta, Move(player, buyer, fee, wage, date(2030, 6, 30),
                                                 clauses=clauses), meta.current_date)


def test_a_sell_on_is_paid_through_the_ledger_when_he_is_sold_on(
        game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, user = game
    with session.write() as conn:
        buyer, next_club = _club(conn, "ENG1", 0, user), _club(conn, "ENG1", 1, user)
        player, wage = _player(conn, user)
        _sell(conn, player, buyer, 2_000_000_00, wage, Clauses(sell_on_percent=20))
        before = _balances(conn, user, buyer, next_club)
        news = _sell(conn, player, next_club, 5_000_000_00, wage)
        after = _balances(conn, user, buyer, next_club)
        assert after[user] - before[user] == 1_000_000_00  # 20% of the €5M
        assert after[buyer] - before[buyer] == 4_000_000_00  # the rest of the fee
        assert after[next_club] - before[next_club] == -5_000_000_00
        assert any("sell-on" in n for n in news)
        status = conn.execute(text("SELECT status, amount_cents FROM transfer_clause")).one()
        assert (status.status, status.amount_cents) == ("paid", 1_000_000_00)
        assert _ledger_matches(conn)
        # Paid once: a third move pays nothing more.
        third = _club(conn, "ENG1", 2, user)
        before = _balances(conn, user)
        _sell(conn, player, third, 3_000_000_00, wage)
        assert _balances(conn, user) == before
    money = client.get("/api/finances").json()
    assert any(t["kind"] == "sell_on" and t["amount_eur"] == 1_000_000
               for t in money["transactions"])


def test_a_sell_on_lapses_when_he_leaves_for_nothing(
        game: tuple[TestClient, CareerSession, int]) -> None:
    _, session, user = game
    world = get_world()
    with session.write() as conn:
        buyer = _club(conn, "ENG1", 0, user)
        player, wage = _player(conn, user)
        _sell(conn, player, buyer, 1_000_000_00, wage, Clauses(sell_on_percent=30))
        meta = read_meta(conn)
        complete_move(conn, world, meta, Move(player, None), meta.current_date)  # released
        assert conn.execute(text("SELECT status FROM transfer_clause")).scalar_one() == "lapsed"


def test_clauses_are_checked_before_anything_is_written(
        game: tuple[TestClient, CareerSession, int]) -> None:
    _, session, user = game
    world = get_world()
    with session.write() as conn:
        meta = read_meta(conn)
        buyer = _club(conn, "ENG1", 0, user)
        player, wage = _player(conn, user)
        for bad in (Clauses(sell_on_percent=80),  # beyond the most
                    Clauses(buy_back_fee_cents=500_000_00, buy_back_until=UNTIL),  # < the fee
                    Clauses(buy_back_fee_cents=2_000_000_00, buy_back_until=date(2035, 6, 30))):
            with pytest.raises(MoveRefused):
                validate_move(conn, world, meta, Move(player, buyer, 1_000_000_00, wage,
                                                      date(2030, 6, 30), clauses=bad),
                              meta.current_date)


def test_the_user_buys_a_player_back(game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, user = game
    with session.write() as conn:
        buyer = _club(conn, "ENG1", 0, user)
        player, wage = _player(conn, user, nth=2)
        _sell(conn, player, buyer, 1_000_000_00, wage,
              Clauses(sell_on_percent=10, buy_back_fee_cents=2_000_000_00, buy_back_until=UNTIL))
        _make_room(conn, user, player)
    listed = client.get("/api/transfers/clauses").json()
    assert {c["kind"] for c in listed["clauses"]} == {"sell_on", "buy_back"}
    assert all(c["yours"] and c["buyer"]["id"] == buyer for c in listed["clauses"])
    clause = next(c for c in listed["clauses"] if c["kind"] == "buy_back")
    with session.read() as conn:
        before = _balances(conn, user, buyer)
    back = client.post(f"/api/transfers/clauses/{clause['id']}/buy-back").json()
    assert back["status"] == "accepted", back
    assert player in {p["id"] for p in client.get(f"/api/clubs/{user}/squad").json()}
    with session.read() as conn:
        after = _balances(conn, user, buyer)
        statuses = dict(conn.execute(text("SELECT kind, status FROM transfer_clause")).all())
        assert _ledger_matches(conn)
    # The buy-back's fee, and no sell-on paid to himself.
    assert after[user] - before[user] == -2_000_000_00
    assert after[buyer] - before[buyer] == 2_000_000_00
    assert statuses == {"buy_back": "used", "sell_on": "lapsed"}
    assert client.get("/api/transfers/clauses").json()["clauses"] == []
    again = client.post(f"/api/transfers/clauses/{clause['id']}/buy-back").json()
    assert again["status"] == "refused"


def test_an_ai_club_uses_its_buy_back_when_he_has_grown(
        game: tuple[TestClient, CareerSession, int]) -> None:
    _, session, user = game
    world = get_world()
    with session.write() as conn:
        holder, buyer = _club(conn, "ENG1", 0, user), _club(conn, "ENG2", 0)
        player, wage = conn.execute(text(  # its best-paid player: one it would want back
            "SELECT person_id, wage_weekly_cents FROM contract WHERE club_id = :c AND "
            "is_active = 1 AND kind = 'player' ORDER BY wage_weekly_cents DESC LIMIT 1"),
            {"c": holder}).one()
        # A cheap buy-back on a player its level: he's worth many times the price.
        _sell(conn, player, buyer, 100_000_00, wage,
              Clauses(buy_back_fee_cents=100_000_00, buy_back_until=UNTIL))
        _make_room(conn, holder, player)
        conn.execute(text("UPDATE transfer SET date = '2026-01-01'"))  # not "just moved"
        meta = read_meta(conn)
        market = _Market(conn, world, meta, meta.current_date, season_calendar_end(world, meta))
        club = market.clubs[holder]
        k = market.players.index[player]
        if (market.value[k] < world.defs.market.clauses.ai_buy_back_trigger * 100_000
                or market.players.overall[k] < market.view(club).level
                - world.defs.market.clauses.ai_buy_back_level_gap):
            pytest.skip("the chosen player doesn't meet the buy-back's test in this world")
        before = _balances(conn, holder, buyer)
        market.use_buy_backs(club)
        owner = conn.execute(text("SELECT club_id FROM contract WHERE person_id = :p AND "
                                  "is_active = 1 AND kind != 'loan'"), {"p": player}
                             ).scalar_one()
        assert owner == holder
        after = _balances(conn, holder, buyer)
        assert (after[holder] - before[holder], after[buyer] - before[buyer]) == (
            -100_000_00, 100_000_00)
        assert conn.execute(text("SELECT status FROM transfer_clause")).scalar_one() == "used"
        assert _ledger_matches(conn)


def test_an_ai_club_buys_back_from_the_user(
        game: tuple[TestClient, CareerSession, int]) -> None:
    _, session, user = game
    world = get_world()
    with session.write() as conn:
        holder = _club(conn, "ENG1", 0, user)
        player, wage = _player(conn, holder, nth=6)
        _make_room(conn, user, 0)
        _sell(conn, player, user, 100_000_00, wage,
              Clauses(buy_back_fee_cents=100_000_00, buy_back_until=UNTIL))
        _make_room(conn, holder, player)
        conn.execute(text("UPDATE transfer SET date = '2026-01-01'"))
        meta = read_meta(conn)
        market = _Market(conn, world, meta, meta.current_date, season_calendar_end(world, meta))
        k = market.players.index[player]
        club = market.clubs[holder]
        story = market.buy_back(club, k, conn.execute(text(
            "SELECT * FROM transfer_clause")).one())
        assert story is not None and "buy-back" in story
        owner = conn.execute(text("SELECT club_id FROM contract WHERE person_id = :p AND "
                                  "is_active = 1 AND kind != 'loan'"), {"p": player}
                             ).scalar_one()
        assert owner == holder


def test_clauses_cost_fee_and_too_many_drive_the_buyer_off(
        game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, user = game
    with session.write() as conn:
        meta = read_meta(conn)
        player = conn.execute(text(
            "SELECT person_id FROM contract WHERE club_id = :c AND is_active = 1 "
            "ORDER BY wage_weekly_cents DESC LIMIT 1"), {"c": user}).scalar_one()
        bidder = _club(conn, "ENG1", 0, user)
        offer = conn.execute(text(
            "INSERT INTO transfer_offer (player_id, bidder_club_id, owner_club_id, kind, status, "
            "fee_cents, wage_weekly_cents, years, created, expires, by_user) VALUES (:p, :b, :c, "
            "'transfer', 'pending', 1000000000, 5000000, 3, :d, '2026-08-30', 0)"),
            {"p": player, "b": bidder, "c": user, "d": meta.current_date.isoformat()}).lastrowid
    plain = client.post(f"/api/transfers/bids/{offer}/quote", json={}).json()
    assert plain["fee_eur"] == 10_000_000 and plain["discount"] == 0
    sell_on = client.post(f"/api/transfers/bids/{offer}/quote",
                          json={"sell_on_percent": 20}).json()
    assert sell_on["fee_eur"] < 10_000_000 and not sell_on["too_much"]
    greedy = {"sell_on_percent": 50, "buy_back_eur": 10_000_000, "buy_back_years": 3}
    assert client.post(f"/api/transfers/bids/{offer}/quote", json=greedy).json()["too_much"]
    refused = client.post(f"/api/transfers/bids/{offer}", json={"action": "accept", **greedy}
                          ).json()
    assert refused["status"] == "rejected" and "strings" in refused["message"]
    assert [b["id"] for b in client.get("/api/transfers/bids").json()] == [offer]  # still open
    sold = client.post(f"/api/transfers/bids/{offer}",
                       json={"action": "accept", "sell_on_percent": 20}).json()
    assert sold["status"] == "accepted" and sold["fee_eur"] == sell_on["fee_eur"], sold
    with session.read() as conn:
        clause = conn.execute(text("SELECT holder_club_id, buyer_club_id, percent FROM "
                                   "transfer_clause")).one()
    assert tuple(clause) == (user, bidder, 20)


def test_clause_costs_and_ai_clauses() -> None:
    rules = get_world().defs.market
    assert clause_discount(1e6, 0, 0, 0, rules) == 0
    assert clause_discount(1e6, 20, 0, 0, rules) == pytest.approx(0.2 * rules.clauses.sell_on_cost)
    cheap = clause_discount(1e6, 0, 1e6, 2, rules)
    dear = clause_discount(1e6, 0, 2.5e6, 2, rules)
    free = clause_discount(1e6, 0, rules.clauses.buy_back_free_ratio * 1e6, 2, rules)
    assert cheap > dear > free == 0
    assert clause_discount(1e6, 0, 1e6, 3, rules) > cheap  # longer costs more
    end, day = date(2027, 6, 30), date(2026, 7, 10)
    old = ai_seller_clauses(rules, 1, (1, 2, 3), 30, 80, 50, 10**8, end, day)
    assert not old.any  # only young players
    draws = [ai_seller_clauses(rules, 1, (i, 2, 3), 19, 80, 50, 10**8, end, day)
             for i in range(400)]
    assert draws == [ai_seller_clauses(rules, 1, (i, 2, 3), 19, 80, 50, 10**8, end, day)
                     for i in range(400)]  # keyed
    with_sell_on = [d for d in draws if d.sell_on_percent]
    with_buy_back = [d for d in draws if d.buy_back_until is not None]
    assert 0 < len(with_sell_on) < 400 and 0 < len(with_buy_back) < 400
    assert all(d.buy_back_fee_cents >= rules.clauses.buy_back_min_ratio * 10**8
               for d in with_buy_back)
    # No buy-back when selling to a club its own size.
    assert not any(ai_seller_clauses(rules, 1, (i, 2, 3), 19, 60, 58, 10**8, end, day
                                     ).buy_back_until for i in range(400))


def test_a_loan_runs_the_length_chosen(game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, user = game
    with session.write() as conn:
        meta = read_meta(conn)
        player, wage = _player(conn, user)
        conn.execute(text("UPDATE contract SET end_date = '2029-06-30' WHERE person_id = :p AND "
                          "is_active = 1"), {"p": player})
        borrower = _club(conn, "ENG4", 0)
        offer = conn.execute(text(
            "INSERT INTO transfer_offer (player_id, bidder_club_id, owner_club_id, kind, status, "
            "fee_cents, wage_weekly_cents, years, created, expires, by_user, loan_end) VALUES "
            "(:p, :b, :c, 'loan', 'pending', 0, :w, NULL, :d, '2026-08-30', 0, '2027-06-30')"),
            {"p": player, "b": borrower, "c": user, "w": wage // 2,
             "d": meta.current_date.isoformat()}).lastrowid
    bid = next(b for b in client.get("/api/transfers/bids").json() if b["id"] == offer)
    options = {o["length"]: o for o in bid["loan_options"]}
    assert bid["loan_end"] == "2027-06-30"
    assert set(options) == {"half", "season", "two_seasons"}
    assert options["half"]["end"] < options["season"]["end"] < options["two_seasons"]["end"]
    assert options["half"]["end"].startswith("2027-01")  # the winter window
    assert all(o["allowed"] for o in options.values())
    lent = client.post(f"/api/transfers/bids/{offer}",
                       json={"action": "accept", "loan_length": "half"}).json()
    assert lent["status"] == "accepted", lent
    loan = next(lo for lo in client.get("/api/transfers/loans").json()
                if lo["player"]["id"] == player)
    assert loan["end"] == options["half"]["end"]


def test_a_loan_cannot_outlast_his_contract(
        game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, user = game
    with session.write() as conn:
        meta = read_meta(conn)
        player, wage = _player(conn, user, nth=1)
        conn.execute(text("UPDATE contract SET end_date = '2027-06-30' WHERE person_id = :p AND "
                          "is_active = 1"), {"p": player})
        borrower = _club(conn, "ENG4", 1)
        offer = conn.execute(text(
            "INSERT INTO transfer_offer (player_id, bidder_club_id, owner_club_id, kind, status, "
            "fee_cents, wage_weekly_cents, years, created, expires, by_user) VALUES "
            "(:p, :b, :c, 'loan', 'pending', 0, :w, NULL, :d, '2026-08-30', 0)"),
            {"p": player, "b": borrower, "c": user, "w": wage // 2,
             "d": meta.current_date.isoformat()}).lastrowid
    bid = next(b for b in client.get("/api/transfers/bids").json() if b["id"] == offer)
    assert {o["length"]: o["allowed"] for o in bid["loan_options"]}["two_seasons"] is False
    long = client.post(f"/api/transfers/bids/{offer}",
                       json={"action": "accept", "loan_length": "two_seasons"}).json()
    assert long["status"] == "refused" and "contract" in long["message"]


def test_the_user_borrows_for_a_length(game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, user = game
    with session.write() as conn:
        _make_room(conn, user, 0)
    young = client.get("/api/market/players", params={"max_age": 21, "min_overall": 55,
                                                        "max_overall": 66}).json()["players"]
    for p in young[:30]:
        options = client.get(f"/api/transfers/loan-options/{p['id']}").json()
        assert [o["length"] for o in options] == ["half", "season", "two_seasons"]
        answer = client.post("/api/transfers/loan", json={
            "player_id": p["id"], "share": 1.0, "length": "half"}).json()
        if answer["status"] == "accepted":
            loan = next(lo for lo in client.get("/api/transfers/loans").json()
                        if lo["player"]["id"] == p["id"])
            assert loan["end"] == options[0]["end"]
            return
    pytest.skip("no club would lend in this world")


def test_the_length_of_a_renewal_sets_his_wage(
        game: tuple[TestClient, CareerSession, int]) -> None:
    client, session, user = game
    rules = get_world().defs.market
    assert wage_for_length(1000, 3, 3, rules) == 1000
    assert wage_for_length(1000, 3, 5, rules) == wage_for_length(1000, 3, 1, rules) > 1000
    assert max_contract_years(24, rules) == 5 and max_contract_years(36, rules) == 1
    squad = client.get(f"/api/clubs/{user}/squad").json()
    young = min((p for p in squad if p["age"] <= 27), key=lambda p: -p["overall"])["id"]
    with session.write() as conn:
        conn.execute(text("UPDATE contract SET end_date = '2027-06-30' WHERE person_id = :p AND "
                          "is_active = 1"), {"p": young})
    terms = next(e for e in client.get("/api/transfers/contracts").json()
                 if e["player_id"] == young)
    by_years = {int(k): v for k, v in terms["asks_by_years"].items()}
    assert set(by_years) == set(range(1, terms["max_years"] + 1))
    assert by_years[terms["years"]] == terms["asks_eur"] == min(by_years.values())
    short = 1 if terms["years"] > 1 else terms["max_years"]
    assert by_years[short] > terms["asks_eur"]
    too_long = client.post(f"/api/transfers/contracts/{young}/renew",
                           json={"years": terms["max_years"] + 1})
    assert too_long.status_code == 422 or "sign for" in too_long.json()["detail"]
    cheap = client.post(f"/api/transfers/contracts/{young}/renew",
                        json={"years": short, "wage_eur": terms["asks_eur"]})
    assert cheap.status_code == 409 and "wants at least" in cheap.json()["detail"]
    done = client.post(f"/api/transfers/contracts/{young}/renew", json={"years": short})
    assert done.status_code == 200, done.json()
    with session.write() as conn:
        end, wage = conn.execute(text("SELECT end_date, wage_weekly_cents FROM contract WHERE "
                                      "person_id = :p AND is_active = 1"), {"p": young}).one()
        assert end == f"{2027 + short}-06-30" and wage == by_years[short] * 100
        settle_expiring(conn, get_world(), read_meta(conn), date(2027, 6, 30),
                        date(2028, 6, 30))
        assert conn.execute(text("SELECT is_active FROM contract WHERE person_id = :p AND "
                                 "club_id = :u ORDER BY id DESC LIMIT 1"),
                            {"p": young, "u": user}).scalar_one() == 1
