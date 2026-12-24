"""The season summary: how the season that has just ended went across the game (champions,
promotions and relegations), and for the user's squad (development, retirements, youth intake).

Built from the save after the rollover, not from the news messages, so it is the same however
the season ended. ``other_news`` keeps what the review doesn't cover out of those messages."""

import re
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date
from typing import Any

from sqlalchemy import Connection, Row, bindparam, func, select, text

from footsim.api import queries
from footsim.api.honours import european_runs, treble
from footsim.api.news import news_sections
from footsim.api.schemas import (
    ClubMoveOut,
    ClubRef,
    ConferenceChampionsOut,
    DevelopmentOut,
    HeadlineOut,
    HonourOut,
    PotentialOut,
    RetirementOut,
    SeasonFinalOut,
    SeasonReviewOut,
    YouthIntakeOut,
)
from footsim.importers.generate import age_on
from footsim.persistence.schema import (
    club,
    club_league_membership,
    competition,
    contract,
    cup_tie,
    league_final,
    league_title,
    nation,
    player_season_overall,
    recruit,
    season,
)
from footsim.scouting.estimates import OWN_CLUB_KNOWLEDGE, potential_label, potential_range
from footsim.world.college.common import is_college_club
from footsim.world.college.recruiting import JOINED, SIGNED
from footsim.world.college.season import NATIONAL_TITLE, college_competition
from footsim.world.context import World
from footsim.world.europe.common import KNOCKOUT, competitions_by_rank
from footsim.world.managing.profile import sharper
from footsim.world.meta import read_meta
from footsim.world.news_scope import news_scope
from footsim.world.overall_history import player_overalls, primary_positions
from footsim.world.squads import display_name

# News the season summary shows in its own sections (see world/season.py and lifecycle.py for
# where each is written), so the news list leaves them out.
_COVERED_NEWS = [re.compile(pattern) for pattern in (
    r"^Player development\. ",
    r"^The .+ season begins\.$",
    r" are .+ champions\.$",
    r" win the .+\.$",  # a play-off's or a cup's winners
    r" (promoted|relegated) to the .+\.$",
    r" retires at \d+\.$",
    r"^Youth intake: ",
    r"^College soccer: ",  # the NCAA's new classes: the College page shows them
)]


def other_news(messages: Iterable[str]) -> list[str]:
    """The news messages the season summary's sections don't already cover."""
    return [m for m in messages if not any(p.search(m) for p in _COVERED_NEWS)]


def _honours(conn: Connection, world: World, season_id: int, comps: dict[int, Row[Any]],
             names: dict[int, str]) -> list[HonourOut]:
    """The champions of each league and the winners of each cup. A play-off's winners aren't
    champions: they show among the promoted clubs (``_moves``, ``via_playoffs``)."""
    comp_ids = {c.key: cid for cid, c in comps.items()}

    def ref(club_id: int) -> ClubRef:
        return ClubRef(id=club_id, name=names[club_id])

    honours: list[HonourOut] = []
    for r in conn.execute(select(league_title).where(league_title.c.season_id == season_id)
                          .order_by(league_title.c.won_on, league_title.c.title)):
        comp = comps[r.competition_id]
        league = world.defs.leagues.get(comp.key)
        if league is not None:
            honours.append(HonourOut(kind="league", key=comp.key, name=r.title,
                                     nation=league.nation, tier=league.tier,
                                     winner=ref(r.club_id)))
    for cup in world.defs.cups.values():
        if cup.key not in comp_ids:
            continue
        final = conn.execute(select(cup_tie.c.winner_club_id).where(
            cup_tie.c.season_id == season_id, cup_tie.c.competition_id == comp_ids[cup.key],
            cup_tie.c.round == len(cup.rounds) - 1,
            cup_tie.c.winner_club_id.is_not(None))).first()
        if final is not None:
            honours.append(HonourOut(kind="cup", key=cup.key, name=cup.name, nation=cup.nation,
                                     tier=0, winner=ref(final.winner_club_id)))
    return sorted(honours, key=lambda h: (h.nation != "ENG", h.nation, h.kind == "cup", h.tier,
                                          h.key))


