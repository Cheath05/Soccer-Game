"""The manager's own coaches: who is looking for work, hiring and letting go, what they're paid, and
what they teach his side (data/config/rules/coaches.yaml).

What he has is one JSON value in game_meta (``coaches``), made when he first hires, so a save from
before needs no migration. The market isn't kept: it's drawn from the career's seed and the month.
His side is his club, or his country if he has no club; a new side starts from nothing, but his
coaches come with him.
"""

from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import date, timedelta
from typing import Any

import numpy as np
import numpy.typing as npt
from sqlalchemy import Connection, Row, text

from footsim.core.rng import derive_rng
from footsim.defs.coaches import CoachTierDef
from footsim.defs.positions import PositionGroup
from footsim.domain.attributes import ATTR_INDEX, ATTRIBUTES
from footsim.world.context import World
from footsim.world.managing import profile as pf
from footsim.world.managing.drills import KEY
from footsim.world.managing.jobs import JobRefused
from footsim.world.meta import CareerMeta, read_key, write_key

ANYBODY = "any_coach"  # game_meta: coaches work for him whatever his reputation (the sandbox)


@dataclass(frozen=True)
class Coach:
    id: str
    name: str
    nation: str | None  # its code
    tier: int  # from 0
    style: str
    second: str | None
    pay: int  # EUR a year
    since: str | None = None  # the day he was hired


@dataclass
class Staff:
    team: int | None = None  # whose styles ``known`` is about
    hired: list[Coach] = field(default_factory=list)
    known: dict[str, float] = field(default_factory=dict)  # style: 0-1


def load(conn: Connection) -> Staff:
    raw = read_key(conn, KEY, None)
    if raw is None:
        return Staff()
    return Staff(raw.get("team"), [Coach(**c) for c in raw.get("hired", [])],
                 {str(k): float(v) for k, v in raw.get("known", {}).items()})


def save(conn: Connection, staff: Staff) -> None:
    write_key(conn, KEY, asdict(staff))


def side_of(meta: CareerMeta) -> int | None:
    return meta.user_club_id if meta.user_club_id is not None else meta.user_nation_id


def limits(world: World, hired: Sequence[Coach]) -> dict[str, float]:
    """How well a side can come to know each style with these coaches: the better of two who both
    teach it."""
    found: dict[str, float] = {}
    for coach in hired:
        own, other = world.defs.coaches.tiers[coach.tier].known
        for style, known in ((coach.style, own), (coach.second, other)):
            if style is not None:
                found[style] = max(found.get(style, 0.0), known)
    return found


def comes(reputation: float, tier: CoachTierDef) -> bool:
    """Whether a coach of ``tier`` would work for him: by his reputation as he sees it, rounded."""
    return round(reputation) >= tier.reputation


def standing(conn: Connection, world: World, reputation: float) -> float:
    """His ``reputation`` as coaches see it: in a sandbox (world/sandbox.py) the best would come."""
    if not read_key(conn, ANYBODY, False):
        return reputation
    return max(reputation, *(tier.reputation for tier in world.defs.coaches.tiers))


def best_tier(world: World, reputation: float) -> int:
    """The best tier of coach who would work for a manager of ``reputation``."""
    return max((k for k, tier in enumerate(world.defs.coaches.tiers)
                if comes(reputation, tier)), default=0)


def _nice(pay: float) -> int:
    step = 10 ** max(2, len(str(int(pay))) - 2)
    return int(round(pay / step) * step)


