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

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Self

import numpy as np
import numpy.typing as npt

from footsim.match.engine.pitch import LENGTH, WIDTH, clip, norms

if TYPE_CHECKING:
    from footsim.defs.match import MovementDef
    from footsim.match.engine.engine import MatchEngine

DT = 0.1  # seconds per tick
UPKEEP_EVERY = 3  # ticks between looks at how hard everyone is running (wind and stamina)

Array = npt.NDArray[np.float64]

# Plain numbers as arrays of one, for the sums done every tick: making an array of a number takes
# NumPy as long as working out all 22 players from it.
NONE, ONE, TINY, TICK = np.array(0.0), np.array(1.0), np.array(1e-6), np.array(DT)
LOOK = np.array(DT * UPKEEP_EVERY)
SET_OFF = np.array(0.5)  # m/s: slower than this he can set off in any direction he likes
_LEAST = np.tile([-2.0, -2.0], (22, 1))  # how far off the pitch they can go
_MOST = np.tile([LENGTH + 2, WIDTH + 2], (22, 1))


@dataclass(frozen=True)
class Rates:
    """What running needs of movement.yaml every tick or so, as arrays of one."""

    walk: Array
    per_metre: Array
    jog: Array
    settle: Array
    fades_at: Array
    tired: Array
    speed_loss: Array
    acceleration_loss: Array
    sprint_from: Array
    sprint_span: Array  # from there to flat out
    recovers_below: Array
    drains: Array
    per_speed_sq: Array

    @classmethod
    def of(cls, m: "MovementDef") -> Self:
        gaits, wind = m.gaits, m.wind
        return cls(*map(np.array, (
            gaits.walk, gaits.per_metre, gaits.jog, gaits.settle, m.acceleration.fades_at,
            m.speed.tired, wind.speed_loss, wind.acceleration_loss, wind.sprint_from,
            1 - wind.sprint_from, wind.recovers_below, m.stamina.base, m.stamina.per_speed_sq)))


def _between(pair: tuple[float, float], rating: float) -> float:
    """A value given at ratings 0 and 100, for ``rating``."""
    return pair[0] + (pair[1] - pair[0]) * rating / 100


def runs(eng: "MatchEngine", i: int) -> None:
    """How fast player ``i`` is and how sharply he can set off, stop and turn, from his ratings.
    (``agile``: x life, for a match somebody plays in. own_man.quicken)"""
    m = eng.defs.movement
    accelerates, turns, brakes = eng.agile
    agility, balance = eng.a(i, "agility"), eng.a(i, "balance")
    eng.max_speed[i] = m.speed.at(eng.a(i, "sprint_speed"))
    eng.accel[i] = accelerates * m.acceleration.at(eng.a(i, "acceleration"))
    brake = brakes * m.braking.at(agility)
    eng.stops[i] = -brake * DT
    eng.eases[i] = 2 * m.gaits.ease * brake
    eng.turn[i] = turns * m.turning.at(0.6 * agility + 0.4 * balance)


def load(eng: "MatchEngine", i: int) -> None:
    """Player ``i``'s limits, from his ratings. A player coming on is fresh."""
    m = eng.defs.movement
    runs(eng, i)
    stamina = eng.a(i, "stamina")
    eng.wind[i] = 1.0
    eng.wind_out[i] = 1.0 / _between(m.wind.lasts, stamina)
    eng.wind_back[i] = 1.0 / _between(m.wind.refills_in, stamina)
    eng.drain[i] = _between(m.stamina.rating, stamina)


def freshen(eng: "MatchEngine") -> None:
    """What everyone has in his legs right now: top speed and acceleration, less as his stamina
    goes and with his wind gone."""
    rates = eng.rates
    spent = ONE - eng.wind
    eng.top = (eng.max_speed * (ONE - rates.tired * (ONE - eng.stamina))
               * (ONE - rates.speed_loss * spent))
    eng.push = eng.accel * (ONE - rates.acceleration_loss * spent)


def run_distance(eng: "MatchEngine", players: Any, seconds: Any, pace: Any = 0.0) -> Any:
    """How far each of ``players`` gets in ``seconds`` flat out, already going that way at
    ``pace`` m/s (from a standing start if not given): his speed closes on its limit, as
    ``move`` has it, tick by tick."""
    limit = eng.rates.fades_at * eng.top[players]
    seconds = np.maximum(seconds, NONE)
    ramp = limit / eng.push[players]  # s: how slowly it closes
    left = ONE - TICK / ramp  # the share of the gap to his limit left after each tick
    return limit * seconds - (limit - pace) * ramp * left * (ONE - left ** (seconds / TICK))


