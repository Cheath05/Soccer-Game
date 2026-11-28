"""Clubs approaching a manager who has only a country (rules.yaml ``club_offers``).

A career managing only a national team (``CareerMeta.user_club_id`` None) gets club offers now
and then: on the month's ``check_day``, a club approaches with a chance that grows with the
country's latest results, and the club's stature is about the manager's (his country's
reputation, its results and whether it's through to the World Cup). An offer stands for
``open_days``; taking it makes the club his (``user_club_id``) and keeps the country job, and
offers stop coming once he has a club. Everything is drawn from ``derive_rng`` by the day.

The offers standing are in game_meta ``club_offers``: [{club, made, until}], the oldest first.
"""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import Connection, text

from footsim.core.rng import derive_rng
from footsim.world.context import World
from footsim.world.international.editions import current
from footsim.world.international.qualifiers import qualified_teams
from footsim.world.meta import CareerMeta, write_meta

KEY = "club_offers"  # game_meta


class OfferRefused(ValueError):
    """No such offer standing, or the manager already has a club."""


@dataclass(frozen=True)
class Offer:
    club_id: int
    made: date
    until: date  # the last day it can be taken


@dataclass(frozen=True)
class Standing:
    """What clubs see in the manager: the chance one approaches this month and the reputation
    the approaching club's is drawn about."""
    ppg: float | None  # his country's points a game over its latest matches (None: none yet)
    chance: float
    reputation: float


def offers(conn: Connection) -> list[Offer]:
    value = conn.execute(text("SELECT value FROM game_meta WHERE key = :k"), {"k": KEY}).scalar()
    found: list[dict[str, Any]] = json.loads(value) if value is not None else []
    return [Offer(int(o["club"]), date.fromisoformat(o["made"]), date.fromisoformat(o["until"]))
            for o in found]


def _save(conn: Connection, found: list[Offer]) -> None:
    conn.execute(text("INSERT INTO game_meta (key, value) VALUES (:k, :v) "
                      "ON CONFLICT(key) DO UPDATE SET value = excluded.value"),
                 {"k": KEY, "v": json.dumps([{"club": o.club_id, "made": o.made.isoformat(),
                                              "until": o.until.isoformat()} for o in found])})


def points_a_game(conn: Connection, club_id: int, matches: int) -> float | None:
    rows = conn.execute(text(
        "SELECT home_club_id, home_goals, away_goals, home_pens, away_pens FROM fixture "
        "WHERE status = 'played' AND (home_club_id = :c OR away_club_id = :c) "
        "ORDER BY date DESC, id DESC LIMIT :n"), {"c": club_id, "n": matches}).all()
    if not rows:
        return None
    points = 0
    for r in rows:  # a shoot-out counts as a draw, as for Elo
        ours, theirs = ((r.home_goals, r.away_goals) if r.home_club_id == club_id
                        else (r.away_goals, r.home_goals))
        points += 3 if ours > theirs else 1 if ours == theirs else 0
    return points / len(rows)


def standing(conn: Connection, world: World, meta: CareerMeta, day: date) -> Standing:
    """The manager of ``meta.user_nation_id`` as clubs see him on ``day``."""
    assert meta.user_nation_id is not None
    rules = world.defs.international.rules
    spec = rules.club_offers
    row = conn.execute(text("SELECT code, elo FROM national_team WHERE club_id = :c"),
                       {"c": meta.user_nation_id}).one()
    ppg = points_a_game(conn, meta.user_nation_id, spec.form_matches)
    gap = (ppg - spec.neutral_ppg) if ppg is not None else 0.0
    chance = min(spec.max_chance, max(spec.min_chance,
                                      spec.base_chance + spec.chance_per_point * gap))
    reputation = rules.reputation.of(float(row.elo)) + spec.reputation_per_point * gap
    if str(row.code) in qualified_teams(conn, current(world, day)):
        reputation += spec.qualified_bonus
    return Standing(ppg, chance, min(99.0, max(1.0, reputation)))


def _league_clubs(conn: Connection, meta: CareerMeta) -> list[tuple[int, int]]:
    """The clubs that may approach: every club of a league this season, (id, reputation)."""
    return [(int(r.id), int(r.reputation)) for r in conn.execute(text(
        "SELECT k.id, k.reputation FROM club_league_membership m "
        "JOIN competition c ON c.id = m.competition_id JOIN club k ON k.id = m.club_id "
        "WHERE m.season_id = :s AND c.type = 'league' ORDER BY k.id"), {"s": meta.season_id})]


def club_offers_day(conn: Connection, world: World, meta: CareerMeta, day: date) -> list[str]:
    """After ``day``: offers that ran out are dropped, and on the check day a club may
    approach. Only while the user has a country and no club. Returns news for him."""
    if meta.user_club_id is not None or meta.user_nation_id is None:
        return []
    spec = world.defs.international.rules.club_offers
    found = offers(conn)
    kept = [o for o in found if o.until > day]
    news: list[str] = []
    if day.day == spec.check_day and len(kept) < spec.max_open:
        offer = _approach(conn, world, meta, day, {o.club_id for o in kept})
        if offer is not None:
            kept.append(offer)
            name = conn.execute(text("SELECT name FROM club WHERE id = :c"),
                                {"c": offer.club_id}).scalar()
            news.append(f"{name} want you as their manager, alongside your country. Their "
                        f"offer stands until {offer.until.strftime('%-d %B')}: see My country.")
    if kept != found:
        _save(conn, kept)
    return news


def _approach(conn: Connection, world: World, meta: CareerMeta, day: date,
              standing_clubs: set[int]) -> Offer | None:
    spec = world.defs.international.rules.club_offers
    seen = standing(conn, world, meta, day)
    rng = derive_rng(meta.seed, "club-offer", day.isoformat())
    if rng.random() >= seen.chance:
        return None
    clubs = [c for c in _league_clubs(conn, meta) if c[0] not in standing_clubs]
    if not clubs:
        return None
    target = seen.reputation + float(rng.normal(0, spec.club_noise))
    near = [c for c in clubs if abs(c[1] - target) <= spec.club_spread]
    if not near:
        near = [min(clubs, key=lambda c: (abs(c[1] - target), c[0]))]
    club_id = near[int(rng.integers(len(near)))][0]
    return Offer(club_id, day, day + timedelta(days=spec.open_days))


def decline(conn: Connection, club_id: int) -> None:
    found = offers(conn)
    if all(o.club_id != club_id for o in found):
        raise OfferRefused("no offer from that club")
    _save(conn, [o for o in found if o.club_id != club_id])


def accept(conn: Connection, world: World, meta: CareerMeta, club_id: int, day: date) -> None:
    """Take a club's offer: it becomes the user's club, alongside his country, with its budget
    worked out for him (the board's plan, or all its cash without a board)."""
    from footsim.world.finance import set_budgets  # finance imports the international package

    if meta.user_club_id is not None:
        raise OfferRefused("you already manage a club")
    if all(o.club_id != club_id or o.until < day for o in offers(conn)):
        raise OfferRefused("no offer from that club")
    meta.user_club_id = club_id
    write_meta(conn, meta)
    _save(conn, [])  # the others lapse: he has a club now
    set_budgets(conn, world, meta, {club_id})
