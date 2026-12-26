"""Finding players anywhere in the world: narrowed by country, league, position, age and more, in
any order, a page at a time. Every kind of career has it, for the professionals (the transfer
market's players) and for college's. Potential is only the public estimate, never his hidden
value."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Literal

import numpy as np
import numpy.typing as npt
from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import Connection, text

from footsim.api.market_view import market_view
from footsim.api.queries import players_named
from footsim.api.routes import Session
from footsim.api.schemas import ClubRef
from footsim.api.session import CareerSession
from footsim.scouting.estimates import OTHER_CLUB_KNOWLEDGE, OWN_CLUB_KNOWLEDGE, potential_ranges
from footsim.world.context import World, get_world
from footsim.world.international.common import nation_ids
from footsim.world.managing.profile import sharper
from footsim.world.market import FREE, read_players
from footsim.world.meta import CareerMeta, read_key, read_meta, write_key
from footsim.world.money import quote
from footsim.world.squads import display_name
from footsim.world.watching import SHORTLIST, UPDATES

router = APIRouter(prefix="/api/market")
PAGE_LIMIT = 100
RATED = 5  # matches before a player's average rating says anything (for ordering by it)

Who = Literal["pro", "college"]
Sort = Literal["overall", "potential", "growth", "value", "wage", "age", "name", "country", "club",
               "league", "position", "contract", "apps", "goals", "assists", "rating", "added"]
POSITIONS = ("GK", "CB", "FB", "DM", "CM", "AM", "W", "ST")

Ints = npt.NDArray[np.int64]
Floats = npt.NDArray[np.float64]


class FoundPlayer(BaseModel):
    id: int
    name: str
    age: int
    position: str  # his position group
    overall: int
    potential_low: int
    potential_high: int
    country: str | None
    club: ClubRef | None  # None: a free agent
    league: str | None  # a college player's: his conference
    value_eur: int | None  # None: a college player
    wage_eur: int | None  # None: a college player or a free agent
    contract_end: str | None
    listed: bool
    shortlisted: bool
    yours: bool
    apps: int  # this season, in every competition
    goals: int
    assists: int
    rating: float | None


class FoundPlayers(BaseModel):
    total: int  # how many match, of whom ``players`` are a page
    players: list[FoundPlayer]


class Choice(BaseModel):
    key: str
    name: str
    players: int


class CountryChoice(Choice):
    code: str | None  # its FIFA code
    region: str | None  # its confederation


class ChoicesOut(BaseModel):
    """What the search can be narrowed to: only where there are players."""

    countries: list[CountryChoice]
    leagues: list[Choice]
    shortlisted: int


@dataclass
class _Everyone:
    """Every professional, or every college player, a row each."""

    ids: Ints
    age: Floats
    position: npt.NDArray[np.str_]
    overall: Floats
    club: Ints  # FREE: none
    names: list[str]
    country: Ints  # its place in ``_Names.countries``, 0: not known
    league: list[str]  # his league's key, "" for none
    ends: list[str]  # his contract's last day, "" for none
    potential: Ints  # the hidden value: only the estimates are shown
    value: Ints | None = None
    wage: Ints | None = None
    listed: npt.NDArray[np.bool_] | None = None
    apps: Ints | None = None
    goals: Ints | None = None
    assists: Ints | None = None
    rating: Floats | None = None


@dataclass
class _Country:
    name: str
    code: str | None = None
    region: str | None = None


@dataclass
class _Names:
    clubs: dict[int, str]
    countries: dict[int, _Country]  # by the first of its rows in the save
    leagues: dict[str, str]
    first: dict[int, int]  # a nation's id: its country's (the save has some under two names)


def _everyone(session: CareerSession, conn: Connection, world: World, meta: CareerMeta,
              who: Who) -> tuple[_Everyone, _Names]:
    """The world's players today, kept until the career changes (``unchanged.Watch``)."""
    watch, key = session.watch, (_everyone, who)
    if watch is not None:
        version, kept = watch.get(key)
        if kept is not None:
            return kept  # type: ignore[no-any-return]
    names = _names(conn, world, meta, who)
    found = _read(session, conn, world, meta, who, *names), names[0]
    if watch is not None:
        watch.keep(key, found, version)
    return found


