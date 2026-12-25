"""Contracts running out (W4-7; docs/plans/w3-w4-finances-transfers.md, "Contracts and loans").

At each rollover, contracts that end with the season are settled:
- An AI club renews the players still in its plans: key players, starters and rotation players
  up to their age limits, and young surplus players with the potential to grow into the side.
  The new wage and length come from transfers/decisions.py, as for a signing. A key player
  whose level is well above his club's may refuse and leave.
- The user's club keeps only those the user renewed during the season (``renew``), for the
  length the user picks: 1 year up to the longest he'll sign at his age (market.yaml
  ``renewal.max_years``). He asks for the length an AI club would give him, and a higher wage
  the further the user's choice is from it (``renewal.wage_per_year_off``). The rest leave on
  30 June, as in real football. News reminds the user on 1 April, 1 May and 1 June.

Everyone who isn't renewed becomes a free agent: his contract ends, and a history row of kind
``expired`` records it. The market can sign him, and an unsigned free agent is likelier to
leave the game (world/lifecycle.py). Nothing here is random except through the career's seed.
"""

from dataclasses import dataclass, field
from datetime import date

import numpy as np
from sqlalchemy import Connection, text

from footsim.core.rng import derive_rng
from footsim.transfers.decisions import (
    Prospect,
    Role,
    contract_years,
    max_contract_years,
    player_accepts,
    wage_demand,
    wage_for_length,
)
from footsim.world.clauses import lapse_clauses
from footsim.world.college.common import COLLEGE_CONTRACT
from footsim.world.context import World
from footsim.world.finance import signing_cost_cents, weeks_left
from footsim.world.managing.profile import wage_factor
from footsim.world.market import FREE, _Market, read_players
from footsim.world.meta import CareerMeta
from footsim.world.mls import sync_clubs
from footsim.world.mls_market import filter_renewals, wage_problem
from footsim.world.money import quote_wage
from footsim.world.squads import display_name

KEY_AGE_LIMIT = 35  # a key player is kept up to this age
AGE_LIMIT = 33  # other starters and rotation players up to this one
YOUNG = 21  # a surplus player this young is kept when his potential is above the club's level
REMINDERS = {(4, 1), (5, 1), (6, 1)}  # (month, day) the user hears about expiring contracts


@dataclass(frozen=True)
class Expiring:
    """One of the user's players whose contract ends with the season, and his terms to stay."""

    player_id: int
    name: str
    age: int
    overall: int
    end_date: str
    wage_eur: int  # now, a week
    asks_eur: int  # to stay, a week, for ``years``
    years: int  # the length he wants
    willing: bool  # whether he'd sign at all
    max_years: int = 1  # the longest he'll sign
    asks_by_years: dict[int, int] = field(default_factory=dict)  # length: wage a week


def _expiring_rows(conn: Connection, season_end: date, club_id: int | None = None
                   ) -> list[tuple[int, int, int, str]]:
    """Active non-loan contracts ending by ``season_end``: (contract id, person, club, end).
    College players' aren't contracts to renew: college soccer runs its own cycle
    (world/college)."""
    where = "AND club_id = :c" if club_id is not None else ""
    return [(int(r.id), int(r.person_id), int(r.club_id), str(r.end_date)) for r in conn.execute(
        text(f"SELECT id, person_id, club_id, end_date FROM contract WHERE is_active = 1 "
             f"AND kind NOT IN ('loan', '{COLLEGE_CONTRACT}') AND end_date <= :e {where} "
             "ORDER BY id"),
        {"e": season_end.isoformat(), "c": club_id})]


class _OwnMarket(_Market):
    """The market as far as one club's own players go: what ``_terms`` asks of it for them, the
    same as the whole market's, without reading every contract in the world first (Home shows
    whose contracts are ending each time it opens)."""

    def __init__(self, conn: Connection, world: World, meta: CareerMeta, day: date,
                 season_end: date, club_id: int) -> None:
        self.conn, self.world, self.meta, self.day = conn, world, meta, day
        self.rules, self.season_end = world.defs.market, season_end
        wages: dict[int, int] = {int(r[0]): int(r[1]) for r in conn.execute(text(
            "SELECT person_id, wage_weekly_cents FROM contract WHERE is_active = 1 "
            "AND kind != 'loan' AND club_id = :c"), {"c": club_id})}
        plays_here: list[int] = list(conn.execute(text(
            "SELECT person_id FROM playing WHERE club_id = :c"), {"c": club_id}).scalars())
        p = self.players = read_players(conn, world, {*wages, *plays_here})
        self.age = (day.toordinal() - p.born) / 365.25
        self.wage = np.zeros(len(p.ids), dtype=np.int64)
        for person, cents in wages.items():
            if person in p.index:
                self.wage[p.index[person]] = cents // 100
        self.clubs = self._load_clubs(only=club_id)
        self.by_club = {club_id: {p.index[person] for person in plays_here if person in p.index}}
        self.views = {}


