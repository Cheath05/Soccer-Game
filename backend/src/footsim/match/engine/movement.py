"""How players run: from where they are towards where they want to be (movement.yaml).

A player's ratings decide how fast he is (sprint_speed), how soon he gets there (acceleration,
which fades as he nears top speed), how hard he can stop (agility) and how sharply he can turn
(agility and balance). So a quick winger beats a full-back by making him turn, and a runner at
full tilt can't change his mind on the spot. With the ball he gives up some of all that, less
the better he dribbles.

He runs as hard as what he's doing asks for: flat out when it's ``urgent``, at his ``effort``
when he has one, and otherwise walking to somewhere near and jogging to somewhere far. Sprints
use up his ``wind``, which easier running gives back over half a minute or so: a side that
hunts the ball all over the pitch is a step slower to the next one. ``stamina`` is the slower
drain, over the whole match.

Everything here is worked out for all 22 at once, from their ratings, once a tick.
"""

from typing import TYPE_CHECKING, Any

import numpy as np
import numpy.typing as npt

from footsim.match.engine.pitch import LENGTH, WIDTH, clip, norms

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

DT = 0.1  # seconds per tick
UPKEEP_EVERY = 3  # ticks between looks at how hard everyone is running (wind and stamina)
STEP = 0.5  # m/s: slower than this he can set off in any direction he likes

Array = npt.NDArray[np.float64]


def _between(pair: tuple[float, float], rating: float) -> float:
    """A value given at ratings 0 and 100, for ``rating``."""
    return pair[0] + (pair[1] - pair[0]) * rating / 100


def load(eng: "MatchEngine", i: int) -> None:
    """Player ``i``'s limits, from his ratings. A player coming on is fresh."""
    m = eng.defs.movement
    agility, balance = eng.a(i, "agility"), eng.a(i, "balance")
    eng.max_speed[i] = m.speed.at(eng.a(i, "sprint_speed"))
    eng.accel[i] = m.acceleration.at(eng.a(i, "acceleration"))
    eng.brake[i] = m.braking.at(agility)
    eng.turn[i] = m.turning.at(0.6 * agility + 0.4 * balance)
    stamina = eng.a(i, "stamina")
    eng.wind[i] = 1.0
    eng.wind_out[i] = 1.0 / _between(m.wind.lasts, stamina)
    eng.wind_back[i] = 1.0 / _between(m.wind.refills_in, stamina)
    eng.drain[i] = _between(m.stamina.rating, stamina)


def freshen(eng: "MatchEngine") -> None:
    """What everyone has in his legs right now: top speed and acceleration, less as his stamina
    goes and with his wind gone."""
    m = eng.defs.movement
    spent = 1 - eng.wind
    eng.top = (eng.max_speed * (1 - m.speed.tired * (1 - eng.stamina))
               * (1 - m.wind.speed_loss * spent))
    eng.push = eng.accel * (1 - m.wind.acceleration_loss * spent)


def run_distance(eng: "MatchEngine", players: Any, seconds: Any, pace: Any = 0.0) -> Any:
    """How far each of ``players`` gets in ``seconds`` flat out, already going that way at
    ``pace`` m/s (from a standing start if not given): his speed closes on its limit, as
    ``move`` has it, tick by tick."""
    limit = eng.defs.movement.acceleration.fades_at * eng.top[players]
    seconds = np.maximum(seconds, 0.0)
    ramp = limit / eng.push[players]  # s: how slowly it closes
    left = 1 - DT / ramp  # the share of the gap to his limit left after each tick
    return limit * seconds - (limit - pace) * ramp * left * (1 - left ** (seconds / DT))


