"""Watching a match live over a WebSocket.

The match is played by match.live.session.LiveSession, which keeps the engine a little ahead of
what the viewer sees. This module only moves messages: about 20 times a second it applies
the viewer's commands, lets the session advance the match, and sends the new frames and
state. Matches live in memory until they finish, so a page reload reconnects to the same
match (paused). One viewer watches a match at a time: opening it again takes it over, and the
viewer before is told so. A match belongs to the career loaded when it started (see
CareerSession).

Protocol v3 (JSON). v3 added what the viewer draws players from: ``kits`` (init,
match/live/kits.py), ``venue`` (init: the ground's name and size) and ``actions`` (init and
frames, match/live/actions.py), and how fast the match goes by (init and frames,
match/live/pace.py).
  Server -> client: init | frames | ack | end | error | taken (another viewer has the match now).
    ``t`` is the match time on screen, and the state in the same message (score, clock, stats,
    line-up, commentary) belongs to it; the user's own tactics and changes are the latest.
    ``pace`` is a list of [match time, match seconds a real second at 1x]: the viewer goes on
    from ``t`` by the straight lines between them, times ``speed``, and stops at ``hold_at``
    until told otherwise. ``play_rate`` is the pace at ``t`` and ``rate`` the match's average.
    ``frames`` and ``actions`` run ahead of ``t``, so the viewer sees a kick coming.
    What hasn't changed since the last message may be left out (stats, line-up, tactics...).
  Client -> server: pause | resume | speed {value} | mode {value: full|highlights} |
    formation {key} | instruction {key, value} | sub {out, in} |
    swap {a, b} (two players on the pitch change positions) |
    move {player, slot} (a player takes a slot: swapping with its holder, or filling it if
    it's empty after a red card) | role {player, role} (a player's role, or a waiting
    substitute's) | cancel_sub {out} (call off a substitution not yet made) | auto_subs {value} |
    assistant {value} (the AI manager adjusts the user's tactics) | start_period | finish.
    Any command may carry a cmd_id, echoed back in its ack.
  A match somebody plays in as one man (api/play.py, match/live/play.py) is the same, with ``own``
    in every message (how it stands with him: stage, starts_in, has_it...) and one more command:
    pad {x, y, sprint, l1, l2, r1, did: [[button, down|up, held 0-1, l1, r1], ...]}, sent when
    something on the controller has changed. The stick is in pitch coordinates.
"""

import asyncio
import contextlib
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from footsim.api import sim
from footsim.api.auth import registry, same_origin, signed_in
from footsim.api.problem_log import note_error
from footsim.api.session import CareerSession
from footsim.defs.match import VenueDef
from footsim.match.live.session import LiveSession
from footsim.persistence.schema import club, fixture
from footsim.world.career import agent_match
from footsim.world.context import get_world
from footsim.world.meta import read_meta
from footsim.world.results import record_result

router = APIRouter()

LOOP_SECONDS = 0.05  # real seconds between updates while playing
PAUSED_SECONDS = 0.25


@dataclass
class LiveMatch:
    session: LiveSession
    fixture_id: int
    day: date
    names: tuple[str, str]
    career: CareerSession
    generation: int  # the career it belongs to (CareerSession.generation)
    trial: bool = False  # played as one man, for its own sake (api/play.py): never recorded
    viewer: object | None = None  # whoever is watching it (a token for the connection)
    # Whatever touches the match runs one at a time, on whichever thread.
    lock: threading.Lock = field(default_factory=threading.Lock)


async def _guarded[R](live: LiveMatch, fn: Callable[[], R]) -> R:
    """Run ``fn`` on the match, off the event loop (other players' matches and pages don't
    wait on this one) and holding the match's lock (never two threads in one engine)."""
    def run() -> R:
        with live.lock:
            try:
                return fn()
            except Exception as exc:
                note_error(live.career, "watching a match", exc)
                raise
    return await asyncio.to_thread(run)


async def _session(ws: WebSocket) -> CareerSession | None:
    """The signed-in account's career, or None when nobody is signed in or, with accounts on,
    the page isn't this site's (the HTTP middleware doesn't see WebSockets)."""
    reg = registry(ws)
    if reg.accounts is not None and not same_origin(ws):
        return None
    account = await signed_in(ws)
    return reg.for_account(account) if account is not None else None


class NotNow(ValueError):
    """A match that can't be opened, for a reason to tell the player."""


def _open(session: CareerSession, fixture_id: int) -> LiveMatch:
    live: LiveMatch | None = session.live_matches.get(fixture_id)
    if live is not None:
        return live
    if sim.running(session):
        raise NotNow("the game is simulating to a date: stop it or let it finish")
    world = get_world()
    generation = session.generation
    with session.read() as conn:
        meta = read_meta(conn)
        fx = conn.execute(select(fixture).where(fixture.c.id == fixture_id)).first()
        if fx is None or fx.status != "scheduled":
            raise NotNow("this match isn't waiting to be played")
        if fx.home_club_id not in meta.user_teams and fx.away_club_id not in meta.user_teams:
            raise NotNow("not your match")
        if fx.date != meta.current_date.isoformat():
            raise NotNow("this match isn't today")
        engine = agent_match(conn, world, meta, fx, meta.current_date, record=True)
        clubs = {r.id: r for r in conn.execute(select(
            club.c.id, club.c.name, club.c.reputation, club.c.stadium_name,
            club.c.stadium_capacity).where(
                club.c.id.in_([fx.home_club_id, fx.away_club_id])))}
        names = {key: row.name for key, row in clubs.items()}
    user_team = 0 if fx.home_club_id in meta.user_teams else 1
    playback = LiveSession(engine, world, world.defs.presentation, user_team,
                           venue_of(world.defs.presentation.venue, clubs[fx.home_club_id],
                                    bool(fx.neutral)))
    live = LiveMatch(playback, fixture_id, meta.current_date,
                     (names[fx.home_club_id], names[fx.away_club_id]), session, generation)
    with session.lock:
        if session.generation != generation:
            raise NotNow("the career changed while the match was being set up")
        session.live_matches[fixture_id] = live
    return live