def _terms(market: _Market, club_id: int, k: int) -> tuple[int, int, bool]:
    """What a player asks to stay at his club: (weekly wage, years, willing)."""
    rules = market.rules
    club = market.clubs[club_id]
    going = market.going_rate(club, float(market.players.overall[k]))
    asks = wage_demand(going, float(market.wage[k]), False, rules)
    years = contract_years(float(market.age[k]), rules)
    role = market.view(club).roles.get(k, Role.SURPLUS)
    level = market.world.defs.world_build.reputation
    own_level = level.club_base + level.club_per_point * (
        float(market.players.overall[k]) - level.club_reference_overall)
    willing = True
    if role is Role.KEY and own_level - club.reputation > rules.reach:
        mood = derive_rng(market.meta.seed, "renewal", int(market.players.ids[k]),
                          market.meta.season_id).normal()
        willing = player_accepts(Prospect(
            reputation_step=club.reputation - own_level, wage_ratio=asks / max(
                float(market.wage[k]), 1.0), starts_now=True, would_start=True, listed=False,
            mood=float(mood)), rules)
    return asks, years, willing


def _is_keeper(market: _Market, k: int) -> bool:
    return str(market.players.primary[k]) == "GK"


def _keeps(market: _Market, club_id: int, k: int) -> bool:
    """Whether an AI club wants to keep a player whose contract is ending."""
    view = market.view(market.clubs[club_id])
    role = view.roles.get(k, Role.SURPLUS)
    age = float(market.age[k])
    if role is Role.KEY:
        return age <= KEY_AGE_LIMIT
    if role in (Role.STARTER, Role.ROTATION):
        return age <= AGE_LIMIT
    if _is_keeper(market, k):
        # A club keeps its best few keepers (market.yaml keepers_wanted) though only one plays:
        # its backups are kept as rotation players are, keepers playing on longer.
        p = market.players
        keepers = sorted((j for j in view.rows if _is_keeper(market, j)),
                         key=lambda j: (-float(p.in_group["GK"][j]), int(p.ids[j])))
        if k in keepers[:market.rules.keepers_wanted]:
            return age <= AGE_LIMIT + market.world.defs.lifecycle.retirement.keeper_years
    pid = int(market.players.ids[k])
    potential: int = market.conn.execute(text("SELECT pa_hidden FROM player WHERE person_id = :p"),
                                    {"p": pid}).scalar_one()
    return age <= YOUNG and potential > view.level


def settle_expiring(conn: Connection, world: World, meta: CareerMeta, last_day: date,
                    new_season_end: date) -> list[str]:
    """At the rollover (``last_day`` is the old season's last): AI clubs renew whom they want;
    everyone else whose contract ends now leaves as a free agent. Returns the user's news."""
    old_end = last_day
    rows = _expiring_rows(conn, old_end)
    if not rows:
        return []
    market = _Market(conn, world, meta, last_day, old_end)
    news: list[str] = []
    renewals, leavers = [], []
    for contract_id, person, club_id, _ in rows:
        k = market.players.index.get(person)
        if k is None or int(market.owner[k]) == FREE:
            continue
        if club_id != meta.user_club_id and club_id in market.clubs and _keeps(market, club_id, k):
            asks, years, willing = _terms(market, club_id, k)
            if willing:
                end = date(new_season_end.year + years - 1, 6, 30)
                renewals.append({"id": contract_id, "end": end.isoformat(), "wage": asks * 100})
                continue
        leavers.append((contract_id, person, club_id))
    # MLS's clubs renew only within its roster rules (world/mls.py).
    renewals, leavers = filter_renewals(conn, world, meta, last_day, renewals, leavers,
                                        {c: (p, club) for c, p, club, _ in rows})
    leavers, kept = _keep_a_squad(conn, world, market, leavers, new_season_end, renewals)
    news += kept
    if renewals:
        conn.execute(text("UPDATE contract SET end_date = :end, wage_weekly_cents = :wage "
                          "WHERE id = :id"), renewals)
    for contract_id, person, club_id in leavers:
        conn.execute(text("UPDATE contract SET is_active = 0, listed = 0 WHERE id = :id"),
                     {"id": contract_id})
        lapse_clauses(conn, person, club_id)  # a sell-on on him is worth nothing now
        conn.execute(text(
            "INSERT INTO transfer (player_id, from_club_id, to_club_id, date, season_id, kind, "
            "fee_cents, wage_weekly_cents, contract_end, by_user) VALUES (:p, :c, NULL, :d, :s, "
            "'expired', 0, 0, NULL, :u)"),
            {"p": person, "c": club_id, "d": old_end.isoformat(), "s": meta.season_id,
             "u": int(club_id == meta.user_club_id)})
        if club_id == meta.user_club_id:
            who = conn.execute(text("SELECT first_name, last_name, known_as FROM person "
                                    "WHERE id = :p"), {"p": person}).one()
            news.append(f"{display_name(who.first_name, who.last_name, who.known_as)} leaves "
                        "as his contract runs out.")
    return news