# --- headlines ------------------------------------------------------------------------
#
# Notable results, found in the database rather than in the news text. Each kind is a builder
# in ``_HEADLINE_BUILDERS``; a Treble comes first (kind "treble"), then the European
# competitions' winners (kind "continental_title").

# A country's top flight makes the headlines when the country has at least this many
# divisions in the game: the big leagues, not a one-division country's only league.
MAJOR_LEAGUE_MIN_DIVISIONS = 2
# A cup win is an upset when the winner's club reputation is at least this far below the mean
# reputation of the cup's strongest entrants (the favourites). For scale, top-flight clubs'
# reputations run about 63-89, second-tier clubs' about 46-67.
UPSET_REPUTATION_GAP = 20
UPSET_FAVOURITES = 3  # how many of the strongest entrants (by reputation) are the favourites


def _league_titles(conn: Connection, world: World, season_id: int, comps: dict[int, Row[Any]],
                   names: dict[int, str]) -> list[HeadlineOut]:
    """The champions of the top flight of every country with several divisions in the game."""
    divisions: dict[str, int] = defaultdict(int)
    for lg in world.defs.leagues.values():
        divisions[lg.nation] += 1
    headlines = []
    for r in conn.execute(select(league_title).where(league_title.c.season_id == season_id,
                                                     league_title.c.kind == "champion")):
        comp = comps[r.competition_id]
        league = world.defs.leagues.get(comp.key)
        if (league is None or divisions[league.nation] < MAJOR_LEAGUE_MIN_DIVISIONS
                or league.tier != min(lg.tier for lg in world.defs.leagues.values()
                                      if lg.nation == league.nation)):
            continue
        headlines.append((league.nation, HeadlineOut(
            kind="league_title", text=f"{names[r.club_id]} are {r.title} champions.",
            club=ClubRef(id=r.club_id, name=names[r.club_id]), competition=comp.name,
            nation=league.nation)))
    headlines.sort(key=lambda h: (h[0] != "ENG", h[0], h[1].competition))
    return [h for _, h in headlines]


def _cup_upsets(conn: Connection, world: World, season_id: int, comps: dict[int, Row[Any]],
                names: dict[int, str]) -> list[HeadlineOut]:
    """Cups won by a club from below the country's top flight, or far weaker than the
    favourites (``UPSET_REPUTATION_GAP``)."""
    comp_ids = {c.key: cid for cid, c in comps.items()}
    reputation = {r.id: r.reputation for r in conn.execute(select(club.c.id, club.c.reputation))}
    tier_of: dict[int, int] = {}
    for r in conn.execute(select(club_league_membership).where(
            club_league_membership.c.season_id == season_id)):
        tier_of[r.club_id] = comps[r.competition_id].tier or 0
    league_of = {r.club_id: comps[r.competition_id].name for r in conn.execute(
        select(club_league_membership).where(club_league_membership.c.season_id == season_id))}
    headlines = []
    for cup in world.defs.cups.values():
        if cup.key not in comp_ids:
            continue
        cid = comp_ids[cup.key]
        final = conn.execute(select(cup_tie.c.winner_club_id).where(
            cup_tie.c.season_id == season_id, cup_tie.c.competition_id == cid,
            cup_tie.c.round == len(cup.rounds) - 1,
            cup_tie.c.winner_club_id.is_not(None))).first()
        if final is None:
            continue
        winner = final.winner_club_id
        entrants = {club_id for r in conn.execute(select(cup_tie.c.club_a_id, cup_tie.c.club_b_id)
                                                  .where(cup_tie.c.season_id == season_id,
                                                         cup_tie.c.competition_id == cid))
                    for club_id in (r.club_a_id, r.club_b_id) if club_id is not None}
        top_flight = min((lg.tier for lg in world.defs.leagues.values()
                          if lg.nation == cup.nation), default=1)
        favourites = sorted((reputation[c] for c in entrants), reverse=True)[:UPSET_FAVOURITES]
        lower = tier_of.get(winner, top_flight) > top_flight
        weaker = bool(favourites) and (sum(favourites) / len(favourites)
                                       - reputation[winner] >= UPSET_REPUTATION_GAP)
        if not (lower or weaker):
            continue
        origin = league_of.get(winner)
        headlines.append(HeadlineOut(
            kind="cup_upset", text=f"{names[winner]} win the {cup.name}.",
            club=ClubRef(id=winner, name=names[winner]), competition=cup.name, nation=cup.nation,
            detail=(f"A shock: they play in the {origin}." if lower and origin
                    else "Far weaker than the favourites on paper.")))
    return sorted(headlines, key=lambda h: (h.nation != "ENG", h.nation, h.competition))


