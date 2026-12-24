"""How likely a ball along the ground is to be cut out on its way.

Before an opponent has read it, it only comes off him if it's struck straight at him. After that
one of them goes for it, whoever can get to some point of its path soonest, and usually takes it
if he gets there before it has gone by; the rest only get to it now and then, as it passes them.
All of them more often the slower it's going. The man on the ball weighs every pass up like this
(actions, through), and it's how the pass is then played (defence._press sends the man, and
actions.resolve_loose_or_pass decides by the same chances).
"""

from typing import TYPE_CHECKING

import numpy as np
import numpy.typing as npt

from footsim.match.engine import actions
from footsim.match.engine.movement import run_distance
from footsim.match.engine.pitch import BOX_DEPTH, BOX_HALF, LENGTH, MID_Y

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

Array = npt.NDArray[np.float64]


def taken(eng: "MatchEngine", team: int, ball: Array, unit: Array, struck: Array, times: Array,
          target: Array, opps: npt.NDArray[np.int64], opp_pts: Array) -> Array:
    """The chance each of ``opps`` cuts out each ball side ``team`` rolls from ``ball`` along
    ``unit`` for ``target``, ``struck`` at so many m/s, looked at ``times`` seconds into its way
    (balls x moments). The side's attacking frame."""
    rules = eng.defs.passing
    friction = eng.roll_friction
    speed = struck[:, None] - friction * times
    along = struck[:, None] * times - friction * times * times / 2
    points = ball + unit[:, None, :] * along[..., None]
    dx = points[..., 0, None] - opp_pts[None, None, :, 0]
    dy = points[..., 1, None] - opp_pts[None, None, :, 1]
    need = np.sqrt(dx * dx + dy * dy)
    going = eng.vel[opps] * eng.attack_dir[team]
    pace = (dx * going[None, None, :, 0] + dy * going[None, None, :, 1]) / np.maximum(need, 1e-6)
    can = run_distance(eng, opps[None, None, :],
                       times[..., None] - eng.reads_pass[opps][None, None, :], pace)
    reckons = rules.estimate
    reach = np.full(need.shape, actions.CONTROL_RADIUS * reckons.reach)
    # They all throw themselves at one into their box.
    scale = np.where(into_box(target), rules.box.cuts, rules.intercept_scale)[:, None]
    sent = actions.average_take(eng, speed, rules.goes_for_it)[..., None]
    passing = actions.average_take(eng, speed, scale)[..., None]
    # A keeper only has his hands (and his reach) inside his box, and there he hardly ever misses.
    boxed = (points[..., 0] > LENGTH - BOX_DEPTH) & (np.abs(points[..., 1] - MID_Y) < BOX_HALF)
    keeper = eng.keeper(1 - team)
    if keeper is not None and boxed.any():
        his = opps == keeper
        in_reach = boxed[..., None] & his
        reach = np.where(in_reach, actions.KEEPER_REACH, reach)
        gathers = actions.gathers(eng, keeper)
        sent, passing = np.where(in_reach, gathers, sent), np.where(in_reach, gathers, passing)
    read = times[..., None] >= eng.reads_pass[opps][None, None, :]
    goes = (actions._sigmoid((can + reach - need) / rules.through.scale) * read * sent).max(axis=1)
    cut: Array = (actions._sigmoid((reach - need) / reckons.edge) * read * passing).max(axis=1)
    rows = np.arange(len(cut))
    first = goes.argmax(axis=1)
    cut[rows, first] = np.maximum(cut[rows, first], goes[rows, first])
    return 1 - (1 - cut) * (1 - blocked(eng, ball, unit, struck, target, opps, opp_pts))


def into_box(target: Array) -> npt.NDArray[np.bool_]:
    """Which of these points (attacking frame) are in the other side's penalty area?"""
    result: npt.NDArray[np.bool_] = (target[:, 0] >= LENGTH - BOX_DEPTH) & (
        np.abs(target[:, 1] - MID_Y) <= BOX_HALF)
    return result


def blocked(eng: "MatchEngine", ball: Array, unit: Array, struck: Array, target: Array,
            opps: npt.NDArray[np.int64], opp_pts: Array) -> Array:
    """The chance each of ``opps`` is hit by each ball before he can have read it."""
    rules, box = eng.defs.passing.blocked, eng.defs.passing.box
    boxed = into_box(target)[:, None]
    reach = np.where(boxed, box.reach, rules.reach)
    chance = np.where(boxed, box.chance, rules.chance)
    rel = opp_pts - ball
    along = unit @ rel.T
    across = np.abs(unit[:, 0, None] * rel[None, :, 1] - unit[:, 1, None] * rel[None, :, 0])
    unread = (along > 0) & (along < struck[:, None] * eng.reads_pass[opps][None, :])
    # Not quite a sharp edge: he can't place it to the centimetre.
    edge = eng.defs.passing.estimate.edge
    result: Array = chance * unread * np.clip((reach - across) / edge + 0.5, 0.0, 1.0)
    return result


def at_his_foot(eng: "MatchEngine", ball: Array, unit: Array, pts: Array) -> npt.NDArray[np.bool_]:
    """Which of the men at ``pts`` are close enough to block each cross struck along ``unit`` as it
    leaves his foot (defending.yaml cross_block)?"""
    rules = eng.defs.defending.cross_block
    rel = pts - ball
    along = unit @ rel.T
    across = np.abs(unit[:, 0, None] * rel[None, :, 1] - unit[:, 1, None] * rel[None, :, 0])
    result: npt.NDArray[np.bool_] = (along > 0.2) & (along < rules.within) & (across < rules.reach)
    return result
