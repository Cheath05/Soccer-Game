"""On-ball decisions and their physical execution.

The player on the ball scores his options (shoot, pass to each teammate or into a runner's
path, cross, dribble, clear) by estimated success probability x value gained, minus the
cost of losing the ball where he stands, plus tactical and role biases. He then samples
one option (softmax), so better decision-makers choose well more consistently.

Execution is physical: the pass or shot leaves with an error that depends on the relevant
skill and pressure, and the ball then has to beat interceptors, blocks and the keeper.
"""

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np

from footsim.core.special import erf
from footsim.defs.positions import PositionGroup
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import duels
from footsim.match.engine.behaviours import offside_line
from footsim.match.engine.pitch import (
    BOX_DEPTH,
    BOX_HALF,
    GOAL_HALF,
    LENGTH,
    MID_Y,
    WIDTH,
    clamp,
    clip,
    goal_angle,
    in_own_box,
    loss_cost,
    norm,
    norms,
    threat,
)
from footsim.match.engine.state import MAX_SUBS, PassInfo, ShotInfo
from footsim.match.penalties import penalty_probability
from footsim.match.ratings import match_rating
from footsim.match.teams import SheetPlayer
from footsim.ratings.overall import familiarity_factor

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

RETAIN = 0.015  # value of simply keeping the ball
CONTROL_RADIUS = 1.3
TOUCH_HEIGHT = 2.0  # m: nobody can touch a ball higher than this
TAKE_FLOOR = 0.05  # everyone in reach has at least this chance of getting to the ball
SQRT2 = math.sqrt(2.0)
# Nodes and weights for averaging over a standard normal error (Gauss-Hermite, 5 points):
# the passer's estimate goes through the pass's execution errors without random draws.
_NODES, _WEIGHTS = np.polynomial.hermite_e.hermegauss(5)
_WEIGHTS = _WEIGHTS / _WEIGHTS.sum()
_FURTHER = np.array([0.0, 3.0, 6.0, 10.0])  # m beyond the nearest point a receiver may take it
KEEPER_REACH = 2.4  # arms: keepers gather balls further away in their own box
KEEPER_DIVE = 2.5  # how far a keeper can throw himself to catch a shot
NO_OFFSIDE = frozenset({"throw_in", "goal_kick", "corner"})  # restarts (Law 11)
# How a counter can start: the ball won in open play, never from a restart.
COUNTER_SOURCES = frozenset({"tackle", "interception", "recovery", "loose", "save", "claim"})


@dataclass(frozen=True)
class PassOption:
    receiver: int  # -1 for a clearance
    target: tuple[float, float]  # attacking frame
    lofted: bool
    estimate: float  # estimated success chance


@dataclass(frozen=True)
class CarryOption:
    target: tuple[float, float]  # attacking frame
    urgent: bool


Option = tuple[float, str, PassOption | CarryOption | None]


@dataclass(frozen=True)
class ShotChance:
    """A shot from where the ball is, for an average shooter against an average keeper:
    start_shot plays it so, and decide weighs it up the same way."""

    pressure: float  # the nearest outfield opponent putting him off (shot_pressure)
    cone: int  # outfield opponents between the ball and the posts (counted up to the cap)
    xg: float  # its chance of scoring, blocks included (shooting.yaml chance)
    blockers: int  # outfield opponents close enough to the shot's line to block it
    block: float  # the chance one of them does


def _sigmoid(x: float | np.ndarray) -> float | np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


# --- possession ------------------------------------------------------------------------


def gain_possession(eng: "MatchEngine", i: int, delay: float | None = None,
                    how: str = "loose") -> None:
    """``how`` says how the ball was won (for the match log): pass, interception, recovery,
    tackle, loose, save, claim, or the restart kind."""
    if eng.last_touch < 0 or int(eng.team_of[eng.last_touch]) != int(eng.team_of[i]):
        eng.turnover_at = eng.t
    team = int(eng.team_of[i])
    if eng.possession_start is None or eng.possession_start[0] != team:
        eng.start_possession(team, how)
    eng.owner = i
    eng.state = "owned"
    eng.ball_z = 0.0
    eng.ball_vz = 0.0
    eng.last_touch = i
    eng.pass_info = None
    eng.carry_target = None
    eng.carry_urgent = False
    if delay is None:
        hold = eng.effect(team, "tempo").hold
        if how in ("tackle", "interception", "recovery", "loose") and _counter_chance(eng, i):
            hold = eng.defs.tactics.transition.counter_hold  # win it and go
        delay = hold + 0.35 * (1 - eng.a(i, "first_touch") / 100) + float(eng.rng.uniform(0, 0.2))
    eng.decide_at = eng.t + delay


def _countering(eng: "MatchEngine", team: int, bx: float) -> bool:
    """Is ``team`` on a counter (Phase E)? It won the ball in its own half within the counter
    window, and fewer than ``counter_unset`` outfield opponents are goal-side of the ball
    (tactics.yaml transition)."""
    if not eng.possessions:
        return False
    poss = eng.possessions[-1]
    rules = eng.defs.tactics.transition
    if (poss.team != team or poss.source not in COUNTER_SOURCES or poss.start_x >= LENGTH / 2
            or eng.t - poss.start_t >= rules.counter_window):
        return False
    opps = eng.att_points(team, eng.pos[eng.outfield_indices(1 - team)])
    return int(np.sum(opps[:, 0] > bx)) < rules.counter_unset


def _counter_chance(eng: "MatchEngine", i: int) -> bool:
    """Did ``i`` just win the ball in his own half with room to break into?"""
    team = int(eng.team_of[i])
    x, _ = eng.to_att(team, float(eng.pos[i, 0]), float(eng.pos[i, 1]))
    if x > LENGTH / 2:
        return False
    keeper = eng.keeper(1 - team)
    ahead = sum(1 for k in eng.team_indices(1 - team) if k != keeper
                and eng.to_att(team, float(eng.pos[k, 0]), float(eng.pos[k, 1]))[0] > x)
    return ahead <= 6


def owner_tick(eng: "MatchEngine") -> None:
    i = eng.owner
    if duels.contest(eng, i):
        return
    team = int(eng.team_of[i])
    opp = eng.team_indices(1 - team)
    pressed = len(opp) and float(np.min(norms(eng.pos[opp] - eng.pos[i], axis=1))) < 1.8
    if eng.t >= eng.decide_at or (pressed and eng.t >= eng.decide_at - 0.25):
        decide(eng, i)


# --- decisions -------------------------------------------------------------------------


def decide(eng: "MatchEngine", i: int, mode: str | None = None) -> None:
    """Choose and start the owner's next action. ``mode`` restricts options at restarts."""
    team = int(eng.team_of[i])
    role = eng.role[i]
    pts = eng.att_points(team, eng.pos)
    vel = eng.vel * eng.attack_dir[team]
    bx, by = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    ball = np.array([bx, by])
    mates = [int(j) for j in eng.team_indices(team) if j != i]
    opps = eng.team_indices(1 - team)
    opp_pts = pts[opps]
    nearest = float(np.min(norms(opp_pts - ball, axis=1))) if len(opps) else 99.0
    pressure = clamp((3.2 - nearest) / 3.2, 0, 1)
    line = offside_line(opp_pts, bx)
    options: list[Option] = []

    # Shooting: an option whenever the chance is one real players take (shooting.yaml).
    if mode in (None, "free_kick") and bx > 66:
        distance = math.hypot(LENGTH - bx, MID_Y - by)
        # He sees the chance as the shot will play it: the place, the man closing him down,
        # and the bodies between him and the goal (start_shot).
        xg = shot_chance(eng, i, team, bx, by).xg
        preference = (1.0 + 0.6 * role.on_ball.shoot_bias
                      + eng.effect(team, "mentality").shoot_preference)
        if 18 < distance < 30:  # from range, his long shots decide how keen he is
            preference *= 0.45 + eng.a(i, "long_shots") / 140
        shooting = eng.defs.shooting
        if xg >= shooting.min_xg or mode == "free_kick":
            # A shot that doesn't go in gives the ball up (a save, a miss, a block), as a pass
            # that fails does. What it's worth against keeping the ball is shooting.yaml's value.
            utility = xg * preference * shooting.value - (1 - xg) * float(loss_cost(bx, by))
            options.append((utility, "shot", None))

    # Passing: every teammate, plus balls into the path of forward runners.
    if mode != "shoot":
        options += _pass_options(eng, i, team, mates, pts, vel, ball, opps, opp_pts, pressure,
                                 line, mode)

    # Carrying the ball.
    if mode is None:
        options += _carry_options(eng, i, team, ball, pressure)

    if not options:
        return
    decisions = eng.a(i, "decisions")
    temperature = (0.004 + 0.010 * (1 - decisions / 100) + 0.004 * (1 - float(eng.stamina[i]))
                   + max(0.0, eng.effect(team, "tempo").care))
    temperature *= eng.venue_bias(team, eng.defs.home_advantage.crowd.decisions * eng.crowd
                                  * pressure)
    utilities = np.array([u for u, _, _ in options])
    weights = np.exp((utilities - utilities.max()) / temperature)
    choice = options[int(eng.rng.choice(len(options), p=weights / weights.sum()))]
    if eng.debug:
        eng.decision_debug = _decision_debug(eng, i, team, options, utilities, choice)
    _, kind, payload = choice
    if kind == "shot":
        start_shot(eng, i)
    elif isinstance(payload, PassOption):
        start_pass(eng, i, payload.receiver, payload.target, payload.lofted,
                   "throw" if mode == "throw" else kind, pressure, payload.estimate)
    elif isinstance(payload, CarryOption):
        if payload.target != (float(bx), float(by)):  # shielding isn't a carry
            eng.emit("carry", team, i, urgent=payload.urgent, xa=round(float(bx), 1),
                     to_xa=round(payload.target[0], 1), to_ya=round(payload.target[1], 1))
        carry = np.array(eng.to_pitch(team, *payload.target), dtype=np.float64)
        eng.carry_target = carry
        eng.carry_urgent = payload.urgent
        eng.target[i] = carry
        eng.urgent[i] = payload.urgent
        eng.decide_at = eng.t + (0.9 if payload.urgent else 1.1)


def _decision_debug(eng: "MatchEngine", i: int, team: int, options: list[Option],
                    utilities: np.ndarray, choice: Option) -> dict[str, Any]:
    """The ball carrier's five best options and his pick, for the debug overlay."""
    top = []
    for k in np.argsort(-utilities)[:5]:
        utility, kind, payload = options[int(k)]
        target = estimate = None
        if isinstance(payload, (PassOption, CarryOption)):
            target = [round(v, 1) for v in eng.to_pitch(team, *payload.target)]
        if isinstance(payload, PassOption):
            estimate = round(payload.estimate, 2)
        top.append({"kind": kind, "utility": round(float(utility), 4), "target": target,
                    "estimate": estimate, "chosen": options[int(k)] is choice})
    return {"t": round(eng.t, 1), "player": i, "options": top}


