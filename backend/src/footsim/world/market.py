"""The AI transfer market (W4-5; docs/plans/w3-w4-finances-transfers.md, "The AI market").

Every club but the user's buys and sells in its own country's transfer windows, by the rules
in transfers/decisions.py. It moves players through world/transfers.py like everyone else.
- **When:** a club looks at the market every few days of its window, on its own phase, and
  more often in the last week.
- **What for:** needs from its formation (a missing starter, thin cover, a weak or ageing
  starter), most urgent first.
- **Whom:** the best affordable players for the need, anywhere, free agents included, from
  one snapshot of the market a day.
- **How:** the seller's answer, then the player's, then the move.

On its first look in a window a club lists its surplus, and a club in trouble lists its
best-paid spare players. Everything is keyed to the career's seed, so a career run twice trades
the same way. The user's club and players are left out here: W4-6 brings them in, as offers.
"""

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Any
from weakref import WeakKeyDictionary

import numpy as np
import numpy.typing as npt
from sqlalchemy import Connection, Engine, select, text, update

from footsim.core.rng import derive_rng
from footsim.defs.calendar import DateRange
from footsim.defs.finance import WageLevel
from footsim.defs.formations import FormationDef
from footsim.defs.positions import PositionGroup
from footsim.domain.attributes import ATTRIBUTES
from footsim.persistence.schema import transfer_offer
from footsim.transfers.decisions import (
    Haggle,
    Prospect,
    Role,
    asking_price,
    buyer_ceiling,
    clauses_too_much,
    club_level,
    contract_years,
    free_agent_accepts,
    haggle,
    opening_bid,
    player_accepts,
    reservation_price,
    seller_answer,
    squad_roles,
    wage_demand,
)
from footsim.transfers.valuation import values_eur
from footsim.world.clauses import (
    NO_CLAUSES,
    Clauses,
    ai_seller_clauses,
    buy_back_clause,
    discount,
    live_clauses_sql,
    round_fee,
    season_year_end,
)
from footsim.world.college.common import IN_COLLEGE_SQL
from footsim.world.context import AI_FORMATIONS, World
from footsim.world.finance import wage_bills, weeks_left
from footsim.world.international.common import IN_POOL_SQL
from footsim.world.loans import Loan, ai_loan_end, loan_ends, season_loan_end, start_loan
from footsim.world.managing.profile import wage_factor
from footsim.world.meta import CareerMeta, players_epoch
from footsim.world.mls import WEEKS, figures
from footsim.world.mls_market import addition_problem, fee_split
from footsim.world.money import money_text, quote, quote_wage
from footsim.world.squads import display_name
from footsim.world.transfers import Move, MoveRefused, complete_move, seller_refusal
from footsim.world.windows import club_window_nation, open_window

META_KEY = "market_day"  # the last day the market ran (after_day may run a day twice)
FAMILIAR = 15  # familiarity (0-20) at which a player can play a position
GROUPS = [g.value for g in PositionGroup]
FREE = -1  # the owner of a free agent


# --- what changes only monthly: ratings and positions -----------------------------------