def _trebles(conn: Connection, world: World, season_id: int, comps: dict[int, Row[Any]],
             names: dict[int, str]) -> list[HeadlineOut]:
    """The Treble, if a club won it: its top league, its country's main cup and the Champions
    League in one season."""
    found = treble(conn, world, season_id)
    if found is None:
        return []
    name = names[found.club_id]
    return [HeadlineOut(
        kind="treble", text=f"{name} win the Treble.", club=ClubRef(id=found.club_id, name=name),
        competition="Treble", nation=found.nation,
        detail=f"The {found.league}, the {found.cup} and the {found.europe}.",
        trophies=found.trophies)]


def _continental_titles(conn: Connection, world: World, season_id: int,
                        comps: dict[int, Row[Any]], names: dict[int, str]) -> list[HeadlineOut]:
    """The European competitions' winners, the Champions League first, with the beaten
    finalists."""
    comp_ids = {c.key: cid for cid, c in comps.items()}
    country = {r.id: r.code for r in conn.execute(
        select(club.c.id, nation.c.code).join(nation, nation.c.id == club.c.nation_id))}
    headlines = []
    for comp in competitions_by_rank(world):
        if comp.key not in comp_ids:
            continue
        final = conn.execute(select(cup_tie).where(
            cup_tie.c.season_id == season_id, cup_tie.c.competition_id == comp_ids[comp.key],
            cup_tie.c.round == KNOCKOUT + len(comp.knockout) - 1,
            cup_tie.c.winner_club_id.is_not(None))).first()
        if final is None:
            continue
        winner = final.winner_club_id
        beaten = final.club_b_id if winner == final.club_a_id else final.club_a_id
        headlines.append(HeadlineOut(
            kind="continental_title", text=f"{names[winner]} win the {comp.name}.",
            club=ClubRef(id=winner, name=names[winner]), competition=comp.name,
            nation=country.get(winner, ""),
            detail=f"They beat {names[beaten]} in the final." if beaten else None))
    return headlines


_HEADLINE_BUILDERS: list[Callable[[Connection, World, int, dict[int, Row[Any]], dict[int, str]],
                                  list[HeadlineOut]]] = [
    _trebles, _continental_titles, _league_titles, _cup_upsets]


def _headlines(conn: Connection, world: World, season_id: int, comps: dict[int, Row[Any]],
               names: dict[int, str]) -> list[HeadlineOut]:
    return [h for build in _HEADLINE_BUILDERS for h in build(conn, world, season_id, comps, names)]