def _names(conn: Connection, world: World, meta: CareerMeta, who: Who
           ) -> tuple[_Names, dict[int, str]]:
    """What clubs, countries and leagues are called, and each club's league."""
    clubs = {int(r.id): str(r.name) for r in conn.execute(text("SELECT id, name FROM club"))}
    countries = {int(r.id): _Country(str(r.name))
                 for r in conn.execute(text("SELECT id, name FROM nation"))}
    first = {i: i for i in countries}
    for code, ids in nation_ids(conn, world).items():
        team = world.defs.international.teams.get(code)
        if ids and team is not None:
            first |= dict.fromkeys(ids, min(ids))
            countries[min(ids)] = _Country(team.name, code, team.confederation)
    if who == "pro":
        rows = conn.execute(text(
            "SELECT m.club_id, c.key, c.name FROM club_league_membership m JOIN competition c "
            "ON c.id = m.competition_id WHERE m.season_id = :s"), {"s": meta.season_id}).all()
        return (_Names(clubs, countries, {str(r.key): str(r.name) for r in rows}, first),
                {int(r.club_id): str(r.key) for r in rows})
    college = world.defs.college
    conferences = {k: c.name for k, c in college.conferences.items()}
    if college.lower is not None:
        for division in college.lower.divisions.values():
            conferences |= {k: c.name for k, c in division.conferences.items()}
    league_of = {int(r[0]): str(r[1]) for r in conn.execute(text(
        "SELECT club_id, conference FROM college_team "
        "UNION ALL SELECT club_id, conference FROM lower_team"))}
    return _Names(clubs, countries, conferences, first), league_of


def _read(session: CareerSession, conn: Connection, world: World, meta: CareerMeta, who: Who,
          names: _Names, league_of: dict[int, str]) -> _Everyone:
    people = {int(r[0]): r for r in conn.execute(text(
        "SELECT pe.id, pe.first_name, pe.last_name, pe.known_as, pe.nation_id, p.pa_hidden, "
        "k.club_id, k.end_date FROM person pe JOIN player p ON p.person_id = pe.id "
        "LEFT JOIN contract k ON k.person_id = pe.id AND k.is_active = 1 AND k.kind != 'loan' "
        "WHERE p.retired_on IS NULL"))}
    market = market_view(session, conn, world, meta) if who == "pro" else None
    players = market.players if market is not None else read_players(conn, world, college=True)
    rows = [people[i] for i in players.id_list]
    club = np.array([r[6] if r[6] is not None else FREE for r in rows], dtype=np.int64)
    everyone = _Everyone(
        ids=players.ids, age=(meta.current_date.toordinal() - players.born) / 365.25,
        position=players.primary, overall=players.overall, club=club,
        names=[display_name(r[1], r[2], r[3]) for r in rows],
        country=np.array([names.first.get(r[4], 0) for r in rows], dtype=np.int64),
        league=[league_of.get(c, "") for c in club.tolist()],
        ends=[r[7] or "" for r in rows],
        potential=np.array([r[5] for r in rows], dtype=np.int64))
    if market is not None:
        everyone.value, everyone.listed = market.value, market.listed
        everyone.wage = np.where(club == FREE, 0, market.wage)
    _add_season(conn, meta, everyone, players.index)
    return everyone


def _add_season(conn: Connection, meta: CareerMeta, e: _Everyone, index: dict[int, int]) -> None:
    n = len(e.ids)
    totals = np.zeros((n, 3), dtype=np.int64)
    e.rating = np.zeros(n, dtype=np.float64)
    for r in conn.execute(text(
            "SELECT pm.player_id, COUNT(*), SUM(pm.goals), SUM(pm.assists), AVG(pm.rating) "
            "FROM player_match pm JOIN fixture f ON f.id = pm.fixture_id "
            "WHERE f.season_id = :s GROUP BY pm.player_id"), {"s": meta.season_id}):
        k = index.get(r[0])
        if k is not None:
            totals[k] = r[1], r[2], r[3]
            e.rating[k] = r[4]
    e.apps, e.goals, e.assists = totals.T


def _potentials(conn: Connection, world: World, meta: CareerMeta, e: _Everyone, rows: Ints
                ) -> tuple[Ints, Ints]:
    """The range of potential the user's staff see in each of ``rows``, as his page shows it."""
    known = np.where(e.club[rows] == (meta.user_club_id or 0), OWN_CLUB_KNOWLEDGE,
                     OTHER_CLUB_KNOWLEDGE) + sharper(conn, world, meta)
    return potential_ranges(e.potential[rows], e.overall[rows], e.age[rows].astype(np.int64),
                            known, meta.seed, e.ids[rows])