def _pass_options(eng: "MatchEngine", i: int, team: int, mates: list[int], pts: np.ndarray,
                  vel: np.ndarray, ball: np.ndarray, opps: np.ndarray, opp_pts: np.ndarray,
                  pressure: float, line: float, mode: str | None) -> list[Option]:
    bx, by = ball
    directness = eng.effect(team, "passing").directness
    receivers: list[int] = []
    points: list[tuple[float, float]] = []
    kinds: list[str] = []
    for j in mates:
        jx, jy = pts[j]
        distance = math.hypot(jx - bx, jy - by)
        max_range = 25.0 if mode == "throw" else 40.0 if mode == "long_throw" else 60.0
        if distance < 3.0 or distance > max_range:
            continue
        if mode == "kickoff" and jx > bx:
            continue
        if eng.group[j] is PositionGroup.GK and distance > 30:
            continue  # no long back-passes to the keeper
        if distance > 32 and jx < bx - 5:
            continue  # nobody chips a long ball back towards his own goal
        lead = min(1.0, distance / 18) * 0.6
        receivers.append(j)
        points.append((jx + vel[j, 0] * lead, jy + vel[j, 1] * lead))
        kinds.append("pass")
        group = eng.group[j]
        if mode is None and (eng.running[j] or group in (PositionGroup.ST, PositionGroup.W)) \
                and jx > bx + 4 and jx > 45:
            receivers.append(j)
            points.append((min(jx + 7.0, LENGTH - 3), jy + vel[j, 1] * 0.8))
            kinds.append("through")
        if mode in (None, "corner", "long_throw") and bx > (70 if mode else 78) and \
                abs(by - MID_Y) > 12 and \
                jx > LENGTH - 17 and abs(jy - MID_Y) < 14:
            receivers.append(j)
            points.append((jx, jy))
            kinds.append("cross")
    if mode in ("corner", "long_throw"):
        keep = [k for k, kind in enumerate(kinds) if kind == "cross"]
        if not keep:
            keep = [k for k, j in enumerate(receivers) if pts[j][0] > LENGTH - 20]
        receivers = [receivers[k] for k in keep]
        points = [points[k] for k in keep]
        kinds = ["cross"] * len(keep)
    if not receivers:
        return []

    target = np.array(points)
    delta = target - ball
    length = np.maximum(norms(delta, axis=1), 1e-6)
    to_keeper = np.array([eng.group[j] is PositionGroup.GK for j in receivers])
    lofted = (np.array([k == "cross" for k in kinds]) | (length > 32)) & ~to_keeper
    if eng.defs.passing.estimate.honest:  # Step 2.3c, work in progress: off until accepted
        success = _estimate_success(eng, i, team, receivers, kinds, target, length, lofted,
                                    ball, opps, opp_pts, pts, pressure, mode)
    else:
        success = _heuristic_success(eng, i, receivers, kinds, target, length, lofted, ball,
                                     opp_pts, pts, pressure)

    value = threat(target[:, 0], target[:, 1])
    value = np.where(np.array(kinds) == "cross", value * 1.1, value)
    # A pass that fails is lost where it fails, not at the passer's feet: a ball in the air
    # where it comes down (or out of play beyond it), a ground pass on its way or at the man.
    # So a long ball out of trouble risks the ball far from our goal. How far the cost moves
    # there is ``loss_where_lost`` (1: all the way), while defences can't yet deal with long
    # balls as real ones do (Phase D).
    lost_at = np.where(lofted[:, None], target, (target + ball) / 2)
    w = eng.defs.passing.loss_where_lost
    lost_at = w * lost_at + (1 - w) * ball[None, :]
    loss = loss_cost(lost_at[:, 0], lost_at[:, 1])
    here = float(loss_cost(bx, by))
    utility = success * (value + RETAIN) - (1 - success) * loss
    forward = target[:, 0] - bx
    utility += 0.004 * directness * forward / 10
    if directness < 0:
        utility -= 0.012 * (length > 25)
    utility += 0.01 * eng.role[i].on_ball.pass_risk * (value - float(threat(bx, by)))
    countering = mode is None and _countering(eng, team, bx)
    if countering:  # the defence isn't set: get it forward while it's on
        utility += eng.defs.tactics.transition.counter_forward * np.maximum(forward, 0.0) / 10
    # Offside (Law 11) is judged on where the receiver is when the ball is played. The passer
    # notices anyone offside by more than his blind spot, which good decision-makers keep
    # small: only marginal ones slip past him (and the assistant referee flags them). None from
    # a throw-in, a goal kick or a corner.
    restart_free = mode in ("throw", "long_throw", "corner", "goal_kick")
    blind = eng.defs.passing.offside_blind_spot * (1 - eng.a(i, "decisions") / 100)
    decisions = eng.a(i, "decisions")
    in_behind = (target[:, 0] > line + 0.3) & (target[:, 0] > bx) & (target[:, 0] > 52.5)
    options: list[Option] = []
    for k, j in enumerate(receivers):
        receiver_x = pts[j][0]
        if (not restart_free and receiver_x > line + 0.3 + blind and receiver_x > bx
                and receiver_x > 52.5):
            continue  # he sees the offside and doesn't play it
        # A stopgap until defenders track runners (Phase D): in settled play a ball in behind
        # the line is played only now and then. Without it, through balls are close to free
        # goals. On a counter the defence isn't set, and that ball is the counter (Phase E).
        if (kinds[k] == "through" and in_behind[k] and not countering
                and eng.rng.random() < 0.3 + 0.65 * decisions / 100):
            continue
        options.append((float(utility[k]), kinds[k],
                        PassOption(j, (float(target[k, 0]), float(target[k, 1])),
                                   bool(lofted[k]), float(success[k]))))
    # A clearance is the last resort: heavy pressure close to our own goal.
    if mode is None and bx < 25 and pressure > 0.6:
        clear_to = (min(bx + 45, 80.0), clamp(by + eng.rng.normal(0, 12), 4, 64))
        clear_utility = 0.005 + 0.12 * pressure**2 * here
        options.append((clear_utility, "clearance", PassOption(-1, clear_to, True, 0.3)))
    return options


def _carry_options(eng: "MatchEngine", i: int, team: int, ball: np.ndarray,
                   pressure: float) -> list[Option]:
    bx, by = ball
    role = eng.role[i]
    options: list[Option] = []
    toward_goal = by + (MID_Y - by) * (0.35 if bx > 70 else 0.1)
    # Keepers never challenge a carrier (duels.contest), so only outfield players are in his way.
    opps = eng.outfield_indices(1 - team)
    opp_pts = eng.att_points(team, eng.pos[opps])
    dribble = duels.dribble_score(eng, i)
    for dy in (-6.0, 0.0, 6.0):
        aim = np.array([min(bx + 8.0, LENGTH - 2), clamp(toward_goal + dy, 3, 65)])
        step = aim - ball
        step /= max(norm(step), 1e-6)
        probe = ball + step * 4.0
        gaps = norms(opp_pts - probe, axis=1) if len(opp_pts) else np.full(1, 20.0)
        blocker = float(np.min(gaps))
        free = blocker > 7.0
        if free:
            p_keep = 0.97  # open grass is almost free
        else:
            # Running at a defender: his chance of getting past, as the duel would settle it
            # (his dribbling against the defender's tackling), and better the further away
            # the defender is.
            k = int(opps[int(np.argmin(gaps))])
            tackle = duels.tackle_score(eng, k, near_own_goal=probe[0] > LENGTH - 35)
            p_keep = float(_sigmoid((dribble - tackle) / 12 - eng.defs.duels.take_on_edge
                                    + (blocker - 4.0) * 0.7))
        value = float(threat(aim[0], aim[1]))
        utility = p_keep * (value + RETAIN * 0.8) - (1 - p_keep) * float(loss_cost(bx, by))
        utility += 0.012 * role.on_ball.dribble_bias + (0.004 if free else 0.0)
        options.append((utility, "carry",
                        CarryOption((float(aim[0]), float(aim[1])), not free or bx > 60)))
    # Shielding: keep the ball and wait for support (not an option in the final third,
    # where standing still just lets the defence organise).
    if bx < 70:
        keep = 1 - 0.7 * pressure
        utility = (keep * (0.8 * float(threat(bx, by)) + RETAIN)
                   - (1 - keep) * float(loss_cost(bx, by)))
        options.append((utility, "carry", CarryOption((float(bx), float(by)), False)))
    return options


# --- passes ----------------------------------------------------------------------------


def pass_error(eng: "MatchEngine", team: int, skill: Any, pressure: float, fatigue: float,
               distance: Any, lofted: Any, composure: float, crowd: bool = True
               ) -> tuple[Any, Any]:
    """How far a pass can go astray: the spread of its direction (radians) and of its length
    (a fraction of it), from the passer's skill, pressure (and his composure under it),
    fatigue, the distance, the ball's flight, the tempo and the crowd (passing.yaml
    ``execution``). A ball in the air goes astray more with distance than one on the ground.
    One model for the pass itself and for the passer's estimate of it (which leaves out the
    crowd: that's stress he doesn't allow for). Works on single passes and on arrays alike."""
    ex = eng.defs.passing.execution
    calm = (1 - ex.composure) + ex.composure * 2 * (1 - composure / 100)
    beyond = np.maximum(0.0, distance - 15)
    spread = (ex.base + ex.skill * (1 - skill / 100) + ex.pressure * pressure * calm
              + ex.fatigue * fatigue + (ex.per_metre + ex.lofted_per_metre * lofted) * beyond
              + ex.lofted * lofted)
    spread = spread * (1 + eng.effect(team, "tempo").hurry)  # hurried passes go astray more
    if crowd:
        home = eng.defs.home_advantage
        spread = spread * eng.venue_bias(team, home.crowd.execution * eng.crowd * pressure)
        if home.familiarity.execution:
            spread = spread * eng.venue_bias(team, home.familiarity.execution)
    length_spread = (ex.length_skill * (1.2 - skill / 100)
                     + (ex.length_per_metre + ex.lofted_length_per_metre * lofted) * distance)
    return spread, length_spread


def _take_chance(eng: "MatchEngine", interceptions: Any, anticipation: Any, closeness: Any,
                 speed: Any, lofted: Any) -> Any:
    """An opponent's chance of taking a pass within his reach: his interceptions and
    anticipation, how close he is to its path, its pace, and whether it's in the air. One model
    for the ball (resolve_loose_or_pass) and the passer's estimate."""
    p = (0.18 + 0.4 * interceptions / 100 + 0.1 * anticipation / 100) * closeness
    p = p * eng.defs.passing.intercept_scale
    p = p * clip(1.2 - speed / 25, 0.4, 1.0)
    return np.where(lofted, p * 0.7, p)