def _moves(conn: Connection, world: World, season_id: int, comps: dict[int, Row[Any]],
           names: dict[int, str]) -> tuple[list[ClubMoveOut], list[ClubMoveOut]]:
    """Clubs whose league changed from this season to the next: up (promoted) or down."""
    member: dict[int, dict[int, int]] = defaultdict(dict)
    for r in conn.execute(select(club_league_membership).where(
            club_league_membership.c.season_id.in_([season_id, season_id + 1]))):
        member[r.season_id][r.club_id] = r.competition_id
    finals = {(r.competition_id, r.club_id): r for r in conn.execute(
        select(league_final).where(league_final.c.season_id == season_id))}
    moves: list[tuple[bool, int, ClubMoveOut]] = []
    for club_id, old in member[season_id].items():
        new = member[season_id + 1].get(club_id)
        if new is None or new == old:
            continue
        final = finals.get((old, club_id))
        league = world.defs.leagues.get(comps[old].key)
        tier = comps[new].tier or 0
        up = tier < (comps[old].tier or 0)
        moves.append((up, tier, ClubMoveOut(
            club=ClubRef(id=club_id, name=names[club_id]), nation=league.nation if league else "",
            from_league=comps[old].name, to_league=comps[new].name,
            position=final.position if final else None,
            via_playoffs=bool(final and final.outcome == "playoff_winner"))))
    moves.sort(key=lambda m: (m[1], m[2].position or 0, m[2].club.name))
    return ([m for up, _, m in moves if up], [m for up, _, m in moves if not up])


def _development(conn: Connection, season_id: int, user: int, season_start: str, today: date
                 ) -> tuple[list[DevelopmentOut], bool, str | None]:
    """The user's players whose overall changed over the season, from the overalls recorded as
    it began and as the next one began. Also whether the season has any record, and the day
    it began being kept if that was after the start (a save upgraded mid-season)."""
    table = player_season_overall
    kept: str | None = conn.execute(select(func.min(table.c.recorded_on)).where(
        table.c.season_id == season_id)).scalar_one()
    if kept is None:
        return [], False, None
    since = kept if kept > season_start else None
    squad = [r.person_id for r in conn.execute(select(contract.c.person_id).where(
        contract.c.club_id == user, contract.c.is_active == 1))]
    overall: dict[int, dict[int, int]] = defaultdict(dict)
    for r in conn.execute(select(table).where(table.c.season_id.in_([season_id, season_id + 1]),
                                              table.c.player_id.in_(squad))):
        overall[r.season_id][r.player_id] = r.overall
    changed = [pid for pid, before in overall[season_id].items()
               if pid in overall[season_id + 1] and overall[season_id + 1][pid] != before]
    people = {r.id: r for r in conn.execute(text(
        "SELECT id, first_name, last_name, known_as, birth_date FROM person WHERE id IN :ids")
        .bindparams(bindparam("ids", expanding=True)), {"ids": changed or [0]})}
    positions = primary_positions(conn, changed)
    rows = [DevelopmentOut(
        player_id=pid, name=display_name(people[pid].first_name, people[pid].last_name,
                                         people[pid].known_as),
        position=positions.get(pid, "CM"),
        age=age_on(date.fromisoformat(people[pid].birth_date), today),
        before=overall[season_id][pid], after=overall[season_id + 1][pid],
        change=overall[season_id + 1][pid] - overall[season_id][pid]) for pid in changed]
    rows.sort(key=lambda d: (-d.change, d.name))
    return rows, True, since


def _retired(conn: Connection, world: World, day: str, user: int | None, names: dict[int, str]
             ) -> list[RetirementOut]:
    """Players who retired as the season ended: the user's, and other clubs' good ones."""
    people = conn.execute(text("""
        SELECT p.id, p.first_name, p.last_name, p.known_as, p.birth_date
        FROM person p JOIN player pl ON pl.person_id = p.id WHERE pl.retired_on = :day
    """), {"day": day}).all()
    if not people:
        return []
    ids = [p.id for p in people]
    clubs: dict[int, int] = {r.person_id: r.club_id for r in conn.execute(
        select(contract.c.person_id, contract.c.club_id).where(
            contract.c.end_date == day, contract.c.is_active == 0,
            contract.c.person_id.in_(ids)).order_by(contract.c.id))}
    overalls = player_overalls(conn, world, ids)
    positions = primary_positions(conn, ids)
    notable_from = world.defs.lifecycle.retirement.news_from
    retired = []
    for p in people:
        club_id = clubs.get(p.id)
        own = club_id is not None and club_id == user
        if own or (club_id is not None and overalls[p.id] >= notable_from):
            retired.append(RetirementOut(
                player_id=p.id, name=display_name(p.first_name, p.last_name, p.known_as),
                position=positions.get(p.id, "CM"),
                age=age_on(date.fromisoformat(p.birth_date), date.fromisoformat(day)),
                overall=overalls[p.id],
                club=ClubRef(id=club_id, name=names[club_id]) if club_id is not None else None,
                own_player=own))
    return sorted(retired, key=lambda r: (-r.overall, r.name))


