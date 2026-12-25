"""A penalty shootout, played out kick by kick (Law 10).

It follows the last whistle as a period of its own. A coin decides which goal and who goes first.
Everyone waits in the centre circle; the two keepers take turns in goal, and the one who isn't
stands where the goal line meets the penalty area. Each taker walks up, puts the ball on the spot
and shoots; it ends once one side can't be caught.

Who scores is decided as in every other engine (match/penalties.py): the taker's penalties and
composure against the keeper's diving and reflexes. None of it counts in the match's score, shots or
ratings. Times and places: restarts.yaml ``shootout``.
"""

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np

from footsim.match.engine import movement
from footsim.match.engine.actions import KEEPER_DIVE, reachable
from footsim.match.engine.pitch import (
    BOX_HALF,
    GOAL_HALF,
    LENGTH,
    MID_X,
    MID_Y,
    PENALTY_SPOT,
    clamp,
    norm,
)
from footsim.match.engine.state import TAKER_REACH, Restart
from footsim.match.penalties import decided, penalty_probability

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

DT = movement.DT
GRAVITY = 9.81
SPEED = 22.0  # m/s a penalty is struck at, as in a match (actions.start_shot)


@dataclass
class Kick:
    team: int
    taker: int  # player index
    outcome: str  # goal | saved | off


@dataclass
class Shootout:
    end: int  # which goal: 1 the one at x = LENGTH, -1 the other
    first: int  # the side that kicks first
    order: list[list[int]]  # each side's takers, by player index
    guards: list[int]  # who goes in goal for each side
    kicks: list[Kick] = field(default_factory=list)
    stage: str = "walk"  # walk | flight | after | over
    team: int = 0  # whose kick it is...
    taker: int = -1  # ...and who takes it
    until: float = 0.0  # when this stage is over
    aim: Any = None  # where the ball in flight crosses the line (pitch coordinates)
    meets: float = 0.0  # m of its flight after which the keeper gets to it (0: he doesn't)
    flown: float = 0.0
    resolved: bool = False
    hero: int = -1  # the man the winners run to

    @property
    def score(self) -> tuple[int, int]:
        scored = [k.team for k in self.kicks if k.outcome == "goal"]
        return scored.count(0), scored.count(1)

    @property
    def winner(self) -> int:
        """Whoever can't be caught any more, or -1."""
        taken = [sum(k.team == t for k in self.kicks) for t in (0, 1)]
        return decided(self.score, (taken[0], taken[1]))


def start(eng: "MatchEngine") -> None:
    """Toss up, and everyone to his place (a deliberate reset: there has been a break)."""
    end = 1 if eng.rng.random() < 0.5 else -1
    first = int(eng.rng.random() < 0.5)
    order = [sorted((int(i) for i in eng.team_indices(t)),
                    key=lambda i: -eng.players[i].player.attr("penalties")) for t in (0, 1)]
    # A side with more men left leaves some out, so that both have as many takers.
    most = min(len(side) for side in order)
    guards = [k if (k := eng.keeper(t)) is not None else order[t][-1] for t in (0, 1)]
    eng.shootout = Shootout(end, first, [side[:most] for side in order], guards)
    eng.pens = (0, 0)
    side = eng.sheets[first].name
    eng._announce("penalties", first, f"Penalty shootout: {side} go first")
    _next(eng)
    eng.pos = eng.target.copy()
    taker = eng.shootout.taker
    eng.pos[taker] = _place(eng, eng.shootout, taker)  # he has the walk up to do
    eng.pos[~eng.active] = (-10.0, -10.0)
    eng.vel[:] = 0


def tick(eng: "MatchEngine") -> None:
    """One tick of it, in place of play."""
    so = eng.shootout
    assert so is not None
    if so.stage == "walk":
        restart = eng.restart
        assert restart is not None
        if not restart.placed and eng.t >= restart.awarded_at + eng.defs.restarts.ball_out:
            eng.ball = np.array(restart.spot)
            eng.ball_z = 0.0
            eng.owner = -1
            restart.placed = True
        there = float(norm(eng.pos[so.taker] - restart.spot)) < TAKER_REACH
        guard = so.guards[1 - so.team]
        ready = float(norm(eng.pos[guard] - eng.target[guard])) < 0.5
        if so.until == 0 and there and ready and restart.placed:  # he gathers himself
            so.until = restart.ready_at = eng.t + float(
                eng.rng.uniform(*eng.defs.restarts.shootout.ready))
            eng._announce("shootout_kick", so.team,
                          f"{eng.players[so.taker].player.name} steps up...")
        elif so.until and eng.t >= so.until:
            _kick(eng, so)
    elif so.stage == "flight":
        _fly(eng, so)
    elif eng.t >= so.until:
        if so.stage == "over":
            eng.end_shootout()
            return
        _next(eng)
    if so.stage != "flight" and eng.restart is None:
        _roll(eng)
    movement.move(eng)


