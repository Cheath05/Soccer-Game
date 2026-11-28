"""Knockout cups through a season (data/config/cups/*.yaml, dates in each country's calendar).

Every country's cups are played on its own calendar (calendars/<nation>-*.yaml, cups:), so each
league keeps to its own country's dates. Each round is drawn once the one before it is over.
Where a round sends more clubs through than half of those in it, the highest-ranked are exempt
(a bye). A club's league match within two days of a cup match is moved to the nearest free day
for both clubs, a midweek where possible, as real fixture lists are rearranged; leagues a round
``blocks`` play nothing that day in the first place. The winner of a tie earns that round's prize
money (``cup_prizes`` in finance.yaml), a one-off ``prize`` in the club's ledger."""

from collections import Counter
from datetime import date, timedelta
from typing import Any

from sqlalchemy import Connection, Row, func, or_, select, text, update

from footsim.competitions.calendars import shifted_calendar
from footsim.core.rng import derive_rng
from footsim.defs.calendar import SeasonCalendarDef
from footsim.defs.cups import CupDef
from footsim.match.report import Decider
from footsim.persistence.schema import (
    club,
    club_league_membership,
    competition,
    cup_tie,
    fixture,
    league_final,
    nation,
)
from footsim.world.context import World
from footsim.world.finance import Entry, post
from footsim.world.meta import CareerMeta
from footsim.world.news_scope import NewsScope
from footsim.world.squads import club_name

REST_DAYS = 2  # clear days a club gets between two matches
MIDWEEK = (1, 2)  # Tuesday, Wednesday: where a rearranged match goes if it can
CUP_SHIFT = 7  # the most days a cup tie moves earlier (or a final later) for a European match


def cups_in(world: World, calendar: SeasonCalendarDef) -> list[CupDef]:
    """The cups this calendar has dates for."""
    return [world.defs.cups[key] for key in calendar.cups if key in world.defs.cups]


def season_calendar_of(world: World, calendar_key: str, season_id: int) -> SeasonCalendarDef:
    """One of the calendars in the data (England's, Spain's...) for season ``season_id``."""
    return shifted_calendar(world.defs.calendars[calendar_key], season_id - 1)


def season_cups(world: World, season_id: int) -> list[tuple[CupDef, SeasonCalendarDef]]:
    """Every cup with dates in season ``season_id``, each with the calendar that dates it: its
    own country's, whichever country the career started in."""
    result = []
    for key in sorted(world.defs.calendars):
        calendar = season_calendar_of(world, key, season_id)
        result += [(cup, calendar) for cup in cups_in(world, calendar)]
    return result


def cups_in_play(conn: Connection, world: World, season_id: int
                 ) -> list[tuple[CupDef, SeasonCalendarDef]]:
    """The season's cups whose leagues are all in the career. A save from before a country's
    league has no clubs for its cups until its next season, when the league is added."""
    leagues = {r.key for r in conn.execute(select(competition.c.key))}
    return [(cup, calendar) for cup, calendar in season_cups(world, season_id)
            if {e.league for e in cup.entrants} <= leagues]


def _tiers(world: World) -> tuple[int, ...]:
    """The clear days a rearranged match looks for: REST_DAYS if any day has them, else (a
    crowded season) rules/rescheduling.yaml crowded_rest_days, never fewer."""
    return tuple(sorted({REST_DAYS, world.defs.rescheduling.crowded_rest_days}, reverse=True))


def blocked_dates(world: World, calendar: SeasonCalendarDef, league_key: str) -> set[date]:
    """Days a league plays nothing because a cup round has them (its ``blocks``). ``calendar``
    is the league's own country's."""
    days: set[date] = set()
    for cup in cups_in(world, calendar):
        for rnd, legs in zip(cup.rounds, calendar.cups[cup.key], strict=True):
            if league_key in rnd.blocks:
                days.update(legs)
    return days


def cup_competition_id(conn: Connection, cup: CupDef) -> int:
    """A cup's competition row, added the first time it's played."""
    existing = conn.execute(select(competition.c.id).where(competition.c.key == cup.key)).first()
    if existing is not None:
        return int(existing.id)
    nation_id = conn.execute(text("SELECT id FROM nation WHERE code = :code"),
                             {"code": cup.nation}).scalar()
    inserted = conn.execute(competition.insert().values(
        key=cup.key, name=cup.name, short_name=cup.short_name, nation_id=nation_id,
        type="cup", tier=None, sim_level="playable"))
    key = inserted.inserted_primary_key
    assert key is not None
    return int(key[0])