def _youth(conn: Connection, world: World, day: str, user: int, seed: int) -> list[YouthIntakeOut]:
    """The youngsters who joined the user's academy as the season began, best prospect first."""
    rows = conn.execute(text("""
        SELECT p.id, p.first_name, p.last_name, p.known_as, p.birth_date, pl.pa_hidden
        FROM contract k JOIN person p ON p.id = k.person_id
        JOIN player pl ON pl.person_id = p.id
        WHERE k.club_id = :club AND k.kind = 'youth' AND k.start_date = :day
    """), {"club": user, "day": day}).all()
    ids = [r.id for r in rows]
    overalls = player_overalls(conn, world, ids)
    positions = primary_positions(conn, ids)
    youngsters = []
    sharp = sharper(conn, world, read_meta(conn))
    for r in rows:
        age = age_on(date.fromisoformat(r.birth_date), date.fromisoformat(day))
        low, high = potential_range(r.pa_hidden, overalls[r.id], age,
                                    OWN_CLUB_KNOWLEDGE + sharp, seed, r.id)
        youngsters.append(YouthIntakeOut(
            player_id=r.id, name=display_name(r.first_name, r.last_name, r.known_as),
            position=positions.get(r.id, "CM"), age=age, overall=overalls[r.id],
            potential=PotentialOut(low=low, high=high, label=potential_label(high))))
    return sorted(youngsters, key=lambda y: (-y.potential.high, y.name))


def season_review(conn: Connection, world: World, season_id: int, user: int | None
                  ) -> SeasonReviewOut:
    """How ``season_id`` ended. The rollover into the next season has happened: its first day
    is when the retirements and the youth intake took place."""
    meta = read_meta(conn)
    seasons = {r.id: r for r in conn.execute(select(season))}
    following = seasons.get(season_id + 1)
    comps = queries._competitions(conn)
    names = queries._club_names(conn)
    promoted, relegated = _moves(conn, world, season_id, comps, names)
    development: list[DevelopmentOut] = []
    recorded, since = True, None
    if user is not None:
        development, recorded, since = _development(
            conn, season_id, user, seasons[season_id].start_date, meta.current_date)
    retired: list[RetirementOut] = []
    youth: list[YouthIntakeOut] = []
    if following is not None:
        retired = _retired(conn, world, following.start_date, user, names)
        if user is not None:
            youth = _youth(conn, world, following.start_date, user, meta.seed)
    # Only what the user follows: no leagues on fast results, nor their countries' cups, nor
    # (following no professional league) Europe, the headlines or other clubs' retirements.
    scope = news_scope(conn, world, meta)
    honours = [h for h in _honours(conn, world, season_id, comps, names)
               if (scope.follows_league(h.key) if h.kind == "league"
                   else scope.follows_nation(h.nation) if h.kind == "cup"
                   else not scope.quiet_world)]
    promoted = [m for m in promoted if scope.follows_nation(m.nation)]
    relegated = [m for m in relegated if scope.follows_nation(m.nation)]
    headlines = [] if scope.quiet_world else _headlines(conn, world, season_id, comps, names)
    if scope.quiet_world:
        retired = [r for r in retired if r.own_player]
    return SeasonReviewOut(
        season=seasons[season_id].label, next_season=following.label if following else None,
        honours=honours, headlines=headlines, promoted=promoted,
        relegated=relegated, development=development, development_recorded=recorded,
        development_since=since, retired=retired, youth=youth)


