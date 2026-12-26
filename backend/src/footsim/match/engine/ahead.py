"""What comes next, if nothing changes: a copy of a match, played on for a moment.

A watched match is worked out well before it's seen, so the picture knows of a kick in time to
swing the leg for it. A match somebody plays in (match/live/play.py) is hardly ahead of the picture
at all. But all its chances come from one generator, so a copy of it goes the very same way until
something is pressed: the picture is told what that has coming, and told again after every tick.

The match itself isn't touched, and its generator isn't drawn from."""

import copy
from collections import deque
from typing import TYPE_CHECKING, Any

from footsim.match.engine import own_man
from footsim.match.engine.log import EngineEvent

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

# Kept by a match and never looked at again as it's played: the copy starts its own.
_WRITTEN = ("log", "feed", "events", "possessions", "frames")
# Never changed as it's played: the copy uses the same ones.
_FIXED = ("defs", "sheets", "crowd", "decider", "_blends", "rates")


def foresee(eng: "MatchEngine", ticks: int) -> tuple[list[list[float]], list[EngineEvent]]:
    """The next ``ticks`` ticks of ``eng``, as they'll go if nothing more is pressed: the frames,
    and what happens in them."""
    if eng.finished or eng.at_break:
        return [], []
    twin = _twin(eng)
    twin.record = twin.hold_at_breaks = True
    for _ in range(ticks):
        if twin.finished or twin.at_break:
            break
        twin.step()
    return list(twin.frames), twin.log


def next_taken(eng: "MatchEngine", most: float = 180.0) -> float:
    """When the restart that play is waiting for will be taken (or the period will end), with
    whoever's being played left to himself till then: a match time."""
    twin = _twin(eng)
    twin.record, twin.hold_at_breaks = False, True
    if twin.own is not None and twin.own.on:
        own_man.hands(twin, False)
    until = eng.t + most
    while twin.restart is not None and twin.t < until and not (twin.finished or twin.at_break):
        twin.step()
    return twin.t


def _twin(eng: "MatchEngine") -> "MatchEngine":
    memo: dict[int, Any] = {}
    state = vars(eng)
    for name in _FIXED:
        memo[id(state[name])] = state[name]
    for player in eng.players:
        memo[id(player)] = player
    for bench in eng.bench:
        for player in bench:
            memo[id(player)] = player
    for role in eng.role:
        memo[id(role)] = role
    for formation in eng.formation:
        memo[id(formation)] = formation
    twin = object.__new__(type(eng))
    memo[id(eng)] = twin
    for name, value in state.items():
        if name == "frames":
            twin.frames = deque()
        elif name in _WRITTEN:
            setattr(twin, name, [])
        else:
            setattr(twin, name, copy.deepcopy(value, memo))
    return twin