def _places(words: list[str]) -> Ints:
    """Each word's place in the alphabet, the empty ones last."""
    order = {w: n for n, w in enumerate(sorted(set(words), key=lambda w: (not w, w.casefold())))}
    return np.array([order[w] for w in words], dtype=np.int64)


@router.get("/players")
def players(  # noqa: PLR0913 (a filter each)
        session: Session, who: Who = "pro", sort: Sort = "overall", reverse: bool = False,
        name: Annotated[str | None, Query(max_length=40)] = None,
        position: Annotated[list[str] | None, Query()] = None,
        country: int | None = None, region: str | None = None, league: str | None = None,
        min_overall: int = 0, max_overall: int = 99, min_potential: int = 0,
        min_age: int = 0, max_age: int = 99, max_value_eur: int | None = None,
        max_wage_eur: int | None = None, free_agents: bool = False, listed_only: bool = False,
        ending: bool = False, shortlisted: bool = False, mine: bool = False,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=PAGE_LIMIT)] = 60) -> FoundPlayers:
    """The players who match, a page of them. ``sort`` starts from the end most want to see first
    (the best, the dearest, A, the youngest); ``reverse`` from the other. ``ending``: a contract
    that runs out this season. ``mine``: the user's own players too."""
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        e, names = _everyone(session, conn, world, meta, who)
        ages = np.floor(e.age)
        keep = ((e.overall >= min_overall) & (e.overall <= max_overall)
                & (ages >= min_age) & (ages <= max_age))
        if not mine and meta.user_club_id is not None:
            keep &= e.club != meta.user_club_id
        if position:
            keep &= np.isin(e.position, position)
        if country is not None:
            keep &= e.country == country
        if region:
            keep &= np.isin(e.country, [i for i, c in names.countries.items()
                                        if c.region == region])
        if league:
            keep &= np.array(e.league) == league
        if free_agents:
            keep &= e.club == FREE
        if listed_only:
            keep &= e.listed if e.listed is not None else False
        if max_value_eur is not None and e.value is not None:
            keep &= e.value <= max_value_eur
        if max_wage_eur is not None and e.wage is not None:
            keep &= e.wage <= max_wage_eur
        if ending:
            last = str(conn.execute(text("SELECT end_date FROM season WHERE id = :s"),
                                    {"s": meta.season_id}).scalar_one())
            keep &= np.array([bool(d) and d <= last for d in e.ends], dtype=bool)
        starred = [int(i) for i in read_key(conn, SHORTLIST, [])]
        if shortlisted:
            keep &= np.isin(e.ids, starred)
        if name and name.strip():
            keep &= np.isin(e.ids, [pid for pid, _ in players_named(conn, name)])
        rows = np.nonzero(keep)[0]
        # Everyone's potential is worked out only if it decides who is shown, or where.
        everyones = min_potential > 0 or sort in ("potential", "growth")
        low, high = _potentials(conn, world, meta, e, rows) if everyones else (rows, rows)
        if min_potential > 0:
            good = high >= min_potential
            rows, low, high = rows[good], low[good], high[good]
        key = _order(e, names, rows, low + high, sort, starred)
        if reverse:
            key = np.where(np.isnan(key), key, -key)
        # Those without one (a free agent's wage) come last either way; then the better first.
        order = np.lexsort((e.ids[rows], e.age[rows], -e.overall[rows], key))
        page = order[offset:offset + limit]
        shown = rows[page]
        low, high = (low[page], high[page]) if everyones else _potentials(
            conn, world, meta, e, shown)
        return FoundPlayers(total=len(rows), players=[
            _found(e, names, world, meta, int(k), int(lo), int(hi), set(starred))
            for k, lo, hi in zip(shown, low, high, strict=True)])


