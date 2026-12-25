"""Any competition's results, a match day at a time: every league, cup and European competition, and
college soccer by division and conference. What a career of one kind sees of the others."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import ColumnElement, func, or_, select

from footsim.api.queries import _club_names, _competitions, fixtures_out
from footsim.api.routes import Session
from footsim.api.schemas import ResultsOut
from footsim.persistence.schema import college_team, fixture, lower_team, season
from footsim.world.meta import read_meta

router = APIRouter(prefix="/api/competitions")


@router.get("/{key}/results")
def results(key: str, session: Session, day: str | None = None, season_id: int | None = None,
            conference: str | None = None) -> ResultsOut:
    """The matches of ``day``, or of the last match day before it. With no day: the latest played,
    or the first to come before the season starts. ``conference``: only a college conference's
    clubs' matches."""
    with session.read() as conn:
        meta = read_meta(conn)
        comps = _competitions(conn)
        comp = next((c for c in comps.values() if c.key == key), None)
        if comp is None:
            raise HTTPException(404, f"no competition {key}")
        shown = season_id or meta.season_id
        label = conn.execute(select(season.c.label).where(season.c.id == shown)).scalar()
        if label is None:
            raise HTTPException(404, "no such season")
        which = [fixture.c.competition_id == comp.id, fixture.c.season_id == shown]
        if conference is not None:
            clubs = select(college_team.c.club_id).where(
                college_team.c.conference == conference).union(
                select(lower_team.c.club_id).where(lower_team.c.conference == conference))
            which.append(or_(fixture.c.home_club_id.in_(clubs), fixture.c.away_club_id.in_(clubs)))

        def nearest(*also: ColumnElement[bool], last: bool = False) -> str | None:
            pick = func.max if last else func.min
            found = conn.execute(select(pick(fixture.c.date)).where(*which, *also)).scalar()
            return str(found) if found is not None else None

        at = (nearest(fixture.c.date <= day, last=True) if day is not None
              else nearest(fixture.c.status == "played", last=True)) or nearest()
        rows = conn.execute(select(fixture).where(*which, fixture.c.date == at)
                            .order_by(fixture.c.round, fixture.c.id)).all() if at else []
        return ResultsOut(
            competition=key, name=comp.name, season=str(label), day=at,
            previous=nearest(fixture.c.date < at, last=True) if at else None,
            next=nearest(fixture.c.date > at) if at else None,
            fixtures=fixtures_out(conn, rows, _club_names(conn), comps))