def season_final(conn: Connection, world: World, user: int, messages: Iterable[str] = ()
                 ) -> SeasonFinalOut | None:
    """How the user's club finished the season that has just ended, and the review of it."""
    meta = read_meta(conn)
    ended = meta.season_id - 1
    if is_college_club(conn, user):
        return _college_final(conn, world, user, ended, list(messages))
    row = conn.execute(
        select(league_final, competition.c.name).join(
            competition, competition.c.id == league_final.c.competition_id).where(
            league_final.c.season_id == ended, league_final.c.club_id == user)).first()
    if row is None:
        return None
    return SeasonFinalOut(
        competition=row.name, position=row.position, played=row.played, won=row.won,
        drawn=row.drawn, lost=row.lost, goals_for=row.goals_for, goals_against=row.goals_against,
        points=row.points, outcome=row.outcome,
        cups=queries.cup_runs(conn, world, user).get(ended, []),
        europe=european_runs(conn, world, user).get(ended, []),
        review=season_review(conn, world, ended, user), news=other_news(messages),
        news_sections=news_sections(other_news(messages), queries._club_names(conn).get(user)))


def _college_final(conn: Connection, world: World, user: int, ended: int, messages: list[str]
                   ) -> SeasonFinalOut | None:
    """A college coach's season summary: the program's season (its conference's finish, its
    record over every game, its NCAA run), the conference champions and the national champion,
    the class that signed, and the review (development, retirements)."""
    meta = read_meta(conn)
    rec = queries.college_season_record(conn, world, meta, user, ended)
    comp = college_competition(conn, world)
    if rec is None or comp is None:
        return None
    names = queries._club_names(conn)

    def ref(club_id: int | None) -> ClubRef | None:
        return ClubRef(id=club_id, name=names[club_id]) if club_id is not None else None

    titles = {(str(r.phase), str(r.kind)): int(r.club_id) for r in conn.execute(
        select(league_title).where(league_title.c.season_id == ended,
                                   league_title.c.competition_id == comp))}
    champions = []
    for key, conf in sorted(world.defs.college.conferences.items(),
                            key=lambda kv: kv[1].short_name):
        has_tournament = conf.tournament >= 2
        regular = titles.get((key, "award" if has_tournament else "champion"))
        won = titles.get((key, "champion")) if has_tournament else None
        if regular is not None or won is not None:
            champions.append(ConferenceChampionsOut(
                conference=conf.short_name, regular_season=ref(regular), tournament=ref(won)))
    national = conn.execute(select(league_title.c.club_id).where(
        league_title.c.season_id == ended, league_title.c.competition_id == comp,
        league_title.c.title == NATIONAL_TITLE)).scalar()
    from footsim.world.college import all_division

    adt_comp = all_division.competition_id(conn, world)
    adt = conn.execute(select(league_title.c.club_id).where(
        league_title.c.season_id == ended, league_title.c.competition_id == adt_comp,
        league_title.c.title == all_division.TITLE)).scalar() if adt_comp is not None else None
    signed: dict[int, int] = defaultdict(int)
    for r in conn.execute(select(recruit.c.stars).where(
            recruit.c.class_season == ended + 1, recruit.c.club_id == user,
            recruit.c.status.in_((SIGNED, JOINED)))):
        signed[int(r.stars)] += 1
    news = other_news(messages)
    return SeasonFinalOut(
        competition=rec.conference_name, position=rec.conference_position or 0,
        played=rec.won + rec.drawn + rec.lost, won=rec.won, drawn=rec.drawn, lost=rec.lost,
        goals_for=rec.goals_for, goals_against=rec.goals_against,
        points=rec.conference_points, outcome="champion" if "national" in rec.titles else None,
        review=season_review(conn, world, ended, user), news=news,
        news_sections=news_sections(news, names.get(user)), college=rec,
        conference_champions=champions,
        national_champion=ref(int(national)) if national is not None else None,
        all_division_champion=ref(int(adt)) if adt is not None else None,
        class_signed=dict(sorted(signed.items(), reverse=True)))
