"""Clauses in a sale: sell-on and buy-back (the user's 12 Oct backlog, "more control of
transfers"; in W4's terms, docs/plans/w3-w4-finances-transfers.md).

A selling club may write two clauses into a sale (``world/transfers.py`` ``Move.clauses``):
- a **sell-on**: when the buyer sells him on, the seller (the clause's ``holder``) gets
  ``percent`` of that fee. It's paid through the ledger (kind ``sell_on``) out of the fee the
  buyer gets, and the budgets follow as for a fee (``reinvest`` of it);
- a **buy-back**: until ``until`` the holder may buy him back from the buyer for ``fee_cents``.
  The buyer can't refuse; the player signs at the wage he'd ask there. It goes through
  ``validate_move`` and ``complete_move`` like any signing (window, budget, squads).

A clause binds only the club that bought him with it. When he leaves that club, every clause on
that sale is settled: a sell-on is paid (or lapses, if he leaves for nothing), a buy-back is used
(he went back to the holder) or lapses. A buy-back past its date lapses too.

Clauses cost fee (``transfers/decisions.py`` ``clause_discount``): the buyer takes a share off
what it pays, so the seller trades money now for money later. AI sellers write clauses into some
sales of young players, to each other and to the user (keyed draws), and AI holders use their
buy-backs when the player has grown well past the price (``world/market.py``).
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import Connection, Row, text

from footsim.core.rng import derive_rng
from footsim.defs.market import MarketDef
from footsim.transfers.decisions import clause_discount
from footsim.world.context import World
from footsim.world.finance import Entry, post
from footsim.world.meta import CareerMeta
from footsim.world.money import money_text
from footsim.world.squads import club_name, display_name


@dataclass(frozen=True)
class Clauses:
    """What a seller writes into a sale. ``buy_back_until`` None: no buy-back."""

    sell_on_percent: int = 0
    buy_back_fee_cents: int = 0
    buy_back_until: date | None = None

    @property
    def any(self) -> bool:
        return self.sell_on_percent > 0 or self.buy_back_until is not None


NO_CLAUSES = Clauses()


def season_year_end(season_end: date, day: date, years: int) -> date:
    """30 June ``years`` seasons on: this season's when it has more than a month to run (as a
    contract's end, world/market.py ``_contract_end``)."""
    first = season_end.year if (season_end - day).days > 30 else season_end.year + 1
    return date(first + years - 1, 6, 30)


def buy_back_years(until: date | None, season_end: date, day: date) -> int:
    """How many seasons a buy-back runs (0: none)."""
    if until is None:
        return 0
    return max(1, until.year - season_year_end(season_end, day, 1).year + 1)


def discount(clauses: Clauses, fee_cents: int, season_end: date, day: date,
             rules: MarketDef) -> float:
    """The share the buyer takes off the fee for these clauses."""
    return clause_discount(fee_cents, clauses.sell_on_percent, clauses.buy_back_fee_cents,
                           buy_back_years(clauses.buy_back_until, season_end, day), rules)


def clause_problem(clauses: Clauses, fee_cents: int, day: date, rules: MarketDef) -> str | None:
    """Why these clauses can't go into a sale for ``fee_cents``, if they can't."""
    c = rules.clauses
    if not 0 <= clauses.sell_on_percent <= c.sell_on_max:
        return f"A sell-on is 0 to {c.sell_on_max}% of the next fee."
    if clauses.buy_back_until is not None:
        if fee_cents <= 0:
            return "A buy-back goes with a fee."
        if clauses.buy_back_until <= day:
            return "A buy-back must run beyond today."
        if clauses.buy_back_until.year - day.year > c.buy_back_max_years:
            return f"A buy-back runs {c.buy_back_max_years} seasons at most."
        if clauses.buy_back_fee_cents < c.buy_back_min_ratio * fee_cents:
            return "A buy-back costs at least what he's sold for."
    elif clauses.buy_back_fee_cents:
        return "A buy-back needs a last date."
    return None


def write_clauses(conn: Connection, transfer_id: int, player_id: int, holder: int, buyer: int,
                  clauses: Clauses) -> None:
    if clauses.sell_on_percent > 0:
        conn.execute(text(
            "INSERT INTO transfer_clause (transfer_id, player_id, holder_club_id, buyer_club_id, "
            "kind, percent, status) VALUES (:t, :p, :h, :b, 'sell_on', :pc, 'active')"),
            {"t": transfer_id, "p": player_id, "h": holder, "b": buyer,
             "pc": clauses.sell_on_percent})
    if clauses.buy_back_until is not None:
        conn.execute(text(
            "INSERT INTO transfer_clause (transfer_id, player_id, holder_club_id, buyer_club_id, "
            "kind, fee_cents, until, status) VALUES (:t, :p, :h, :b, 'buy_back', :f, :u, "
            "'active')"),
            {"t": transfer_id, "p": player_id, "h": holder, "b": buyer,
             "f": clauses.buy_back_fee_cents, "u": clauses.buy_back_until.isoformat()})


