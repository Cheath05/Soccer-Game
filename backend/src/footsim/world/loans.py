"""Loans (W4-8; docs/plans/w3-w4-finances-transfers.md, "Contracts and loans").

A loan is a contract row of kind ``loan`` at the borrowing club, beside his permanent contract
at his parent club. Its wage is the borrower's share of his wage. The ``playing`` view puts him
in the borrower's squad, and ``wage_bills`` charges each club its share. It ends on its end date,
and he's back without a write to his permanent contract.

AI clubs and the user go through the same two functions (``validate_loan``, ``start_loan``):
- the borrower's window is open;
- the borrower can pay its share for the weeks left in the season;
- the parent keeps its senior and keeper floors;
- the borrower stays within the squad limit;
- the loan ends no later than his contract;
- he isn't on loan already.

A loan runs one of three lengths (``LENGTHS``, ``loan_ends``): half a season (until the
borrower's next window opens, so he can move again then), to the season's end, or to the end of
next season. The user picks the length when lending or borrowing; an AI borrower draws one
(``ai_loan_end``, market.yaml ``loan_lengths``). The borrower's budget pays its share for the
weeks of the loan this season.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import Connection, text

from footsim.core.rng import derive_rng
from footsim.world.college.common import in_college, is_college_club
from footsim.world.context import World
from footsim.world.finance import signing_cost_cents, weeks_left
from footsim.world.international.common import in_pool
from footsim.world.meta import CareerMeta
from footsim.world.mls import sync_clubs
from footsim.world.mls_market import addition_problem
from footsim.world.squads import club_name, display_name
from footsim.world.transfers import (
    MoveRefused,
    _check_seller,
    _drop_from_lineup,
    on_loan,
    owner_contract,
    senior_squad,
    void_offers,
)
from footsim.world.windows import club_window_nation, next_window_start, window_open

LENGTHS = ("half", "season", "two_seasons")
LENGTH_NAMES = {"half": "Half a season", "season": "To the season's end",
                "two_seasons": "To the end of next season"}
HALF_MIN_DAYS = 60  # a half-season loan ends at least this long before the season's


@dataclass(frozen=True)
class Loan:
    player_id: int
    borrower_id: int
    end: date
    share: float  # of his weekly wage the borrower pays (0 to 1)
    by_user: bool = False


def season_loan_end(season_end: date, day: date) -> date:
    """The end of the season a loan made on ``day`` runs to: this one's, or next season's in the
    summer window's June."""
    year = season_end.year if (season_end - day).days > 30 else season_end.year + 1
    return date(year, 6, 30)


def loan_ends(conn: Connection, world: World, meta: CareerMeta, borrower_id: int, day: date,
              season_end: date) -> dict[str, date]:
    """The end of each length a loan to ``borrower_id`` could run from ``day``. Half a season
    is there only when the borrower's next window opens well before the season ends."""
    season = season_loan_end(season_end, day)
    ends = {}
    nation = club_window_nation(conn, borrower_id, meta.season_id)
    opens = next_window_start(world, nation, meta.season_id, day + timedelta(days=30))
    if opens is not None and opens <= season - timedelta(days=HALF_MIN_DAYS):
        ends["half"] = opens
    ends["season"] = season
    ends["two_seasons"] = date(season.year + 1, 6, 30)
    return ends


def ai_loan_end(conn: Connection, world: World, meta: CareerMeta, player_id: int,
                borrower_id: int, age: float, day: date, season_end: date) -> date:
    """The length an AI borrower asks for (a keyed draw by market.yaml ``loan_lengths``), among
    those that end with his contract or before; two seasons only for the young."""
    rules = world.defs.market.loan_lengths
    ends = loan_ends(conn, world, meta, borrower_id, day, season_end)
    owner = owner_contract(conn, player_id)
    last = owner.end_date if owner is not None else ends["season"].isoformat()
    options = [n for n in LENGTHS if n in ends and ends[n].isoformat() <= last
               and (n != "two_seasons" or age <= rules.two_seasons_max_age)]
    weights = [rules.weights[n] for n in options]
    if not options or sum(weights) <= 0:
        return ends["season"]
    draw = derive_rng(meta.seed, "loan-length", player_id, borrower_id, day.isoformat()
                      ).random() * sum(weights)
    for name, weight in zip(options, weights, strict=True):
        draw -= weight
        if draw < 0:
            return ends[name]
    return ends[options[-1]]


def loan_weeks(conn: Connection, meta: CareerMeta, day: date, end: date) -> float:
    """The weeks of a loan this season: what the borrower's budget pays its share for."""
    return max(1.0, min(weeks_left(conn, meta.season_id, day), (end - day).days / 7))