def start_cups(conn: Connection, world: World, meta: CareerMeta, today: date) -> list[str]:
    """Draw the first round of each of the season's cups, in every country."""
    messages: list[str] = []
    for cup, calendar in cups_in_play(conn, world, meta.season_id):
        messages += _draw(conn, world, meta, calendar, cup, 0, today)
    return messages


def progress_cups(conn: Connection, world: World, meta: CareerMeta, today: date,
                  scope: NewsScope | None = None) -> list[str]:
    """Settle the ties played so far, and draw the next round once a round is over. The news
    leaves out the cups of countries the user doesn't follow (``scope``)."""
    out: list[str] = []
    ids = {r.key: r.id for r in conn.execute(select(competition.c.id, competition.c.key))}
    for cup, calendar in cups_in_play(conn, world, meta.season_id):
        messages: list[str] = []
        _progress_cup(conn, world, meta, today, cup, calendar, ids, messages)
        if scope is None or scope.follows_nation(cup.nation):
            out += messages
    return out


def _progress_cup(conn: Connection, world: World, meta: CareerMeta, today: date, cup: CupDef,
                  calendar: SeasonCalendarDef, ids: dict[str, int], messages: list[str]
                  ) -> None:
    """One cup's day (``progress_cups``): its news goes into ``messages``."""
    ties = _ties(conn, meta.season_id, ids[cup.key]) if cup.key in ids else []
    if not ties:
        # A save from before the cups, in a season whose first round is still to come:
        # start it now (its league matches are rearranged around the ties as usual).
        if today + timedelta(days=REST_DAYS) < calendar.cups[cup.key][0][0]:
            messages += _draw(conn, world, meta, calendar, cup, 0, today)
        return
    current = max(t.round for t in ties)
    if today < calendar.cups[cup.key][current][0]:
        return  # none of this round's matches is due yet
    decided = []
    for t in ties:
        if t.round == current and t.winner_club_id is None:
            winner = _winner(conn, meta.season_id, cup.key, t)
            if winner is not None:
                conn.execute(update(cup_tie).where(cup_tie.c.id == t.id)
                             .values(winner_club_id=winner))
                decided.append((t, winner))
    # Prize money, once: a tie is decided only while it has no winner, so a day that runs
    # again pays nothing more.
    post(conn, today, meta.season_id, [
        Entry(winner, "prize", cup_prize_cents(world, cup, current), ids[cup.key])
        for _, winner in decided])
    messages += _results_news(conn, meta, cup, current, decided)
    if any(t.round == current and t.winner_club_id is None
           for t in _ties(conn, meta.season_id, ids[cup.key])):
        return
    if current + 1 < len(cup.rounds):
        messages += _draw(conn, world, meta, calendar, cup, current + 1, today)
    elif decided:
        messages.append(f"{club_name(conn, decided[0][1])} win the {cup.name}.")


def cup_prize_cents(world: World, cup: CupDef, round_index: int) -> int:
    """The prize money, in cents, for winning a tie in round ``round_index`` of ``cup``
    (``cup_prizes`` in finance.yaml)."""
    return round(world.defs.finance.cup_prizes[cup.key][round_index] * 100)


def cup_decider(conn: Connection, world: World, fx: Row[Any]) -> Decider | None:
    """Knockout rules for a cup fixture; None for a first leg."""
    rnd = world.defs.cups[fx.stage].rounds[fx.round]
    if rnd.legs == 1:
        return Decider(extra_time=rnd.extra_time, penalties=rnd.penalties)
    if fx.leg != 2:
        return None
    first = conn.execute(select(fixture).where(
        fixture.c.season_id == fx.season_id, fixture.c.stage == fx.stage,
        fixture.c.round == fx.round, fixture.c.tie == fx.tie, fixture.c.leg == 1)).one()
    prior = ((first.home_goals, first.away_goals) if first.home_club_id == fx.home_club_id
             else (first.away_goals, first.home_goals))
    return Decider(extra_time=rnd.extra_time, penalties=rnd.penalties, first_leg=prior)


def _ties(conn: Connection, season_id: int, competition_id: int) -> list[Row[Any]]:
    return list(conn.execute(select(cup_tie).where(
        cup_tie.c.season_id == season_id, cup_tie.c.competition_id == competition_id,
    ).order_by(cup_tie.c.round, cup_tie.c.id)).all())


