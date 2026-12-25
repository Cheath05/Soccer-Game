"""The sandbox, in any career: money for the user's club and for himself (world/sandbox.py)."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from footsim.api.routes import Session, _not_simulating
from footsim.world import sandbox
from footsim.world.context import get_world
from footsim.world.managing import coaches
from footsim.world.managing import profile as pf
from footsim.world.meta import read_key, read_meta

router = APIRouter(prefix="/api/settings")


class SandboxOut(BaseModel):
    club_for: str | None  # what his club's money is for: transfers | program (None: it has none)
    club_eur: int
    own_eur: int  # his savings
    any_coach: bool  # coaches work for him whatever his reputation
    # a classic college program's scholarships for everyone (None: not one)
    full_rides: bool | None


class SandboxIn(BaseModel):
    """What to add, and what to turn on or off (None: as it is)."""

    club_eur: int = Field(default=0, ge=0, le=sandbox.MOST)
    own_eur: int = Field(default=0, ge=0, le=sandbox.MOST)
    any_coach: bool | None = None
    full_rides: bool | None = None


@router.get("/sandbox")
def get_sandbox(session: Session) -> SandboxOut:
    with session.read() as conn:
        meta = read_meta(conn)
        profile = pf.load(conn, get_world(), meta)
        if profile is None:
            raise HTTPException(404, "watching only: you have no team")
        kind, cents = sandbox.club_money(conn, meta) or (None, 0)
        return SandboxOut(club_for=kind, club_eur=cents // 100, own_eur=profile.savings,
                          any_coach=bool(read_key(conn, coaches.ANYBODY, False)),
                          full_rides=sandbox.full_rides(conn, meta))


@router.post("/sandbox")
def add_money(body: SandboxIn, session: Session) -> SandboxOut:
    _not_simulating(session)
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            if body.club_eur:
                sandbox.give_club(conn, meta, body.club_eur)
            if body.own_eur:
                sandbox.give_manager(conn, get_world(), meta, body.own_eur)
            if body.full_rides is not None:
                sandbox.set_full_rides(conn, meta, body.full_rides)
        except sandbox.NothingToGive as exc:
            raise HTTPException(409, str(exc)) from exc
        if body.any_coach is not None:
            sandbox.set_any_coach(conn, body.any_coach)
    session.autosave()
    return get_sandbox(session)