def _keep_a_squad(conn: Connection, world: World, market: _Market,
                  leavers: list[tuple[int, int, int]], new_season_end: date,
                  renewals: list[dict[str, object]]) -> tuple[list[tuple[int, int, int]],
                                                             list[str]]:
    """No club is left unable to field a side: where the leavers would take a club below the
    senior floor (``user_min_players``) or the keepers' (``user_min_keepers``), its best leavers
    (keepers first, for the keepers' floor) stay on one-year deals at the wage they ask until
    it's back at the floors. Returns the leavers who still go, and the user's news."""
    floor = world.defs.lifecycle.squads.user_min_players
    keeper_floor = world.defs.lifecycle.squads.user_min_keepers
    by_club: dict[int, list[tuple[int, int, int]]] = {}
    for leaver in leavers:
        by_club.setdefault(leaver[2], []).append(leaver)
    end = date(new_season_end.year, 6, 30).isoformat()
    going, news = [], []
    for club_id, club_leavers in sorted(by_club.items()):
        seniors = int(conn.execute(text(
            "SELECT COUNT(*) FROM contract WHERE club_id = :c AND is_active = 1 "
            "AND kind = 'player'"), {"c": club_id}).scalar_one())
        leaving_seniors = int(conn.execute(text(
            "SELECT COUNT(*) FROM contract WHERE id IN (" + ", ".join(
                str(c) for c, _, _ in club_leavers) + ") AND kind = 'player'")).scalar_one())
        short = floor - (seniors - leaving_seniors)
        index = market.players.index
        leaving = {person for _, person, _ in club_leavers}
        on_books: list[int] = list(conn.execute(text(
            "SELECT person_id FROM contract WHERE club_id = :c AND is_active = 1 "
            "AND kind = 'player'"), {"c": club_id}).scalars())
        staying = [p for p in on_books if p not in leaving]
        keepers = sum(1 for p in staying if p in index and _is_keeper(market, index[p]))
        keepers_short = keeper_floor - keepers
        ranked = sorted(club_leavers, key=lambda lv: (
            not (keepers_short > 0 and lv[1] in index and _is_keeper(market, index[lv[1]])),
            -float(market.players.overall[index[lv[1]]]) if lv[1] in index else 0.0, lv[1]))
        for contract_id, person, _ in ranked:
            k = index.get(person)
            keeper_needed = keepers_short > 0 and k is not None and _is_keeper(market, k)
            if (short > 0 or keeper_needed) and k is not None and club_id in market.clubs:
                asks, _, _ = _terms(market, club_id, k)
                renewals.append({"id": contract_id, "end": end, "wage": asks * 100})
                short -= 1
                keepers_short -= int(keeper_needed)
                if club_id == market.meta.user_club_id:
                    who = conn.execute(text("SELECT first_name, last_name, known_as FROM person "
                                            "WHERE id = :p"), {"p": person}).one()
                    news.append(f"{display_name(who.first_name, who.last_name, who.known_as)} "
                                "signs on for another year: the squad needed the numbers.")
                continue
            going.append((contract_id, person, club_id))
    return going, news