def _winner(conn: Connection, season_id: int, cup_key: str, tie: Row[Any]) -> int | None:
    games = conn.execute(select(fixture).where(
        fixture.c.season_id == season_id, fixture.c.stage == cup_key,
        fixture.c.round == tie.round, fixture.c.tie == tie.tie,
    ).order_by(fixture.c.leg)).all()
    if not games or any(g.status != "played" for g in games):
        return None
    goals = {tie.club_a_id: 0, tie.club_b_id: 0}
    for g in games:
        goals[g.home_club_id] += g.home_goals
        goals[g.away_club_id] += g.away_goals
    if goals[tie.club_a_id] != goals[tie.club_b_id]:
        return int(tie.club_a_id if goals[tie.club_a_id] > goals[tie.club_b_id]
                   else tie.club_b_id)
    last = games[-1]
    if last.home_pens is None:
        return None
    return int(last.home_club_id if last.home_pens > last.away_pens else last.away_club_id)


def _standing(conn: Connection, world: World, season_id: int
              ) -> dict[int, tuple[int, int, int, int]]:
    """Each league club's place for exemptions and entry: its league's tier this season, then
    last season's tier and finish (promoted clubs below those who stayed up), then its
    reputation (all a first season has to go on)."""
    key_of = {r.id: r.key for r in conn.execute(select(competition.c.id, competition.c.key))}

    def tier(competition_id: int) -> int:
        return world.defs.leagues[key_of[competition_id]].tier

    now = {r.club_id: tier(r.competition_id) for r in conn.execute(
        select(club_league_membership).where(club_league_membership.c.season_id == season_id))
        if key_of[r.competition_id] in world.defs.leagues}
    last = {r.club_id: (tier(r.competition_id), r.position) for r in conn.execute(
        select(league_final).where(league_final.c.season_id == season_id - 1))
        if key_of[r.competition_id] in world.defs.leagues}
    reputation = {r.id: r.reputation for r in conn.execute(select(club.c.id, club.c.reputation))}
    return {c: (t, *last.get(c, (t, 99)), -reputation.get(c, 0)) for c, t in now.items()}


def _entrants(conn: Connection, cup: CupDef, round_index: int, season_id: int,
              standing: dict[int, tuple[int, int, int, int]]) -> list[int]:
    ids = {r.key: r.id for r in conn.execute(select(competition.c.id, competition.c.key))}
    clubs: list[int] = []
    for entry in cup.entering(round_index):
        query = select(club_league_membership.c.club_id).where(
            club_league_membership.c.season_id == season_id,
            club_league_membership.c.competition_id == ids[entry.league])
        if entry.nation is not None:  # the league's clubs of one nation (MLS's US clubs)
            query = query.join(club, club.c.id == club_league_membership.c.club_id).where(
                club.c.nation_id == select(nation.c.id).where(
                    nation.c.code == entry.nation).scalar_subquery())
        members = [r.club_id for r in conn.execute(query)]
        members.sort(key=lambda c: standing[c][1:])  # last season's finish within the league
        if entry.ranks is not None:
            members = members[entry.ranks[0] - 1:entry.ranks[1]]
        clubs += members
    return clubs