def _claim_chance(eng: "MatchEngine", keeper: int) -> float:
    """A keeper's chance of claiming a cross he gets to (_aerial and the passer's estimate)."""
    return 0.3 + 0.45 * eng.a(keeper, "gk_command_of_area") / 100


def _run_distance(eng: "MatchEngine", players: np.ndarray, seconds: Any) -> Any:
    """How far each of ``players`` gets in ``seconds`` from standing, as _move_players runs
    an urgent player: top speed max_speed * (0.7 + 0.3 * stamina), reached at his own
    acceleration."""
    top = eng.max_speed[players] * (0.7 + 0.3 * eng.stamina[players])
    accel = eng.accel[players]
    seconds = np.maximum(seconds, 0.0)
    ramp = top / accel
    return np.where(seconds < ramp, 0.5 * accel * seconds**2, top * seconds - top**2 / (2 * accel))


def _ground_arrival(eng: "MatchEngine", recv: np.ndarray, length: np.ndarray,
                    spread: np.ndarray, length_spread: np.ndarray, arrive: np.ndarray,
                    read: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For ground passes: the chance the ball comes within the receiver's reach, and the pace
    factor on his first touch when it does, averaged over the pass's angle and length errors
    (start_pass's, at Gauss-Hermite nodes). A ball struck off line passes him at a distance
    he must cover after reading it (``estimate.adjust`` of his running, fitted); one
    struck too softly stops short and he must come to it before it's lost; one struck too hard
    gets there sooner and faster."""
    friction = eng.roll_friction
    # Axes: option, angle node, length node, and where along its path he meets it.
    angle = spread[:, None, None, None] * _NODES[None, :, None, None]
    factor = clip(1 + length_spread[:, None, None, None] * _NODES[None, None, :, None],
                     0.5, 1.6)
    distance = length[:, None, None, None]
    v0 = np.sqrt(arrive[:, None, None, None] ** 2 + 2 * friction * factor * distance)
    stops = v0**2 / (2 * friction)  # how far it rolls
    along = distance * np.cos(angle)  # level with where he was meant to take it...
    perp = distance * np.abs(np.sin(angle))  # ...and this far to its side
    # He may take it where it passes nearest, or further on as it rolls (a runner chasing a
    # ball going his way): a few points along its path, up to where it stops.
    meet = np.minimum(along + _FURTHER[None, None, None, :], stops)
    v_meet = np.sqrt(np.maximum(v0**2 - 2 * friction * meet, 0.0))
    t_meet = (v0 - v_meet) / friction
    need = np.hypot(perp, meet - along)
    run = eng.defs.passing.estimate.adjust * _run_distance(
        eng, recv[:, None, None, None], t_meet - read[:, None, None, None])
    can = run + CONTROL_RADIUS >= need
    first = np.argmax(can, axis=3)  # the earliest point he can make
    reached = can.any(axis=3).astype(float)
    v_first = np.take_along_axis(v_meet, first[..., None], axis=3)[..., 0]
    weight = _WEIGHTS[None, :, None] * _WEIGHTS[None, None, :]
    p_arrive = (reached * weight).sum(axis=(1, 2))
    pace = np.where(reached > 0, 1 - np.maximum(0.0, v_first - 15) / 30, 0.0)
    mean_pace = (pace * weight).sum(axis=(1, 2)) / np.maximum(p_arrive, 1e-9)
    return p_arrive, np.where(p_arrive > 0, mean_pace, 1.0)


def _low_flight(length: np.ndarray, flight: np.ndarray) -> np.ndarray:
    """How far from the passer a lofted ball is still low enough to touch (start_pass's
    flight: it rises at g * flight / 2)."""
    vz = 9.81 * flight / 2
    disc = vz**2 - 2 * 9.81 * TOUCH_HEIGHT
    t_low = np.where(disc > 0, (vz - np.sqrt(np.maximum(disc, 0.0))) / 9.81, flight)
    result: np.ndarray = t_low * length / flight
    return result


def _landing_chance(eng: "MatchEngine", j: int, point: np.ndarray, flight: float, cross: bool,
                    opps: np.ndarray, opp_pts: np.ndarray, secure: float,
                    regather: float) -> float:
    """Where a lofted ball comes down, as _aerial (crosses) and _long_ball_contest (long balls)
    play it: the keeper may claim a cross; an opponent who can get there in time contests the
    header; otherwise the receiver takes it like any pass."""
    passing = eng.defs.passing
    dist = norms(opp_pts - point, axis=1)
    there = dist - _run_distance(eng, opps, flight)  # how close each can get by the landing
    claim = 0.0
    if cross and point[0] > LENGTH - 7:
        for k, o in enumerate(opps):
            if eng.group[int(o)] is PositionGroup.GK and there[k] < 5.0:
                claim = _claim_chance(eng, int(o))
    radius = 3.0 if cross else passing.aerial_contest_radius
    outfield = [k for k, o in enumerate(opps) if eng.group[int(o)] is not PositionGroup.GK]
    # Defenders already there contest it, and so does the one quickest to get there: the
    # defending side sends one man to a dropping ball, not everyone.
    rivals = [int(opps[k]) for k in outfield if dist[k] < radius]
    if outfield:
        chaser = min(outfield, key=lambda k: float(there[k]))
        if there[chaser] < radius and int(opps[chaser]) not in rivals:
            rivals.append(int(opps[chaser]))
    if not rivals:
        return (1 - claim) * secure
    best = max(_aerial_strength(eng, r) for r in rivals)
    win = float(_sigmoid((_aerial_strength(eng, j) - best) / 8))
    clean = 1 - eng.defs.duels.aerial_foul_chance
    if cross:
        return (1 - claim) * clean * win
    keep = passing.header_to_feet + (1 - passing.header_to_feet) * regather
    return clean * win * keep


def _cross_landing(eng: "MatchEngine", i: int, j: int, team: int, ball: np.ndarray,
                   target: np.ndarray, spread: float, length_spread: float, read: float,
                   opps: np.ndarray, opp_pts: np.ndarray, pts: np.ndarray) -> tuple[float, float]:
    """A cross, as _aerial plays it, averaged over its angle and length errors (start_pass's,
    at the Gauss-Hermite nodes). Where it drops it may be out of play or claimed by the keeper;
    otherwise any attacker who gets within 3 m of it can win the header, not only the man it
    was aimed at, outright if no defender is there and against the best one if one is. Returns
    the chance it drops where an attacker can contest it, and the chance his side then wins it.
    A ball that drops with nobody there runs loose, counted as lost."""
    delta = target - ball
    distance = max(float(norm(delta)), 0.5)
    heading = math.atan2(float(delta[1]), float(delta[0]))
    angles = heading + spread * _NODES[:, None]
    reach = distance * clip(1 + length_spread * _NODES[None, :], 0.5, 1.6)
    land = np.stack([ball[0] + np.cos(angles) * reach, ball[1] + np.sin(angles) * reach], axis=-1)
    flight = np.broadcast_to(clip(0.9 + reach / 25, 1.1, 2.8), land.shape[:2])
    in_play = ((land[..., 0] >= 0) & (land[..., 0] <= LENGTH)
               & (land[..., 1] >= 0) & (land[..., 1] <= WIDTH))
    est = eng.defs.passing.estimate
    mates = np.array([m for m in eng.team_indices(team) if m != i
                      and eng.group[int(m)] is not PositionGroup.GK], dtype=int)
    # The man it's aimed at runs for where it was meant to drop, then adjusts once he has read
    # it; the others are making their own runs into the box, and only drift towards it.
    gap = norms(pts[mates] - target, axis=1)
    covered = _run_distance(eng, mates, flight[..., None])
    slack = np.where(mates == j, est.adjust * np.maximum(
        0.0, covered - np.maximum(gap, _run_distance(eng, mates, np.full(1, read)))),
        est.closing * covered)
    aimed = np.where((mates == j)[:, None], target[None, :], pts[mates])
    short = np.where(mates == j, np.maximum(0.0, gap - covered), 0.0)  # not even there in time
    att_dist = norms(land[..., None, :] - aimed[None, None, :, :], axis=3) + short
    att_there = att_dist - slack < 3.0
    outfield = np.array([k for k, o in enumerate(opps)
                         if eng.group[int(o)] is not PositionGroup.GK], dtype=int)
    keeper = [k for k, o in enumerate(opps) if eng.group[int(o)] is PositionGroup.GK]
    strength = {int(m): _aerial_strength(eng, int(m)) for m in mates}
    clean = 1 - eng.defs.duels.aerial_foul_chance
    arrive = win_given = 0.0
    weights = _WEIGHTS[:, None] * _WEIGHTS[None, :]
    for a in range(len(_NODES)):
        for b in range(len(_NODES)):
            if not in_play[a, b] or not att_there[a, b].any():
                continue
            point, time = land[a, b], float(flight[a, b])
            dist = norms(opp_pts - point, axis=1)
            there = dist - _run_distance(eng, opps, time)
            claim = 0.0
            if point[0] > LENGTH - 7:
                for k in keeper:
                    if there[k] < 5.0:
                        claim = _claim_chance(eng, int(opps[k]))
            rivals = [int(opps[k]) for k in outfield if dist[k] < 3.0]
            if len(outfield):
                chaser = int(outfield[int(np.argmin(there[outfield]))])
                if there[chaser] < 3.0 and int(opps[chaser]) not in rivals:
                    rivals.append(int(opps[chaser]))
            best = max(strength[int(m)] for m in mates[att_there[a, b]])
            if rivals:
                rival = max(_aerial_strength(eng, r) for r in rivals)
                won = clean * float(_sigmoid((best - rival) / 8))
            else:
                won = 1.0
            arrive += weights[a, b]
            win_given += weights[a, b] * (1 - claim) * won
    return arrive, (win_given / arrive if arrive > 0 else 0.0)


def _long_landing(eng: "MatchEngine", j: int, ball: np.ndarray, target: np.ndarray,
                  pos_j: np.ndarray, spread: float, length_spread: float, read: float,
                  secure: float, regather: float, opps: np.ndarray, opp_pts: np.ndarray
                  ) -> tuple[float, float]:
    """A long ball in the air, as the physics plays it, averaged over its angle and length
    errors (start_pass's, at the Gauss-Hermite nodes). Where it drops it may be out of play.
    The receiver runs for where it was meant to go until he reads it, then for where it's
    really dropping; the nearest opponents go for it from the kick. If both get there, a header
    decides it (_long_ball_contest); if he gets there alone he takes it as any pass; otherwise
    it's a race for the loose ball, which the side closer to it usually wins. Returns the chance
    it drops in play, and the chance his side then has it."""
    passing, est = eng.defs.passing, eng.defs.passing.estimate
    delta = target - ball
    distance = max(float(norm(delta)), 0.5)
    heading = math.atan2(float(delta[1]), float(delta[0]))
    angles = heading + spread * _NODES[:, None]
    reach = distance * clip(1 + length_spread * _NODES[None, :], 0.5, 1.6)
    land = np.stack([ball[0] + np.cos(angles) * reach, ball[1] + np.sin(angles) * reach], axis=-1)
    flight = np.broadcast_to(clip(0.9 + reach / 25, 1.1, 2.8), land.shape[:2])
    in_play = ((land[..., 0] >= 0) & (land[..., 0] <= LENGTH)
               & (land[..., 1] >= 0) & (land[..., 1] <= WIDTH))
    recv = np.array([j])
    gap = float(norm(target - pos_j))
    early = float(_run_distance(eng, recv, np.full(1, read))[0])
    toward = (target - pos_j) / max(gap, 1e-6)
    at_read = pos_j + toward * min(early, gap)  # where he is once he has read it
    radius = passing.aerial_contest_radius
    outfield = np.array([k for k, o in enumerate(opps)
                         if eng.group[int(o)] is not PositionGroup.GK], dtype=int)
    clean = 1 - eng.defs.duels.aerial_foul_chance
    keep = passing.header_to_feet + (1 - passing.header_to_feet) * regather
    mine = _aerial_strength(eng, j)
    weights = _WEIGHTS[:, None] * _WEIGHTS[None, :]
    landed = ours = 0.0
    for a in range(len(_NODES)):
        for b in range(len(_NODES)):
            if not in_play[a, b]:
                continue
            point, time = land[a, b], float(flight[a, b])
            run = float(_run_distance(eng, recv, np.full(1, time))[0])
            margin = max(0.0, run - early) - float(norm(point - at_read))
            if len(outfield):
                dist = norms(opp_pts[outfield] - point, axis=1)
                theirs = _run_distance(eng, opps[outfield], time - est.opponent_reaction) - dist
                best = float(theirs.max())
            else:
                theirs, best = np.zeros(0), -99.0
            if margin >= -radius and best >= -radius:
                rival = max(_aerial_strength(eng, int(opps[outfield[k]]))
                            for k in np.flatnonzero(theirs >= -radius))
                p = clean * float(_sigmoid((mine - rival) / 8)) * keep
            elif margin >= -CONTROL_RADIUS:
                p = secure
            else:
                p = float(_sigmoid((margin - best) / est.reach_scale)) * secure
            landed += weights[a, b]
            ours += weights[a, b] * p
    return landed, (ours / landed if landed > 0 else 0.0)


def _heuristic_success(eng: "MatchEngine", i: int, receivers: list[int], kinds: list[str],
                       target: np.ndarray, length: np.ndarray, lofted: np.ndarray,
                       ball: np.ndarray, opp_pts: np.ndarray, pts: np.ndarray,
                       pressure: float) -> np.ndarray:
    """The pre-2.3c estimate, kept while the honest one is finished (see progress.md, 2.3c).
    Measured in 2.3a: it underrates short and medium passes and overrates crosses."""
    delta = target - ball
    unit = delta / length[:, None]
    ground_speed = clip(10 + 0.35 * length, 12, 26)
    flight = clip(0.9 + length / 25, 1.1, 2.8)
    speed = np.where(lofted, length / flight, ground_speed)
    rel = opp_pts[None, :, :] - ball[None, None, :]
    along = np.einsum("pkd,pd->pk", rel, unit)
    perp = norms(rel - along[..., None] * unit[:, None, :], axis=2)
    t_ball = np.maximum(along, 0) / speed[:, None]
    t_opp = np.maximum(perp - 1.0, 0) / 6.5 + 0.35
    valid = (along > 1.0) & (along < length[:, None] + 1.5)
    risk = np.where(valid, _sigmoid((t_ball - t_opp) * 4.0), 0.0)
    landing = along > length[:, None] - 4.0
    risk = np.where(lofted[:, None] & ~landing, risk * 0.25, risk)
    p_lane = np.prod(1 - 0.82 * eng.defs.passing.intercept_scale * risk, axis=1)
    marker = norms(target[:, None, :] - opp_pts[None, :, :], axis=2).min(axis=1) \
        if len(opp_pts) else np.full(len(target), 20.0)
    touch = np.array([eng.a(j, "first_touch") for j in receivers])
    p_receive = (0.55 + 0.45 * _sigmoid((marker - 1.8) * 1.3)) * (0.82 + 0.18 * touch / 100)
    skill = np.array([
        eng.a(i, "crossing") if kind == "cross" else
        eng.a(i, "long_passing") if dist > 25 else eng.a(i, "short_passing")
        for kind, dist in zip(kinds, length, strict=True)])
    p_exec = 1 - (0.015 + (length / 48) ** 2 * 0.45 * (1.25 - skill / 100)) * (1 + 0.8 * pressure)
    recv_pts = np.array([pts[j] for j in receivers])
    recv_speed = np.array([eng.max_speed[j] for j in receivers]) * 0.9
    arrival = np.where(lofted, flight, length / ground_speed)
    recv_gap = norms(recv_pts - target, axis=1)
    p_reach = np.exp(-np.maximum(0.0, recv_gap - recv_speed * arrival) / 2.5)
    contest = _sigmoid((marker - recv_gap + 1.0) * 0.8)
    success: np.ndarray = clip(
        p_lane * p_receive * p_exec * p_reach * (0.5 + 0.5 * contest), 0.02, 0.98)
    return success


@dataclass
class EstimateParts:
    """The passer's estimate of each pass option, part by part (_estimate_parts)."""

    path: np.ndarray  # no opponent picks it up on the way
    reach: np.ndarray  # the receiver gets to where it's going
    arrive: np.ndarray  # it comes within his reach, given the slack his run leaves him
    secure: np.ndarray  # he keeps it: his first touch, or the contest where a lofted ball lands

    def success(self) -> np.ndarray:
        result: np.ndarray = clip(self.path * self.reach * self.arrive * self.secure,
                                     0.02, 0.98)
        return result


def _estimate_success(eng: "MatchEngine", i: int, team: int, receivers: list[int],
                      kinds: list[str], target: np.ndarray, length: np.ndarray,
                      lofted: np.ndarray, ball: np.ndarray, opps: np.ndarray,
                      opp_pts: np.ndarray, pts: np.ndarray, pressure: float,
                      mode: str | None = None) -> np.ndarray:
    return _estimate_parts(eng, i, team, receivers, kinds, target, length, lofted, ball, opps,
                           opp_pts, pts, pressure, mode).success()


def _estimate_parts(eng: "MatchEngine", i: int, team: int, receivers: list[int],
                    kinds: list[str], target: np.ndarray, length: np.ndarray,
                    lofted: np.ndarray, ball: np.ndarray, opps: np.ndarray,
                    opp_pts: np.ndarray, pts: np.ndarray, pressure: float,
                    mode: str | None = None) -> EstimateParts:
    """The passer's estimate of each pass succeeding, from the models the pass is then played
    with: his execution spread (pass_error), the ball's pace (passing.yaml ``pace``), opponents
    picking it up on the way (_take_chance), the receiver getting there and reading it
    (_read_delay), his first touch (``control``), and the contest where a lofted ball lands.
    Honest by construction: how well a player chooses is left to his decisions (the softmax)."""
    passing = eng.defs.passing
    pace, control, est = passing.pace, passing.control, passing.estimate
    recv = np.array(receivers)
    cross = np.array([kind == "cross" for kind in kinds])
    skill = np.array([85.0 if mode == "throw" else  # a throw-in is thrown as start_pass plays it
                      eng.a(i, "crossing") if kind == "cross" else
                      eng.a(i, "long_passing") if dist > 25 else eng.a(i, "short_passing")
                      for kind, dist in zip(kinds, length, strict=True)])
    spread, length_spread = pass_error(eng, team, skill, pressure, 1 - float(eng.stamina[i]),
                                       length, lofted, eng.a(i, "composure"), crowd=False)
    # When it gets there: the ball's pace (a lofted ball's flight as start_pass plays it).
    friction = eng.roll_friction
    back = (target[:, 0] < pace.back_zone) & (target[:, 0] < float(ball[0]))
    arrive = np.where(back, pace.arrive_back, pace.arrive + pace.arrive_per_metre * length)
    v0 = np.sqrt(arrive**2 + 2 * friction * length)
    flight = clip(0.9 + length / 25, 1.1, 2.8)
    t_arrive = np.where(lofted, flight, (v0 - arrive) / friction)
    # Can the receiver get there, and still adjust once he has read where it's really going?
    # Until then he runs for where it was meant to go; the ground he covers beyond that is
    # his slack for a pass that's off.
    gap = norms(pts[recv] - target, axis=1)
    covered = _run_distance(eng, recv, t_arrive)
    p_reach = np.exp(-np.maximum(0.0, gap - covered) / est.reach_scale)
    read = np.array([_read_delay(eng, int(j)) for j in receivers])
    # The running he has to spare once he has read it goes into adjusting to a pass that's off
    # (``estimate.adjust`` of it, fitted to how receivers do in the physics).
    slack = CONTROL_RADIUS + est.adjust * np.maximum(
        0.0, covered - np.maximum(gap, _run_distance(eng, recv, read)))
    # A lofted ball lands off by its angle and length errors; he gets there if it's within his
    # slack. A ground ball is followed through its errors as the physics plays it.
    p_arrive = (erf(slack / (SQRT2 * np.maximum(length * spread, 1e-6)))
                * erf(slack / (SQRT2 * np.maximum(length * length_spread, 1e-6))))
    ground_arrive, ground_pace = _ground_arrival(eng, recv, length, spread, length_spread,
                                                 arrive, read)
    p_arrive = np.where(lofted, p_arrive, ground_arrive)
    # Opponents picking it up on the way: anywhere short of the receiver for a ground pass, and
    # only while a lofted ball is still low near the passer (where it lands is contested below).
    p_path = np.ones(len(recv))
    if len(opps):
        unit = (target - ball) / length[:, None]
        rel = opp_pts[None, :, :] - ball[None, None, :]
        along = np.einsum("pkd,pd->pk", rel, unit)
        perp = norms(rel - along[..., None] * unit[:, None, :], axis=2)
        s = clip(along, 0.0, length[:, None])
        v_s = np.sqrt(np.maximum(v0[:, None] ** 2 - 2 * friction * s, arrive[:, None] ** 2))
        t_ball = np.where(lofted[:, None], s * (flight / length)[:, None],
                          (v0[:, None] - v_s) / friction)
        speed = np.where(lofted[:, None], (length / flight)[:, None], v_s)
        closing = est.closing * _run_distance(eng, opps[None, :], t_ball - est.opponent_reaction)
        off_line = np.maximum(0.0, perp - closing)
        low = _low_flight(length, flight)
        # A ground ball can be taken anywhere up to the receiver, including by a man just
        # beyond him who steps across it.
        touchable = (along > 0.0) & np.where(lofted[:, None], along < low[:, None],
                                             along < length[:, None] + CONTROL_RADIUS)
        # A keeper in his own box reaches further and gathers almost everything (as
        # resolve_loose_or_pass plays him).
        near = ball[None, None, :] + unit[:, None, :] * s[..., None]
        in_box = ((near[..., 0] >= LENGTH - BOX_DEPTH)
                  & (np.abs(near[..., 1] - MID_Y) <= BOX_HALF))
        keeper = np.array([eng.group[int(o)] is PositionGroup.GK for o in opps])[None, :] & in_box
        reach = np.where(keeper, KEEPER_REACH, CONTROL_RADIUS)
        closeness = np.sqrt(clip(1 - off_line / reach, 0.0, 1.0))
        take = _take_chance(eng, eng.attr[opps, ATTR_INDEX["interceptions"]][None, :],
                            eng.attr[opps, ATTR_INDEX["anticipation"]][None, :], closeness,
                            speed, lofted[:, None])
        take = np.maximum(TAKE_FLOOR * passing.intercept_scale, take)
        gather = 0.93 + 0.06 * eng.attr[opps, ATTR_INDEX["gk_handling"]][None, :] / 100
        take = np.where(keeper, gather, take)
        take = np.where(touchable & (off_line < reach), take, 0.0)
        p_path = np.prod(1 - take, axis=1)
    # Securing it: his first touch under pressure, and a heavy touch won back or not. The
    # pressure is the nearest opponent's when the ball gets there, after he has closed in.
    outfield = np.array([eng.group[int(o)] is not PositionGroup.GK for o in opps], dtype=bool)
    if outfield.any():
        markers, marker_pts = opps[outfield], opp_pts[outfield]
        to_target = norms(target[:, None, :] - marker_pts[None, :, :], axis=2)
        closed = est.closing * _run_distance(eng, markers[None, :],
                                             t_arrive[:, None] - est.opponent_reaction)
        after = np.maximum(0.0, to_target - closed)
        marker = after.min(axis=1)
        quality = _marker_factor(eng, markers[np.argmin(after, axis=1)])
    else:
        marker = np.full(len(recv), 20.0)
        quality = np.ones(len(recv))
    close = clip((control.pressure_radius - marker) / control.pressure_radius, 0.0, 1.0)
    close = close * quality  # a better marker puts him off more (as _touch_pressure)
    touch = eng.attr[recv, ATTR_INDEX["first_touch"]]
    w = control.touch_skill
    pace_factor = np.where(lofted, 1 - np.maximum(0.0, length / flight - 15) / 30, ground_pace)
    first_touch = (control.receiver * ((1 - w) + w * touch / 100) * pace_factor
                   * (1 - control.pressure_penalty * close * (1 - touch / 100)))
    free, pressed = est.regather
    regather = clip(free - (free - pressed) * close, 0.0, 1.0)  # a top marker: below pressed
    secure = first_touch + (1 - first_touch) * regather
    # A long ball is whoever's who gets to where it drops, as the physics plays it.
    for k in np.flatnonzero(lofted & ~cross):
        p_reach[k] = 1.0
        p_arrive[k], secure[k] = _long_landing(
            eng, int(recv[k]), ball, target[k], pts[int(recv[k])], float(spread[k]),
            float(length_spread[k]), float(read[k]), float(secure[k]), float(regather[k]),
            opps, opp_pts)
    # A cross is anyone's in the box who gets to it, as _aerial plays it.
    for k in np.flatnonzero(cross):
        p_reach[k] = 1.0
        p_arrive[k], secure[k] = _cross_landing(
            eng, i, int(recv[k]), team, ball, target[k], float(spread[k]),
            float(length_spread[k]), float(read[k]), opps, opp_pts, pts)
    return EstimateParts(p_path, p_reach, p_arrive, secure)


def start_pass(eng: "MatchEngine", i: int, j: int, target: tuple[float, float], lofted: bool,
               kind: str, pressure: float = 0.0, estimate: float = 1.0) -> None:
    team = int(eng.team_of[i])
    bx, by = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    tx, ty = target
    distance = max(math.hypot(tx - bx, ty - by), 0.5)
    skill = (eng.a(i, "crossing") if kind == "cross" else eng.a(i, "long_passing")
             if distance > 25 else eng.a(i, "short_passing"))
    if kind == "throw":
        skill = 85.0
    fatigue = 1 - float(eng.stamina[i])
    spread, length_spread = pass_error(eng, team, skill, pressure, fatigue, distance, lofted,
                                       eng.a(i, "composure"))
    angle_error = eng.rng.normal(0, spread)
    length_error = clamp(eng.rng.normal(1.0, length_spread), 0.5, 1.6)
    angle = math.atan2(ty - by, tx - bx) + angle_error
    reach = distance * length_error
    ax, ay = bx + math.cos(angle) * reach, by + math.sin(angle) * reach
    aim = np.array(eng.to_pitch(team, ax, ay))
    direction = aim - eng.ball
    direction /= max(float(norm(direction)), 1e-6)
    if lofted:
        flight = clamp(0.9 + reach / 25, 1.1, 2.8)
        eng.ball_v = direction * reach / flight
        eng.ball_vz = 9.81 * flight / 2
        eng.ball_z = 0.1
    else:
        # Towards our own goal the ball is played softly, to arrive gently at the man; further
        # out, longer passes are struck to arrive with more pace (passing.yaml ``pace``).
        pace = eng.defs.passing.pace
        arrive = (pace.arrive_back if (tx < pace.back_zone and tx < bx)
                  else pace.arrive + pace.arrive_per_metre * distance)
        eng.ball_v = direction * math.sqrt(arrive**2 + 2 * eng.roll_friction * reach)
        eng.ball_vz = 0.0
        eng.ball_z = 0.0
    eng.owner = -1
    eng.state = "pass"
    eng.last_touch = i
    eng.carry_target = None
    intended = eng.to_pitch(team, tx, ty)
    read_at = eng.t + (_read_delay(eng, j) if j >= 0 else 0.0)
    eng.pass_info = PassInfo(i, j, (float(aim[0]), float(aim[1])), lofted, kind, tried={i},
                             estimate=estimate, restart=eng.taking_restart,
                             intended=(float(intended[0]), float(intended[1])), read_at=read_at)
    eng.emit("pass", team, i, kind=kind, lofted=lofted, estimate=round(estimate, 3),
             length=round(distance, 1), xa=round(bx, 1), receiver=j, restart=eng.taking_restart)
    if kind != "clearance":
        eng.stats[team].passes += 1
        eng.lines[eng.players[i].player_id].passes += 1
        if eng.possessions and eng.possessions[-1].team == team:
            eng.possessions[-1].passes += 1
    passer = eng.players[i].player.short_name
    if kind == "through" and j >= 0:
        eng.commentate(team, f"{passer} slides it through for {eng.players[j].player.short_name}",
                       gap=2.0)
    elif kind == "cross":
        eng.commentate(team, f"{passer} whips a cross into the box", gap=2.0)
    elif kind == "clearance":
        eng.commentate(team, f"{passer} clears the danger", gap=4.0)
    if j >= 0:
        # He sets off for where the pass was meant to go; he reads its real path only after
        # his read delay (behaviours._meet_ball).
        eng.target[j] = intended
        eng.urgent[j] = True
        _check_offside(eng, i, j, team, bx)


def _read_delay(eng: "MatchEngine", j: int) -> float:
    """Seconds before receiver ``j`` has read where a pass is really going: quicker with better
    anticipation (passing.yaml ``control.read_delay``, best to worst)."""
    best, worst = eng.defs.passing.control.read_delay
    return worst - (worst - best) * eng.a(j, "anticipation") / 100


def _check_offside(eng: "MatchEngine", i: int, j: int, team: int, ball_x: float) -> None:
    rx, ry = eng.to_att(team, float(eng.pos[j, 0]), float(eng.pos[j, 1]))
    opp_pts = eng.att_points(team, eng.pos[eng.team_indices(1 - team)])
    info = eng.pass_info
    if info is not None and (info.kind == "throw" or info.restart in NO_OFFSIDE):
        return  # no offside from a throw-in, goal kick or corner (Law 11)
    line = offside_line(opp_pts, ball_x)
    if rx > line + 0.3 and rx > ball_x and rx > 52.5:
        eng.stats[team].offsides += 1
        # Measurement only: which pass, from which restart, to a runner or a man standing there.
        eng.emit("offside", team, j, pass_kind=info.kind if info is not None else None,
                 restart=info.restart if info is not None else None,
                 running=bool(eng.running[j]), margin=round(rx - line, 2))
        eng._announce("offside", team, f"Offside: {eng.players[j].player.name}")
        eng.award_restart("free_kick", 1 - team, (float(eng.pos[j, 0]), float(eng.pos[j, 1])),
                          "offside")


def resolve_loose_or_pass(eng: "MatchEngine") -> None:
    info = eng.pass_info
    if info is not None and info.kind == "cross" and _aerial(eng, info):
        return
    if info is not None and info.lofted and info.kind in ("pass", "through") \
            and _long_ball_contest(eng, info):
        return
    if eng.ball_z > TOUCH_HEIGHT:
        return
    path = _path_distance(eng)
    reach = np.full(len(path), CONTROL_RADIUS)
    for side in (0, 1):
        keeper = eng.keeper(side)
        if keeper is not None and in_own_box(*eng.to_att(side, float(eng.ball[0]),
                                                          float(eng.ball[1]))):
            reach[keeper] = KEEPER_REACH
    # A player whose heavy touch has just got away from him can't touch it again yet.
    near = np.flatnonzero(eng.active & (path < reach) & (eng.touch_ready <= eng.t))
    if len(near):
        order = near[np.argsort(path[near])]
        speed = float(norm(eng.ball_v))
        for c in (int(x) for x in order):
            closeness = float(np.sqrt(max(0.0, 1 - path[c] / reach[c])))
            if info is not None and c in info.tried:
                continue
            floor = TAKE_FLOOR  # everyone in reach has some chance of getting to the ball
            keeper_home = eng.group[c] is PositionGroup.GK and in_own_box(
                *eng.to_att(int(eng.team_of[c]), float(eng.ball[0]), float(eng.ball[1])))
            if info is not None:
                if c != info.receiver:  # the intended receiver keeps trying while in reach
                    info.tried.add(c)
                same = eng.team_of[c] == eng.team_of[info.passer]
                if keeper_home:  # keepers gather balls in their own box almost every time
                    p = 0.93 + 0.06 * eng.a(c, "gk_handling") / 100
                    if eng.rng.random() < p:
                        _take(eng, c, info)
                        return
                    continue
                if same:
                    control = eng.defs.passing.control
                    base = control.receiver if c == info.receiver else control.teammate
                    touch = control.touch_skill
                    p = base * ((1 - touch) + touch * eng.a(c, "first_touch") / 100)
                    familiar = eng.defs.home_advantage.familiarity.control
                    if familiar:  # at home a little surer, away a little less (2 - the bias)
                        p *= 2 - eng.venue_bias(int(eng.team_of[c]), familiar)
                    p *= 1 - max(0.0, speed - 15) / 30
                    p *= 1 - _touch_pressure(eng, c) * (1 - eng.a(c, "first_touch") / 100)
                    info.tried.add(c)  # one touch: a miscontrol leaves the ball loose
                    if eng.rng.random() < max(0.05, p):
                        _take(eng, c, info)
                    else:
                        _heavy_touch(eng, c, info)
                    return
                else:
                    p = float(_take_chance(eng, eng.a(c, "interceptions"),
                                           eng.a(c, "anticipation"), closeness, speed,
                                           info.lofted))
                    floor *= eng.defs.passing.intercept_scale  # the scale covers it too
            else:
                same = False
                p = 0.55 + 0.35 * eng.a(c, "first_touch") / 100
                if keeper_home:
                    p = 0.95
            if eng.rng.random() < max(floor, p):
                _take(eng, c, info)
                return
    if eng.state == "pass" and float(norm(eng.ball_v)) < 1.0 and eng.ball_z <= 0:
        eng.state = "loose"
        eng.stopped_pass = (info, eng.t) if info is not None else None
        eng.pass_info = None


def _touch_pressure(eng: "MatchEngine", c: int) -> float:
    """0-1: how close the nearest opponent is to a player taking the ball, scaled so an
    opponent on top of him costs the full control penalty."""
    control = eng.defs.passing.control
    # Outfield opponents: a keeper near the ball in his own box comes for it himself, with his
    # handling (resolve_loose_or_pass), rather than putting the receiver off.
    opps = eng.outfield_indices(1 - int(eng.team_of[c]))
    if not len(opps):
        return 0.0
    gaps = norms(eng.pos[opps] - eng.pos[c], axis=1)
    k = int(opps[int(np.argmin(gaps))])
    closeness = max(0.0, (control.pressure_radius - float(np.min(gaps)))
                    / control.pressure_radius)
    return control.pressure_penalty * closeness * float(_marker_factor(eng, k))


def _marker_factor(eng: "MatchEngine", k: Any) -> Any:
    """How much more (or less) than an average marker opponent ``k`` (or an array of them)
    puts a player receiving the ball off: his marking (defending.yaml touch_pressure)."""
    rules = eng.defs.defending.touch_pressure
    marking = eng.attr[k, ATTR_INDEX["marking"]]
    return np.maximum(0.0, 1 + rules.per_point * (marking - rules.reference))


def _heavy_touch(eng: "MatchEngine", c: int, info: PassInfo) -> None:
    """The ball bounces off a poor first touch and runs loose."""
    low, high = eng.defs.passing.control.heavy_touch_speed
    angle = float(eng.rng.uniform(0, 2 * math.pi))
    eng.ball_v = np.array([math.cos(angle), math.sin(angle)]) * float(eng.rng.uniform(low, high))
    eng.ball_z = 0.0
    eng.ball_vz = 0.0
    eng.last_touch = c
    eng.touch_ready[c] = eng.t + eng.defs.passing.control.retouch_lockout
    eng.state = "loose"
    eng.stopped_pass = (info, eng.t)  # still a completed pass if a teammate gathers it
    eng.pass_info = None
    eng.emit("heavy_touch", int(eng.team_of[c]), c)


def _path_distance(eng: "MatchEngine") -> np.ndarray:
    """Each player's distance to the ball's path during the last tick, so a fast ball can't
    skip past a player between two ticks."""
    start, end = eng.prev_ball, eng.ball
    seg = end - start
    length_sq = float(seg @ seg)
    if length_sq < 1e-9:
        result: np.ndarray = norms(eng.pos - end, axis=1)
        return result
    t = clip(((eng.pos - start) @ seg) / length_sq, 0, 1)
    closest = start + t[:, None] * seg[None, :]
    result = norms(eng.pos - closest, axis=1)
    return result


def _take(eng: "MatchEngine", c: int, info: PassInfo | None) -> None:
    team = int(eng.team_of[c])
    if info is None and eng.stopped_pass is not None:
        # A pass that ran out of pace, gathered a moment later by its own side, still counts.
        stopped, when = eng.stopped_pass
        eng.stopped_pass = None
        if eng.t - when < 3.0 and int(eng.team_of[stopped.passer]) == team:
            info = stopped
    how = "loose"
    if isinstance(info, PassInfo):
        passer_team = int(eng.team_of[info.passer])
        if passer_team == team and info.kind != "clearance":
            # The passer running onto his own stopped ball keeps it for his side, but that
            # completes no pass (and can't set up his own goal).
            if c != info.passer:
                eng.stats[team].passes_completed += 1
                eng.lines[eng.players[info.passer].player_id].passes_completed += 1
                eng.last_completed_pass = (info.passer, c, eng.t)
                eng.emit("pass_result", team, info.passer, result="complete", kind=info.kind,
                         by=c)
            how = "pass"
        elif passer_team != team:
            won_at, _ = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
            if info.kind != "clearance" and cut_out(eng, info):  # a clearance isn't a pass
                eng.lines[eng.players[c].player_id].interceptions += 1
                eng.emit("pass_result", passer_team, info.passer, result="intercepted",
                         kind=info.kind, by=c, by_xa=round(won_at, 1))
                eng.commentate(team, f"{eng.players[c].player.short_name} reads it and intercepts")
                how = "interception"
            else:  # overhit or off target, so it came to him: Opta's ball recovery
                eng.emit("pass_result", passer_team, info.passer, result="recovered",
                         kind=info.kind, by=c, by_xa=round(won_at, 1))
                how = "recovery"
    if how != "pass" and _clears_first_time(eng, c):
        _clear(eng, c, headed=eng.ball_z > 1.2)
        return
    gain_possession(eng, c, how=how)


def _clears_first_time(eng: "MatchEngine", c: int) -> bool:
    """Does outfield player ``c``, reaching a ball that wasn't passed to him, clear it first
    time? Only in his own danger zone with an attacker closing in: likelier in his box, the
    closer the attacker, and the less composed he is (defending.yaml clearances)."""
    if eng.group[c] is PositionGroup.GK:
        return False
    rules = eng.defs.defending.clearances
    team = int(eng.team_of[c])
    x, y = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    base = rules.box if in_own_box(x, y) else rules.third if x < 35 else 0.0
    if base <= 0:
        return False
    opps = eng.outfield_indices(1 - team)
    if not len(opps):
        return False
    nearest = float(np.min(norms(eng.pos[opps] - eng.ball, axis=1)))
    closeness = max(0.0, (rules.radius - nearest) / rules.radius)
    if closeness <= 0:
        return False
    composure = (1.2 - eng.a(c, "composure") / 100) / (1.2 - rules.composure_reference / 100)
    return bool(eng.rng.random() < min(1.0, base * closeness * composure))


def cut_out(eng: "MatchEngine", info: PassInfo) -> bool:
    """Was the ball still on course for the pass's target area, and not yet past it, when an
    opponent took it? Then he got into its path: an interception."""
    speed = float(norm(eng.ball_v))
    if speed < 1e-6:
        return False
    radius = eng.defs.passing.target_area
    ahead = np.asarray(info.target, dtype=float) - eng.ball
    along = float(ahead @ eng.ball_v) / speed
    across = math.sqrt(max(0.0, float(ahead @ ahead) - along * along))
    return along > -radius and across <= radius


def _aerial(eng: "MatchEngine", info: PassInfo) -> bool:
    """A cross arriving in the box: keeper claim, then a heading duel."""
    landing = np.array(info.target)
    if float(norm(eng.ball - landing)) > 2.5 or eng.ball_z > 2.8:
        return False
    team = int(eng.team_of[info.passer])
    keeper = eng.keeper(1 - team)
    dx, _ = eng.to_att(1 - team, float(eng.ball[0]), float(eng.ball[1]))
    if keeper is not None and dx < 7 and float(norm(eng.pos[keeper] - eng.ball)) < 5:
        claim = _claim_chance(eng, keeper)
        if eng.rng.random() < claim:
            eng.emit("aerial", 1 - team, keeper, won="keeper")
            eng._announce("claim", 1 - team, f"{eng.players[keeper].player.name} claims the cross")
            gain_possession(eng, keeper, delay=2.0, how="claim")
            return True
    near = np.flatnonzero(eng.active & (norms(eng.pos - eng.ball, axis=1) < 3.0))
    outfield = [int(k) for k in near if eng.group[k] is not PositionGroup.GK]
    attackers = [k for k in outfield if eng.team_of[k] == team]
    defenders = [k for k in outfield if eng.team_of[k] != team]
    if not attackers and not defenders:
        # Nobody there: it runs loose, and still counts as completed if a teammate gathers it
        # in time, as a ground pass that stops short does.
        eng.stopped_pass = (info, eng.t)
        eng.pass_info = None
        eng.state = "loose"
        return True

    def aerial(k: int) -> float:
        return _aerial_strength(eng, k)

    best_a = max(attackers, key=aerial) if attackers else None
    best_d = max(defenders, key=aerial) if defenders else None
    if (best_a is not None and best_d is not None
            and eng.rng.random() < eng.defs.duels.aerial_foul_chance):
        eng.pass_info = None
        duels.aerial_foul(eng, best_a, best_d)
        return True
    if best_a is not None and (best_d is None or eng.rng.random() < float(
            _sigmoid((aerial(best_a) - aerial(best_d)) / 8))):
        eng.pass_info = None
        eng.last_completed_pass = (info.passer, best_a, eng.t)
        eng.stats[team].passes_completed += 1
        eng.lines[eng.players[info.passer].player_id].passes_completed += 1
        eng.emit("aerial", team, best_a, won="attack", contested=best_d is not None,
                 rival=best_d)
        eng.emit("pass_result", team, info.passer, result="complete", kind=info.kind,
                 by=best_a)
        eng.ball_z = 0.0
        hx, hy = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
        # As a shot from the ground is weighed up: the header as start_shot will play it.
        if shot_chance(eng, best_a, team, hx, hy, header=True).xg >= eng.defs.shooting.header_xg:
            eng.owner = best_a
            start_shot(eng, best_a, header=True)
        else:  # no angle for goal: he nods it down for a teammate
            angle = float(eng.rng.normal(math.pi, 0.8))
            eng.ball_v = np.array([math.cos(angle) * eng.attack_dir[team], math.sin(angle)]) \
                * float(eng.rng.uniform(3, 7))
            eng.ball_vz = float(eng.rng.uniform(0.5, 2))
            eng.ball_z = 1.5
            eng.last_touch = best_a
            eng.owner = -1
            eng.state = "loose"
            eng.emit("knock_down", team, best_a)
        return True
    assert best_d is not None
    eng.emit("aerial", 1 - team, best_d, won="defence", contested=best_a is not None,
             rival=best_a)
    _clear(eng, best_d, with_head=True)
    return True


def _aerial_strength(eng: "MatchEngine", k: int) -> float:
    height = eng.players[k].player.height_cm
    return (0.4 * eng.a(k, "heading_accuracy") + 0.3 * eng.a(k, "jumping")
            + 0.15 * eng.a(k, "strength") + 0.15 * eng.a(k, "bravery") + 0.6 * (height - 180))


def _long_ball_contest(eng: "MatchEngine", info: PassInfo) -> bool:
    """A long ball dropping near an opponent: a header decides who gets it. The receiver
    may head it down to himself; an opponent who wins it heads it away as a second ball."""
    landing = np.array(info.target)
    if float(norm(eng.ball - landing)) > 2.5 or eng.ball_z > 2.8 or info.receiver < 0:
        return False
    team = int(eng.team_of[info.passer])
    radius = eng.defs.passing.aerial_contest_radius
    rivals = [int(k) for k in eng.team_indices(1 - team) if eng.group[k] is not PositionGroup.GK
              and float(norm(eng.pos[k] - eng.ball)) < radius]
    receiver = info.receiver
    if not rivals or float(norm(eng.pos[receiver] - eng.ball)) > radius:
        return False
    rival = max(rivals, key=lambda k: _aerial_strength(eng, k))
    if eng.rng.random() < eng.defs.duels.aerial_foul_chance:
        eng.pass_info = None
        duels.aerial_foul(eng, receiver, rival)
        return True
    won = eng.rng.random() < float(_sigmoid(
        (_aerial_strength(eng, receiver) - _aerial_strength(eng, rival)) / 8))
    eng.emit("aerial", team if won else 1 - team, receiver if won else rival,
             won="attack" if won else "defence", contested=True, long_ball=True,
             rival=rival if won else receiver)
    if won:
        if eng.rng.random() < eng.defs.passing.header_to_feet:
            _take(eng, receiver, info)
        else:
            _heavy_touch(eng, receiver, info)
        return True
    info.tried.add(receiver)
    _clear(eng, rival, headed=True)
    return True


def _clear(eng: "MatchEngine", k: int, headed: bool = False, with_head: bool = False) -> None:
    """``k`` clears it. ``headed`` balls don't go as far; ``with_head`` only says so in the log,
    for a cross headed away at a kick's pace."""
    team = int(eng.team_of[k])
    if eng.rng.random() < eng.defs.passing.clearance_wide_share:  # put it out wide
        angle = float(eng.rng.uniform(0.7, 1.2)) * (1.0 if eng.rng.random() < 0.5 else -1.0)
    else:
        angle = float(eng.rng.normal(0, 0.5))
    direction = np.array([math.cos(angle) * eng.attack_dir[team], math.sin(angle)])
    eng.ball_v = direction * float(eng.rng.uniform(8, 14) if headed else eng.rng.uniform(13, 20))
    eng.ball_vz = float(eng.rng.uniform(2, 5) if headed else eng.rng.uniform(3, 7))
    eng.ball_z = 1.0
    eng.owner = -1
    eng.state = "loose"
    eng.pass_info = None
    eng.last_touch = k
    eng.emit("clearance", team, k, headed=headed or with_head)


# --- shots -----------------------------------------------------------------------------


def shot_chance(eng: "MatchEngine", i: int, team: int, bx: float, by: float,
                header: bool = False) -> ShotChance:
    """Player ``i``'s shot from (bx, by) (attacking frame): the pressure on him, its chance of
    scoring for an average shooter against an average keeper (the fitted model in
    shooting.yaml: the place, a header, the defenders in the way, the pressure), and his
    chance of having it blocked. Only outfield opponents: the keeper's part is the save."""
    distance = math.hypot(LENGTH - bx, MID_Y - by)
    opps = eng.outfield_indices(1 - team)
    opp_pts = eng.att_points(team, eng.pos[opps])
    pressure = shot_pressure(eng, i, team, bx, by)
    fit = eng.defs.shooting.chance
    cone = min(_defenders_in_cone(bx, by, opp_pts), fit.cone_max)
    z = (fit.intercept + fit.angle * goal_angle(bx, by) + fit.distance * distance
         + fit.header * header + fit.cone * cone + fit.closeness * pressure)
    xg = 1.0 / (1.0 + math.exp(-z))
    # Defenders in the shot's line can block it: how far either side of it each reaches is
    # his positioning, and how often he gets a body on it his bravery (defending.yaml).
    rules = eng.defs.defending.blocks
    goal_dir = np.array([LENGTH - bx, MID_Y - by]) / max(distance, 1e-6)
    rel = opp_pts - np.array([bx, by])
    along = rel @ goal_dir
    perp = np.abs(rel[:, 0] * goal_dir[1] - rel[:, 1] * goal_dir[0])
    reach = np.maximum(rules.reach_min, rules.reach + rules.reach_per_point
                       * (eng.attr[opps, ATTR_INDEX["def_positioning"]] - rules.reference))
    in_line = (along > rules.near) & (along < min(distance, rules.far)) & (perp < reach)
    chance = clip(rules.chance + rules.chance_per_point
                     * (eng.attr[opps, ATTR_INDEX["bravery"]] - rules.reference),
                     0.0, rules.chance_max)
    block = min(rules.max, 1.0 - float(np.prod(1.0 - chance[in_line])))
    return ShotChance(pressure, cone, xg, int(np.sum(in_line)), block)


def shot_pressure(eng: "MatchEngine", i: int, team: int, bx: float, by: float) -> float:
    """How much the nearest outfield opponent puts a shooter off: his closeness (1 on top of
    him, 0 at the radius), as the shot model was fitted on it for an average shooter and
    defender. Better defenders more (their positioning and tackling), a composed shooter less
    (defending.yaml shot_pressure). A keeper's part is the save."""
    rules = eng.defs.defending.shot_pressure
    opps = eng.outfield_indices(1 - team)
    if not len(opps):
        return 0.0
    gaps = norms(eng.att_points(team, eng.pos[opps]) - np.array([bx, by]), axis=1)
    k = int(opps[int(np.argmin(gaps))])
    closeness = clamp((rules.radius - float(np.min(gaps))) / rules.radius, 0, 1)
    closer = (eng.a(k, "def_positioning") + eng.a(k, "standing_tackle")) / 2
    composure = (1.2 - eng.a(i, "composure") / 100) / (1.2 - rules.composure_reference / 100)
    return closeness * composure * max(0.0, 1 + rules.per_point * (closer - rules.reference))


def start_shot(eng: "MatchEngine", i: int, header: bool = False, penalty: bool = False,
               free_kick: bool = False) -> None:
    team = int(eng.team_of[i])
    bx, by = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    distance = math.hypot(LENGTH - bx, MID_Y - by)
    opps = eng.team_indices(1 - team)
    opp_pts = eng.att_points(team, eng.pos[opps])
    # A penalty or a direct free kick is struck unchallenged (the wall is in the free kick's
    # expected goals); anything else is the chance decide weighed up.
    chance = (ShotChance(0.0, 0, 0.0, 0, 0.0) if (penalty or free_kick)
              else shot_chance(eng, i, team, bx, by, header=header))
    pressure = chance.pressure
    keeper = eng.keeper(1 - team)
    gk = (np.mean([eng.a(keeper, a) for a in ("gk_reflexes", "gk_diving", "gk_positioning")])
          if keeper is not None else 25.0)
    if penalty:
        skill = eng.a(i, "penalties")
        xg = 0.76
        p_goal = penalty_probability(eng.players[i].player,
                                     eng.players[keeper].player if keeper is not None else None)
        p_on = 0.9
    else:
        # His skill for the shot, against the rating the shot model stands for (shooting.yaml
        # reference): an average shooter and keeper score the chance's xG, better ones more.
        ref = eng.defs.shooting.reference
        if header:
            skill, average = eng.a(i, "heading_accuracy"), ref.heading
        elif free_kick:
            skill, average = eng.a(i, "free_kicks"), ref.long_shots
        elif distance > 18:
            skill, average = eng.a(i, "long_shots"), ref.long_shots
        else:
            skill, average = eng.a(i, "finishing"), ref.finishing
        xg = (max(0.02, 0.09 - 0.0025 * max(distance - 18, 0)) if free_kick
              else chance.xg)
        p_on = clamp(0.20 + 0.40 * skill / 100 - 0.012 * max(distance - 10, 0)
                             - 0.08 * pressure + 0.35 * math.exp(-distance / 4), 0.12, 0.92)
        fin, keep = eng.defs.shooting.finishing, eng.defs.shooting.keeping
        finishing = (fin.base + fin.slope * skill / 100) / (fin.base + fin.slope * average / 100)
        keeping = ((keep.base - keep.slope * gk / 100)
                   / (keep.base - keep.slope * ref.keeper / 100))
        # The xG has blocks in it; a shot that gets through scores that much more often.
        p_goal = min(0.95, xg / (1 - chance.block) * finishing * keeping)
    p_on = max(p_on, min(0.95, p_goal / 0.95))
    blockers, block_chance = chance.blockers, chance.block
    xg = float(xg)  # the chance's xG, as a real xG model rates it: before who shoots and saves
    roll = eng.rng.random()
    if blockers and eng.rng.random() < block_chance:
        outcome = "blocked"
    elif roll < p_goal:
        outcome = "goal"
    elif roll < p_on:
        outcome = "saved"
    else:
        outcome = "off"

    # Where the ball goes (attacking frame, on the goal line).
    if outcome == "off":
        if eng.rng.random() < 0.5:
            wide = GOAL_HALF + float(eng.rng.uniform(0.3, 3))
            ty = MID_Y + float(eng.rng.choice([-1, 1])) * wide
            tz = float(eng.rng.uniform(0.2, 2.0))
        else:
            ty = MID_Y + float(eng.rng.uniform(-GOAL_HALF, GOAL_HALF))
            tz = float(eng.rng.uniform(2.7, 4.5))
    else:
        ty = MID_Y + float(eng.rng.uniform(-GOAL_HALF + 0.3, GOAL_HALF - 0.3))
        tz = float(eng.rng.uniform(0.2, 2.1))
        if outcome == "saved":
            window = _save_window(eng, team, keeper, bx, by)
            if window is None:  # no shot on target passes within his reach: he's beaten
                outcome = "goal"
            else:  # a saved shot is one he can reach: the same draw, placed in his window
                low, high = window
                ty = low + (ty - (MID_Y - GOAL_HALF + 0.3)) / (2 * GOAL_HALF - 0.6) * (high - low)
    speed = 22.0 if penalty else (13.0 if header else 17.0 + 13.0 * eng.a(i, "shot_power") / 100)
    aim = np.array(eng.to_pitch(team, LENGTH + 0.5, ty))
    direction = aim - eng.ball
    travel = max(float(norm(direction)), 0.5)
    direction /= travel
    flight = travel / speed
    eng.ball_v = direction * speed
    eng.ball_z = 0.5 if header else 0.1
    eng.ball_vz = (tz - eng.ball_z + 0.5 * 9.81 * flight**2) / flight
    resolve = travel
    if outcome == "saved" and keeper is not None:
        kx, ky = eng.to_att(team, float(eng.pos[keeper, 0]), float(eng.pos[keeper, 1]))
        # The save happens in front of the goal line, never behind it.
        resolve = max(0.5, min(math.hypot(kx - bx, ky - by) - 0.5, travel - 1.5))
        # He goes for the point where the shot will pass him, and keeps going until it does.
        path = aim - eng.ball
        along = clamp((eng.pos[keeper] - eng.ball) @ path / max(float(path @ path), 1e-9),
                              0.0, 1.0)
        eng.target[keeper] = eng.ball + along * path
    elif outcome == "blocked":
        resolve = float(eng.rng.uniform(min(1.5, travel / 2), max(min(8.0, travel), 1.5)))
        resolve = min(resolve, max(0.3, travel - 1.5))  # blocked in front of the goal line
    eng.owner = -1
    eng.state = "shot"
    eng.last_touch = i
    eng.carry_target = None
    eng.shot_info = ShotInfo(i, outcome, xg, keeper, resolve, header=header, penalty=penalty)
    outfield = [k for k, j in enumerate(opps.tolist()) if j != keeper]
    ball = np.array([bx, by])
    eng.emit(
        "shot", team, i, xg=round(xg, 4), outcome=outcome, header=header, penalty=penalty,
        free_kick=free_kick, distance=round(distance, 1), xa=round(bx, 1), ya=round(by, 1),
        blockers=blockers, cone=chance.cone, pressure=round(pressure, 3),
        goal_side=int(np.sum(opp_pts[outfield, 0] > bx)) if outfield else 0,
        nearest=round(float(np.min(norms(opp_pts[outfield] - ball, axis=1))), 1)
        if outfield else 99.0,
        aim=[round(eng.to_pitch(team, LENGTH, ty)[1], 1), round(tz, 1)],
    )
    if eng.possessions and eng.possessions[-1].team == team:
        eng.possessions[-1].shots += 1
    line = eng.lines[eng.players[i].player_id]
    line.shots += 1
    eng.stats[team].shots += 1
    eng.stats[team].xg += xg
    eng.player_xg[line.player_id] = eng.player_xg.get(line.player_id, 0.0) + xg
    if outcome in ("goal", "saved"):
        line.shots_on_target += 1
        eng.stats[team].shots_on_target += 1
    name = eng.players[i].player.name
    what = "heads" if header else "shoots"
    if penalty:
        eng._announce("shot", team, f"{name} steps up...")
    else:
        eng._announce("shot", team, f"{name} {what} from {distance:.0f} m")


def _save_window(eng: "MatchEngine", team: int, keeper: int | None, bx: float,
                 by: float) -> tuple[float, float] | None:
    """The stretch of the goal mouth (attacking frame) a shot from (bx, by) can be aimed at and
    still pass within the keeper's dive, or None if no shot on target does."""
    if keeper is None:
        return None
    kx, ky = eng.to_att(team, float(eng.pos[keeper, 0]), float(eng.pos[keeper, 1]))
    depth = kx - bx
    if depth < 0.5:  # he's level with the shooter, or behind him
        return None
    scale = (LENGTH + 0.5 - bx) / depth  # his depth to the goal line, along lines from the ball
    centre = by + (ky - by) * scale
    low = max(MID_Y - GOAL_HALF + 0.3, centre - KEEPER_DIVE * scale)
    high = min(MID_Y + GOAL_HALF - 0.3, centre + KEEPER_DIVE * scale)
    return (low, high) if low <= high else None


def _defenders_in_cone(bx: float, by: float, pts: np.ndarray) -> int:
    """How many of ``pts`` (outfield opponents, attacking frame) are inside the triangle
    between the ball and the goal posts."""
    share = (pts[:, 0] - bx) / max(LENGTH - bx, 0.1)
    low = by + share * (MID_Y - GOAL_HALF - by)
    high = by + share * (MID_Y + GOAL_HALF - by)
    inside = ((np.minimum(low, high) - 0.5 <= pts[:, 1])
              & (pts[:, 1] <= np.maximum(low, high) + 0.5))
    return int(np.sum((pts[:, 0] > bx) & inside))


def shot_tick(eng: "MatchEngine") -> None:
    info = eng.shot_info
    if info is None or info.outcome not in ("saved", "blocked"):
        return
    if info.travelled < info.resolve_distance:
        return
    team = int(eng.team_of[info.shooter])
    if info.outcome == "blocked":
        eng.shot_info = None
        blockers = eng.outfield_indices(1 - team)  # only outfield players block (shot_chance)
        blocker = int(blockers[np.argmin(norms(eng.pos[blockers] - eng.ball, axis=1))])
        roll = eng.rng.random()
        eng.emit("block", 1 - team, blocker,
                 how="cleared" if roll < 0.45 else "corner" if roll < 0.75 else "loose")
        if roll < 0.45:  # the blocker gets it away
            eng._announce("block", 1 - team, f"Blocked by {eng.players[blocker].player.name}")
            _clear(eng, blocker)
        elif roll < 0.75:  # deflected behind
            eng._announce("block", 1 - team, "Blocked, out for a corner")
            eng.stats[team].corners += 1
            line_x = LENGTH if eng.attack_dir[team] > 0 else 0.0
            corner_y = 0.0 if float(eng.ball[1]) < MID_Y else 68.0
            eng.award_restart("corner", team, (line_x, corner_y))
        else:  # a genuine loose rebound, back out towards the edge of the box
            eng._announce("block", 1 - team, "Blocked!")
            angle = float(eng.rng.normal(0, 0.9))
            back = -eng.attack_dir[team]
            direction = np.array([math.cos(angle) * back, math.sin(angle)])
            eng.ball_v = direction * float(eng.rng.uniform(4, 10))
            eng.ball_vz = float(eng.rng.uniform(0, 3))
            eng.last_touch = blocker
            eng.state = "loose"
        return
    keeper = info.keeper
    eng.shot_info = None
    if keeper is None:
        eng.state = "loose"
        return
    eng.lines[eng.players[keeper].player_id].saves += 1
    kname = eng.players[keeper].player.name
    if eng.rng.random() < 0.5 + 0.4 * eng.a(keeper, "gk_handling") / 100:
        # The keeper dives (at most KEEPER_DIVE metres) and the ball ends up in his hands.
        reach = eng.ball - eng.pos[keeper]
        distance = float(norm(reach))
        if distance > 1e-6:
            eng.pos[keeper] = eng.pos[keeper] + reach / distance * min(distance, KEEPER_DIVE)
        eng.emit("save", 1 - team, keeper, how="catch",
                 teleported=round(max(0.0, distance - KEEPER_DIVE), 1),
                 z=round(max(eng.ball_z, 0.0), 1))
        eng._announce("save", 1 - team, f"Saved by {kname}")
        eng.ball = eng.pos[keeper].copy()
        gain_possession(eng, keeper, delay=float(eng.rng.uniform(2.5, 4.5)), how="save")
        return
    eng.last_touch = keeper
    if eng.rng.random() < 0.3:
        eng.emit("save", 1 - team, keeper, how="tip", teleported=0.0,
                 z=round(max(eng.ball_z, 0.0), 1))
        eng._announce("save", 1 - team, f"{kname} tips it behind for a corner!")
        eng.stats[team].corners += 1
        line_x = LENGTH if eng.attack_dir[team] > 0 else 0.0
        corner_y = 0.0 if float(eng.ball[1]) < MID_Y else 68.0
        eng.award_restart("corner", team, (line_x, corner_y))
        return
    eng.emit("save", 1 - team, keeper, how="parry", teleported=0.0,
             z=round(max(eng.ball_z, 0.0), 1))
    eng._announce("save", 1 - team, f"{kname} parries it away!")
    back = -eng.attack_dir[team]  # away from the goal being attacked
    side = 1.0 if float(eng.ball[1]) >= MID_Y else -1.0  # keepers push shots wide
    eng.ball_v = np.array([back * float(eng.rng.uniform(3, 8)),
                           side * float(eng.rng.uniform(8, 15))])
    eng.ball_vz = float(eng.rng.uniform(0.5, 3))
    eng.state = "loose"


# --- substitutions and ratings ---------------------------------------------------------


def ai_substitutions(eng: "MatchEngine", team: int) -> None:
    if eng.subs_used[team] >= MAX_SUBS or not eng.bench[team]:
        return
    waiting = eng.pending_for(team)
    going = {off for off, _ in waiting}
    coming = {on for _, on in waiting}
    tired = sorted((int(i) for i in eng.team_indices(team)
                    if eng.group[i] is not PositionGroup.GK and eng.stamina[i] < 0.62
                    and i != eng.owner and eng.players[i].player_id not in going),
                   key=lambda i: float(eng.stamina[i]))
    for i in tired[:2]:
        if eng.subs_used[team] >= MAX_SUBS or not eng.bench[team]:
            return
        bench = [sp for sp in eng.bench[team] if sp.player_id not in coming]
        pool = [sp for sp in bench if sp.group is not PositionGroup.GK]
        if not pool:
            return
        # Whoever rates highest in the tired player's position, in his best role there.
        fits = [(_sub_fit(eng, sp, i), sp) for sp in pool]
        (_value, role), incoming = max(fits, key=lambda f: (f[0][0], -f[1].number))
        coming.add(incoming.player_id)
        eng.substitute(team, eng.players[i].player_id, incoming.player_id, role)


def _sub_fit(eng: "MatchEngine", sp: SheetPlayer, i: int) -> tuple[float, str | None]:
    """How a substitute would rate in player ``i``'s position, and the role he'd rate highest
    in there (None, keeping the slot's role, when his role ratings aren't known)."""
    position = eng.position[i]
    familiarity = familiarity_factor(sp.player.positions.get(position, 0))
    if not sp.role_overalls:
        same = sp.group is eng.group[i]
        return sp.rating * (1.0 if same else familiarity), None
    roles = [r.key for r in eng.defs.roles_for(eng.group[i]) if r.key in sp.role_overalls]
    best = max(roles, key=lambda k: (sp.role_overalls[k], k == eng.role[i].key))
    return sp.role_overalls[best] * familiarity, best


def rate_players(eng: "MatchEngine") -> None:
    for team in (0, 1):
        result = (eng.score[team] > eng.score[1 - team]) - (eng.score[team] < eng.score[1 - team])
        conceded = eng.score[1 - team]
        club = eng.sheets[team].club_id
        groups = {sp.player_id: sp.group for sp in [*eng.sheets[team].starters,
                                                    *eng.sheets[team].bench]}
        for line in eng.lines.values():
            if line.club_id != club:
                continue
            group = groups.get(line.player_id, PositionGroup.CM)
            line.rating = match_rating(line, group, result, conceded, line.minutes)