def validate_loan(conn: Connection, world: World, meta: CareerMeta, loan: Loan,
                  day: date) -> None:
    """Raise MoveRefused, with the reason, unless ``loan`` can start on ``day``."""
    alive = conn.execute(text("SELECT retired_on FROM player WHERE person_id = :p"),
                         {"p": loan.player_id}).first()
    if alive is None or alive.retired_on is not None:
        raise MoveRefused("No such player.")
    if in_college(conn, loan.player_id):
        raise MoveRefused("He plays college soccer: he can't be loaned.")
    if is_college_club(conn, loan.borrower_id):
        raise MoveRefused("College programs don't take players on loan.")
    if in_pool(conn, loan.player_id):
        raise MoveRefused("He plays at home, outside the leagues in the game.")
    owner = owner_contract(conn, loan.player_id)
    if owner is None:
        raise MoveRefused("A free agent can't be loaned: sign him instead.")
    if owner.club_id == loan.borrower_id:
        raise MoveRefused("He already belongs to that club.")
    if on_loan(conn, loan.player_id):
        raise MoveRefused("He's already out on loan.")
    if not 0.0 <= loan.share <= 1.0:
        raise MoveRefused("The borrower pays between none and all of his wage.")
    if loan.end <= day or loan.end.isoformat() > owner.end_date:
        raise MoveRefused("A loan ends after today and before his contract does.")
    nation = club_window_nation(conn, loan.borrower_id, meta.season_id)
    if not window_open(world, nation, meta.season_id, day):
        raise MoveRefused("The transfer window is closed.")
    budget = conn.execute(text("SELECT transfer_budget_cents FROM club_finance "
                               "WHERE club_id = :c"), {"c": loan.borrower_id}).scalar()
    cost = signing_cost_cents(0, round(loan.share * owner.wage_weekly_cents),
                              loan_weeks(conn, meta, day, loan.end))
    if budget is None or cost > budget:
        raise MoveRefused("That's beyond the budget.")
    if (len(senior_squad(conn, world, loan.borrower_id, day)) + 1
            > world.defs.lifecycle.squads.max_players):
        raise MoveRefused("The squad is full.")
    problem = addition_problem(conn, world, meta, loan.borrower_id, loan.player_id,
                               round(loan.share * owner.wage_weekly_cents), day, loan=True,
                               contract_weekly=owner.wage_weekly_cents)
    if problem is not None:
        raise MoveRefused(problem)
    _check_seller(conn, world, owner.club_id, loan.player_id, day)


def start_loan(conn: Connection, world: World, meta: CareerMeta, loan: Loan,
               day: date) -> str:
    """Make ``loan`` (checked first). Returns the news."""
    validate_loan(conn, world, meta, loan, day)
    owner = owner_contract(conn, loan.player_id)
    assert owner is not None
    share_cents = round(loan.share * owner.wage_weekly_cents)
    conn.execute(text(
        "INSERT INTO contract (person_id, club_id, kind, start_date, end_date, "
        "wage_weekly_cents, release_clause_cents, is_active, listed) VALUES "
        "(:p, :b, 'loan', :s, :e, :w, NULL, 1, 0)"),
        {"p": loan.player_id, "b": loan.borrower_id, "s": day.isoformat(),
         "e": loan.end.isoformat(), "w": share_cents})
    conn.execute(text(
        "INSERT INTO transfer (player_id, from_club_id, to_club_id, date, season_id, kind, "
        "fee_cents, wage_weekly_cents, contract_end, by_user) VALUES "
        "(:p, :f, :t, :d, :s, 'loan', 0, :w, :e, :u)"),
        {"p": loan.player_id, "f": owner.club_id, "t": loan.borrower_id, "d": day.isoformat(),
         "s": meta.season_id, "w": share_cents, "e": loan.end.isoformat(),
         "u": int(loan.by_user)})
    cost = signing_cost_cents(0, share_cents, loan_weeks(conn, meta, day, loan.end))
    conn.execute(text("UPDATE club_finance SET transfer_budget_cents = transfer_budget_cents "
                      "- :c WHERE club_id = :b"), {"c": cost, "b": loan.borrower_id})
    _drop_from_lineup(conn, owner.club_id, loan.player_id)
    conn.execute(text("UPDATE contract SET loan_listed = 0 WHERE id = :id"), {"id": owner.id})
    void_offers(conn, loan.player_id, keep_user_talks=loan.by_user)
    sync_clubs(conn, world, meta, [owner.club_id, loan.borrower_id], day)
    until = f"{loan.end.day} {loan.end.strftime('%B %Y')}"
    return (f"{_name(conn, loan.player_id)} joins {club_name(conn, loan.borrower_id)} on loan "
            f"from {club_name(conn, owner.club_id)} until {until}.")


def end_loans(conn: Connection, meta: CareerMeta, day: date) -> list[str]:
    """Loans whose end date has passed end: each player is back at his parent club. Returns the
    news of the user's."""
    rows = conn.execute(text(
        "SELECT l.id, l.person_id, l.club_id AS borrower, o.club_id AS parent FROM contract l "
        "JOIN contract o ON o.person_id = l.person_id AND o.is_active = 1 AND o.kind != 'loan' "
        "WHERE l.is_active = 1 AND l.kind = 'loan' AND l.end_date < :d ORDER BY l.id"),
        {"d": day.isoformat()}).all()
    news = []
    for r in rows:
        conn.execute(text("UPDATE contract SET is_active = 0 WHERE id = :id"), {"id": r.id})
        conn.execute(text(
            "INSERT INTO transfer (player_id, from_club_id, to_club_id, date, season_id, kind, "
            "fee_cents, wage_weekly_cents, contract_end, by_user) VALUES "
            "(:p, :f, :t, :d, :s, 'loan_return', 0, 0, NULL, 0)"),
            {"p": r.person_id, "f": r.borrower, "t": r.parent, "d": day.isoformat(),
             "s": meta.season_id})
        _drop_from_lineup(conn, r.borrower, r.person_id)
        if meta.user_club_id in (r.borrower, r.parent):
            news.append(f"{_name(conn, r.person_id)}'s loan at {club_name(conn, r.borrower)} "
                        "is over.")
    return news


def _name(conn: Connection, player_id: int) -> str:
    who = conn.execute(text("SELECT first_name, last_name, known_as FROM person WHERE id = :p"),
                       {"p": player_id}).one()
    return display_name(who.first_name, who.last_name, who.known_as)