def move(eng: "MatchEngine") -> None:
    """One tick of everybody's running."""
    rates = eng.rates
    pos, vel = eng.pos, eng.vel
    way = eng.target - pos
    dx, dy = way[:, 0], way[:, 1]
    dist = np.sqrt(dx * dx + dy * dy)
    top, accel, turn = eng.top, eng.push, eng.turn
    stopping = ~eng.urgent | eng.running | eng.settle  # he means to stop where he's going
    i = eng.owner
    if i >= 0:  # the ball costs him pace and nimbleness, more with an opponent on him
        ball = eng.defs.movement.with_ball
        dribbling = eng.a(i, "dribbling")
        rivals = eng.team_indices(1 - int(eng.team_of[i]))
        tight = len(rivals) and float(norms(pos.take(rivals, axis=0) - pos[i], axis=1).min()
                                      ) < ball.tight_radius
        nimble = _between(ball.agility, dribbling)
        top, accel, turn = top.copy(), accel.copy(), turn.copy()
        top[i] *= _between(ball.tight if tight else ball.speed, dribbling)
        accel[i] *= nimble
        turn[i] *= nimble
        stopping[i] = not eng.urgent[i]
    easy = top * np.minimum(rates.jog, rates.walk + rates.per_metre * dist)
    speed = np.where(eng.urgent, top, np.where(eng.effort > NONE, eng.effort * top, easy))
    # Going to a spot (not chasing a ball or a man, whose place moves as he does) he slows in
    # time to stop on it: a runner holding the offside line, a restart's taker, anyone
    # finding his place.
    slowing = np.minimum(np.sqrt(eng.eases * dist), dist / rates.settle)
    speed = np.where(stopping, np.minimum(speed, slowing), speed)
    near = ONE / np.maximum(dist, TINY)
    ux, uy = dx * near, dy * near
    vx, vy = vel[:, 0], vel[:, 1]
    now = np.sqrt(vx * vx + vy * vy)
    # What he wants, along the way he's going and across it. Nearly standing, he's going
    # wherever he likes.
    going = now > SET_OFF
    per = ONE / np.maximum(now, TINY)
    hx, hy = np.where(going, vx * per, ux), np.where(going, vy * per, uy)
    along = speed * (ux * hx + uy * hy)
    across = speed * (uy * hx - ux * hy)
    quicker = accel * TICK * np.maximum(NONE, ONE - now / (rates.fades_at * top))
    ahead = now + np.minimum(np.maximum(along - now, eng.stops), quicker)
    most = turn * TICK
    aside = np.minimum(np.maximum(across, -most), most)
    velocity = np.empty_like(vel)
    velocity[:, 0] = ahead * hx - aside * hy
    velocity[:, 1] = ahead * hy + aside * hx
    pace = np.sqrt(ahead * ahead + aside * aside)
    moved = clip(pos + velocity * TICK, _LEAST, _MOST)
    if len(eng.team_indices(0)) + len(eng.team_indices(1)) < len(pos):  # somebody's been sent off
        off = ~eng.active
        velocity[off] = 0.0
        pace[off] = 0.0
        moved[off] = (-10.0, -10.0)
    eng.vel, eng.pace, eng.pos = velocity, pace, moved


def upkeep(eng: "MatchEngine") -> None:
    """What the last ``UPKEEP_EVERY`` ticks of running have taken out of everybody, and given
    back."""
    rates = eng.rates
    share = eng.pace / eng.max_speed
    sprinting = np.maximum(NONE, share - rates.sprint_from) / rates.sprint_span
    easing = np.maximum(NONE, rates.recovers_below - share) / rates.recovers_below
    eng.wind = clip(eng.wind + LOOK * (easing * eng.wind_back - sprinting * eng.wind_out),
                    NONE, ONE)
    drain = LOOK * (rates.drains + rates.per_speed_sq * eng.pace**2) * eng.drain
    if eng.clock_rate != 1.0 and eng.restart is None:  # a short match tires them as a long one
        drain = drain * eng.clock_rate
        if eng.own is not None and eng.own.on:  # somebody's own man is never still
            drain[eng.own.i] *= eng.defs.own_man.short.tires
    eng.stamina = np.maximum(NONE, eng.stamina - drain * eng.pressing_costs() * eng.active)
    freshen(eng)
