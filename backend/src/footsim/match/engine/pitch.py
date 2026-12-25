"""Pitch geometry and the value models the agent engine reasons with.

All functions here work in a team's *attacking frame*: x runs from the team's own goal line
(0) to the opponent's (105), y across the pitch (0-68). The engine converts to and from
pitch coordinates.
"""

import math
from typing import Any

import numpy as np
import numpy.typing as npt

from footsim.defs.match import WorthDef

LENGTH = 105.0
WIDTH = 68.0
MID_X = LENGTH / 2
MID_Y = WIDTH / 2
GOAL_HALF = 3.66
GOAL_HEIGHT = 2.44
BOX_DEPTH = 16.5
BOX_HALF = 20.16
SIX_DEPTH = 5.5
SIX_HALF = 9.16
PENALTY_SPOT = LENGTH - 11.0

Array = npt.NDArray[np.float64]

# A point seen from the other end is the far corner less it. This is a row for each point, because
# NumPy takes three times as long to take a table of points from a single row.
_CORNERS = np.tile([LENGTH, WIDTH], (64, 1))


def goal_bearings(bx: float, by: float, edge: float = 0.0) -> tuple[float, float]:
    """The posts as bearings from (bx, by) (attacking frame), ``edge`` m inside them."""
    ahead = LENGTH - bx
    return (math.atan2(MID_Y - GOAL_HALF + edge - by, ahead),
            math.atan2(MID_Y + GOAL_HALF - edge - by, ahead))


def within_his_dive(bx: float, by: float, kx: float, ky: float, dive: float, edge: float = 0.3
                    ) -> tuple[float, float] | None:
    """The bearings on which a shot from (bx, by) is on target (``edge`` m inside the posts) and
    passes within ``dive`` m of a keeper at (kx, ky). None if there aren't any."""
    if kx < bx + 0.5:  # he's level with the shooter, or behind him
        return None
    # As bearings from the ball: measured across the pitch instead, a keeper on his near post for
    # a shot from the byline counted as beaten, with the ball coming past his chest.
    left, right = goal_bearings(bx, by, edge)
    him = math.atan2(ky - by, kx - bx)
    either_side = math.asin(min(1.0, dive / math.hypot(kx - bx, ky - by)))
    low, high = max(left, him - either_side), min(right, him + either_side)
    return (low, high) if low <= high else None


def goal_covered(bx: float, by: float, kx: float, ky: float, dive: float) -> float:
    """The share of the goal mouth a keeper at (kx, ky) can reach for a shot from (bx, by)."""
    found = within_his_dive(bx, by, kx, ky, dive)
    left, right = goal_bearings(bx, by, 0.3)
    return (found[1] - found[0]) / (right - left) if found is not None and right > left else 0.0


def goal_angle(x: float, y: float) -> float:
    """Angle (radians) subtended by the goal posts from (x, y)."""
    dx = max(LENGTH - x, 0.05)
    return abs(math.atan2(MID_Y + GOAL_HALF - y, dx) - math.atan2(MID_Y - GOAL_HALF - y, dx))


def turned(pts: Array) -> Array:
    """``pts`` (up to 64 of them) as seen from the other end of the pitch."""
    result: Array = _CORNERS[:len(pts)] - pts
    return result


def threat(worth: WorthDef, x: Array | float, y: Array | float,
           theirs: Array | None = None) -> Array:
    """The goals a side can expect to make from having the ball at (x, y): how close to their
    goal it is and, given the x of their outfield players (``theirs``), how few of them are still
    between it and the goal. What the other side makes in the same time (``worth.reply``) isn't
    taken off."""
    ball, opened = worth.ball, worth.opened
    x = np.asarray(x, dtype=float)
    away = np.hypot(LENGTH - x, ball.across * (MID_Y - np.asarray(y)))
    result: Array = (ball.base + ball.forward / LENGTH * x
                     + ball.near_goal * np.exp(-away / ball.falls))
    if theirs is not None:
        between = np.count_nonzero(theirs > x[..., None] + 0.5, axis=-1)
        usual = np.minimum(opened.by_goal + opened.per_metre * (LENGTH - x), opened.most)
        result = result * np.exp(opened.each * (usual - between))
    return result


def loss_cost(worth: WorthDef, x: Array | float, y: Array | float) -> Array:
    """What losing the ball at (x, y) costs: what having it there is worth to them."""
    result: Array = threat(worth, LENGTH - np.asarray(x), WIDTH - np.asarray(y)) - worth.reply
    return result


def offside_line(opp_pts: Array, ball_x: float) -> float:
    """x of the second-last opponent in the attacking frame (never inside our own half)."""
    if len(opp_pts) < 2:
        return LENGTH
    xs = opp_pts[:, 0].copy()
    xs.partition(-2)
    return max(float(xs[-2]), ball_x, MID_X)


def lane_clearance(ball: Array, points: Array, opp_pts: Array) -> Array:
    """Distance of the nearest opponent to each passing lane from the ball."""
    d = points - ball
    length = np.maximum(np.sqrt(d[:, 0] ** 2 + d[:, 1] ** 2), 1e-6)
    ux, uy = (d[:, 0] / length)[:, None], (d[:, 1] / length)[:, None]
    rx, ry = (opp_pts[:, 0] - ball[0])[None, :], (opp_pts[:, 1] - ball[1])[None, :]
    s = clip(rx * ux + ry * uy, 0.0, length[:, None])
    dx, dy = rx - s * ux, ry - s * uy
    result: Array = np.sqrt((dx * dx + dy * dy).min(axis=1))
    return result


def in_box(x: float, y: float) -> bool:
    """Inside the penalty area the team is attacking."""
    return x >= LENGTH - BOX_DEPTH and abs(y - MID_Y) <= BOX_HALF


def in_own_box(x: float, y: float) -> bool:
    return x <= BOX_DEPTH and abs(y - MID_Y) <= BOX_HALF


def clamp(x: float, low: float, high: float) -> float:
    """``float(np.clip(x, low, high))`` for one number, without NumPy's call overhead (the
    engine made half a million of these a match): the same max-then-min, so the same result to
    the last bit."""
    return float(min(max(x, low), high))


def clip(a: Any, low: Any, high: Any) -> Any:
    """``np.clip`` on arrays as its ufunc computes it (the maximum with ``low``, then the
    minimum with ``high``), minus the layers of argument handling around it."""
    return np.minimum(np.maximum(a, low), high)


def norm(v: Array) -> float:
    """A vector's length, computed exactly as np.linalg.norm computes it (the square root of
    v·v) but without its argument handling, which was the engine's biggest single cost."""
    if v.ndim != 1:
        raise ValueError("norm takes one vector; use norms for rows")
    return math.sqrt(float(v.dot(v)))


def norms(m: Array, axis: int) -> Array:
    """Lengths of the (x, y) pairs along ``axis``, always the last one, computed exactly as
    np.linalg.norm(m, axis=axis) computes them. Adding two columns takes NumPy half as long as
    adding along an axis of two."""
    if m.shape[-1] != 2 or axis not in (-1, m.ndim - 1):
        raise ValueError("norms takes (x, y) pairs along the last axis")
    square = m * m
    result: Array = np.sqrt(square[..., 0] + square[..., 1])
    return result