def _draw(conn: Connection, world: World, meta: CareerMeta, calendar: SeasonCalendarDef,
          cup: CupDef, round_index: int, today: date) -> list[str]:
    season_id = meta.season_id
    competition_id = cup_competition_id(conn, cup)
    rnd = cup.rounds[round_index]
    standing = _standing(conn, world, season_id)
    carried = [t.winner_club_id for t in _ties(conn, season_id, competition_id)
               if t.round == round_index - 1]
    clubs = carried + _entrants(conn, cup, round_index, season_id, standing)
    through = rnd.qualifiers if rnd.qualifiers is not None else len(clubs) // 2
    exempt = sorted(clubs, key=lambda c: standing.get(c, (99, 99, 99, 0)))[:2 * through
                                                                           - len(clubs)]
    playing = [c for c in clubs if c not in set(exempt)]
    rng = derive_rng(meta.seed, "cup-draw", season_id, cup.key, round_index)
    order = [playing[k] for k in rng.permutation(len(playing))]
    ties = list(zip(order[0::2], order[1::2], strict=True))
    if rnd.host == "higher_ranked":  # the better-placed club hosts
        worst = (99, 99, 99, 0)
        ties = [(a, b) if standing.get(a, worst) <= standing.get(b, worst) else (b, a)
                for a, b in ties]
    rows = [{"tie": f"B{n}", "club_a_id": c, "club_b_id": None, "winner_club_id": c}
            for n, c in enumerate(exempt, start=1)]
    rows += [{"tie": str(n), "club_a_id": a, "club_b_id": b, "winner_club_id": None}
             for n, (a, b) in enumerate(ties, start=1)]
    conn.execute(cup_tie.insert(), [{"season_id": season_id, "competition_id": competition_id,
                                     "round": round_index, **row} for row in rows])
    days = calendar.cups[cup.key][round_index]
    for n, (a, b) in enumerate(ties, start=1):
        legs = [(a, b)] if rnd.legs == 1 else [(a, b), (b, a)]
        for leg, ((home, away), day) in enumerate(zip(legs, days, strict=True), start=1):
            conn.execute(fixture.insert().values(
                season_id=season_id, competition_id=competition_id, stage=cup.key,
                round=round_index, tie=str(n), leg=leg if rnd.legs == 2 else None,
                date=day.isoformat(), home_club_id=home, away_club_id=away,
                neutral=int(rnd.neutral), status="scheduled"))
    for a, b in ties:
        for club_id in (a, b):
            for day in days:
                clear_way(conn, world, club_id, day, today)
    # A tie too close to one of its clubs' European matches, or to another cup tie already
    # moved for one, moves (European dates never do).
    for fx in conn.execute(select(fixture).where(
            fixture.c.season_id == season_id, fixture.c.stage == cup.key,
            fixture.c.round == round_index).order_by(fixture.c.id)).all():
        if _near_fixed(conn, fx):
            _move_cup_tie(conn, world, fx, today)
    return _draw_news(conn, meta, cup, round_index, ties, exempt, days)


def make_room(conn: Connection, world: World, club_id: int, day: date, today: date
              ) -> list[int]:
    """A European match for ``club_id`` on ``day``: move its league matches (``clear_way``)
    and its domestic cup ties too close to it to free days nearby. The cup matches moved."""
    clear_way(conn, world, club_id, day, today)
    moved: list[int] = []
    window = ((day - timedelta(days=REST_DAYS)).isoformat(),
              (day + timedelta(days=REST_DAYS)).isoformat())
    for fx in conn.execute(select(fixture).where(
            fixture.c.status == "scheduled", fixture.c.stage.in_(list(world.defs.cups)),
            or_(fixture.c.home_club_id == club_id, fixture.c.away_club_id == club_id),
            fixture.c.date.between(*window))).all():
        if _move_cup_tie(conn, world, fx, today):
            moved.append(fx.id)
    return moved


def moved_ties_news(conn: Connection, world: World, meta: CareerMeta,
                    fixture_ids: list[int]) -> list[str]:
    """News of the user's cup matches that ``make_room`` moved (their draw gave the old date)."""
    user = meta.user_club_id
    lines = []
    for fx in conn.execute(select(fixture).where(fixture.c.id.in_(sorted(set(fixture_ids))))
                           .order_by(fixture.c.date)).all():
        if user not in (fx.home_club_id, fx.away_club_id):
            continue
        cup = world.defs.cups[fx.stage]
        day = date.fromisoformat(fx.date)
        lines.append(f"{cup.name} {cup.rounds[fx.round].name.lower()}: "
                     f"{club_name(conn, fx.home_club_id)} v {club_name(conn, fx.away_club_id)} "
                     f"moves to {day:%a} {day.day} {day:%b}, to make room for a European "
                     f"match.")
    return lines


def _near_fixed(conn: Connection, fx: Row[Any]) -> bool:
    """Whether a cup tie's match is within REST_DAYS of another of its clubs' matches that
    isn't a league match (those move out of a cup tie's way): a European match, or another
    cup's tie (moved for a European one)."""
    day = date.fromisoformat(fx.date)
    window = ((day - timedelta(days=REST_DAYS)).isoformat(),
              (day + timedelta(days=REST_DAYS)).isoformat())
    return conn.execute(select(fixture.c.id).where(
        fixture.c.id != fx.id, fixture.c.stage != "league",
        or_(fixture.c.stage != fx.stage, fixture.c.round != fx.round,
            fixture.c.tie != fx.tie),
        or_(fixture.c.home_club_id.in_((fx.home_club_id, fx.away_club_id)),
            fixture.c.away_club_id.in_((fx.home_club_id, fx.away_club_id))),
        fixture.c.date.between(*window))).first() is not None