def market(conn: Connection, world: World, meta: CareerMeta, reputation: float) -> list[Coach]:
    """Who's looking for work this month: mostly coaches who would come to a manager of
    ``reputation``, and a few to aim for. The same list all month
    (reputations move only when a season ends), less whoever he has. The sandbox's any coach
    (``ANYBODY``) makes it another list, of the best."""
    rules = world.defs.coaches
    month = meta.current_date.strftime("%Y-%m")
    rng = derive_rng(meta.seed, "coaches", month)
    styles = [s.key for s in world.defs.styles.values() if s.needs]
    people = conn.execute(text(
        "SELECT p.first_name, p.last_name, n.code FROM person p LEFT JOIN nation n "
        "ON n.id = p.nation_id WHERE p.first_name != '' AND p.last_name != '' ORDER BY p.id "
        "LIMIT 20000")).all()
    by_nation: dict[str | None, list[Row[Any]]] = {}
    for person in people:
        by_nation.setdefault(person[2], []).append(person)
    top = best_tier(world, standing(conn, world, reputation))
    have = {coach.id for coach in load(conn).hired}
    found = []
    for n in range(rules.market.size):
        step = int(rng.choice(3, p=np.array(rules.market.tiers) / sum(rules.market.tiers)))
        tier = min(max(top + (0, -1, 1)[step], 0), len(rules.tiers) - 1)
        style = styles[n % len(styles)]  # somebody for every style, every month
        others = [s for s in styles if s != style]
        second = others[int(rng.integers(len(others)))]
        pay = _nice(rules.tiers[tier].pay * float(rng.uniform(*rules.pay_range)))
        # A first name and a last one from two people of one country.
        one = people[int(rng.integers(len(people)))]
        same = by_nation[one.code]
        other = same[int(rng.integers(len(same)))]
        has_second = float(rng.random()) < rules.market.second
        coach = Coach(f"{month}-{n}", f"{one.first_name} {other.last_name}", one.code, tier, style,
                      second if has_second else None, pay)
        if coach.id not in have:
            found.append(coach)
    # The best of those who'd come first, then those who wouldn't yet.
    return sorted(found, key=lambda c: (c.tier > top, -c.tier, c.pay))


def signing_fee(world: World, coach: Coach) -> int:
    return round(coach.pay * world.defs.coaches.signing)


def leaving_fee(world: World, coach: Coach) -> int:
    return round(coach.pay * world.defs.coaches.leaving)


def _manager(conn: Connection, world: World, meta: CareerMeta) -> pf.Profile:
    profile = pf.load(conn, world, meta)
    if profile is None:
        raise JobRefused("You're only watching: there's no team to coach.")
    return profile


def hire(conn: Connection, world: World, meta: CareerMeta, coach_id: str, day: date) -> None:
    profile, staff, rules = _manager(conn, world, meta), load(conn), world.defs.coaches
    coach = next((c for c in market(conn, world, meta, profile.reputation) if c.id == coach_id),
                 None)
    if coach is None:
        raise JobRefused("He isn't looking for work any more.")
    if len(staff.hired) >= rules.staff:
        raise JobRefused(f"You can have {rules.staff} coaches: let one go first.")
    if not comes(standing(conn, world, profile.reputation), rules.tiers[coach.tier]):
        raise JobRefused(f"{coach.name} won't work for a manager of your reputation yet.")
    fee = signing_fee(world, coach)
    if fee > profile.savings:
        raise JobRefused("You can't afford his signing fee yet.")
    if fee:
        profile.post(day, -fee, f"Signed {coach.name}")
        pf.save(conn, profile)
    _settle_in(staff, meta)
    staff.hired.append(replace(coach, since=day.isoformat()))
    save(conn, staff)


def let_go(conn: Connection, world: World, meta: CareerMeta, coach_id: str, day: date) -> None:
    profile, staff = _manager(conn, world, meta), load(conn)
    coach = next((c for c in staff.hired if c.id == coach_id), None)
    if coach is None:
        raise JobRefused("He doesn't work for you.")
    fee = min(leaving_fee(world, coach), max(profile.savings, 0))  # what he has, if he's short
    if fee:
        profile.post(day, -fee, f"Let {coach.name} go")
        pf.save(conn, profile)
    staff.hired.remove(coach)
    save(conn, staff)


