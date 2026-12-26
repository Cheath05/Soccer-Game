"""The problems kept for the player to send on (api/problem_log.py): what an unforeseen failure
answers, and the list on Settings."""

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from footsim.api.auth import Session, session_for
from footsim.api.problem_log import (
    PLACES,
    Problem,
    forget_problems,
    kept_problems,
    note,
    note_error,
    problems_file,
)

SORRY = ("Something went wrong in the game. It has been noted: Settings, Problems has the "
         "details to send on.")

router = APIRouter(prefix="/api/problems")


def note_request(request: Request, exc: Exception) -> None:
    """Keep what went wrong answering a request."""
    route = request.scope.get("route")  # its pattern: no numbers of players or clubs to look up
    path = request.url.path
    pattern = getattr(route, "path", path)
    doing = f"{request.method} {path}" + (f" ({pattern})" if pattern != path else "")
    try:
        session = session_for(request)
    except Exception:  # noqa: BLE001 - nobody's career: nowhere to keep it
        return
    note_error(session, doing, exc)


class ProblemIn(BaseModel):
    """One a page had by itself, or one it was told of."""

    doing: str = Field(max_length=300)
    error: str = Field(max_length=2000)
    trace: list[str] = Field(default=[], max_length=PLACES)


@router.get("")
def problems(session: Session) -> list[Problem]:
    """What has gone wrong lately, the latest first."""
    return kept_problems(problems_file(session))


@router.post("")
def add_problem(body: ProblemIn, session: Session) -> list[Problem]:
    note(session, body.doing, body.error, body.trace)
    return kept_problems(problems_file(session))


@router.delete("")
def clear_problems(session: Session) -> list[Problem]:
    forget_problems(session)
    return []