def _free_cup_day(conn: Connection, world: World, fx: Row[Any], today: date) -> date | None:
    """The nearest day both clubs of a domestic cup tie are free (REST_DAYS clear of their
    other matches): after today and at most CUP_SHIFT earlier, or later but before the cup's
    next round (so the tie is decided in time for its draw; a final at most CUP_SHIFT later),
    and on the right side of its other leg. Away from its country's other cup dates too if it
    can be (their ties may not be drawn yet)."""
    original = date.fromisoformat(fx.date)
    low = max(today + timedelta(days=1), original - timedelta(days=CUP_SHIFT))
    high = original + timedelta(days=CUP_SHIFT)
    calendar = _cup_calendar(world, fx.stage, fx.season_id)
    if calendar is not None and fx.round + 1 < len(calendar.cups[fx.stage]):
        high = calendar.cups[fx.stage][fx.round + 1][0] - timedelta(days=REST_DAYS + 1)
    if fx.leg is not None:
        other = conn.execute(select(fixture.c.date).where(
            fixture.c.season_id == fx.season_id, fixture.c.stage == fx.stage,
            fixture.c.round == fx.round, fixture.c.tie == fx.tie,
            fixture.c.id != fx.id)).scalar()
        if other is not None:
            gap = timedelta(days=REST_DAYS + 1)
            if fx.leg == 1:
                high = min(high, date.fromisoformat(other) - gap)
            else:
                low = max(low, date.fromisoformat(other) + gap)
    clubs = (fx.home_club_id, fx.away_club_id)
    rows = conn.execute(select(fixture.c.date, fixture.c.stage, fixture.c.status).where(
        fixture.c.id != fx.id,
        or_(fixture.c.home_club_id.in_(clubs), fixture.c.away_club_id.in_(clubs)))).all()
    cup_days = ({day + timedelta(days=k)
                 for key, rounds in calendar.cups.items() for n, legs in enumerate(rounds)
                 if (key, n) != (fx.stage, fx.round)
                 for day in legs for k in range(-REST_DAYS, REST_DAYS + 1)}
                if calendar is not None else set())
    for rest in _tiers(world):  # full rest if any day has it, else a crowded season's
        fixed: set[date] = set()  # near either club's cup, European or played matches: never
        league: Counter[date] = Counter()  # near its league matches: they can move instead
        for row in rows:
            day = date.fromisoformat(row.date)
            near = [day + timedelta(days=k) for k in range(-rest, rest + 1)]
            if row.stage == "league" and row.status == "scheduled":
                league.update(near)
            else:
                fixed.update(near)
        free = [low + timedelta(days=k) for k in range((high - low).days + 1)
                if low + timedelta(days=k) not in fixed]
        if free:
            return min(free, key=lambda d: (d in cup_days, league[d], abs((d - original).days),
                                            d.weekday() not in MIDWEEK, d < original))
    return None


def _move_cup_tie(conn: Connection, world: World, fx: Row[Any], today: date) -> bool:
    """Move a domestic cup tie to ``_free_cup_day``, and the league matches then too close to
    it out of its way (``clear_way``). Whether its date changed."""
    moved = _free_cup_day(conn, world, fx, today)
    if moved is None:
        return False
    conn.execute(update(fixture).where(fixture.c.id == fx.id).values(date=moved.isoformat()))
    for club_id in (fx.home_club_id, fx.away_club_id):
        clear_way(conn, world, club_id, moved, today)
    return bool(moved.isoformat() != fx.date)


def _cup_calendar(world: World, cup_key: str, season_id: int) -> SeasonCalendarDef | None:
    """The calendar (its country's) that dates a cup, for season ``season_id``."""
    for key, calendar in world.defs.calendars.items():
        if cup_key in calendar.cups:
            return season_calendar_of(world, key, season_id)
    return None


def clear_way(conn: Connection, world: World, club_id: int, cup_day: date,
               today: date) -> None:
    """Move any league match of ``club_id`` too close to his cup match on ``cup_day``."""
    window = ((cup_day - timedelta(days=REST_DAYS)).isoformat(),
              (cup_day + timedelta(days=REST_DAYS)).isoformat())
    clashes = conn.execute(select(fixture).where(
        fixture.c.status == "scheduled", fixture.c.stage == "league",
        or_(fixture.c.home_club_id == club_id, fixture.c.away_club_id == club_id),
        fixture.c.date.between(*window))).all()
    for fx in clashes:
        day = _free_day(conn, world, fx, today)
        if day is not None:
            conn.execute(update(fixture).where(fixture.c.id == fx.id)
                         .values(date=day.isoformat()))


