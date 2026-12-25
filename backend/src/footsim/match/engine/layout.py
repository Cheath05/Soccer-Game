"""Where a side's formation and roles put its players, and what each of them is there for.

Worked out once and kept until the side changes (a formation, role or place changed, a player
on or off), because the engine asks several times a second.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
import numpy.typing as npt

from footsim.defs.formations import Phase
from footsim.defs.positions import PositionGroup
from footsim.defs.roles import RunType

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

Array = npt.NDArray[np.float64]

MARKERS = {PositionGroup.CB, PositionGroup.FB, PositionGroup.DM, PositionGroup.CM}
BACK = {PositionGroup.CB, PositionGroup.FB}
ATTACKERS = {PositionGroup.ST, PositionGroup.W, PositionGroup.AM}
RUN_TYPES = tuple(RunType)


@dataclass
class Layout:
    """One row (or entry) per player on the pitch, in ``team_indices`` order."""

    places: dict[Phase, Array]  # formation coordinates (0-1) in each phase, role included...
    leans: dict[Phase, Array]  # ...and the role's own part of it: up the pitch, and out to his wing
    furthest: list[float]  # formation x no further forward than this with the ball near our goal
    keeper: int  # his row, or -1...
    keeper_leans: dict[Phase, float]  # ...and how far his role has him up the pitch, from ``leans``
    outlets: list[int]  # rows of those who stay up when the side's pinned back, the first first
    outfield: list[int]  # everyone else's rows
    flank: list[int]  # -1 out on the left wing, 1 on the right, 0 neither
    front_wide: tuple[int, int]  # rows of the men furthest forward on the left and right wings...
    back_wide: tuple[int, int]  # ...and of those behind them (-1: nobody)
    centre_backs: list[int]
    full_backs: list[int]
    back_line: list[int]  # rows of its defenders
    markers: list[int]  # rows of those who pick men up...
    forwards: list[int]  # ...and of those who do only near our goal, or pressing high
    taste: list[tuple[float, ...]]  # each player's taste for each kind of run (RUN_TYPES)
    reach: Array  # m each will go from his place to find space


def build(eng: "MatchEngine", team: int) -> Layout:
    idx = [int(i) for i in eng.team_indices(team)]
    slots = {s.id: s for s in eng.formation[team].slots}
    defending, rules = eng.defs.shape.defending, eng.defs.attack
    wing = rules.shape.flank
    base = [(s.base.x, s.base.y) if (s := slots.get(eng.slot[i])) else (0.4, 0.5) for i in idx]
    places, leans = {}, {}
    for phase in Phase:
        rows = np.array(base, dtype=float).reshape(len(idx), 2)
        own = np.zeros_like(rows)
        for k, i in enumerate(idx):
            slot = slots.get(eng.slot[i])
            if slot and phase in slot.phase_offsets:
                rows[k] += (slot.phase_offsets[phase].dx, slot.phase_offsets[phase].dy)
            rows[k, 0] += rules.shape.lifts.get(eng.group[i], {}).get(phase, 0.0)
            role = eng.role[i].movement.phase_offsets.get(phase)
            if role is not None:
                y = rows[k, 1]
                side = 0.0 if abs(y - 0.5) < 0.05 else (1.0 if y > 0.5 else -1.0)
                rows[k] += (role.dx, role.d_out * side)
                own[k] = (role.dx, role.d_out)
        places[phase], leans[phase] = rows, own
    groups = [eng.group[i] for i in idx]
    flank = [-1 if y < wing else 1 if y > 1 - wing else 0 for _, y in base]
    front, back = [], []
    for side in (-1, 1):
        out = sorted((k for k in range(len(idx)) if flank[k] == side), key=lambda k: -base[k][0])
        front.append(out[0] if out else -1)
        back.append(out[1] if len(out) > 1 else -1)
    outfield = [k for k, g in enumerate(groups) if g is not PositionGroup.GK]
    taste = []
    for i, group in zip(idx, groups, strict=True):
        usual = rules.taste.get(group, {})
        likes = eng.role[i].movement.runs
        taste.append(tuple(min(1.0, usual.get(run, 0.0) + likes.get(run, 0.0))
                           for run in RUN_TYPES))
    low, per = rules.space.reach
    highest = max((base[k][0] for k in outfield), default=0.0)
    keeper = next((k for k, g in enumerate(groups) if g is PositionGroup.GK), -1)
    return Layout(
        places=places,
        leans=leans,
        furthest=[defending.drop.get(g, 2.0) for g in groups],
        keeper=keeper,
        keeper_leans={phase: float(own[keeper, 0]) if keeper >= 0 else 0.0
                      for phase, own in leans.items()},
        outlets=_outlets(eng, idx, base, groups, highest - defending.up_front),
        outfield=outfield,
        flank=flank,
        front_wide=(front[0], front[1]),
        back_wide=(back[0], back[1]),
        centre_backs=[k for k in outfield if groups[k] is PositionGroup.CB],
        full_backs=[k for k in outfield if groups[k] is PositionGroup.FB],
        back_line=[k for k in outfield if groups[k] in BACK],
        markers=[k for k in outfield if groups[k] in MARKERS],
        forwards=[k for k in outfield if groups[k] in (PositionGroup.AM, PositionGroup.W)],
        taste=taste,
        reach=np.array([low + per * eng.role[i].movement.freedom for i in idx]),
    )


def _outlets(eng: "MatchEngine", idx: list[int], base: list[tuple[float, float]],
             groups: list[PositionGroup], front: float) -> list[int]:
    """Who stays up when the side's pinned back, the first of them first: the quickest of the men
    furthest forward (beyond ``front``, formation x), then the attackers, those furthest forward
    first and the quickest of each."""
    def pace(k: int) -> float:
        return float(eng.top[idx[k]])

    ahead = [k for k, g in enumerate(groups) if g is not PositionGroup.GK and base[k][0] > front]
    if not ahead:
        return []
    first = max(ahead, key=pace)
    others = [k for k, g in enumerate(groups) if g in ATTACKERS and k != first]
    return [first, *sorted(others, key=lambda k: (k not in ahead, -pace(k)))]