def venue_of(rules: VenueDef, home: Any, neutral: bool) -> dict[str, Any]:
    """The ground to draw: its name if it's known, and its size (0 a park, 1 the biggest) from
    its capacity or, as most clubs' isn't known, from the club's reputation. A neutral ground
    is a big one."""
    if neutral:
        return {"name": None, "size": rules.neutral}
    low, high = rules.reputation
    size = (home.stadium_capacity / rules.capacity if home.stadium_capacity
            else (home.reputation - low) / (high - low))
    return {"name": home.stadium_name, "size": round(min(max(size, rules.smallest), 1.0), 2)}


def _belongs(session: CareerSession, live: LiveMatch) -> bool:
    if live.trial:
        return session.trial is live
    return (session.generation == live.generation
            and session.live_matches.get(live.fixture_id) is live)


def _finish(session: CareerSession, live: LiveMatch) -> bool:
    """Play out the rest, record the result and autosave. False if the career has changed
    since the match started (another save was loaded), in which case nothing is written."""
    live.session.finish()
    if live.trial:
        with session.lock:
            mine = _belongs(session, live)
            session.trial = None if mine else session.trial
        return mine
    report = live.session.engine.report()
    with session.lock:
        if not _belongs(session, live):
            return False
        with session.write() as conn:
            record_result(conn, live.fixture_id, report, live.day, "live")
        session.live_matches.pop(live.fixture_id, None)
        session.autosave()
    return True


@router.websocket("/api/fixtures/{fixture_id}/live")
async def live_match(ws: WebSocket, fixture_id: int) -> None:
    await _watch(ws, lambda session: _open(session, fixture_id))


def _open_trial(session: CareerSession) -> LiveMatch:
    if session.trial is None:
        raise NotNow("that match is over: start another one")
    live: LiveMatch = session.trial
    return live


@router.websocket("/api/play/live")
async def trial_match(ws: WebSocket) -> None:
    await _watch(ws, _open_trial)


async def _watch(ws: WebSocket, opened: Callable[[CareerSession], LiveMatch]) -> None:
    session = await _session(ws)
    if session is None:
        await ws.close(code=4401)  # sign in first
        return
    await ws.accept()
    try:
        live = await asyncio.to_thread(opened, session)
    except Exception as exc:  # noqa: BLE001 - report any setup failure to the client
        if not isinstance(exc, NotNow):
            await asyncio.to_thread(note_error, session, "opening a match to watch", exc)
        await ws.send_json({"type": "error", "message": str(exc)})
        await ws.close()
        return
    playback = live.session
    loop = asyncio.get_running_loop()
    me = object()

    def opening() -> dict[str, Any]:
        live.viewer = me
        playback.pause(loop.time())
        playback.debug = playback.engine.debug = False  # a reloaded viewer starts without it
        return playback.init_message(live.names, loop.time())

    await ws.send_json(await _guarded(live, opening))

    inbox: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    async def reader() -> None:
        try:
            while True:
                inbox.put_nowait(await ws.receive_json())
        except (WebSocketDisconnect, RuntimeError):
            inbox.put_nowait({"type": "_disconnected"})

    task = asyncio.create_task(reader())
    finishing = False
    pending: list[dict[str, Any]] = []  # a command that arrived while we were waiting
    try:
        while True:
            started = loop.time()
            if live.viewer is not me:
                await ws.send_json({"type": "taken", "message": (
                    "This match is being watched in another tab or window.")})
                return
            while pending or not inbox.empty():
                cmd = pending.pop(0) if pending else inbox.get_nowait()
                kind = cmd.get("type")
                if kind == "_disconnected":
                    return
                if kind in ("finish", "instant"):
                    finishing = True
                    continue
                error, tick = await _guarded(live, lambda c=cmd: (  # type: ignore[misc]
                    playback.apply(c, loop.time()), playback.engine.tick_count))
                if error:
                    await ws.send_json({"type": "error", "message": error,
                                        "cmd_id": cmd.get("cmd_id")})
                elif cmd.get("cmd_id") is not None:
                    await ws.send_json({"type": "ack", "cmd_id": cmd["cmd_id"], "tick": tick})
            if not _belongs(session, live):
                await ws.send_json({"type": "error", "message": (
                    "Another career was loaded, so this match was abandoned and not recorded.")})
                return
            if finishing or playback.over(loop.time()):
                if not await _guarded(live, lambda: _finish(session, live)):
                    await ws.send_json({"type": "error", "message": (
                        "Another career was loaded, so this match was not recorded.")})
                    return
                await ws.send_json({**playback.end_message(), "fixture_id": live.fixture_id})
                return
            await ws.send_json(await _guarded(live, lambda: playback.update_message(
                playback.pump(loop.time()), loop.time())))
            pause = PAUSED_SECONDS if playback.paused else LOOP_SECONDS
            # Wait for the next update, but act on a command the moment it arrives.
            with contextlib.suppress(TimeoutError):
                pending.append(await asyncio.wait_for(
                    inbox.get(), max(0.0, pause - (loop.time() - started))))
    finally:
        def leaving() -> None:
            if live.viewer is me:  # nobody's watching now
                live.viewer = None
                playback.pause(loop.time())

        await _guarded(live, leaving)
        task.cancel()
        with contextlib.suppress(Exception):
            await ws.close()