def _next(eng: "MatchEngine") -> None:
    """The next man up."""
    so = eng.shootout
    assert so is not None
    n = len(so.kicks)
    so.team = so.first if n % 2 == 0 else 1 - so.first
    so.taker = so.order[so.team][(n // 2) % len(so.order[so.team])]
    so.stage = "walk"
    so.until = 0.0  # he isn't there yet
    # Both sides shoot at the same goal, so which way they attack changes with the taker.
    eng.attack_dir = [so.end if t == so.team else -so.end for t in (0, 1)]
    spot = eng.to_pitch(so.team, PENALTY_SPOT, MID_Y)
    eng.restart = Restart("penalty", so.team, spot, eng.t + 99, taker=so.taker,
                          variant="penalty", awarded_at=eng.t, placed=False)
    eng.state = "dead"
    eng.ball_v[:] = 0
    eng.ball_vz = 0.0
    eng.emit("restart", so.team, at=spot, kind="penalty", variant="penalty",
             shootout=True)
    _places(eng, so)


def _places(eng: "MatchEngine", so: Shootout) -> None:
    rules = eng.defs.restarts.shootout
    eng.urgent[:] = eng.running[:] = False
    eng.settle[:] = True
    eng.effort[:] = rules.walk
    for i in np.flatnonzero(eng.active).tolist():
        if i not in so.guards:
            eng.target[i] = _place(eng, so, i)
    kicks, waits = so.guards[1 - so.team], so.guards[so.team]
    eng.target[kicks] = eng.to_pitch(so.team, LENGTH - rules.off_line, MID_Y)
    eng.target[waits] = eng.to_pitch(so.team, LENGTH - 1.2, MID_Y + BOX_HALF)
    eng.effort[kicks] = eng.effort[waits] = rules.keepers
    eng.target[so.taker] = eng.to_pitch(so.team, PENALTY_SPOT, MID_Y)


def _place(eng: "MatchEngine", so: Shootout, i: int) -> tuple[float, float]:
    """Where he waits: two rows in the centre circle, a side either way from the middle."""
    apart = eng.defs.restarts.shootout.apart
    team = int(eng.team_of[i])
    k = [j for j in eng.team_indices(team).tolist() if j != so.guards[team]].index(i)
    across = 1.0 + apart * (k // 2) + 0.4 * apart * (k % 2)
    return MID_X - so.end * apart * (k % 2), MID_Y + (across if team == 0 else -across)


def _kick(eng: "MatchEngine", so: Shootout) -> None:
    assert eng.restart is not None
    team, taker, guard = so.team, so.taker, so.guards[1 - so.team]
    eng.emit("restart_taken", team, taker, kind="penalty", variant="penalty",
             wait=round(eng.t - eng.restart.awarded_at, 1), teleported=False,
             box_attackers=None, box_defenders=None)
    eng.restart = None
    scores = penalty_probability(
        eng.players[taker].player,
        eng.players[guard].player if eng.keeper(1 - team) is not None else None)
    on = max(eng.defs.shooting.penalty.on_target, min(0.95, scores / 0.95))
    roll = float(eng.rng.random())
    outcome = "goal" if roll < scores else "saved" if roll < on else "off"
    bx, by = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    y = MID_Y + float(eng.rng.uniform(-GOAL_HALF + 0.3, GOAL_HALF - 0.3))
    z = float(eng.rng.uniform(0.2, 2.1))
    so.meets = 0.0
    if outcome == "saved":
        kx, ky = eng.to_att(team, float(eng.pos[guard, 0]), float(eng.pos[guard, 1]))
        window = reachable(bx, by, kx, ky)
        if window is None:
            outcome = "off"
        else:  # one he can get to: the same draw, placed in his reach
            low, high = window
            y = low + (y - (MID_Y - GOAL_HALF + 0.3)) / (2 * GOAL_HALF - 0.6) * (high - low)
            so.meets = max(0.5, math.hypot(kx - bx, y - by) - 0.5)
    if outcome == "off":
        if eng.rng.random() < 0.5:
            y = MID_Y + float(eng.rng.choice([-1, 1])) * (GOAL_HALF + float(eng.rng.uniform(.3, 2)))
        else:
            z = float(eng.rng.uniform(2.7, 4.5))
    so.aim = np.array(eng.to_pitch(team, LENGTH, y))
    way = so.aim - eng.ball
    travel = float(norm(way))
    flight = travel / SPEED
    eng.ball_v = way / travel * SPEED
    eng.ball_z = 0.1
    eng.ball_vz = (z - eng.ball_z) / flight + 0.5 * GRAVITY * (flight - DT)
    eng.owner = -1
    eng.state = "shot"
    so.flown, so.resolved, so.stage = 0.0, False, "flight"
    so.kicks.append(Kick(team, taker, outcome))
    # He goes where he can get to it, or a little late. The taker stops where he struck it.
    late = 1.0 if so.meets else 0.6
    eng.target[guard, 1] += late * clamp(float(so.aim[1]) - eng.target[guard, 1],
                                         -KEEPER_DIVE, KEEPER_DIVE)
    eng.urgent[guard] = True
    eng.target[taker] = eng.pos[taker]
    eng.emit("pen_kick", team, taker, outcome=outcome, xg=round(eng.defs.shooting.penalty.xg, 4),
             aim=[round(float(so.aim[1]), 1), round(z, 1)])


def _fly(eng: "MatchEngine", so: Shootout) -> None:
    kick = so.kicks[-1]
    guard = so.guards[1 - so.team]
    eng.ball = eng.ball + eng.ball_v * DT
    so.flown += SPEED * DT
    eng.ball_z = max(0.0, eng.ball_z + eng.ball_vz * DT)
    eng.ball_vz -= GRAVITY * DT
    if kick.outcome == "saved":
        over = so.flown - so.meets
        if over < 0:
            return
        eng.ball = eng.ball - eng.ball_v / SPEED * over  # where they meet
        eng.ball_z = max(0.0, eng.ball_z - eng.ball_vz * over / SPEED)
        reach = eng.ball - eng.pos[guard]
        far = float(norm(reach))
        held = float(eng.rng.random()) < eng.defs.restarts.shootout.holds
        eng.emit("pen_save", 1 - so.team, guard, how="catch" if held else "parry",
                 z=round(eng.ball_z, 1))
        if far > 1e-6:
            eng.pos[guard] = eng.pos[guard] + reach / far * min(far, KEEPER_DIVE)
        eng.target[guard] = eng.pos[guard]
        if held:
            eng.owner = guard
            eng.ball = eng.pos[guard].copy()
            eng.ball_z = 0.0
            eng.ball_v[:] = 0
        else:  # off his gloves, and away to the side
            side = 1.0 if float(eng.ball[1]) >= MID_Y else -1.0
            eng.ball_v = np.array([-so.end * float(eng.rng.uniform(2, 6)),
                                   side * float(eng.rng.uniform(4, 8))])
            eng.ball_vz = float(eng.rng.uniform(1, 3))
        _over(eng, so)
        return
    beyond = (float(eng.ball[0]) - (LENGTH if so.end > 0 else 0.0)) * so.end
    if beyond < 0:
        return
    if kick.outcome == "goal":  # the net takes the pace off it
        eng.ball_v = eng.ball_v * 0.05
        eng.ball = np.array([(LENGTH if so.end > 0 else 0.0) + so.end * min(beyond, 1.4),
                             float(eng.ball[1])])
        eng.ball_vz = min(eng.ball_vz, 0.0)
    else:
        eng.ball_v = eng.ball_v * 0.2  # into the hoardings
    _over(eng, so)


def _over(eng: "MatchEngine", so: Shootout) -> None:
    """That kick is over: say what it means."""
    rules = eng.defs.restarts.shootout
    kick, winner = so.kicks[-1], so.winner
    eng.pens = so.score
    eng.state = "dead"
    eng.urgent[:] = False
    name = eng.players[kick.taker].player.name
    how = {"goal": f"{name} scores!",
           "saved": f"{eng.players[so.guards[1 - so.team]].player.name} saves from {name}!",
           "off": f"{name} misses!"}[kick.outcome]
    tally = f"{so.score[0]}-{so.score[1]}"
    eng.emit("pen_over", so.team, kick.taker, outcome=kick.outcome, winner=winner)
    if winner < 0:
        eng._announce("shootout", so.team, f"{how} {tally}")
        so.stage, so.until = "after", eng.t + rules.after
        return
    eng._announce("shootout", so.team,
                  f"{how} {eng.sheets[winner].name} win the shootout {tally}")
    so.stage, so.until = "over", eng.t + rules.celebrates
    # The winners run to whoever won it for them; the others stay where they are.
    so.hero = kick.taker if winner == so.team else so.guards[winner]
    middle = eng.pos[so.hero] - (so.end * 4.0, 0.0)
    eng.target[:] = eng.pos
    eng.target[so.hero] = middle
    others = [i for i in map(int, eng.team_indices(winner)) if i != so.hero]
    for k, i in enumerate(others):
        round_ = 2 * math.pi * k / len(others)
        eng.target[i] = middle + np.array([math.cos(round_), math.sin(round_)]) * (
            1.3 + 0.9 * (k % 2))
        eng.effort[i] = rules.runs


def _roll(eng: "MatchEngine") -> None:
    """The ball comes to rest by itself once the kick's over."""
    if eng.owner >= 0:
        return
    eng.ball = eng.ball + eng.ball_v * DT
    eng.ball_v = eng.ball_v * 0.93
    if eng.ball_z > 0 or eng.ball_vz > 0:
        eng.ball_z = max(0.0, eng.ball_z + eng.ball_vz * DT)
        eng.ball_vz = 0.0 if eng.ball_z == 0 else eng.ball_vz - GRAVITY * DT