def _free_day(conn: Connection, world: World, fx: Row[Any], today: date) -> date | None:
    """A day both clubs are free for a moved league match, after today, within the league's
    season, outside its country's international windows and winter break, and clear of its
    country's cup dates (all on the league's own calendar): one within nearby_days of its date
    if there is one (rules/rescheduling.yaml: a Saturday match after a Thursday European tie
    goes to the Sunday), else the nearest midweek, else the nearest day; later rather than
    earlier."""
    key: str = conn.execute(select(competition.c.key).where(
        competition.c.id == fx.competition_id)).scalar_one()
    league = world.defs.leagues[key]
    calendar = season_calendar_of(world, league.calendar, fx.season_id)
    phase = None
    if league.phases:  # a phase's match stays within the phase's dates
        total = int(conn.execute(select(func.max(fixture.c.round)).where(
            fixture.c.competition_id == fx.competition_id, fixture.c.season_id == fx.season_id,
            fixture.c.stage == "league")).scalar() or 1)
        size = max(1, total // len(league.phases))
        phase = league.phases[min(len(league.phases) - 1, (fx.round - 1) // size)].key
    dates = calendar.competitions[league.calendar_key(phase)]
    clubs = (fx.home_club_id, fx.away_club_id)
    others = [date.fromisoformat(row.date) for row in conn.execute(select(fixture.c.date).where(
        fixture.c.id != fx.id,
        or_(fixture.c.home_club_id.in_(clubs), fixture.c.away_club_id.in_(clubs))))]
    cup_days = {day + timedelta(days=k) for rounds in calendar.cups.values() for legs in rounds
                for day in legs for k in range(-REST_DAYS, REST_DAYS + 1)}
    original = date.fromisoformat(fx.date)
    nearby = world.defs.rescheduling.nearby_days
    for rest in _tiers(world):  # full rest if any day has it, else a crowded season's
        busy = {played + timedelta(days=k) for played in others for k in range(-rest, rest + 1)}
        free = []
        day = max(today + timedelta(days=1), dates.start)
        while day <= dates.end:
            paused = (dates.pause_for_international_windows
                      and calendar.in_international_window(day))
            resting = any(b.contains(day) for b in calendar.blackout)
            if day not in busy and not paused and not resting:
                free.append(day)
            day += timedelta(days=1)
        clear = [d for d in free if d not in cup_days] or free
        near = [d for d in clear if abs((d - original).days) <= nearby]
        if near:
            return min(near, key=lambda d: (abs((d - original).days), d < original))
        if clear:
            return min(clear, key=lambda d: (d.weekday() not in MIDWEEK,
                                             abs((d - original).days), d < original))
    return None


def _draw_news(conn: Connection, meta: CareerMeta, cup: CupDef, round_index: int,
               ties: list[tuple[int, int]], exempt: list[int], days: list[date]) -> list[str]:
    user = meta.user_club_id
    if user is None:
        return []
    name = cup.rounds[round_index].name
    if user in exempt:
        return [f"{club_name(conn, user)} are exempt from the {cup.name} {name.lower()}."]
    for a, b in ties:
        if user in (a, b):
            moved: list[str] = list(conn.execute(select(fixture.c.date).where(  # for Europe?
                fixture.c.season_id == meta.season_id, fixture.c.stage == cup.key,
                fixture.c.round == round_index,
                or_(fixture.c.home_club_id == user, fixture.c.away_club_id == user))
                .order_by(fixture.c.date)).scalars())
            when = " and ".join(f"{d:%a} {d.day} {d:%b}" for d in (
                [date.fromisoformat(m) for m in moved] or days))
            return [f"{cup.name} {name.lower()} draw: {club_name(conn, a)} v "
                    f"{club_name(conn, b)} ({when})."]
    return []


def _results_news(conn: Connection, meta: CareerMeta, cup: CupDef, round_index: int,
                  decided: list[tuple[Row[Any], int]]) -> list[str]:
    user = meta.user_club_id
    if user is None:
        return []
    for tie, winner in decided:
        if user in (tie.club_a_id, tie.club_b_id) and winner != user:
            name = cup.rounds[round_index].name.lower()
            return [f"{club_name(conn, user)} are out of the {cup.name}, beaten by "
                    f"{club_name(conn, winner)} in the {name}."]
    return []
