"""A ball for a man to run on to: through a gap in their last line, over the top of it, or down
the side for somebody going round the outside.

It's a race. The ball has to reach a point when the runner does, and before any defender or the
keeper gets there or cuts it out on the way. ``best_balls`` works that race out for each runner
the man on the ball has seen going, at points further and further ahead of him, on the ground and
in the air, and gives the best ball for each; and for a man standing up against their last line,
who sets off when he sees a long one hit. The runner's pace, how soon the defenders read it
(their anticipation), how far the keeper is off his line, and how well the passer strikes it all
decide it, because they decide the race when the ball is really played (passing.yaml through).

Everything here is in the attacking side's frame (x from its own goal).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
import numpy.typing as npt

from footsim.defs.positions import PositionGroup
from footsim.match.engine import actions, lanes
from footsim.match.engine.movement import run_distance
from footsim.match.engine.pitch import (
    LENGTH,
    MID_Y,
    WIDTH,
    clip,
    loss_cost,
    norms,
    threat,
)

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

Array = npt.NDArray[np.float64]

_ON_THE_WAY = np.array([0.3, 0.55, 0.8, 1.0])  # shares of its travel at which it can be cut out
_FURTHER_ON = np.array([0.0, 3.0, 7.0])  # m


@dataclass(frozen=True)
class Ball:
    runner: int
    target: tuple[float, float]  # attacking frame
    lofted: bool
    seconds: float  # when the two meet
    success: float
    value: float
    standing: bool  # he isn't on his way yet


def best_balls(eng: "MatchEngine", i: int, team: int, going: list[int], up: list[int], pts: Array,
               vel: Array, ball: Array, opps: npt.NDArray[np.int64], opp_pts: Array,
               pressure: float, first: bool = False) -> list[Ball]:
    """The best ball player ``i`` could play ahead of each of the men ``going`` for one, and over
    the top for those ``up`` against their last line, who go when they see it hit. ``first``: he'd
    play it first time."""
    rules = eng.defs.passing.through
    runners = going + up
    who = np.array(runners)
    leads = np.array(rules.leads)
    here = pts[who]
    way = eng.spot[who] - here
    way[len(going):] = (1.0, 0.0)
    far = np.maximum(norms(way, axis=1), 1e-6)
    way = way / far[:, None]
    pace = (vel[who] * way).sum(axis=1)
    late = np.where(np.arange(len(who)) < len(going), 0.0, rules.shoulder.late)
    ran = np.asarray(run_distance(eng, who[:, None],
                                  np.maximum(leads[None, :] - late[:, None], 0.0), pace[:, None]))
    spots = (here[:, None, :] + way[:, None, :] * ran[..., None]).reshape(-1, 2)
    seconds = np.tile(leads, len(who))
    inside = ((spots[:, 0] < LENGTH - 2.0) & (spots[:, 1] > 1.5) & (spots[:, 1] < WIDTH - 1.5))
    line = spots - ball
    distance = np.maximum(norms(line, axis=1), 1e-6)
    unit = line / distance[:, None]
    close = norms(here - ball, axis=1).repeat(len(leads))
    inside &= (distance > 5.0) & (distance < rules.furthest) & (close > 3.0)
    if not inside.any():
        return []
    worth = _worth(eng, spots, seconds, opps, opp_pts)
    # Lost on its way along the ground, and where it comes down in the air (actions._pass_options).
    midway = loss_cost(eng.defs.worth, (spots[:, 0] + ball[0]) / 2, (spots[:, 1] + ball[1]) / 2)
    beyond = loss_cost(eng.defs.worth, spots[:, 0], spots[:, 1])
    ground = _on_the_ground(eng, i, team, ball, unit, distance, seconds, opps, opp_pts, pressure,
                            first)
    above = _over_the_top(eng, i, team, spots, distance, seconds, opps, opp_pts, pressure, first)
    found = []
    for r, j in enumerate(runners):
        rows = slice(r * len(leads), (r + 1) * len(leads))
        best: Ball | None = None
        best_utility = 0.0
        standing = r >= len(going)
        for lofted, success in ((True, above),) if standing else ((False, ground), (True, above)):
            lost = beyond if lofted else midway
            utility = np.where(inside[rows], success[rows] * worth[rows]
                               - (1 - success[rows]) * lost[rows], -np.inf)
            k = int(np.argmax(utility))
            if success[rows][k] < 0.05 or not np.isfinite(utility[k]):
                continue
            if best is None or utility[k] > best_utility:
                n = r * len(leads) + k
                best_utility = float(utility[k])
                best = Ball(j, (float(spots[n, 0]), float(spots[n, 1])), lofted,
                            float(seconds[n]), float(success[n]), float(worth[n]), standing)
        if best is not None:
            found.append(best)
    return found


def _worth(eng: "MatchEngine", spots: Array, seconds: Array, opps: npt.NDArray[np.int64],
           opp_pts: Array) -> Array:
    """What having the ball at each of ``spots`` in ``seconds`` is worth: the threat there, or a
    good deal more with only the keeper left to beat."""
    outfield = np.array([eng.group[int(o)] is not PositionGroup.GK for o in opps], dtype=bool)
    men, theirs = opps[outfield], opp_pts[outfield]
    value = threat(eng.defs.worth, spots[:, 0], spots[:, 1], theirs[:, 0])
    clean = clean_through(eng, spots, seconds, men, theirs)
    result: Array = np.where(clean, np.maximum(value, prospect(eng, spots)), value)
    return result - eng.defs.worth.reply


def prospect(eng: "MatchEngine", spots: Array) -> Array:
    """What being clean through at each of ``spots`` is worth: he still has to get close enough
    to shoot, from a decent angle."""
    rules = eng.defs.passing.through
    away = np.hypot(LENGTH - spots[:, 0], MID_Y - spots[:, 1])
    side = rules.square
    square = clip(1 - (np.abs(spots[:, 1] - MID_Y) - side.within) / side.falls, side.least, 1.0)
    result: Array = (rules.clean * square
                     * np.exp(-np.maximum(0.0, away - rules.finish.shoots) / rules.fades))
    return result


def clean_through(eng: "MatchEngine", spots: Array, seconds: Any, men: npt.NDArray[np.int64],
                  theirs: Array, ball: Array | None = None) -> npt.NDArray[np.bool_]:
    """At each of ``spots``, ``seconds`` from now: could a man with the ball there run on to
    where he'd shoot from, and shoot, without any of the outfield defenders ``men`` getting
    across him or in the way of it? With ``ball``, he's running there with it from here, and
    nobody may get across him on the way either."""
    if not len(men):
        return np.ones(len(spots), dtype=bool)
    away = np.hypot(LENGTH - spots[:, 0], MID_Y - spots[:, 1])
    begins = np.broadcast_to(np.asarray(seconds, dtype=float), len(spots))
    clean = ~_cut_off(eng, spots, np.array([[LENGTH, MID_Y]]), begins,
                      np.maximum(away - eng.defs.passing.through.finish.shoots, 0.0), men, theirs)
    if ball is not None:
        clean &= ~_cut_off(eng, ball[None, :], spots, np.zeros(len(spots)),
                           np.full(len(spots), LENGTH), men, theirs)
    return clean


def _cut_off(eng: "MatchEngine", start: Array, end: Array, begins: Array, runs: Array,
             men: npt.NDArray[np.int64], theirs: Array) -> npt.NDArray[np.bool_]:
    """Can one of ``men`` get in the way of him between ``start`` and ``end``? He sets off
    ``begins`` seconds from now, and shoots after ``runs`` metres."""
    way = end - start
    far = np.maximum(np.hypot(way[:, 0], way[:, 1]), 1e-6)
    ux, uy = (way[:, 0] / far)[:, None], (way[:, 1] / far)[:, None]
    rx = theirs[None, :, 0] - start[:, 0, None]
    ry = theirs[None, :, 1] - start[:, 1, None]
    along = (rx * ux + ry * uy)[..., None]
    across = (rx * uy - ry * ux)[..., None]  # to one side of his way or the other
    # Each goes for the nearest point of his way, or one further along it. One who's behind
    # him has to catch him up.
    ahead = along + _FURTHER_ON
    on = np.clip(ahead, 0.0, far[:, None, None])
    need = np.sqrt((on - along) ** 2 + across**2)
    runs = runs[:, None, None]
    rules = eng.defs.passing.through.finish
    time = (begins[:, None, None] + np.minimum(on, runs) / rules.runs
            + np.maximum(on - runs, 0.0) / rules.shot)
    # Each is on his way somewhere already: along his way and across it.
    vx, vy = (eng.vel[men] * eng.attack_dir[1 - int(eng.team_of[men[0]])]).T
    pace = ((on - along) * (vx * ux + vy * uy)[..., None]
            - across * (vx * uy - vy * ux)[..., None]) / np.maximum(need, 1e-6)
    can = run_distance(eng, men[None, :, None], time - eng.reads_pass[men][None, :, None], pace)
    result: npt.NDArray[np.bool_] = ((ahead >= 0) & (can + rules.in_the_way >= need)).any(
        axis=(1, 2))
    return result


def _on_the_ground(eng: "MatchEngine", i: int, team: int, ball: Array, unit: Array,
                   distance: Array, seconds: Array, opps: npt.NDArray[np.int64], opp_pts: Array,
                   pressure: float, first: bool) -> Array:
    """The chance each ball, rolled so that it gets there in ``seconds``, comes off."""
    rules = eng.defs.passing.through
    friction = eng.roll_friction
    struck = distance / seconds + friction * seconds / 2
    arrives = distance / seconds - friction * seconds / 2
    possible = (arrives >= rules.slowest) & (struck <= rules.hardest)
    if not len(opps):
        cut = np.zeros((len(distance), 1))
    else:
        cut = lanes.taken(eng, team, ball, unit, struck, seconds[:, None] * _ON_THE_WAY[None, :],
                          ball + unit * distance[:, None], opps, opp_pts)
    clear = np.prod(1 - cut, axis=1)
    return np.where(possible, clear * _struck_right(eng, i, team, distance, seconds, False,
                                                    pressure, first), 0.0)


def _over_the_top(eng: "MatchEngine", i: int, team: int, spots: Array, distance: Array,
                  seconds: Array, opps: npt.NDArray[np.int64], opp_pts: Array,
                  pressure: float, first: bool) -> Array:
    """The chance each ball, lifted over them to drop there, comes off: he has to be there as it
    comes down, and with a defender under it too it's a header."""
    rules = eng.defs.passing.through
    flight = actions.flight_time(eng, distance)
    late = seconds - flight
    meets = np.exp(-((late / rules.timing) ** 2))
    if not len(opps):
        cut = np.zeros((len(distance), 1))
    else:
        rel = spots[:, None, :] - opp_pts[None, :, :]
        need = np.sqrt((rel * rel).sum(axis=2))
        going = eng.vel[opps] * eng.attack_dir[team]
        can = run_distance(eng, opps[None, :], flight[:, None] - eng.reads_pass[opps][None, :],
                           (rel * going).sum(axis=2) / np.maximum(need, 1e-6))
        there = actions._sigmoid((can + eng.defs.passing.estimate.under - need) / rules.scale)
        cut = np.asarray(there * (1 - rules.header))
    clear = 1 - cut.max(axis=1)  # one of them goes up with him
    result: Array = np.where(distance > rules.over_from, meets * clear * _struck_right(
        eng, i, team, distance, flight, True, pressure, first), 0.0)
    return result


def _struck_right(eng: "MatchEngine", i: int, team: int, distance: Array, seconds: Array,
                  lofted: bool, pressure: float, first: bool) -> Array:
    """The chance player ``i`` strikes it near enough to where he means to for the runner to
    adjust to, and the runner then keeps it."""
    rules = eng.defs.passing.through
    skill = np.where(distance > 25, actions.pass_skill(eng, i, "through", 30.0),
                     actions.pass_skill(eng, i, "through", 10.0))
    spread, length_spread = actions.pass_error(
        eng, team, skill, pressure, 1 - float(eng.stamina[i]), distance, lofted,
        eng.a(i, "composure"), crowd=False,
        first_touch=eng.a(i, "first_touch") if first else None)
    result: Array = rules.control * actions.strikes_it_right(
        eng, actions.mishits(eng, skill, pressure, eng.a(i, "composure"), lofted),
        distance * spread, distance * length_spread,
        actions.CONTROL_RADIUS + rules.bends * seconds,
        actions.CONTROL_RADIUS + rules.adjusts * seconds)
    return result
