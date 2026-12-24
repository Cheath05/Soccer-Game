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
from footsim.match.engine.pitch import norm

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

G = 9.81
REACH = 0.9  # m from the ball at which a player can play it
HEAD = 2.0  # m: nobody can play a ball higher than this
TIMES = np.array([0.1, 0.25, 0.4, 0.6, 0.8, 1.0, 1.25, 1.5, 1.8, 2.1, 2.5, 3.0, 3.6, 4.5])
_EVERYONE = np.arange(22)[:, None]


def path(eng: "MatchEngine") -> tuple[np.ndarray, np.ndarray]:
    """How far along its way the ball will have gone at each of TIMES if nobody touches it, and
    whether a player could play it then (it's low enough)."""
    speed = float(norm(eng.ball_v))
    friction = eng.roll_friction
    down = 0.0
    playable = np.ones(len(TIMES), dtype=bool)
    if eng.ball_z > 0 or eng.ball_vz > 0:
        z, vz = eng.ball_z, eng.ball_vz
        down = (vz + math.sqrt(vz * vz + 2 * G * z)) / G  # s until it lands
        high = vz * vz + 2 * G * (z - HEAD)
        if high > 0:  # between these times it's over everyone's head
            root = math.sqrt(high)
            playable = ((vz - root) / G >= TIMES) | ((vz + root) / G <= TIMES)
        rolling = np.maximum(0.0, TIMES - down)
        along = speed * np.minimum(TIMES, down)
        speed *= 0.75  # the bounce
    else:
        rolling, along = TIMES, np.zeros(len(TIMES))
    rolling = np.minimum(rolling, speed / friction)
    return along + speed * rolling - 0.5 * friction * rolling * rolling, playable


def reckon(eng: "MatchEngine") -> None:
    """Where and when each player can first get to the ball (``meet_spot`` in pitch
    coordinates, ``meet_at`` in seconds from now), allowing him his moment to read it."""
    speed = float(norm(eng.ball_v))
    if speed < 0.3 and eng.ball_z <= 0:
        spots = np.repeat(eng.ball[None, :], len(TIMES), axis=0)
        playable = np.ones(len(TIMES), dtype=bool)
    else:
        along, playable = path(eng)
        spots = eng.ball + (eng.ball_v / max(speed, 1e-6)) * along[:, None]
    dx = spots[None, :, 0] - eng.pos[:, 0, None]
    dy = spots[None, :, 1] - eng.pos[:, 1, None]
    need = np.sqrt(dx * dx + dy * dy)
    pace = (eng.vel[:, 0, None] * dx + eng.vel[:, 1, None] * dy) / np.maximum(need, 1e-6)
    waits = np.maximum(0.0, _reaction(eng) - (eng.t - eng.free_since))
    can = REACH + movement.run_distance(eng, _EVERYONE, TIMES[None, :] - waits[:, None], pace)
    there = playable[None, :] & (can >= need)
    first = np.argmax(there, axis=1)
    rows = _EVERYONE[:, 0]
    late = ~there[rows, first]
    first[late] = len(TIMES) - 1  # not before it has stopped: he goes to where it will be
    eng.meet_at = np.where(late, TIMES[-1] + (need[:, -1] - can[:, -1]) / eng.top,
                           np.maximum(TIMES[first], waits))
    eng.meet_spot = spots[first]


def _reaction(eng: "MatchEngine") -> np.ndarray:
    """Seconds before each player sets off for the ball once it has been struck (or has come
    loose). The man a pass is for knows it's coming."""
    if eng.state == "pass" and eng.pass_info is not None and eng.pass_info.receiver >= 0:
        waits = eng.reads_pass.copy()
        waits[eng.pass_info.receiver] = 0.0
        return waits
    return eng.reads_loose
