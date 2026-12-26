"""The match's structured event log: what happened, where, when and to whom.

The engine appends an EngineEvent for every football action as it happens. Nothing in the
simulation reads the log back, so recording it can never change a match. The calibration
probe, commentary and match analytics interpret it afterwards.

Event kinds and their data:
  restart        kind, spot                       a restart is awarded
  restart_taken  kind, wait, teleported, box_attackers, box_defenders (corners)
  pass           kind, lofted, estimate, length, xa (passer's x in his attacking frame), receiver,
                 restart (the one it took, or None), first (played first time), headed
  pass_result    result (complete|intercepted|recovered), kind, by (whoever got to it), by_xa
                 (where, in his own side's frame; not when complete)
  pass_block     a pass struck straight at an opponent comes off him
  cross_block    how (corner|throw|loose)
  aerial         won (attack|defence|keeper), contested, rival (the man beaten to it, or None). A
                 keeper's claim has neither. A headed ``pass`` right after it is that header
  knock_down     a header that goes to nobody
  heavy_touch    the ball gets away from him
  clearance      headed
  carry          urgent, xa, to_xa, to_ya  (where he sets off for with it, attacking frame)
  duel           outcome (won|beaten|foul), kind (tackle|take_on), carrier, sliding, xa (tackler's
                 attacking frame)
  foul           victim, card (none|yellow|second_yellow|red), penalty
  shot           xg, outcome, header, penalty, free_kick, distance, xa, ya, goal_side,
                 nearest, blockers, cone, pressure, aim ([y, z] on the goal line)
  save           how (catch|tip|parry), teleported, z
  block          how (cleared|corner|loose)
  goal           own_goal, penalty, assist
  pen_kick       a shootout's penalty: outcome (goal|saved|off), aim, xg
  pen_save       ...the keeper gets to it: how, z
  pen_over       ...and it's over: outcome, winner (-1: nobody yet)
  call           want: a man somebody is playing calls for the ball
  skill          ...makes a skill move
  lunge          sliding, away: ...goes in for a ball that isn't there (it's so many m off)
  instruction    key, value, by (user|manager)
  offside, sub, injury, period
Positions (x, y) are pitch coordinates in metres; ``team`` is 0 (home) or 1 (away).
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class EngineEvent:
    t: float
    kind: str
    team: int | None
    player: int | None  # engine index 0-21, None for team-level events
    x: float
    y: float
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Possession:
    """One team's uninterrupted control of the ball, from winning it to losing it."""

    team: int
    start_t: float
    start_x: float  # where it was won, in the team's attacking frame
    source: str  # tackle | interception | recovery | loose | save | claim | kickoff | ...
    end_t: float | None = None
    max_x: float = 0.0
    final_third: bool = False
    box: bool = False
    passes: int = 0
    shots: int = 0
    goals: int = 0
