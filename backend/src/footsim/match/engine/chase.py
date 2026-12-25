"""Who gets to a ball nobody has, where, and how soon.

A pass on its way, a loose ball, a ball over the top: the ball's path is known (it rolls and
slows, or flies and lands), and each player reaches it at the first point he can get to in the
time it takes to come there. The receiver, the man who'd cut it out, the keeper who might come
for it and whoever wins a loose ball all go by this, so nobody runs to where a ball was.
"""

import math
from typing import TYPE_CHECKING

import numpy as np

from footsim.match.engine import movement
from footsim.match.engine.pitch import GOAL_HALF, GOAL_HEIGHT, MID_Y, norm

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

G = 9.81
REACH = 0.9  # m from the ball at which a player can play it
HEAD = 2.0  # m: nobody can play a ball higher than this
TIMES = np.array([0.1, 0.25, 0.4, 0.6, 0.8, 1.0, 1.25, 1.5, 1.8, 2.1, 2.5, 3.0, 3.6, 4.5])
_UNTIL = np.arange(0.1, 6.1, 0.1)  # s from now
_EVERYONE = np.arange(22)[:, None]


def path(eng: "MatchEngine", times: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How far along its way the ball will have gone at each of ``times`` (s from now) if nobody
    touches it, and how high it will be then."""
    speed = float(norm(eng.ball_v))
    friction = eng.roll_friction
    high = np.zeros(len(times))
    if eng.ball_z > 0 or eng.ball_vz > 0:
        z, vz = eng.ball_z, eng.ball_vz
        down = (vz + math.sqrt(vz * vz + 2 * G * z)) / G  # s until it lands
        high = np.where(times < down, z + vz * times - 0.5 * G * times * times, 0.0)
        rolling = np.maximum(0.0, times - down)
        along = speed * np.minimum(times, down)
        speed *= 0.75  # the bounce
    else:
        rolling, along = times, np.zeros(len(times))
    rolling = np.minimum(rolling, speed / friction)
    return along + speed * rolling - 0.5 * friction * rolling * rolling, high


def going_in(eng: "MatchEngine", team: int) -> bool:
    """Will the ball go into ``team``'s goal, or just wide of it, if nobody touches it?"""
    x, y = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    vx, vy = (eng.ball_v * eng.attack_dir[team]).tolist()
    if vx >= -1e-6 or x <= 0.0 or abs(y - vy * x / vx - MID_Y) >= GOAL_HALF + 0.5:
        return False
    along, high = path(eng, _UNTIL)
    there = np.flatnonzero(along >= x * math.hypot(vx, vy) / -vx)
    return bool(len(there)) and float(high[there[0]]) < GOAL_HEIGHT + 0.3


def reckon(eng: "MatchEngine") -> None:
    """Where and when each player can first get to the ball (``meet_spot`` in pitch
    coordinates, ``meet_at`` in seconds from now), allowing him his moment to read it."""
    speed = float(norm(eng.ball_v))
    if speed < 0.3 and eng.ball_z <= 0:
        spots = np.repeat(eng.ball[None, :], len(TIMES), axis=0)
        playable = np.ones(len(TIMES), dtype=bool)
    else:
        along, high = path(eng, TIMES)
        playable = high <= HEAD
        spots = eng.ball + (eng.ball_v / max(speed, 1e-6)) * along[:, None]
    dx = spots[None, :, 0] - eng.pos[:, 0, None]
    dy = spots[None, :, 1] - eng.pos[:, 1, None]
    need = np.sqrt(dx * dx + dy * dy)
    pace = (eng.vel[:, 0, None] * dx + eng.vel[:, 1, None] * dy) / np.maximum(need, movement.TINY)
    waits = np.maximum(0.0, reaction(eng) - (eng.t - eng.free_since))
    can = REACH + movement.run_distance(eng, _EVERYONE, TIMES[None, :] - waits[:, None], pace)
    there = playable[None, :] & (can >= need)
    first = there.argmax(axis=1)
    rows = _EVERYONE[:, 0]
    late = ~there[rows, first]
    first[late] = len(TIMES) - 1  # not before it has stopped: he goes to where it will be
    eng.meet_at = np.where(late, TIMES[-1] + (need[:, -1] - can[:, -1]) / eng.top,
                           np.maximum(TIMES[first], waits))
    eng.meet_spot = spots[first]


def reaction(eng: "MatchEngine") -> np.ndarray:
    """Seconds before each player sets off for the ball once it has been struck (or has come
    loose). The man a pass is for knows it's coming."""
    if eng.state == "pass" and eng.pass_info is not None and eng.pass_info.receiver >= 0:
        waits = eng.reads_pass.copy()
        waits[eng.pass_info.receiver] = 0.0
        return waits
    return eng.reads_loose