def _order(e: _Everyone, names: _Names, rows: Ints, potential: Ints, sort: Sort,
           starred: list[int]) -> Floats:
    """What ``rows`` are put in order by, the lowest first; NaN where there is nothing."""

    def words(of: Callable[[int], str]) -> Floats:
        found = [of(int(k)) for k in rows]
        return np.where([not w for w in found], np.nan, _places(found))

    def most(numbers: Any) -> Floats:  # what a college player has none of: all alike
        return -numbers[rows].astype(float) if numbers is not None else np.zeros(len(rows))

    if sort == "potential":
        return -potential.astype(float)
    if sort == "growth":  # the most still to come
        return 2 * e.overall[rows] - potential
    if sort == "age":
        return e.age[rows]
    if sort == "name":
        return words(lambda k: e.names[k])
    if sort == "country":
        return words(lambda k: _from(names, e, k) or "")
    if sort == "club":
        return words(lambda k: names.clubs.get(int(e.club[k]), ""))
    if sort == "league":
        return words(lambda k: names.leagues.get(e.league[k], ""))
    if sort == "contract":
        return words(lambda k: e.ends[k])
    if sort == "position":
        return np.array([POSITIONS.index(p) for p in e.position[rows]], dtype=float)
    if sort == "added":  # to the shortlist, the last first
        place = {pid: n for n, pid in enumerate(starred)}
        return np.array([-place[pid] if pid in place else np.nan for pid in e.ids[rows].tolist()],
                        dtype=float)
    if sort == "rating" and e.rating is not None and e.apps is not None:
        return np.where(e.apps[rows] < RATED, np.nan, -e.rating[rows])
    if sort == "wage" and e.wage is not None:
        return np.where(e.club[rows] == FREE, np.nan, -e.wage[rows].astype(float))
    return most({"value": e.value, "apps": e.apps, "goals": e.goals,
                 "assists": e.assists, "wage": e.wage}.get(sort, e.overall))


def _from(names: _Names, e: _Everyone, k: int) -> str | None:
    country = names.countries.get(int(e.country[k]))
    return country.name if country is not None else None


def _found(e: _Everyone, names: _Names, world: World, meta: CareerMeta, k: int, low: int,
           high: int, starred: set[int]) -> FoundPlayer:
    club, pid = int(e.club[k]), int(e.ids[k])
    assert e.apps is not None and e.goals is not None and e.assists is not None
    assert e.rating is not None
    apps = int(e.apps[k])
    return FoundPlayer(
        id=pid, name=e.names[k], age=int(e.age[k]), position=str(e.position[k]),
        overall=int(e.overall[k]), potential_low=low, potential_high=high,
        country=_from(names, e, k),
        club=ClubRef(id=club, name=names.clubs[club]) if club != FREE else None,
        league=names.leagues.get(e.league[k]),
        value_eur=quote(float(e.value[k]), world, meta.currency) if e.value is not None else None,
        wage_eur=int(e.wage[k]) if e.wage is not None and club != FREE else None,
        contract_end=e.ends[k] or None, listed=bool(e.listed[k]) if e.listed is not None else False,
        shortlisted=pid in starred, yours=club == meta.user_club_id, apps=apps,
        goals=int(e.goals[k]), assists=int(e.assists[k]),
        rating=round(float(e.rating[k]), 2) if apps else None)


class UpdateOut(BaseModel):
    day: str
    player_id: int | None  # None: about them all (the window has opened)
    text: str


class UpdatesOut(BaseModel):
    """What has become of the user's saved players, the latest first (world/watching.py)."""

    unread: int
    lines: list[UpdateOut]


@router.get("/saved/updates")
def saved_updates(session: Session) -> UpdatesOut:
    with session.read() as conn:
        return UpdatesOut.model_validate(read_key(conn, UPDATES, {"unread": 0, "lines": []}))


@router.put("/saved/updates/read")
def read_updates(session: Session) -> UpdatesOut:
    """The user has looked at them."""
    with session.write() as conn:
        kept = read_key(conn, UPDATES, {"unread": 0, "lines": []}) | {"unread": 0}
        write_key(conn, UPDATES, kept)
    session.autosave()
    return UpdatesOut.model_validate(kept)


@router.get("/players/choices")
def choices(session: Session, who: Who = "pro") -> ChoicesOut:
    """The countries players come from and the leagues they play in, by name."""
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        e, names = _everyone(session, conn, world, meta, who)
        from_, counts = np.unique(e.country, return_counts=True)
        countries = [CountryChoice(key=str(n), players=c, **vars(names.countries[n]))
                     for n, c in zip(from_.tolist(), counts.tolist(), strict=True) if n]
        keys, counts = np.unique(np.array(e.league), return_counts=True)
        leagues = [Choice(key=k, name=names.leagues[k], players=c)
                   for k, c in zip(keys.tolist(), counts.tolist(), strict=True) if k]
        kept = np.isin(e.ids, [int(i) for i in read_key(conn, SHORTLIST, [])])
    return ChoicesOut(countries=sorted(countries, key=lambda c: c.name.casefold()),
                      leagues=sorted(leagues, key=lambda c: c.name.casefold()),
                      shortlisted=int(kept.sum()))