def move(eng: "MatchEngine") -> None:
    """One tick of everybody's running."""
    m = eng.defs.movement
    gaits = m.gaits
    pos, vel = eng.pos, eng.vel
    dx, dy = eng.target[:, 0] - pos[:, 0], eng.target[:, 1] - pos[:, 1]
    dist = np.sqrt(dx * dx + dy * dy)
    top, accel, turn = eng.top, eng.push, eng.turn
    stopping = ~eng.urgent | eng.running | eng.settle  # he means to stop where he's going
    i = eng.owner
    if i >= 0:  # the ball costs him pace and nimbleness, more with an opponent on him
        ball = m.with_ball
        dribbling = eng.a(i, "dribbling")
        rivals = eng.team_indices(1 - int(eng.team_of[i]))
        tight = len(rivals) and float(np.min(norms(pos[rivals] - pos[i], axis=1))
                                      ) < ball.tight_radius
        nimble = _between(ball.agility, dribbling)
        top, accel, turn = top.copy(), accel.copy(), turn.copy()
        top[i] *= _between(ball.tight if tight else ball.speed, dribbling)
        accel[i] *= nimble
        turn[i] *= nimble
        stopping[i] = not eng.urgent[i]
    easy = top * np.minimum(gaits.jog, gaits.walk + gaits.per_metre * dist)
    speed = np.where(eng.urgent, top, np.where(eng.effort > 0, eng.effort * top, easy))
    # Going to a spot (not chasing a ball or a man, whose place moves as he does) he slows in
    # time to stop on it: a runner holding the offside line, a restart's taker, anyone
    # finding his place.
    slowing = np.minimum(np.sqrt(2 * gaits.ease * eng.brake * dist), dist / gaits.settle)
    speed = np.where(stopping, np.minimum(speed, slowing), speed)
    near = 1.0 / np.maximum(dist, 1e-6)
    ux, uy = dx * near, dy * near
    vx, vy = vel[:, 0], vel[:, 1]
    now = np.sqrt(vx * vx + vy * vy)
    # What he wants, along the way he's going and across it. Nearly standing, he's going
    # wherever he likes.
    going = now > STEP
    per = 1.0 / np.maximum(now, 1e-6)
    hx, hy = np.where(going, vx * per, ux), np.where(going, vy * per, uy)
    along = speed * (ux * hx + uy * hy)
    across = speed * (uy * hx - ux * hy)
    quicker = accel * DT * np.maximum(0.0, 1 - now / (m.acceleration.fades_at * top))
    ahead = now + np.minimum(np.maximum(along - now, -eng.brake * DT), quicker)
    aside = np.minimum(np.maximum(across, -turn * DT), turn * DT)
    velocity = np.empty_like(vel)
    velocity[:, 0] = ahead * hx - aside * hy
    velocity[:, 1] = ahead * hy + aside * hx
    off = ~eng.active
    velocity[off] = 0.0
    eng.vel = velocity
    eng.pace = np.sqrt(ahead * ahead + aside * aside)
    eng.pace[off] = 0.0
    moved = pos + velocity * DT
    moved[:, 0] = clip(moved[:, 0], -2, LENGTH + 2)
    moved[:, 1] = clip(moved[:, 1], -2, WIDTH + 2)
    moved[off] = (-10.0, -10.0)
    eng.pos = moved


def upkeep(eng: "MatchEngine") -> None:
    """What the last ``UPKEEP_EVERY`` ticks of running have taken out of everybody, and given
    back."""
    m = eng.defs.movement
    seconds = DT * UPKEEP_EVERY
    share = eng.pace / eng.max_speed
    sprinting = np.maximum(0.0, share - m.wind.sprint_from) / (1 - m.wind.sprint_from)
    easing = np.maximum(0.0, m.wind.recovers_below - share) / m.wind.recovers_below
    eng.wind = clip(eng.wind + seconds * (easing * eng.wind_back - sprinting * eng.wind_out),
                    0.0, 1.0)
    pressing = np.where(eng.team_of == 0, eng.effect(0, "pressing").fatigue,
                        eng.effect(1, "pressing").fatigue)
    drain = seconds * (m.stamina.base + m.stamina.per_speed_sq * eng.pace**2) * eng.drain
    eng.stamina = np.maximum(0.0, eng.stamina - drain * pressing * eng.active)
    freshen(eng)
