"""What has gone wrong in the game, kept so that the player can send it on.

The app on a phone has nowhere to look when a page answers "something went wrong", so every
failure nobody expected (a request's, a simulation's, a match's, a page's own) is noted beside the
saves: when, which build, what was being done, the error, and the places in the code it came
through. Of the career only its kind and date go in, and folders are cut from the paths, which can
hold the player's name. Settings lists them (``GET /api/problems``), with a button to copy them."""

from __future__ import annotations

import json
import os
import re
import threading
import traceback
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel

from footsim.core.build_info import build_info
from footsim.world.meta import read_meta

if TYPE_CHECKING:
    from footsim.api.session import CareerSession

FILE = "problems.json"
KEPT = 30  # different ones, the latest first
PLACES = 14  # of the code, the last ones: where it broke
LONGEST = 600  # characters of an error's own words

_lock = threading.Lock()


class Problem(BaseModel):
    at: str  # the last time, by the clock on the wall
    version: str
    doing: str  # what was asked for: "POST /api/career/advance"
    career: str | None  # its kind and date: "college, 2027-02-02"
    error: str
    trace: list[str]
    times: int = 1


def note(session: CareerSession, doing: str, error: str, trace: list[str]) -> None:
    """Keep one. The same thing happening again only counts up. Never raises: this is what runs
    when something else already has."""
    try:
        found = Problem(at=datetime.now().astimezone().isoformat(timespec="seconds"),
                        version=str(build_info()["version"]), doing=doing[:200],
                        career=_career(session), error=_plain(error)[:LONGEST],
                        trace=[_plain(t)[:300] for t in trace])
        path = problems_file(session)
        with _lock:
            kept = kept_problems(path)
            for old in kept:
                if (old.doing, old.error, old.trace) == (found.doing, found.error, found.trace):
                    found.times += old.times
                    kept.remove(old)
                    break
            _write(path, [found, *kept][:KEPT])
    except Exception:  # noqa: BLE001 - the first error is the one that matters
        traceback.print_exc()


def note_error(session: CareerSession, doing: str, exc: BaseException) -> None:
    """Keep an exception, with where it came from."""
    places = [f"{f.filename}:{f.lineno} {f.name}" for f in traceback.extract_tb(exc.__traceback__)]
    ours = [p for p in places[:-1] if "/footsim/" in p] + places[-1:]
    note(session, doing, f"{type(exc).__name__}: {exc}", ours[-PLACES:])


def _career(session: CareerSession) -> str | None:
    if not session.active:
        return None
    try:
        with session.read() as conn:
            meta = read_meta(conn)
            college = conn.exec_driver_sql(
                "SELECT 1 FROM college_team WHERE club_id = ?", (meta.user_club_id,)).first()
    except Exception:  # noqa: BLE001 - the save itself may be what's wrong
        return "couldn't be read"
    kind = "a country" if meta.user_club_id is None else "college" if college else "club"
    return f"{kind}, {meta.current_date.isoformat()}"


_PATH = re.compile(r"(?:/[^\s:'\"/]+){2,}")


def _plain(words: str) -> str:
    """``words`` with the folders cut from any path: they can hold the player's name."""
    return _PATH.sub(lambda m: _short(m.group()), words)


def _short(path: str) -> str:
    if path.startswith("/api/"):
        return path
    _, ours, inside = path.rpartition("/footsim/")
    return inside if ours else path.rpartition("/")[2]


def problems_file(session: CareerSession) -> Path:
    return Path(session.saves.root) / FILE


def kept_problems(path: Path) -> list[Problem]:
    """Those in ``path``, the latest first; none if it can't be read."""
    try:
        return [Problem.model_validate(p) for p in json.loads(path.read_text())]
    except (OSError, ValueError):
        return []


def _write(path: Path, problems: list[Problem]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_suffix(".new")
    fresh.write_text(json.dumps([p.model_dump() for p in problems]))
    os.replace(fresh, path)


def forget_problems(session: CareerSession) -> None:
    with _lock:
        problems_file(session).unlink(missing_ok=True)