def expiring_for_user(conn: Connection, world: World, meta: CareerMeta, day: date,
                      season_end: date) -> list[Expiring]:
    """The user's players whose contracts end with this season, and what each asks to stay."""
    if meta.user_club_id is None:
        return []
    rows = _expiring_rows(conn, season_end, meta.user_club_id)
    if not rows:
        return []
    market = _OwnMarket(conn, world, meta, day, season_end, meta.user_club_id)
    cheaper = wage_factor(conn, world, meta)  # the user's way with players
    result = []
    for _, person, _, end in rows:
        k = market.players.index.get(person)
        if k is None:
            continue
        asks, years, willing = _terms(market, meta.user_club_id, k)
        asks = round(asks * cheaper)
        longest = max_contract_years(float(market.age[k]), market.rules)
        years = min(years, longest)
        # Round figures in the user's currency.
        by_years = {n: quote_wage(wage_for_length(asks, years, n, market.rules), world,
                                  meta.currency) for n in range(1, longest + 1)}
        who = conn.execute(text("SELECT first_name, last_name, known_as FROM person "
                                "WHERE id = :p"), {"p": person}).one()
        result.append(Expiring(person, display_name(who.first_name, who.last_name, who.known_as),
                               int(market.age[k]), int(market.players.overall[k]), end,
                               int(market.wage[k]), by_years[years], years, willing, longest,
                               by_years))
    return sorted(result, key=lambda e: (-e.overall, e.player_id))


class RenewalRefused(Exception):
    """Why a renewal can't happen (shown to the user)."""


def renew(conn: Connection, world: World, meta: CareerMeta, day: date, season_end: date,
          player_id: int, wage_eur: int | None = None, years: int | None = None) -> str:
    """The user renews one of their players whose contract is ending, for ``years`` (the length
    he wants if None; up to the longest he'll sign), at the wage he asks for that length (or
    more). The raise counts against this season's budget for the weeks left. Returns the
    news."""
    mine = [e for e in expiring_for_user(conn, world, meta, day, season_end)
            if e.player_id == player_id]
    if not mine:
        raise RenewalRefused("His contract isn't ending this season.")
    terms = mine[0]
    if not terms.willing:
        raise RenewalRefused(f"{terms.name} won't sign a new contract with you.")
    length = years or terms.years
    if not 1 <= length <= terms.max_years:
        raise RenewalRefused(f"{terms.name} will sign for 1 to {terms.max_years} "
                             f"{'year' if terms.max_years == 1 else 'years'}.")
    asks = terms.asks_by_years[length]
    wage = asks if wage_eur is None else wage_eur
    if wage < asks:
        raise RenewalRefused(f"{terms.name} wants at least the wage he asked.")
    raise_cents = max(0, wage - terms.wage_eur) * 100
    cost = signing_cost_cents(0, raise_cents, weeks_left(conn, meta.season_id, day))
    budget = int(conn.execute(text("SELECT transfer_budget_cents FROM club_finance "
                                   "WHERE club_id = :c"), {"c": meta.user_club_id}).scalar_one())
    if cost > budget:
        raise RenewalRefused("That's beyond the budget.")
    assert meta.user_club_id is not None
    problem = wage_problem(conn, world, meta, meta.user_club_id, player_id, wage * 100, day)
    if problem is not None:
        raise RenewalRefused(problem)
    end = date(season_end.year + length, 6, 30)
    conn.execute(text(
        "UPDATE contract SET end_date = :end, wage_weekly_cents = :wage WHERE person_id = :p "
        "AND club_id = :c AND is_active = 1 AND kind != 'loan'"),
        {"end": end.isoformat(), "wage": wage * 100, "p": player_id, "c": meta.user_club_id})
    if cost:
        conn.execute(text("UPDATE club_finance SET transfer_budget_cents = "
                          "transfer_budget_cents - :c WHERE club_id = :u"),
                     {"c": cost, "u": meta.user_club_id})
    sync_clubs(conn, world, meta, [meta.user_club_id], day)
    return f"{terms.name} signs a new contract to {end.year}."


def contract_reminders(conn: Connection, world: World, meta: CareerMeta, day: date,
                       season_end: date) -> list[str]:
    """On 1 April, 1 May and 1 June: the user's players whose contracts are about to end."""
    if (day.month, day.day) not in REMINDERS or meta.user_club_id is None:
        return []
    count = len(_expiring_rows(conn, season_end, meta.user_club_id))
    if not count:
        return []
    days = (season_end - day).days
    return [f"{count} of your players' contracts end in {days} days. Renew the ones you want on "
            "the Transfers page (Contracts); the others leave on 30 June."]