def settle_clauses(conn: Connection, world: World, meta: CareerMeta, player_id: int,
                   seller: int, to_club: int | None, seller_cash_cents: int, transfer_id: int,
                   day: date) -> list[str]:
    """He leaves ``seller`` (to ``to_club``; None: released): the clauses of the sale that
    brought him there are settled. A sell-on is paid out of the cash the seller gets (unless he
    goes back to its holder, or for nothing). Returns news for the user's club."""
    rows = conn.execute(text(
        "SELECT * FROM transfer_clause WHERE player_id = :p AND buyer_club_id = :s "
        "AND status = 'active' ORDER BY id"), {"p": player_id, "s": seller}).all()
    news = []
    for r in rows:
        status, amount = "lapsed", None
        if r.kind == "sell_on":
            if to_club is not None and to_club != r.holder_club_id and seller_cash_cents > 0:
                amount = round(seller_cash_cents * r.percent / 100)
                status = "paid"
        elif to_club == r.holder_club_id and r.until >= day.isoformat():
            status = "used"
        conn.execute(text(
            "UPDATE transfer_clause SET status = :st, settled_transfer_id = :t, amount_cents = :a "
            "WHERE id = :id"), {"st": status, "t": transfer_id, "a": amount, "id": r.id})
        if not amount:
            continue
        post(conn, day, meta.season_id, [Entry(seller, "sell_on", -amount, transfer_id),
                                         Entry(r.holder_club_id, "sell_on", amount, transfer_id)])
        reinvest = round(world.defs.finance.reinvest * amount)
        conn.execute(text(
            "UPDATE club_finance SET transfer_budget_cents = transfer_budget_cents + :change "
            "WHERE club_id = :club"), [{"club": seller, "change": -reinvest},
                                       {"club": r.holder_club_id, "change": reinvest}])
        money = money_text(amount / 100, world, meta.currency)
        name = _name(conn, player_id)
        if r.holder_club_id == meta.user_club_id:
            news.append(f"Your {r.percent}% sell-on on {name} earns you {money} from "
                        f"{club_name(conn, seller)}.")
        elif seller == meta.user_club_id:
            news.append(f"{club_name(conn, r.holder_club_id)} get {money} of the fee: their "
                        f"{r.percent}% sell-on on {name}.")
    return news


def lapse_clauses(conn: Connection, player_id: int, club_id: int) -> None:
    """He has left ``club_id`` other than by a move (his contract ran out): its clauses lapse."""
    conn.execute(text("UPDATE transfer_clause SET status = 'lapsed' WHERE player_id = :p AND "
                      "buyer_club_id = :c AND status = 'active'"), {"p": player_id, "c": club_id})


def live_clauses_sql(where: str) -> str:
    """Active clauses still binding: the player still belongs to the buyer, and a buy-back
    hasn't run out (``:d`` the day). ``where`` narrows them."""
    return ("SELECT tc.* FROM transfer_clause tc JOIN contract k ON k.person_id = tc.player_id "
            "AND k.is_active = 1 AND k.kind != 'loan' AND k.club_id = tc.buyer_club_id "
            "WHERE tc.status = 'active' AND (tc.kind != 'buy_back' OR tc.until >= :d) AND "
            + where + " ORDER BY tc.id")


def buy_back_clause(conn: Connection, clause_id: int, day: date) -> Row[object] | None:
    return conn.execute(text(live_clauses_sql("tc.id = :id AND tc.kind = 'buy_back'")),
                        {"id": clause_id, "d": day.isoformat()}).first()


def ai_seller_clauses(rules: MarketDef, seed: int, keys: tuple[object, ...], age: float,
                      seller_reputation: float, buyer_reputation: float, fee_cents: int,
                      season_end: date, day: date) -> Clauses:
    """The clauses an AI club writes into a sale of a young player (keyed draws): sometimes a
    sell-on, and a buy-back when it's selling to a much smaller club. None for older players."""
    c = rules.clauses
    if age > c.ai_max_age or fee_cents <= 0:
        return NO_CLAUSES
    rng = derive_rng(seed, "sale-clauses", *keys)
    sell_on = 0
    if rng.random() < c.ai_sell_on_chance:
        low, high = c.ai_sell_on_percent
        steps = list(range(low, high + 1, c.sell_on_step)) or [low]
        sell_on = int(steps[int(rng.integers(len(steps)))])
    until, buy_back_fee = None, 0
    if (seller_reputation - buyer_reputation >= c.ai_buy_back_gap
            and rng.random() < c.ai_buy_back_chance):
        years = int(rng.integers(c.ai_buy_back_years[0], c.ai_buy_back_years[1] + 1))
        ratio = float(rng.uniform(*c.ai_buy_back_ratio))
        until = season_year_end(season_end, day, years)
        buy_back_fee = round_fee(ratio * fee_cents)
    return Clauses(sell_on, buy_back_fee, until)


def round_fee(cents: float) -> int:
    """A clause's fee in round figures: to €10K (cents)."""
    step = 1_000_000
    return max(step, int(-(-cents // step)) * step)


def _name(conn: Connection, player_id: int) -> str:
    who = conn.execute(text("SELECT first_name, last_name, known_as FROM person WHERE id = :p"),
                       {"p": player_id}).one()
    return display_name(who.first_name, who.last_name, who.known_as)