def new_side(conn: Connection, meta: CareerMeta) -> None:
    """He has changed clubs: what his old side learned stays behind, for nobody."""
    staff = load(conn)
    if staff.hired or staff.known:
        _settle_in(staff, meta)
        save(conn, staff)


def _settle_in(staff: Staff, meta: CareerMeta) -> None:
    """A new side has everything to learn."""
    side = side_of(meta)
    if staff.team != side:
        staff.team, staff.known = side, {}


def coaches_day(conn: Connection, world: World, meta: CareerMeta, day: date) -> list[str]:
    """After ``day``: what his side has learned, and on the first of the month what he pays them.
    Returns news for him."""
    staff = load(conn)
    if not staff.hired and not staff.known:
        return []
    news = []
    _settle_in(staff, meta)
    if day.day == 1 and staff.hired:
        profile = _manager(conn, world, meta)
        for coach in list(staff.hired):
            month = _month_pay(coach, day)
            if month > profile.savings:
                staff.hired.remove(coach)
                news.append(f"You couldn't pay {coach.name}, so he has left your staff.")
                continue
            if month:
                profile.post(day, -month, f"Pay, {coach.name}")
        pf.save(conn, profile)
    rules, can = world.defs.coaches, limits(world, staff.hired)
    for style in sorted(set(staff.known) | set(can)):
        now, most = staff.known.get(style, 0.0), can.get(style, 0.0)
        if now < most:
            now = min(most, now + max(_pace(world, coach, style) for coach in staff.hired) / 7)
        elif now > most:
            now = max(most, now - rules.forgets / 7)
        staff.known[style] = round(now, 5)
    staff.known = {style: known for style, known in staff.known.items() if known > 0}
    save(conn, staff)
    return news


def _month_pay(coach: Coach, day: date) -> int:
    """What he's owed on ``day``, a first of the month, for the month before: his days of it."""
    last = day - timedelta(days=1)
    since = date.fromisoformat(coach.since) if coach.since is not None else last.replace(day=1)
    worked = (day - max(since, last.replace(day=1))).days
    return round(coach.pay / 12 * max(worked, 0) / last.day)


def _pace(world: World, coach: Coach, style: str) -> float:
    """How much of ``style`` a side learns from him a week."""
    tier = world.defs.coaches.tiers[coach.tier]
    own, other = tier.known
    return (own if style == coach.style else other if style == coach.second else 0.0) / tier.weeks


@dataclass(frozen=True)
class Training:
    """What his coaches do for his players' growth this month."""

    factor: npt.NDArray[np.float64]  # x each player's growth
    focus: npt.NDArray[np.float64]  # (players, attributes): where points go besides (shares)


def training(conn: Connection, world: World, meta: CareerMeta, ids: list[int],
             groups: list[PositionGroup]) -> Training | None:
    """For the players ``ids`` (of ``groups``); None if he has no coaches or no club."""
    hired = load(conn).hired
    if not hired or meta.user_club_id is None:
        return None
    own = set(pf.own_players(conn, meta.user_club_id))
    factor, focus = np.ones(len(ids)), np.zeros((len(ids), len(ATTRIBUTES)))
    rules = world.defs.coaches
    for coach in hired:
        needs = world.defs.styles[coach.style].needs
        for i, (pid, group) in enumerate(zip(ids, groups, strict=True)):
            asked = {ATTR_INDEX[name] for need in needs if group in need.who
                     for name in need.ratings} if pid in own else set()
            if asked:
                factor[i] *= 1 + rules.tiers[coach.tier].growth
                focus[i, sorted(asked)] = 1.0
    total = np.maximum(focus.sum(axis=1, keepdims=True), 1.0)
    return Training(factor, rules.focus * focus / total)


def days_to_learn(world: World, known: float, hired: Sequence[Coach], style: str) -> int:
    """How long until his side knows ``style`` as well as these coaches can teach it."""
    most = limits(world, hired).get(style, 0.0)
    if known >= most:
        return 0
    return int(np.ceil((most - known) / max(_pace(world, coach, style) for coach in hired) * 7))