@dataclass
class _Players:
    """Every active player's ratings and positions (they change on the 1st of the month)."""

    ids: npt.NDArray[np.int64]
    index: dict[int, int]
    in_group: dict[str, npt.NDArray[np.float64]]  # his overall in each position group
    can_play: dict[str, npt.NDArray[np.bool_]]  # familiar with a position in the group
    primary: npt.NDArray[np.str_]  # his best position's group
    overall: npt.NDArray[np.float64]  # in his best position's group
    birth: list[str]
    premium: npt.NDArray[np.float64]
    reputation: npt.NDArray[np.float64]
    born: npt.NDArray[np.int64]  # his birth date's ordinal (ages are worked out from it)
    # The same as plain lists, for squads' Python loops (``_Market.view``).
    id_list: list[int] = field(default_factory=list)
    rating_list: dict[str, list[float]] = field(default_factory=dict)
    able_list: dict[str, list[bool]] = field(default_factory=dict)
    primary_list: list[str] = field(default_factory=list)
    # Each group's players who can play in it (rows, ascending), and their overalls there.
    able_rows: dict[str, npt.NDArray[np.intp]] = field(default_factory=dict)
    able_rating: dict[str, npt.NDArray[np.float64]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.able_rows = {g: np.nonzero(a)[0] for g, a in self.can_play.items()}
        self.able_rating = {g: self.in_group[g][rows] for g, rows in self.able_rows.items()}
        self.id_list = self.ids.tolist()
        self.rating_list = {g: a.tolist() for g, a in self.in_group.items()}
        self.able_list = {g: a.tolist() for g, a in self.can_play.items()}
        self.primary_list = [str(g) for g in self.primary]


# The latest _Players for each open database, by players_epoch (world/meta.py): every writer of
# the columns read here bumps the epoch in the save itself, so a cache filled before a change,
# here or in another process, is never used. The date and counts are a second guard. The epoch
# counts changes along one line of play, so it can't tell two lines apart; but each opening of
# a save (a load, a new career, a sim worker's job) is its own Engine, so another line of play
# never finds this one's players. A write that rolls back forgets what it may have cached.
_CACHE: WeakKeyDictionary[Engine, tuple[tuple[Any, ...], _Players]] = WeakKeyDictionary()


def forget_players(engine: Engine) -> None:
    """Drop the players cached for ``engine``: a write to it rolled back."""
    _CACHE.pop(engine, None)


def _matched(players: _Players, rows: Sequence[Sequence[Any]]
             ) -> tuple[npt.NDArray[np.int64], list[Sequence[Any]]]:
    """The market's players among ``rows`` (a player's id first): their rows in the market,
    and those rows, in order. Others (college and pool players, the retired) are left out."""
    row_of = players.index.get
    kept = [(k, r) for r in rows if (k := row_of(r[0])) is not None]
    return np.array([k for k, _ in kept], dtype=np.int64), [r for _, r in kept]


def _players(conn: Connection, world: World, meta: CareerMeta, day: date) -> _Players:
    count, top = conn.execute(text(
        "SELECT COUNT(*), MAX(person_id) FROM player WHERE retired_on IS NULL")).one()
    key = (meta.seed, meta.season_id, day.year, day.month, count, top, players_epoch(conn))
    cached = _CACHE.get(conn.engine)
    if cached is not None and cached[0] == key:
        return cached[1]
    players = read_players(conn, world)
    _CACHE[conn.engine] = (key, players)
    return players


def read_players(conn: Connection, world: World, only: Iterable[int] | None = None,
                 college: bool = False) -> _Players:
    """Every active player of the market's (``only``: those of these), read from the save, or
    every ``college`` player instead."""
    marks = "" if only is None else ", ".join(str(int(i)) for i in only) or "NULL"
    which = f"AND p.person_id IN ({marks}) " if marks else ""
    # College players are outside the market until they turn pro (world/college), and the
    # made-up home-based players of national teams always are (world/international): leaving
    # them out here keeps them out of every club's view, search and offer, and the cache smaller.
    where = "IN" if college else "NOT IN"
    result = conn.execute(text(
        "SELECT p.person_id AS id, pe.birth_date AS birth, p.reputation AS reputation, "
        f"COALESCE(p.value_premium, 0) AS premium, {', '.join(f'a.{a}' for a in ATTRIBUTES)} "
        "FROM player p "
        "JOIN person pe ON pe.id = p.person_id JOIN player_attr a ON a.player_id = p.person_id "
        f"WHERE p.retired_on IS NULL AND p.person_id {where} ({IN_COLLEGE_SQL}) "
        f"AND p.person_id NOT IN ({IN_POOL_SQL}) {which}"
        "ORDER BY p.person_id"))
    rows = result.all()
    ids = np.array([r.id for r in rows], dtype=np.int64)
    index = {int(i): n for n, i in enumerate(ids)}
    attrs = np.array([r[4:] for r in rows], dtype=float).reshape(-1, len(ATTRIBUTES))
    by_group = world.model.group_overalls(attrs)
    in_group = {g.value: np.asarray(by_group[g], dtype=float) for g in PositionGroup}
    can_play = {g: np.zeros(len(ids), dtype=bool) for g in GROUPS}
    best: dict[int, tuple[int, str]] = {}
    group_of = {key: p.group.value for key, p in world.defs.positions.items()}
    for player_id, position, familiarity in conn.execute(text(
            "SELECT player_id, position, familiarity FROM player_position "
            f"{f'WHERE player_id IN ({marks}) ' if marks else ''}ORDER BY player_id, position")):
        n = index.get(int(player_id))
        if n is None:
            continue
        group = group_of[position]
        if familiarity >= FAMILIAR:
            can_play[group][n] = True
        if player_id not in best or familiarity > best[player_id][0]:
            best[player_id] = (familiarity, group)
    primary = np.array([best.get(int(i), (0, "CM"))[1] for i in ids])
    for n, g in enumerate(primary):
        can_play[str(g)][n] = True
    overall = np.array([in_group[str(g)][n] for n, g in enumerate(primary)], dtype=float)
    births = [r.birth for r in rows]
    return _Players(ids, index, in_group, can_play, primary, np.round(overall),
                    births, np.array([r.premium for r in rows], dtype=float),
                    np.array([r.reputation for r in rows], dtype=float),
                    np.array([date.fromisoformat(b).toordinal() for b in births],
                             dtype=np.int64))


# --- clubs ----------------------------------------------------------------------------


@dataclass
class _Club:
    id: int
    reputation: float
    nation: str
    league: str | None  # its league's key this season; None outside the game's leagues
    wage_level: WageLevel
    formation: FormationDef
    budget: int  # euros, for fees and new wages this season
    balance: int
    bill: int  # weekly wages, euros
    capacity: int  # the weekly wages its income supports, euros
    signed: int = 0  # this window
    sold: int = 0
    minimum_wage: float = 0.0  # the least it pays a week, euros (MLS's senior minimum there)
    mls: bool = False  # it plays under MLS's roster rules (world/mls.py)

    @property
    def distressed(self) -> bool:
        return self.balance < 0 or self.bill > 1.2 * self.capacity


@dataclass
class _Need:
    group: str
    kind: str  # short | upgrade | depth | succession | improve
    urgency: float
    low: float  # the overall wanted, in the group
    high: float
    beat: float  # the overall to beat (the starter he'd replace), or 0
    max_age: float


@dataclass
class _View:
    """A club's squad, as the market sees it on the day."""

    rows: list[int]
    starters: dict[str, list[int]]
    level: float
    roles: dict[int, Role]
    cover: dict[str, int] = field(default_factory=dict)


class _Market:
    def __init__(self, conn: Connection, world: World, meta: CareerMeta, day: date,
                 season_end: date) -> None:
        self.conn, self.world, self.meta, self.day = conn, world, meta, day
        self.rules = world.defs.market
        self.season_end = season_end
        self.weeks_left = max(1.0, (season_end - day).days / 7)
        self.players = _players(conn, world, meta, day)
        p = self.players
        n = len(p.ids)
        self.owner = np.full(n, FREE, dtype=np.int64)
        self.wage = np.zeros(n, dtype=np.int64)  # euros a week (a free agent's last)
        self.years_left = np.zeros(n, dtype=float)
        self.listed = np.zeros(n, dtype=bool)
        self.loan_listed = np.zeros(n, dtype=bool)  # the user's players up for loan
        self.moved = np.zeros(n, dtype=bool)
        self.plays_for = np.full(n, FREE, dtype=np.int64)  # where he plays (on loan: there)
        self.on_loan = np.zeros(n, dtype=bool)
        # Read in bulk: the market looks at every player on every day of a window.
        ks, rows = _matched(p, conn.execute(text(
            "SELECT person_id, club_id, wage_weekly_cents, end_date, listed, loan_listed "
            "FROM contract "
            "WHERE is_active = 1 AND kind != 'loan'")).all())
        if rows:
            self.owner[ks] = [r[1] for r in rows]
            self.wage[ks] = np.array([r[2] for r in rows], dtype=np.int64) // 100
            days = (np.array([r[3] for r in rows], dtype="datetime64[D]")
                    - np.datetime64(day.isoformat(), "D")).astype(np.int64)
            self.years_left[ks] = np.maximum(0.0, days / 365.25)
            self.listed[ks] = [bool(r[4]) for r in rows]
            self.loan_listed[ks] = [bool(r[5]) for r in rows]
        last_wage: dict[int, int] = {}
        for pid, cents in conn.execute(text(
                "SELECT person_id, wage_weekly_cents FROM contract k WHERE is_active = 0 "
                "AND NOT EXISTS (SELECT 1 FROM contract a WHERE a.person_id = k.person_id "
                "AND a.is_active = 1) ORDER BY end_date, id")):
            last_wage[int(pid)] = cents // 100  # the last one wins
        ks, rows = _matched(p, list(last_wage.items()))
        if rows:
            self.wage[ks] = [r[1] for r in rows]
        since = (day - timedelta(days=self.rules.moved_rest_days)).isoformat()
        ks, _ = _matched(p, conn.execute(text("SELECT player_id FROM transfer WHERE date > :d"),
                                         {"d": since}).all())
        self.moved[ks] = True
        self.age = (day.toordinal() - p.born) / 365.25
        self.clubs = self._load_clubs()
        # His market's reputation: his club's, or a free agent's own.
        rep = np.array([self.clubs[int(o)].reputation if int(o) in self.clubs else np.nan
                        for o in np.unique(self.owner)], dtype=float)
        rep = rep[np.searchsorted(np.unique(self.owner), self.owner)]
        self.market_rep = np.where(np.isnan(rep), p.reputation, rep)
        self.value = values_eur(world.defs.valuation, p.overall, self.age, p.primary == "GK",
                                self.market_rep, p.premium).astype(np.int64)
        ks, rows = _matched(p, conn.execute(text(
            "SELECT person_id, club_id, kind FROM playing")).all())
        if rows:
            self.plays_for[ks] = [r[1] for r in rows]
            self.on_loan[ks] = [r[2] == "loan" for r in rows]
        # A squad, as needs and roles see it, is who plays there (W4-8).
        self.by_club: dict[int, set[int]] = {}
        playing = np.nonzero(self.plays_for != FREE)[0]
        for k, o in zip(playing.tolist(), self.plays_for[playing].tolist(), strict=True):
            self.by_club.setdefault(o, set()).add(k)
        self.views: dict[int, _View] = {}
        # The transfers before today's first deal, counted once (``counts``).
        self.last_transfer = int(conn.execute(text(
            "SELECT COALESCE(MAX(id), 0) FROM transfer")).scalar_one())
        self.counted: dict[str, tuple[dict[int, int], dict[int, int]]] = {}

    # --- loading -----------------------------------------------------------------------

    def _load_clubs(self, only: int | None = None) -> dict[int, _Club]:
        world, season = self.world, self.meta.season_id
        leagues = {int(r.club_id): str(r.key) for r in self.conn.execute(text(
            "SELECT m.club_id, c.key FROM club_league_membership m JOIN competition c "
            "ON c.id = m.competition_id WHERE m.season_id = :s"), {"s": season})}
        formations = {int(r.club_id): str(r.formation) for r in self.conn.execute(text(
            "SELECT club_id, formation FROM tactic"))}
        bills = {club: bill // 100 for club, bill in wage_bills(self.conn, only).items()}
        # MLS's clubs pay at least its senior minimum (world/mls.py).
        mls = {int(r.club_id) for r in self.conn.execute(text(
            "SELECT club_id FROM mls_club_season WHERE season_id = :s"), {"s": season})}
        mls_minimum = figures(world).senior_minimum / 100 / WEEKS
        floor = world.defs.wage_levels.minimum_weekly_wage
        clubs = {}
        for r in self.conn.execute(text(
                "SELECT c.id, c.reputation, c.source_league, n.code AS nation, "
                "f.transfer_budget_cents AS budget, f.balance_cents AS balance, "
                "f.wage_budget_cents AS capacity FROM club c "
                "JOIN club_finance f ON f.club_id = c.id LEFT JOIN nation n ON n.id = c.nation_id "
                f"{'WHERE c.id = :only' if only is not None else ''} ORDER BY c.id"),
                {} if only is None else {"only": only}):
            league = leagues.get(int(r.id))
            source = (world.defs.leagues[league].source_leagues[:1] if league else []) or [
                r.source_league or ""]
            formation = world.defs.formations.get(formations.get(int(r.id), AI_FORMATIONS[-1]))
            clubs[int(r.id)] = _Club(
                id=int(r.id), reputation=float(r.reputation),
                nation=world.defs.leagues[league].nation if league else str(r.nation or ""),
                league=league, wage_level=world.defs.wage_levels.for_league(source[0]),
                formation=formation or world.defs.formations[AI_FORMATIONS[-1]],
                budget=int(r.budget) // 100, balance=int(r.balance) // 100,
                bill=bills.get(int(r.id), 0), capacity=int(r.capacity) // 100,
                minimum_wage=max(floor, mls_minimum) if int(r.id) in mls else floor,
                mls=int(r.id) in mls)
        return clubs

    def counts(self, club: _Club, window: DateRange) -> None:
        """The club's signings and sales this window. What was done before today is counted
        once a day for every club (``_window_counts``), and today's deals as they come."""
        start = window.start.isoformat()
        signed, sold = self._window_counts(start)
        today_signed, today_sold = self.conn.execute(text(
            "SELECT SUM(to_club_id = :c), SUM(from_club_id = :c) FROM transfer "
            "WHERE id > :last AND date >= :d AND kind IN ('transfer', 'free')"),
            {"c": club.id, "d": start, "last": self.last_transfer}).one()
        club.signed = signed.get(club.id, 0) + int(today_signed or 0)
        club.sold = sold.get(club.id, 0) + int(today_sold or 0)

    def _window_counts(self, start: str) -> tuple[dict[int, int], dict[int, int]]:
        """Each club's signings and sales from ``start`` up to today's first deal."""
        if start not in self.counted:
            signed: dict[int, int] = {}
            sold: dict[int, int] = {}
            for to_club, from_club in self.conn.execute(text(
                    "SELECT to_club_id, from_club_id FROM transfer WHERE id <= :last "
                    "AND date >= :d AND kind IN ('transfer', 'free')"),
                    {"d": start, "last": self.last_transfer}):
                if to_club is not None:
                    signed[int(to_club)] = signed.get(int(to_club), 0) + 1
                if from_club is not None:
                    sold[int(from_club)] = sold.get(int(from_club), 0) + 1
            self.counted[start] = (signed, sold)
        return self.counted[start]

    # --- a squad as the market sees it ---------------------------------------------------

    def demand(self, club: _Club) -> dict[str, int]:
        result: dict[str, int] = {}
        for slot in club.formation.slots:
            group = self.world.defs.positions[slot.position].group.value
            result[group] = result.get(group, 0) + 1
        return result

    def view(self, club: _Club) -> _View:
        if club.id in self.views:
            return self.views[club.id]
        p = self.players
        ids, rating, able = p.id_list, p.rating_list, p.able_list
        rows = sorted(self.by_club.get(club.id, set()), key=lambda k: ids[k])
        demand = self.demand(club)
        taken: set[int] = set()
        starters: dict[str, list[int]] = {}
        for group in GROUPS:  # keepers first, then back to front
            in_group, can = rating[group], able[group]
            fit = [k for k in rows if k not in taken and can[k]]
            fit.sort(key=lambda k: (-in_group[k], ids[k]))
            starters[group] = fit[:demand.get(group, 0)]
            taken.update(starters[group])
        level = club_level([rating[g][k] for g, ks in starters.items() for k in ks])
        lists: dict[str, list[tuple[int, float]]] = {}
        home = {k: g for g, ks in starters.items() for k in ks}
        for k in rows:
            group = home.get(k, p.primary_list[k])
            lists.setdefault(group, []).append((ids[k], rating[group][k]))
        by_id = squad_roles(lists, demand, level, self.rules)
        roles = {k: by_id[ids[k]] for k in rows}
        cover = {g: sum(1 for k in rows if k not in taken and able[g][k]) for g in GROUPS}
        result = _View(rows, starters, level, roles, cover)
        self.views[club.id] = result
        return result

    def needs(self, club: _Club) -> list[_Need]:
        p, rules = self.players, self.rules
        view = self.view(club)
        demand = self.demand(club)
        result = []
        for group in GROUPS:
            wanted = demand.get(group, 0)
            if not wanted:
                continue
            starters = view.starters[group]
            up_low, up_high = view.level + rules.upgrade_band[0], view.level + rules.upgrade_band[1]
            if len(starters) < wanted:
                result.append(_Need(group, "short", 1.0, up_low - rules.weak_gap, up_high, 0.0,
                                    33.0))
                continue
            weakest = min(float(p.in_group[group][k]) for k in starters)
            if weakest < view.level - rules.weak_gap:
                result.append(_Need(group, "upgrade", min(1.0, (view.level - weakest) / 10),
                                    max(up_low - rules.weak_gap, weakest + rules.min_improvement),
                                    up_high, weakest, 31.0))
            spare = (rules.keepers_wanted - 1 if group == "GK"
                     else wanted * (rules.depth_per_slot - 1))
            if view.cover.get(group, 0) < spare and len(view.rows) < rules.squad_max:
                result.append(_Need(group, "depth", 0.3 + 0.1 * (spare - view.cover[group]),
                                    view.level + rules.depth_band[0],
                                    view.level + rules.depth_band[1], 0.0, 33.0))
            for k in starters:
                if self.age[k] < rules.ageing_from:
                    continue
                heir = any(self.age[j] < 30 and p.can_play[group][j]
                           and p.in_group[group][j] >= p.in_group[group][k] - 3
                           for j in view.rows if j != k)
                if not heir:
                    result.append(_Need(group, "succession", 0.25, up_low - rules.weak_gap,
                                        up_high, 0.0, 27.0))
                    break
        if club.budget > 0 and not any(n.kind in ("short", "upgrade") for n in result):
            # Nothing is missing: a club with money to spend still looks to improve its
            # weakest starter (ambition, not need).
            weakest_group, weakest = min(
                ((g, min(float(p.in_group[g][k]) for k in view.starters[g]))
                 for g in GROUPS if view.starters.get(g)), key=lambda gw: gw[1] - view.level)
            result.append(_Need(weakest_group, "improve", rules.improve_urgency,
                                weakest + rules.min_improvement,
                                view.level + rules.upgrade_band[1], weakest, 30.0))
        return sorted(result, key=lambda n: (-n.urgency, GROUPS.index(n.group)))

    # --- buying ---------------------------------------------------------------------------

    def going_rate(self, club: _Club, overall: float) -> float:
        return max(club.minimum_wage, club.wage_level.wage_for(overall))

    def candidates(self, club: _Club, need: _Need, user_club: int | None) -> list[int]:
        p, rules = self.players, self.rules
        rating = p.in_group[need.group]
        # Only those who can play in the group are looked at (rows stay in ascending order).
        able, in_group = p.able_rows[need.group], p.able_rating[need.group]
        mask = ((self.owner[able] != club.id) & ~self.moved[able] & ~self.on_loan[able]
                & (in_group >= need.low) & (in_group <= need.high)
                & (self.age[able] <= need.max_age))
        if need.beat:
            mask &= in_group >= need.beat + rules.min_improvement
        rows = able[mask]
        if not len(rows):
            return []
        reachable = (self.owner[rows] == FREE) | self.listed[rows] | (
            self.market_rep[rows] <= club.reputation + rules.reach)
        rows = rows[reachable]
        if not len(rows):
            return []
        free = self.owner[rows] == FREE
        fee = np.where(free, 0.0, self.value[rows] * np.where(self.listed[rows], 0.9, 1.25))
        level = club.wage_level
        going = np.maximum(club.minimum_wage,
                           level.reference_wage * level.per_point ** (
                               p.overall[rows] - level.reference_overall))
        wage = np.where(free, going * rules.free_agent_discount,
                        np.maximum(going, self.wage[rows] * rules.move_raise))
        cost = fee + wage * self.weeks_left
        share = 1.0 if need.kind == "short" else rules.max_deal_share
        affordable = ((cost <= club.budget * share)
                      & (wage <= club.capacity * rules.max_wage_share))
        if need.kind != "short":
            affordable &= club.bill + wage <= club.capacity * (1 + rules.wage_slack)
        rows, cost, free = rows[affordable], cost[affordable], free[affordable]
        if not len(rows):
            return []
        score = (rating[rows] - (need.beat or need.low) + 0.3 * np.maximum(0.0, 24 - self.age[rows])
                 - 4.0 * cost / max(club.budget, 1) + np.where(free & (need.kind == "depth"), 2.0,
                                                               0.0))
        order = np.lexsort((p.ids[rows], -score))  # the best first; equals by id
        return [int(rows[i]) for i in order[:rules.candidates_per_need]]

    def attempt(self, club: _Club, need: _Need, k: int, window: DateRange) -> str | None:
        """Try to sign the player at row ``k`` for ``need``. Returns the news, or None."""
        p, rules, meta = self.players, self.rules, self.meta
        player_id = int(p.ids[k])
        owner = int(self.owner[k])
        going = self.going_rate(club, float(p.overall[k]))
        if owner == FREE:
            level = self.world.defs.world_build.reputation
            own_level = level.club_base + level.club_per_point * (
                float(p.overall[k]) - level.club_reference_overall)
            if not free_agent_accepts(club.reputation, own_level, rules):
                return None
            fee = 0
            wage = wage_demand(going, None, True, rules)
        elif owner == meta.user_club_id:
            return self.bid_for_user(club, need, k, window)
        else:
            seller = self.clubs.get(owner)
            if seller is None or seller.sold >= rules.max_out:
                return None
            role = self.view(seller).roles.get(k, Role.SURPLUS)
            ask = asking_price(float(self.value[k]), role, float(self.years_left[k]),
                               bool(self.listed[k]), seller.distressed, rules)
            eagerness = derive_rng(meta.seed, "market-bid", self.day.isoformat(), club.id,
                                   player_id).uniform(*rules.bid_eagerness)
            bid = opening_bid(float(self.value[k]), eagerness)
            answer = seller_answer(bid, ask, rules)
            if answer.kind == "reject" and rules.ai_rebid:
                # Turned down, the buyer comes back once, as far as it would go.
                better = min(ask, buyer_ceiling(float(self.value[k]), need.urgency, rules))
                if better > bid:
                    answer = seller_answer(better, ask, rules)
            if answer.kind == "reject":
                return None
            fee = answer.fee
            if fee > buyer_ceiling(float(self.value[k]), need.urgency, rules):
                return None
            wage = wage_demand(going, float(self.wage[k]), False, rules)
            mood = derive_rng(meta.seed, "market-mood", player_id, club.id,
                              window.start.isoformat()).normal()
            prospect = Prospect(
                reputation_step=club.reputation - seller.reputation,
                wage_ratio=wage / max(float(self.wage[k]), 1.0),
                starts_now=role in (Role.KEY, Role.STARTER),
                would_start=need.kind in ("short", "upgrade", "succession", "improve"),
                listed=bool(self.listed[k]), mood=float(mood))
            if not player_accepts(prospect, rules):
                return None
        clauses = NO_CLAUSES
        if owner != FREE:
            # A seller may write clauses into a young player's sale, and takes less for them.
            clauses = ai_seller_clauses(
                rules, meta.seed, (player_id, owner, club.id, self.day.isoformat()),
                float(self.age[k]), self.clubs[owner].reputation, club.reputation, fee * 100,
                self.season_end, self.day)
            if clauses.any:
                fee = round(fee * (1 - discount(clauses, fee * 100, self.season_end, self.day,
                                                rules)))
        if wage > club.capacity * rules.max_wage_share:
            return None
        if fee + wage * self.weeks_left > club.budget:
            return None
        years = contract_years(float(self.age[k]), rules)
        move = Move(player_id, club.id, fee * 100, wage * 100,
                    season_year_end(self.season_end, self.day, years), clauses=clauses)
        # The seller's squad rules are asked first: they turn down most of the moves refused
        # here, and are cheap to ask (complete_move asks them again, last).
        if owner != FREE and seller_refusal(self.conn, self.world, owner, player_id, self.day):
            return None
        try:
            news = complete_move(self.conn, self.world, meta, move, self.day)
        except MoveRefused:
            return None
        self._moved(k, club, owner, wage, years)
        # AI clubs' deals stay out of the user's news (the history has them), but not a
        # sell-on the user is paid from one.
        return " ".join(news[1:])

    def use_buy_backs(self, club: _Club) -> list[str]:
        """An AI club uses its buy-back clauses on players who've grown well past their price
        and would play for it. Returns news for the user (a player bought back from them)."""
        c, news = self.rules.clauses, []
        rows = self.conn.execute(text(live_clauses_sql(
            "tc.kind = 'buy_back' AND tc.holder_club_id = :c")),
            {"c": club.id, "d": self.day.isoformat()}).all()
        for r in rows:
            k = self.players.index.get(int(r.player_id))
            if k is None or self.moved[k] or self.on_loan[k]:
                continue
            fee = r.fee_cents // 100
            if (float(self.value[k]) < c.ai_buy_back_trigger * fee
                    or float(self.players.overall[k])
                    < self.view(club).level - c.ai_buy_back_level_gap):
                continue
            story = self.buy_back(club, k, r)
            if story is not None and int(r.buyer_club_id) == self.meta.user_club_id:
                news.append(story)
        return news

    def buy_back_wage(self, club: _Club, k: int) -> int:
        """The weekly wage (euros) he'd ask to go back to ``club`` under a buy-back."""
        return int(wage_demand(self.going_rate(club, float(self.players.overall[k])),
                               float(self.wage[k]), False, self.rules))

    def buy_back(self, club: _Club, k: int, clause: Any) -> str | None:
        """``club`` uses its buy-back ``clause``: the owner can't refuse, and he signs at the wage
        he'd ask there. Returns the news, or None if a rule stops it (window, budget, squad)."""
        rules = self.rules
        wage = self.buy_back_wage(club, k)
        if club.id == self.meta.user_club_id:
            wage = quote_wage(wage, self.world, self.meta.currency)
        elif wage > club.capacity * rules.max_wage_share:
            return None
        years = contract_years(float(self.age[k]), rules)
        owner = int(self.owner[k])
        move = Move(int(self.players.ids[k]), club.id, int(clause.fee_cents), wage * 100,
                    season_year_end(self.season_end, self.day, years),
                    by_user=club.id == self.meta.user_club_id)
        try:
            news = complete_move(self.conn, self.world, self.meta, move, self.day)
        except MoveRefused:
            return None
        self._moved(k, club, owner, wage, years)
        return " ".join([f"{news[0][:-1]}, under the buy-back clause.", *news[1:]])

    def loan_end(self) -> date:
        """A loan to the end of the season (next season's, in the summer window's June)."""
        return season_loan_end(self.season_end, self.day)

    def ai_loan_end(self, borrower: _Club, k: int) -> date:
        """The length an AI club asks to borrow the player at row ``k`` for (world/loans.py)."""
        return ai_loan_end(self.conn, self.world, self.meta, int(self.players.ids[k]),
                           borrower.id, float(self.age[k]), self.day, self.season_end)

    def loan_candidates(self, club: _Club, need: _Need) -> list[int]:
        """Young players at clubs well above this one who'd cover the need (their clubs decide
        whether they're spare), and any the user has put up for loan."""
        p, rules = self.players, self.rules
        rating = p.in_group[need.group]
        able, in_group = p.able_rows[need.group], p.able_rating[need.group]
        owner = self.owner[able]
        young_at_bigger = ((self.age[able] <= rules.loan_max_age)
                           & (self.market_rep[able] >= club.reputation + rules.loan_level_gap))
        mask = ((owner != club.id) & (owner != FREE) & ~self.moved[able] & ~self.on_loan[able]
                & (young_at_bigger | self.loan_listed[able])
                & (in_group >= need.low) & (in_group <= need.high + 2))
        rows = able[mask]
        order = rows[np.lexsort((p.ids[rows], -rating[rows]))]  # the best first; equals by id
        return [int(k) for k in order[:rules.candidates_per_need]]

    def attempt_loan(self, club: _Club, k: int, window: DateRange) -> str | None:
        """Try to borrow the player at row ``k``: his club lends only a player it has spare (a
        loan offer if he's the user's). Returns the news ("" for none), or None."""
        p, rules, meta = self.players, self.rules, self.meta
        player_id, owner = int(p.ids[k]), int(self.owner[k])
        parent = self.clubs.get(owner)
        if parent is None:
            return None
        if owner == meta.user_club_id:
            return self.loan_offer_for_user(club, k, window)
        if self.view(parent).roles.get(k, Role.SURPLUS) is not Role.SURPLUS:
            return None
        # As for a sale, the parent's squad rules first (validate_loan asks them last).
        if seller_refusal(self.conn, self.world, owner, player_id, self.day):
            return None
        try:
            start_loan(self.conn, self.world, meta,
                       Loan(player_id, club.id, self.ai_loan_end(club, k), rules.loan_share),
                       self.day)
        except MoveRefused:
            return None
        self.on_loan[k], self.moved[k] = True, True
        self.by_club.get(int(self.plays_for[k]), set()).discard(k)
        self.plays_for[k] = club.id
        self.by_club.setdefault(club.id, set()).add(k)
        club.signed += 1
        self._refresh_money(club)
        self.views.pop(club.id, None)
        self.views.pop(owner, None)
        return ""

    def loan_offer_for_user(self, club: _Club, k: int, window: DateRange) -> str | None:
        """An AI club asks to borrow one of the user's young players: an offer like a bid."""
        p, rules, meta = self.players, self.rules, self.meta
        player_id = int(p.ids[k])
        made = self.conn.execute(text(
            "SELECT SUM(status = 'pending') AS waiting, COUNT(*) AS window, "
            "SUM(player_id = :p AND bidder_club_id = :c) AS again FROM transfer_offer "
            "WHERE owner_club_id = :u AND by_user = 0 AND created >= :start"),
            {"p": player_id, "c": club.id, "u": meta.user_club_id,
             "start": window.start.isoformat()}).one()
        if ((made.waiting or 0) >= rules.max_bids_for_user or made.window >= rules.bids_per_window
                or made.again):
            return None
        share = round(rules.loan_share * float(self.wage[k])) * 100
        end = self.ai_loan_end(club, k)
        self.conn.execute(transfer_offer.insert().values(
            player_id=player_id, bidder_club_id=club.id, owner_club_id=meta.user_club_id,
            kind="loan", status="pending", fee_cents=0, counter_fee_cents=None,
            wage_weekly_cents=share, years=None, created=self.day.isoformat(),
            expires=(self.day + timedelta(days=rules.offer_days)).isoformat(), by_user=0,
            loan_end=end.isoformat()))
        names = self.conn.execute(text(
            "SELECT pe.first_name, pe.last_name, pe.known_as, c.name FROM person pe, club c "
            "WHERE pe.id = :p AND c.id = :c"), {"p": player_id, "c": club.id}).one()
        name = display_name(names.first_name, names.last_name, names.known_as)
        until = ("the end of the season" if end == self.loan_end()
                 else f"{end.day} {end.strftime('%B %Y')}")
        return (f"{names.name} want {name} on loan until {until}. Answer them on the Transfers "
                "page.")

    def bid_for_user(self, club: _Club, need: _Need, k: int, window: DateRange) -> str | None:
        """An AI club wants one of the user's players: it doesn't buy him, it makes an offer
        that stands ``offer_days`` and stops sim-to-date. Returns the news, or None."""
        p, rules, meta = self.players, self.rules, self.meta
        player_id = int(p.ids[k])
        # Bids are an event, not a stream: a few a window, and a club turned down for a player
        # doesn't come back for him in the same window.
        made = self.conn.execute(text(
            "SELECT SUM(status = 'pending') AS waiting, COUNT(*) AS window, "
            "SUM(player_id = :p AND bidder_club_id = :c) AS again FROM transfer_offer "
            "WHERE owner_club_id = :u AND by_user = 0 AND created >= :start"),
            {"p": player_id, "c": club.id, "u": meta.user_club_id,
             "start": window.start.isoformat()}).one()
        if ((made.waiting or 0) >= rules.max_bids_for_user or made.window >= rules.bids_per_window
                or made.again):
            return None
        user = self.clubs[int(self.owner[k])]
        role = self.view(user).roles.get(k, Role.SURPLUS)
        eagerness = derive_rng(meta.seed, "market-bid", self.day.isoformat(), club.id,
                               player_id).uniform(*rules.bid_eagerness)
        value = float(self.value[k])
        fee = min(opening_bid(value, eagerness * (1 + 0.2 * need.urgency)),
                  buyer_ceiling(value, need.urgency, rules))
        wage = wage_demand(self.going_rate(club, float(p.overall[k])), float(self.wage[k]),
                           False, rules)
        # The user sees the bid in their currency: it's made in round figures there.
        fee = quote(fee, self.world, meta.currency)
        wage = quote_wage(wage, self.world, meta.currency)
        if (wage > club.capacity * rules.max_wage_share
                or fee + wage * self.weeks_left > club.budget):
            return None
        # An MLS club bids only for a player its roster rules allow (world/mls_market.py).
        if club.mls and (
                fee_split(self.conn, self.world, meta, user.id, club.id, fee * 100).refusal
                or addition_problem(self.conn, self.world, meta, club.id, player_id, wage * 100,
                                    self.day)):
            return None
        mood = derive_rng(meta.seed, "market-mood", player_id, club.id,
                          window.start.isoformat()).normal()
        if not player_accepts(Prospect(
                reputation_step=club.reputation - user.reputation,
                wage_ratio=wage / max(float(self.wage[k]), 1.0),
                starts_now=role in (Role.KEY, Role.STARTER), would_start=True,
                listed=bool(self.listed[k]), mood=float(mood)), rules):
            return None
        self.conn.execute(transfer_offer.insert().values(
            player_id=player_id, bidder_club_id=club.id, owner_club_id=user.id, kind="transfer",
            status="pending", fee_cents=fee * 100, counter_fee_cents=None,
            wage_weekly_cents=wage * 100, years=contract_years(float(self.age[k]), rules),
            created=self.day.isoformat(),
            expires=(self.day + timedelta(days=rules.offer_days)).isoformat(), by_user=0))
        names = self.conn.execute(text(
            "SELECT pe.first_name, pe.last_name, pe.known_as, c.name FROM person pe, club c "
            "WHERE pe.id = :p AND c.id = :c"), {"p": player_id, "c": club.id}).one()
        name = display_name(names.first_name, names.last_name, names.known_as)
        return (f"{names.name} bid {money_text(fee, self.world, meta.currency)} for {name}. "
                "Answer them on the "
                "Transfers page.")

    def _moved(self, k: int, club: _Club, seller_id: int, wage: int, years: int) -> None:
        old_wage = int(self.wage[k])
        self.owner[k], self.wage[k], self.years_left[k] = club.id, wage, years
        self.market_rep[k] = club.reputation
        self.plays_for[k] = club.id
        self.listed[k], self.moved[k] = False, True
        self.by_club.setdefault(club.id, set()).add(k)
        club.signed += 1
        club.bill += wage
        self._refresh_money(club)
        self.views.pop(club.id, None)
        if seller_id != FREE and seller_id in self.clubs:
            seller = self.clubs[seller_id]
            self.by_club[seller_id].discard(k)
            seller.sold += 1
            seller.bill -= old_wage
            self._refresh_money(seller)
            self.views.pop(seller_id, None)

    def _refresh_money(self, club: _Club) -> None:
        r = self.conn.execute(text(
            "SELECT transfer_budget_cents AS budget, balance_cents AS balance FROM club_finance "
            "WHERE club_id = :c"), {"c": club.id}).one()
        club.budget, club.balance = int(r.budget) // 100, int(r.balance) // 100

    # --- selling --------------------------------------------------------------------------

    def list_players(self, club: _Club) -> None:
        """A club's first look in a window: it lists its surplus, its old players who no longer
        make the team, and, in trouble, its best-paid spare players."""
        p, rules = self.players, self.rules
        view = self.view(club)
        for k in view.rows:
            self.listed[k] = False
        surplus = sorted((k for k in view.rows if view.roles[k] is Role.SURPLUS),
                         key=lambda k: (p.overall[k], int(p.ids[k])))
        chosen = set(surplus[:max(0, len(view.rows) - rules.squad_max)])
        chosen.update(k for k in view.rows if self.age[k] >= 31
                      and view.roles[k] in (Role.ROTATION, Role.SURPLUS)
                      and p.overall[k] < view.level - 5)
        if club.distressed:
            spare = sorted((k for k in view.rows if view.roles[k] is not Role.KEY),
                           key=lambda k: (-self.wage[k], int(p.ids[k])))
            chosen.update(spare[:2])
        self.conn.execute(text(
            "UPDATE contract SET listed = 0 WHERE club_id = :c AND is_active = 1 "
            "AND kind != 'loan'"), {"c": club.id})
        if chosen:
            self.conn.execute(text(
                "UPDATE contract SET listed = 1 WHERE person_id = :p AND is_active = 1 "
                "AND kind != 'loan'"), [{"p": int(p.ids[k])} for k in sorted(chosen)])
            for k in chosen:
                self.listed[k] = True


# --- the day ------------------------------------------------------------------------------


def _ran_on(conn: Connection) -> str | None:
    row = conn.execute(text("SELECT value FROM game_meta WHERE key = :k"), {"k": META_KEY}).first()
    return json.loads(row.value) if row else None


def _mark(conn: Connection, day: date) -> None:
    conn.execute(text("INSERT INTO game_meta (key, value) VALUES (:k, :v) "
                      "ON CONFLICT(key) DO UPDATE SET value = excluded.value"),
                 {"k": META_KEY, "v": json.dumps(day.isoformat())})


def _acts(world: World, meta: CareerMeta, club: _Club, window: DateRange, day: date) -> bool:
    rules = world.defs.market
    since, left = (day - window.start).days, (window.end - day).days
    rng = derive_rng(meta.seed, "market-day", day.isoformat(), club.id)
    acts = (since + club.id) % rules.interval_days == 0 or (
        left < rules.deadline_days and rng.random() < rules.deadline_activity)
    if acts and club.league is None:
        acts = rng.random() < rules.outside_league_activity
    return acts


def run_market(conn: Connection, world: World, meta: CareerMeta, day: date,
               season_end: date) -> list[str]:
    """One day of the AI market (at most once a day). Returns the day's notable deals."""
    if _ran_on(conn) == day.isoformat():
        return []
    nations = {c.nation for c in world.defs.calendars.values()}
    windows = {n: open_window(world, n, meta.season_id, day) for n in sorted(nations)}
    if not any(windows.values()):
        return []
    _mark(conn, day)
    conn.execute(text("UPDATE transfer_offer SET status = 'expired' WHERE status = 'pending' "
                      "AND expires < :d"), {"d": day.isoformat()})
    market = _Market(conn, world, meta, day, season_end)
    default = world.defs.market.default_window_nation
    acting = []
    for club in market.clubs.values():
        if club.id == meta.user_club_id:
            continue
        window = windows.get(club.nation) if club.nation in windows else windows.get(default)
        if window is not None and _acts(world, meta, club, window, day):
            acting.append((club, window))
    acting.sort(key=lambda cw: (-cw[0].reputation, cw[0].id))
    news: list[tuple[int, str]] = []
    for club, window in acting:
        market.counts(club, window)
        if (day - window.start).days < world.defs.market.interval_days:
            market.list_players(club)
        news += [(0, story) for story in market.use_buy_backs(club)]
        limit = (world.defs.market.max_in_summer if window.start.month in (5, 6, 7, 8, 9)
                 else world.defs.market.max_in_winter)
        for need in market.needs(club)[:world.defs.market.needs_per_day]:
            if club.signed >= limit:
                break
            # Cover first looks for a loan of a young player who'd play more here.
            options = ([("loan", k) for k in market.loan_candidates(club, need)]
                       if need.kind in ("depth", "short") else [])
            options += [("buy", k) for k in market.candidates(club, need, meta.user_club_id)]
            for how, k in options:
                story = (market.attempt_loan(club, k, window) if how == "loan"
                         else market.attempt(club, need, k, window))
                if story is None:
                    continue
                if story:  # only what concerns the user's club: a bid for one of their players
                    news.append((0, story))
                break
    news.sort(key=lambda n: n[0])
    return [text_ for _, text_ in news[:world.defs.market.max_news] if text_]



# --- the user's side (W4-6): the same rules, asked for by the user ------------------------


@dataclass(frozen=True)
class Terms:
    """What it would take to sign a player now, as the user's club sees it."""

    player_id: int
    club_id: int | None  # his club; None for a free agent
    value_eur: int
    wage_eur: int  # the weekly wage he'd ask of the user's club
    years: int  # the contract he'd sign
    listed: bool
    window_open: bool  # the user's club's window
    budget_eur: int = 0  # the user's budget left: a signing costs the fee and wages to June
    weeks_left: float = 0.0  # the weeks of wages a signing costs this season
    max_rounds: int = 0  # rounds of haggling before a club's price is final
    talks: "Talks | None" = None  # the user's talks for him this window, if any
    clauses: Clauses = NO_CLAUSES  # what his club writes into a sale to the user


@dataclass(frozen=True)
class Talks:
    """Where the user's haggling over a player stands this window."""

    their_price_eur: int
    your_last_bid_eur: int
    rounds_used: int
    rounds_left: int
    final: bool  # their price is their last word
    ended: bool  # they've ended talks for the window


@dataclass(frozen=True)
class OfferResult:
    """The answer to the user's offer: ``accepted`` (done: ``news`` says so), ``countered``
    (the club wants ``fee_eur``), ``rejected`` (by the club or the player: ``message`` says
    who and why), or ``refused`` (against the rules: the window, the budget, the squad)."""

    status: str
    message: str
    fee_eur: int = 0
    wage_eur: int = 0
    years: int = 0
    final: bool = False  # their price is their last word (talks end on the next refusal)
    rounds_left: int = 0  # rounds of talks left before their price is final
    ended: bool = False  # the club has ended talks for this window


def _user_market(conn: Connection, world: World, meta: CareerMeta, day: date) -> _Market:
    if meta.user_club_id is None:
        raise MoveRefused("Watching only: there's no club of your own.")
    end = season_calendar_end(world, meta)
    return _Market(conn, world, meta, day, end)


def season_calendar_end(world: World, meta: CareerMeta) -> date:
    from footsim.world.season import season_calendar

    return season_calendar(world, meta, meta.season_id).season_end


def _contract_end(market: _Market, years: int) -> date:
    first = market.season_end.year if (market.season_end - market.day).days > 30 else (
        market.season_end.year + 1)
    return date(first + years - 1, 6, 30)


def _user_view(market: _Market, k: int) -> tuple[_Club, int, float]:
    """The user's club, his row and the ask of the user's club (the going rate in its league)."""
    assert market.meta.user_club_id is not None
    club = market.clubs[market.meta.user_club_id]
    return club, k, market.going_rate(club, float(market.players.overall[k]))


def _seller_clauses(market: _Market, k: int, buyer: _Club, window: DateRange,
                    gross_ask_eur: float) -> Clauses:
    """The clauses his (AI) club writes into a sale to the user: drawn once a window, the
    buy-back's fee in round figures from the asking price."""
    owner = int(market.owner[k])
    if owner == FREE or owner == buyer.id:
        return NO_CLAUSES
    return ai_seller_clauses(market.rules, market.meta.seed,
                             (int(market.players.ids[k]), owner, buyer.id,
                              window.start.isoformat()),
                             float(market.age[k]), market.clubs[owner].reputation,
                             buyer.reputation, round(gross_ask_eur * 100), market.season_end,
                             market.day)


def _ask_with_clauses(market: _Market, k: int, buyer: _Club, window: DateRange
                      ) -> tuple[float, Clauses]:
    """His club's asking price to the user (euros, before rounding), less what its clauses
    take off, and the clauses."""
    seller = market.clubs[int(market.owner[k])]
    role = market.view(seller).roles.get(k, Role.SURPLUS)
    ask: float = asking_price(float(market.value[k]), role, float(market.years_left[k]),
                              bool(market.listed[k]), seller.distressed, market.rules)
    clauses = _seller_clauses(market, k, buyer, window, ask)
    if clauses.any:
        ask *= 1 - discount(clauses, round(ask * 100), market.season_end, market.day,
                            market.rules)
    return ask, clauses


def player_terms(conn: Connection, world: World, meta: CareerMeta, day: date,
                 player_id: int, market: _Market | None = None) -> Terms:
    """What a player would cost the user (``market``: today's, when it's been read already)."""
    if market is None or meta.user_club_id is None:
        market = _user_market(conn, world, meta, day)
    k = market.players.index.get(player_id)
    if k is None:
        raise MoveRefused("No such player.")
    club, _, going = _user_view(market, k)
    owner = int(market.owner[k])
    free = owner == FREE
    wage = quote_wage(wage_factor(conn, world, meta) * wage_demand(
        going, None if free else float(market.wage[k]), free, market.rules), world,
        meta.currency)
    nation = club_window_nation(conn, club.id, meta.season_id)
    window = open_window(world, nation, meta.season_id, day)
    rules = market.rules
    talks = None
    row = _talks(conn, player_id, club.id, window.start) if window is not None and not free \
        else None
    if row is not None:
        talks = Talks(row.counter_fee_cents // 100, row.fee_cents // 100, row.rounds,
                      max(0, rules.max_rounds - row.rounds), row.rounds >= rules.max_rounds,
                      row.status == "ended")
    clauses = (_ask_with_clauses(market, k, club, window)[1]
               if window is not None and not free and owner != club.id else NO_CLAUSES)
    return Terms(player_id, None if free else owner,
                 quote(float(market.value[k]), world, meta.currency), wage,
                 contract_years(float(market.age[k]), rules), bool(market.listed[k]),
                 window is not None, budget_eur=club.budget,
                 weeks_left=weeks_left(conn, meta.season_id, day),
                 max_rounds=rules.max_rounds, talks=talks, clauses=clauses)


def make_offer(conn: Connection, world: World, meta: CareerMeta, day: date, player_id: int,
               fee_eur: int, wage_eur: int | None = None, years: int | None = None
               ) -> OfferResult:
    """The user's offer for a player, answered at once: his club's answer (the asking price,
    as any club would ask), then his (the same weighing as for any move), then the move."""
    market = _user_market(conn, world, meta, day)
    rules = market.rules
    k = market.players.index.get(player_id)
    if k is None:
        return OfferResult("refused", "No such player.")
    club, _, going = _user_view(market, k)
    owner = int(market.owner[k])
    if owner == club.id:
        return OfferResult("refused", "He's already yours.")
    nation = club_window_nation(conn, club.id, meta.season_id)
    window = open_window(world, nation, meta.season_id, day)
    if window is None:
        return OfferResult("refused", "The transfer window is closed.")
    clauses = NO_CLAUSES
    cheaper = wage_factor(conn, world, meta)  # the user's way with players (world/managing)
    if fee_eur > club.budget:
        return OfferResult("refused", "That's beyond the budget.")
    if owner == FREE:
        if fee_eur:
            return OfferResult("refused", "A free agent costs no fee.")
        level = world.defs.world_build.reputation
        own_level = level.club_base + level.club_per_point * (
            float(market.players.overall[k]) - level.club_reference_overall)
        if not free_agent_accepts(club.reputation, own_level, rules):
            return OfferResult("rejected", "He doesn't want to join a club at your level.")
        asked = quote_wage(cheaper * wage_demand(going, None, True, rules), world, meta.currency)
    else:
        seller = market.clubs[owner]
        role = market.view(seller).roles.get(k, Role.SURPLUS)
        # Prices the user is quoted are round figures in their currency (world/money.py). A
        # club writing clauses into the sale asks less for them.
        net_ask, clauses = _ask_with_clauses(market, k, club, window)
        ask = quote(net_ask, world, meta.currency)
        talks = _talks(conn, player_id, club.id, window.start)
        if talks is not None and talks.status == "ended":
            return OfferResult("rejected", "They've ended talks for this window.", final=True,
                               ended=True)
        current = talks.counter_fee_cents // 100 if talks is not None else ask
        reservation = reservation_price(ask, role, bool(market.listed[k]), seller.distressed,
                                        rules)
        step = haggle(fee_eur, current, reservation, talks.rounds if talks is not None else 0,
                      rules)
        if step.kind != "accept":
            step = replace(step, ask=quote(step.ask, world, meta.currency))
            _save_talks(conn, talks, player_id, club.id, owner, day, window, fee_eur, step)
            # Amounts go as numbers: the page shows them in the user's currency.
            left = max(0, rules.max_rounds - step.rounds)
            if step.kind == "ended":
                return OfferResult("rejected", "They've had enough: talks are over for this "
                                   "window.", fee_eur=step.ask, final=True, ended=True)
            if step.kind == "reject":
                return OfferResult("rejected", "That's well short: they won't move for it.",
                                   fee_eur=step.ask, final=step.final, rounds_left=left)
            moved = step.ask < current
            message = ("They come down a little." if moved else "They won't come down.") + (
                " That's their final price." if step.final else "")
            return OfferResult("countered", message, fee_eur=step.ask, final=step.final,
                               rounds_left=left)
        asked = quote_wage(cheaper * wage_demand(going, float(market.wage[k]), False, rules), world,
                           meta.currency)
        group = str(market.players.primary[k])
        starters = market.view(club).starters.get(group, [])
        weakest = min((float(market.players.in_group[group][j]) for j in starters), default=0.0)
        mood = derive_rng(meta.seed, "market-mood", player_id, club.id,
                          window.start.isoformat()).normal()
        wanted = wage_eur if wage_eur is not None else asked
        if not player_accepts(Prospect(
                reputation_step=club.reputation - seller.reputation,
                wage_ratio=wanted / max(float(market.wage[k]), 1.0),
                starts_now=role in (Role.KEY, Role.STARTER),
                would_start=float(market.players.in_group[group][k]) >= weakest,
                listed=bool(market.listed[k]), mood=float(mood)), rules):
            return OfferResult("rejected", "He doesn't want to move to your club.")
    wage = wage_eur if wage_eur is not None else asked
    if wage < asked:
        return OfferResult("rejected", "He wants a higher wage.",
                           wage_eur=asked)
    length = years or contract_years(float(market.age[k]), rules)
    if owner == FREE:
        clauses = NO_CLAUSES
    elif clauses.buy_back_until is not None:  # a buy-back never costs less than the fee paid
        clauses = replace(clauses, buy_back_fee_cents=max(
            clauses.buy_back_fee_cents,
            round_fee(rules.clauses.buy_back_min_ratio * fee_eur * 100)))
    move = Move(player_id, club.id, fee_eur * 100, wage * 100, _contract_end(market, length),
                by_user=True, clauses=clauses)
    try:
        news = complete_move(conn, world, meta, move, day)
    except MoveRefused as exc:
        return OfferResult("refused", str(exc))
    conn.execute(update(transfer_offer).where(
        transfer_offer.c.player_id == player_id, transfer_offer.c.bidder_club_id == club.id,
        transfer_offer.c.by_user == 1, transfer_offer.c.status == "negotiating")
        .values(status="accepted", fee_cents=fee_eur * 100))
    return OfferResult("accepted", news[0], fee_eur, wage, length)


def _talks(conn: Connection, player_id: int, club_id: int, since: date) -> Any:
    """The user's talks over a player this window, if any (the latest)."""
    return conn.execute(select(transfer_offer).where(
        transfer_offer.c.player_id == player_id, transfer_offer.c.bidder_club_id == club_id,
        transfer_offer.c.by_user == 1, transfer_offer.c.status.in_(("negotiating", "ended")),
        transfer_offer.c.created >= since.isoformat()).order_by(transfer_offer.c.id.desc())
    ).first()


def _save_talks(conn: Connection, talks: Any, player_id: int, club_id: int, owner: int,
                day: date, window: DateRange, bid: int, step: Haggle) -> None:
    status = "ended" if step.kind == "ended" else "negotiating"
    values = {"status": status, "fee_cents": bid * 100, "counter_fee_cents": step.ask * 100,
              "rounds": step.rounds}
    if talks is not None:
        conn.execute(update(transfer_offer).where(transfer_offer.c.id == talks.id)
                     .values(**values))
        return
    conn.execute(transfer_offer.insert().values(
        player_id=player_id, bidder_club_id=club_id, owner_club_id=owner, kind="transfer",
        wage_weekly_cents=None, years=None, created=day.isoformat(),
        expires=window.end.isoformat(), by_user=1, **values))


@dataclass(frozen=True)
class SaleClauses:
    """The clauses the user writes into a sale: a sell-on percentage, and a buy-back for
    ``buy_back_eur`` lasting ``buy_back_years`` seasons (0: none)."""

    sell_on_percent: int = 0
    buy_back_eur: int = 0
    buy_back_years: int = 0

    def clauses(self, market: _Market) -> Clauses:
        if self.buy_back_years <= 0:
            return Clauses(self.sell_on_percent)
        return Clauses(self.sell_on_percent, self.buy_back_eur * 100,
                       season_year_end(market.season_end, market.day, self.buy_back_years))


@dataclass(frozen=True)
class ClauseQuote:
    """What a bidder pays with the user's clauses: ``fee_eur`` (accepting its bid), the share it
    takes off, and whether it would walk away instead."""

    fee_eur: int
    discount: float
    too_much: bool
    problem: str | None = None


def _clause_quote(market: _Market, fee_eur: int, clauses: Clauses) -> ClauseQuote:
    from footsim.world.clauses import clause_problem

    world, meta = market.world, market.meta
    problem = clause_problem(clauses, fee_eur * 100, market.day, market.rules)
    share = discount(clauses, fee_eur * 100, market.season_end, market.day, market.rules)
    net = quote(fee_eur * (1 - share), world, meta.currency) if share else fee_eur
    return ClauseQuote(net, round(share, 4), clauses_too_much(share, market.rules), problem)


def quote_bid_clauses(conn: Connection, world: World, meta: CareerMeta, day: date,
                      offer_id: int, sale: SaleClauses, fee_eur: int | None = None
                      ) -> ClauseQuote:
    """What an AI club's bid becomes with the user's clauses (``fee_eur``: a counter's fee
    instead of its bid)."""
    row = conn.execute(select(transfer_offer).where(transfer_offer.c.id == offer_id)).first()
    if row is None or row.owner_club_id != meta.user_club_id or row.kind != "transfer":
        raise MoveRefused("That offer isn't open.")
    market = _user_market(conn, world, meta, day)
    return _clause_quote(market, fee_eur if fee_eur is not None else row.fee_cents // 100,
                         sale.clauses(market))


def answer_bid(conn: Connection, world: World, meta: CareerMeta, day: date, offer_id: int,
               action: str, fee_eur: int | None = None, sale: SaleClauses | None = None,
               loan_length: str | None = None) -> OfferResult:
    """The user's answer to an AI club's bid for one of their players: ``accept`` (he goes),
    ``reject``, or ``counter`` at ``fee_eur`` (the bidder pays it if it's within what it would
    pay for him and its budget, and walks away otherwise). ``sale``: clauses the user writes
    in; the bidder takes their cost off its bid (or off what it would pay, for a counter), and
    won't take on too many. ``loan_length``: for a loan request, how long the user lends him."""
    row = conn.execute(select(transfer_offer).where(transfer_offer.c.id == offer_id)).first()
    if (row is None or row.owner_club_id != meta.user_club_id or row.status != "pending"
            or row.by_user):
        return OfferResult("refused", "That offer isn't open.")
    if action == "reject":
        conn.execute(update(transfer_offer).where(transfer_offer.c.id == offer_id)
                     .values(status="rejected"))
        return OfferResult("rejected", "You turned it down.")
    if row.kind == "loan":
        return _answer_loan_offer(conn, world, meta, day, row, action, loan_length)
    if action not in ("accept", "counter"):
        return OfferResult("refused", f"Unknown answer {action}.")
    market = _user_market(conn, world, meta, day)
    clauses = (sale or SaleClauses()).clauses(market)
    fee = row.fee_cents // 100
    if action == "counter":
        if fee_eur is None:
            return OfferResult("refused", "Say what you want for him.")
        fee = fee_eur
    terms = _clause_quote(market, fee, clauses)
    if terms.problem is not None:
        return OfferResult("refused", terms.problem)
    if terms.too_much:
        return OfferResult("rejected", "They won't take on that many strings: ask for less in "
                           "the clauses.", fee_eur=fee)
    if action == "counter":
        k = market.players.index[row.player_id]
        bidder = market.clubs[row.bidder_club_id]
        ceiling = buyer_ceiling(float(market.value[k]), 0.5, market.rules) * (
            1 - terms.discount)
        wage = row.wage_weekly_cents // 100
        if fee > ceiling or fee + wage * market.weeks_left > bidder.budget:
            conn.execute(update(transfer_offer).where(transfer_offer.c.id == offer_id)
                         .values(status="withdrawn", counter_fee_cents=fee * 100))
            return OfferResult("rejected", "They won't pay that, and have walked away.")
    else:
        fee = terms.fee_eur  # its bid, less what the clauses take off
    move = Move(row.player_id, row.bidder_club_id, fee * 100, row.wage_weekly_cents,
                _contract_end(market, row.years or 1), by_user=True, clauses=clauses)
    try:
        news = complete_move(conn, world, meta, move, day)
    except MoveRefused as exc:
        conn.execute(update(transfer_offer).where(transfer_offer.c.id == offer_id)
                     .values(status="failed"))
        return OfferResult("refused", str(exc))
    conn.execute(update(transfer_offer).where(transfer_offer.c.id == offer_id)
                 .values(status="accepted", counter_fee_cents=fee * 100))
    return OfferResult("accepted", " ".join(news), fee, row.wage_weekly_cents // 100,
                       row.years or 1)


def bid_arrived(conn: Connection, meta: CareerMeta, day: date) -> bool:
    """Whether an AI club bid for one of the user's players on ``day`` (sim-to-date stops)."""
    if meta.user_club_id is None:
        return False
    return conn.execute(text(
        "SELECT 1 FROM transfer_offer WHERE owner_club_id = :u AND status = 'pending' "
        "AND by_user = 0 AND created = :d LIMIT 1"),
        {"u": meta.user_club_id, "d": day.isoformat()}).first() is not None



def loan_options(conn: Connection, world: World, meta: CareerMeta, day: date,
                 borrower_id: int, player_id: int) -> list[tuple[str, date, bool]]:
    """Each length a loan of ``player_id`` to ``borrower_id`` could run from ``day``: (length,
    end, whether it ends by his contract's end)."""
    market_end = season_calendar_end(world, meta)
    ends = loan_ends(conn, world, meta, borrower_id, day, market_end)
    owner = conn.execute(text("SELECT end_date FROM contract WHERE person_id = :p AND "
                              "is_active = 1 AND kind != 'loan'"), {"p": player_id}).first()
    last = owner.end_date if owner is not None else ""
    return [(name, end, end.isoformat() <= last) for name, end in ends.items()]


def _loan_end_for(conn: Connection, world: World, meta: CareerMeta, day: date,
                  borrower_id: int, player_id: int, length: str) -> date:
    for name, end, fits in loan_options(conn, world, meta, day, borrower_id, player_id):
        if name == length:
            if not fits:
                raise MoveRefused("His contract ends before that: choose a shorter loan.")
            return end
    raise MoveRefused("That loan length isn't on offer now.")


def _answer_loan_offer(conn: Connection, world: World, meta: CareerMeta, day: date,
                       row: Any, action: str, length: str | None = None) -> OfferResult:
    """The user's answer to an AI club asking to borrow one of their players: accepted for the
    length it asked (``row.loan_end``; an older offer: the season), or for ``length``."""
    if action == "counter":
        return OfferResult("refused", "A loan is accepted or turned down.")
    if action != "accept":
        return OfferResult("refused", f"Unknown answer {action}.")
    market = _user_market(conn, world, meta, day)
    try:
        end = (_loan_end_for(conn, world, meta, day, row.bidder_club_id, row.player_id, length)
               if length is not None else date.fromisoformat(row.loan_end) if row.loan_end
               else market.loan_end())
    except MoveRefused as exc:
        return OfferResult("refused", str(exc))
    owner = conn.execute(text("SELECT wage_weekly_cents FROM contract WHERE person_id = :p AND "
                              "is_active = 1 AND kind != 'loan'"), {"p": row.player_id}).first()
    share = row.wage_weekly_cents / owner.wage_weekly_cents if owner and owner.wage_weekly_cents \
        else market.rules.loan_share
    try:
        news = start_loan(conn, world, meta, Loan(row.player_id, row.bidder_club_id,
                                                  end, min(1.0, share)), day)
    except MoveRefused as exc:
        conn.execute(update(transfer_offer).where(transfer_offer.c.id == row.id)
                     .values(status="failed"))
        return OfferResult("refused", str(exc))
    conn.execute(update(transfer_offer).where(transfer_offer.c.id == row.id)
                 .values(status="accepted"))
    return OfferResult("accepted", news)


def make_loan_offer(conn: Connection, world: World, meta: CareerMeta, day: date,
                    player_id: int, share: float, length: str = "season") -> OfferResult:
    """The user asks to borrow a player for ``length`` (world/loans.py ``LENGTHS``), paying
    ``share`` of his wage: his club lends a spare player (a rotation player only for most of
    his wage; never a starter), and he goes where he'll play."""
    market = _user_market(conn, world, meta, day)
    rules = market.rules
    k = market.players.index.get(player_id)
    if k is None:
        return OfferResult("refused", "No such player.")
    club = market.clubs[meta.user_club_id] if meta.user_club_id is not None else None
    assert club is not None
    owner = int(market.owner[k])
    if owner == FREE:
        return OfferResult("refused", "He's a free agent: sign him instead.")
    if owner == club.id:
        return OfferResult("refused", "He's already yours.")
    parent = market.clubs[owner]
    role = market.view(parent).roles.get(k, Role.SURPLUS)
    if role in (Role.KEY, Role.STARTER):
        return OfferResult("rejected", f"{_club_name(conn, owner)} won't loan out a first-team "
                                       "player.")
    if market.age[k] > rules.loan_max_age + 2 and not market.listed[k]:
        return OfferResult("rejected", f"{_club_name(conn, owner)} don't loan out their senior "
                                       "players.")
    if role is Role.ROTATION and share < 0.75:
        return OfferResult("rejected", "They'd want you to pay at least 75% of his wage.")
    window = open_window(world, club_window_nation(conn, club.id, meta.season_id),
                         meta.season_id, day)
    if window is None:
        return OfferResult("refused", "The transfer window is closed.")
    mood = derive_rng(meta.seed, "market-mood", player_id, club.id,
                      window.start.isoformat()).normal()
    if not player_accepts(Prospect(reputation_step=club.reputation - parent.reputation,
                                   wage_ratio=1.0, starts_now=False, would_start=True,
                                   listed=bool(market.listed[k]), mood=float(mood)), rules):
        return OfferResult("rejected", "He doesn't want to go on loan to your club.")
    try:
        end = _loan_end_for(conn, world, meta, day, club.id, player_id, length)
        news = start_loan(conn, world, meta, Loan(player_id, club.id, end, share, by_user=True),
                          day)
    except MoveRefused as exc:
        return OfferResult("refused", str(exc))
    return OfferResult("accepted", news)


def use_buy_back(conn: Connection, world: World, meta: CareerMeta, day: date,
                 clause_id: int) -> OfferResult:
    """The user uses a buy-back clause they hold: the club that bought him can't refuse, and he
    comes back at the wage he'd ask (the rules of any signing apply: window, budget, squad)."""
    clause = buy_back_clause(conn, clause_id, day)
    if clause is None or clause.holder_club_id != meta.user_club_id:
        return OfferResult("refused", "That buy-back clause isn't open.")
    market = _user_market(conn, world, meta, day)
    k = market.players.index.get(int(clause.player_id))
    if k is None:
        return OfferResult("refused", "No such player.")
    if market.on_loan[k]:
        return OfferResult("refused", "He's out on loan: you can buy him back when he's back.")
    club = market.clubs[meta.user_club_id]  # type: ignore[index]
    if open_window(world, club_window_nation(conn, club.id, meta.season_id), meta.season_id,
                   day) is None:
        return OfferResult("refused", "The transfer window is closed.")
    rules = market.rules
    wage = quote_wage(market.buy_back_wage(club, k), world, meta.currency)
    years = contract_years(float(market.age[k]), rules)
    move = Move(int(clause.player_id), club.id, int(clause.fee_cents), wage * 100,
                _contract_end(market, years), by_user=True)
    try:
        news = complete_move(conn, world, meta, move, day)
    except MoveRefused as exc:
        return OfferResult("refused", str(exc))
    story = " ".join([f"{news[0][:-1]}, under your buy-back clause.", *news[1:]])
    return OfferResult("accepted", story, int(clause.fee_cents) // 100, wage, years)


def _club_name(conn: Connection, club_id: int) -> str:
    return str(conn.execute(text("SELECT name FROM club WHERE id = :c"), {"c": club_id}
                            ).scalar_one())
