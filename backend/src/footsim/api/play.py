"""Playing a match as one of your own players, on a controller: a friendly the career never hears
about (match/live/play.py; docs/plans/player-career.md). The page asks who can be played and
starts one here; the match itself goes over the WebSocket in api/live.py."""

import secrets
from typing import Literal, cast

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, text

from footsim.api.live import LiveMatch, venue_of
from footsim.api.routes import Session, _not_simulating
from footsim.core.rng import derive_rng
from footsim.defs.positions import PositionGroup
from footsim.match.engine.engine import MatchEngine
from footsim.match.live.play import PlaySession
from footsim.match.teams import TeamSheet
from footsim.persistence.schema import club
from footsim.ratings.overall import familiarity_factor
from footsim.world.context import World, get_world
from footsim.world.meta import CareerMeta, read_meta
from footsim.world.squads import team_sheet

router = APIRouter(prefix="/api/play")


class ManOut(BaseModel):
    player_id: int
    name: str
    number: int
    position: str
    rating: int
    starts: bool


class OpponentOut(BaseModel):
    id: int
    name: str


class PlayOptionsOut(BaseModel):
    club: OpponentOut
    men: list[ManOut]
    opponents: list[OpponentOut]  # who his side plays this season, the next of them first
    halves: list[int]  # how long a half can be, in real minutes...
    usual: int  # ...and is, unless he says otherwise
    tempo: Literal["slow", "normal", "fast"]  # how fast the play goes by, unless he says
    under_way: bool  # one was started and hasn't been finished


class AssistIn(BaseModel):
    """How much he's helped (own_man.yaml ``assists``)."""

    passing: Literal["assisted", "semi", "manual"] = "assisted"
    shooting: Literal["assisted", "semi", "manual"] = "assisted"
    defending: Literal["assisted", "manual"] = "assisted"


class PlayIn(BaseModel):
    player_id: int
    opponent_id: int
    plays: Literal["full", "moments"] = "full"
    minutes: int | None = None  # a half of a full match takes this many
    tempo: Literal["slow", "normal", "fast"] | None = None
    assist: AssistIn = AssistIn()


class PlayOut(BaseModel):
    seed: int


def _mine(meta: CareerMeta) -> int:
    mine = meta.user_club_id if meta.user_club_id is not None else next(iter(meta.user_teams), None)
    if mine is None:
        raise HTTPException(409, "you have no team to play for")
    return mine


@router.get("")
def play_options(session: Session) -> PlayOptionsOut:
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        mine = _mine(meta)
        sheet = team_sheet(conn, world, mine, meta.current_date)
        rows = conn.execute(text(
            "SELECT c.id, c.name, MIN(CASE WHEN f.status = 'scheduled' THEN f.date END) AS next "
            "FROM fixture f JOIN club c ON c.id = CASE WHEN f.home_club_id = :c "
            "THEN f.away_club_id ELSE f.home_club_id END "
            "WHERE :c IN (f.home_club_id, f.away_club_id) AND f.season_id = :s "
            "GROUP BY c.id, c.name ORDER BY next IS NULL, next, c.name"),
            {"c": mine, "s": meta.season_id}).all()
        if not rows:  # a country between its windows: the best of the others
            rows = conn.execute(text(
                "SELECT c.id, c.name FROM national_team n JOIN club c ON c.id = n.club_id "
                "WHERE c.id != :c ORDER BY n.elo DESC LIMIT 40"), {"c": mine}).all()
    men = [ManOut(player_id=sp.player_id, name=sp.player.name, number=sp.number,
                  position=sp.position, rating=round(sp.rating), starts=sp.slot is not None)
           for sp in [*sheet.starters, *sheet.bench] if sp.group is not PositionGroup.GK]
    short = world.defs.own_man.short
    return PlayOptionsOut(club=OpponentOut(id=mine, name=sheet.name), men=men,
                          opponents=[OpponentOut(id=r.id, name=r.name) for r in rows],
                          halves=short.halves, usual=short.usual,
                          tempo=cast(Literal["slow", "normal", "fast"],
                                     world.defs.own_man.tempo.usual),
                          under_way=session.trial is not None)


@router.post("")
def start_playing(body: PlayIn, session: Session) -> PlayOut:
    """Set the match up. One that was under way is dropped."""
    _not_simulating(session)
    world = get_world()
    if body.minutes is not None and body.minutes not in world.defs.own_man.short.halves:
        raise HTTPException(422, "a half can't be that long")
    seed = secrets.randbelow(2**31)  # a friendly: a new one every time
    with session.read() as conn:
        meta = read_meta(conn)
        mine = _mine(meta)
        if body.opponent_id == mine:
            raise HTTPException(422, "a side can't play itself")
        clubs = {r.id: r for r in conn.execute(select(
            club.c.id, club.c.name, club.c.reputation, club.c.stadium_name,
            club.c.stadium_capacity).where(club.c.id.in_([mine, body.opponent_id])))}
        if body.opponent_id not in clubs:
            raise HTTPException(404, "no such club")
        home = team_sheet(conn, world, mine, meta.current_date)
        try:
            away = team_sheet(conn, world, body.opponent_id, meta.current_date)
        except ValueError as exc:
            raise HTTPException(422, f"they can't put a side out: {exc}") from exc
    _starts_him(world, home, body.player_id)
    try:
        engine = MatchEngine(world.defs, home, away, derive_rng(seed, "own-match"), record=True)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    me = next(i for i, sp in enumerate(engine.players) if sp.player_id == body.player_id)
    playback = PlaySession(engine, world, world.defs.presentation, 0, me, body.plays,
                           venue_of(world.defs.presentation.venue, clubs[mine], False),
                           body.minutes, body.tempo, body.assist.model_dump())
    session.trial = LiveMatch(playback, 0, meta.current_date,
                              (clubs[mine].name, clubs[body.opponent_id].name), session,
                              session.generation, trial=True)
    return PlayOut(seed=seed)


@router.delete("")
def stop_playing(session: Session) -> None:
    session.trial = None


def _starts_him(world: World, sheet: TeamSheet, player_id: int) -> None:
    """Put the man who's to be played in the side, if he's on the bench: in for whoever has the
    place that suits him best."""
    him = next((sp for sp in [*sheet.starters, *sheet.bench] if sp.player_id == player_id), None)
    if him is None:
        raise HTTPException(404, "he isn't in the squad for a match")
    if him.group is PositionGroup.GK:
        raise HTTPException(422, "goalkeepers can't be played yet")
    if him.slot is not None:
        return
    places = [sp for sp in sheet.starters if sp.group is not PositionGroup.GK]
    out = max(places, key=lambda sp: (
        familiarity_factor(him.player.positions.get(sp.position, 0)), -sp.rating))
    him.slot, him.position, him.group, him.role = out.slot, out.position, out.group, out.role
    out.slot = None
    sheet.starters[sheet.starters.index(out)] = him
    sheet.bench[sheet.bench.index(him)] = out
