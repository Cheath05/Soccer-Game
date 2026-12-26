"""On-ball decisions and their physical execution.

The man on the ball weighs up everything he could do: shoot, pass to each team-mate or into a
runner's path, cross, run with it, wait, clear it. Each has a pull made of what it's worth (what
having the ball there would bring, against what losing it would cost), how likely it is to come
off and how far it has to go, with what his role and the side's instructions add; and he does
each with odds e^pull, as real players do (choosing.yaml). A better decision-maker goes for the
better ball more often.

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
from footsim.match.engine import aerial, chase, duels, lanes, own_man, through
from footsim.match.engine.movement import run_distance
from footsim.match.engine.pitch import (
    BOX_DEPTH,
    GOAL_HALF,
    LENGTH,
    MID_Y,
    SIX_HALF,
    WIDTH,
    clamp,
    clip,
    goal_angle,
    goal_covered,
    in_box,
    in_own_box,
    loss_cost,
    norm,
    norms,
    offside_line,
    threat,
    within_his_dive,
)
from footsim.match.engine.state import MAX_SUBS, Intent, PassInfo, ShotInfo
from footsim.match.penalties import penalty_probability
from footsim.match.ratings import match_rating
from footsim.match.teams import SheetPlayer
from footsim.ratings.overall import familiarity_factor

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

CONTROL_RADIUS = 1.3
TOUCH_HEIGHT = 2.0  # m: nobody can touch a ball higher than this
TAKE_FLOOR = 0.05  # everyone in reach has at least this chance of getting to the ball
SQRT2 = math.sqrt(2.0)
_LANE = np.array([0.15, 0.32, 0.5, 0.66, 0.82])  # shares of a pass's way it can be cut out at:
# not the last of it, because the man it's for comes to meet it
KEEPER_REACH = 2.4  # arms: keepers gather balls further away in their own box
KEEPER_DIVE = 2.5  # how far a keeper can throw himself to catch a shot
KEEPER_GRASP = 1.0  # ...and his arms beyond that
NO_OFFSIDE = frozenset({"throw_in", "goal_kick", "corner"})  # restarts (Law 11)
# How a counter can start: the ball won in open play, never from a restart.
COUNTER_SOURCES = frozenset({"tackle", "interception", "recovery", "loose", "save", "claim"})
# Won off the other side in play: those, or a team-mate's header, block or tackle that came to
# him, which he takes as a pass.
WON = COUNTER_SOURCES | {"pass"}
IN_HANDS = frozenset({"interception", "recovery", "loose", "save", "claim"})  # not a back-pass
TICK = 0.1  # s


@dataclass(frozen=True)
class PassOption:
    receiver: int  # -1 for a clearance
    target: tuple[float, float]  # attacking frame
    lofted: bool
    estimate: float  # estimated success chance
    seconds: float | None = None  # when it's to get there (a ball to run on to), if that matters


@dataclass(frozen=True)
class CarryOption:
    target: tuple[float, float]  # attacking frame
    urgent: bool
    at_a_man: bool = False  # there's a defender in the way, and he means to go past him
    effort: float = 0.0  # share of his top speed, if he isn't flat out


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
    team = int(eng.team_of[i])
    if eng.possession_start is None or eng.possession_start[0] != team:
        # Which side had it, not who touched it last: a ball that comes off one of them and back
        # to us was never theirs, and one that a team-mate got a foot to first is still won.
        if how in WON:
            eng.turnover_at = eng.t
        eng.start_possession(team, "recovery" if how == "pass" else how)
    eng.facing = _faces(eng, i, team, how)
    eng.owner = i
    eng.rebound = False
    eng.state = "owned"
    eng.ball_z = 0.0
    eng.ball_vz = 0.0
    eng.last_touch = i
    eng.pass_info = None
    eng.look_at = math.inf
    eng.carry_target = None
    eng.carry_urgent = False
    eng.carry_effort = 0.0
    eng.taking_on = False
    eng.first_time = False
    eng.got_at = eng.t
    eng.in_hands = eng.group[i] is PositionGroup.GK and how in IN_HANDS and in_own_box(
        *eng.to_att(team, float(eng.pos[i, 0]), float(eng.pos[i, 1])))
    _settles(eng, i)
    if eng.in_hands:
        delay = _holds(eng, team)
        out = eng.defs.defending.keeper.walks_out
        _, y = eng.to_att(team, float(eng.pos[i, 0]), float(eng.pos[i, 1]))
        eng.carry_target = np.array(eng.to_pitch(team, out, MID_Y + 0.6 * (y - MID_Y)))
        eng.carry_effort = eng.defs.choosing.strolls.effort
    elif delay is None:
        delay = _takes(eng, i, team, how)
    eng.decide_at = eng.t + delay
    if how in ("pass", "interception", "recovery", "loose", "tackle") and not (
            eng.first_time or eng.in_hands):
        _takes_it_on(eng, i, team, delay)
    if own_man.playing(eng, i):
        own_man.gets_it(eng, i)


def _holds(eng: "MatchEngine", team: int) -> float:
    """Seconds a keeper keeps the ball in his hands: he waits for his side to get up the pitch,
    longer the slower they like to play, or lets it go at once if the other side are still caught
    upfield (defending.yaml keeper)."""
    rules = eng.defs.defending.keeper
    theirs = eng.att_pos(team, eng.outfield_indices(1 - team))
    back = int(np.sum(theirs[:, 0] > LENGTH / 2))
    least, most = rules.quick if back <= rules.caught else rules.holds
    usual = eng.effect(team, "tempo").keeper
    share = usual + min(usual, 1 - usual) * float(eng.rng.uniform(-1, 1))
    return float(least + (most - least) * share)


def _settles(eng: "MatchEngine", i: int) -> None:
    """He needs a moment to get it under control before he can do anything with it."""
    slow, quick = eng.defs.duels.pressed.settles
    eng.act_from = eng.t + slow + (quick - slow) * eng.a(i, "first_touch") / 100


def _takes(eng: "MatchEngine", i: int, team: int, how: str) -> float:
    """Seconds player ``i`` takes before he does something with the ball: none if he plays it
    first time, as he does more often the nearer an opponent is; otherwise as long as his side's
    tempo has it, give or take, and a little more with a poor first touch."""
    rules = eng.defs.choosing
    tempo = eng.effect(team, "tempo")
    if how == "pass":
        opps = eng.outfield_indices(1 - team)
        near = float(np.min(norms(eng.pos[opps] - eng.pos[i], axis=1), initial=99.0))
        first = rules.first_time
        if eng.rng.random() < tempo.first * max(first.least, first.most - first.per_metre * near):
            eng.first_time = True
            eng.act_from = eng.t
            return 0.0
    hold = tempo.hold
    if eng.turnover_at == eng.t and _counter_chance(eng, i):
        hold = min(hold, eng.defs.tactics.transition.counter_hold)  # win it and go
    if eng.lively:
        hold *= own_man.eager(eng, eng.defs.own_man.short.holds)
    varies = math.exp(rules.spread * float(eng.rng.normal()))
    return float(hold * varies + 0.35 * (1 - eng.a(i, "first_touch") / 100))


def _faces(eng: "MatchEngine", i: int, team: int, how: str) -> float:
    """Which way player ``i`` is turned as he takes the ball: the way he's running, or towards
    where it came from, opened up some way towards goal unless he has an opponent at his back."""
    goal = _to_goal(eng, i, team)
    if how not in ("pass", "interception", "recovery", "loose"):
        return goal
    if float(norm(eng.vel[i])) > eng.defs.choosing.on_the_run.faster:
        return math.atan2(float(eng.vel[i, 1]), float(eng.vel[i, 0]))
    if float(norm(eng.ball_v)) < 1.0:
        return goal
    facing = math.atan2(-float(eng.ball_v[1]), -float(eng.ball_v[0]))
    if _at_his_back(eng, i, team, goal) >= 0:
        return facing
    least, most = eng.defs.duels.facing.opens
    opens = math.radians(least + (most - least) * eng.a(i, "first_touch") / 100)
    return facing + clamp(angle(goal - facing), -opens, opens)


def angle(x: float) -> float:
    """An angle as the shorter way round, -pi to pi."""
    return (x + math.pi) % (2 * math.pi) - math.pi


def _to_goal(eng: "MatchEngine", i: int, team: int) -> float:
    """The way to goal for player ``i`` (pitch coordinates)."""
    goal = LENGTH if eng.attack_dir[team] > 0 else 0.0
    return math.atan2(MID_Y - float(eng.pos[i, 1]), goal - float(eng.pos[i, 0]))


def _at_his_back(eng: "MatchEngine", i: int, team: int, goal: float) -> int:
    """The opponent tight behind player ``i`` as he turns to goal, or -1."""
    opps = eng.outfield_indices(1 - team)
    if not len(opps):
        return -1
    rel = eng.pos[opps] - eng.pos[i]
    away = norms(rel, axis=1)
    k = int(np.argmin(away))
    if away[k] > eng.defs.duels.facing.tight:
        return -1
    side = math.atan2(float(rel[k, 1]), float(rel[k, 0]))
    return int(opps[k]) if abs(angle(side - goal)) < math.pi / 2 else -1


def turn(eng: "MatchEngine", i: int, team: int, way: float | None = None) -> None:
    """The man on the ball turns: to face ``way`` if he's told to, or else the way he's running with
    it, or round to face goal if he's standing over it, slowly with an opponent tight behind him and
    quicker the more agile he is (and the stronger of the two)."""
    rules = eng.defs.duels.facing
    goal = _to_goal(eng, i, team)
    slow, quick = rules.round
    rate = math.pi / (slow + (quick - slow) * eng.a(i, "agility") / 100)
    if float(norm(eng.vel[i])) > eng.defs.choosing.on_the_run.faster:
        if way is None:
            way = math.atan2(float(eng.vel[i, 1]), float(eng.vel[i, 0]))
        rate *= rules.running
    else:
        way = goal if way is None else way
        if abs(angle(way - eng.facing)) > 0.01:
            behind = _at_his_back(eng, i, team, goal)
            if behind >= 0:
                low, high = rules.held
                stronger = (eng.a(i, "strength") - eng.a(behind, "strength")) / 100 + 0.5
                rate *= low + (high - low) * clamp(stronger, 0.0, 1.0)
    by = angle(way - eng.facing)
    eng.facing = angle(eng.facing + clamp(by, -rate * TICK, rate * TICK))


def _takes_it_on(eng: "MatchEngine", i: int, team: int, seconds: float) -> None:
    """A player who takes the ball on the move takes it with him, bending towards goal, instead
    of stopping dead on it; and goes for goal flat out if he's clean through. One who was
    standing takes it into whatever room there is, while he looks up."""
    running = eng.defs.choosing.on_the_run
    pace = float(norm(eng.vel[i]))
    x, y = eng.to_att(team, float(eng.pos[i, 0]), float(eng.pos[i, 1]))
    here = np.array([[x, y]])
    men = eng.outfield_indices(1 - team)
    theirs = eng.att_pos(team, men)
    if pace < running.faster:
        rules = eng.defs.choosing.strolls
        if eng.group[i] is PositionGroup.GK or seconds < 0.3:
            return
        way, room = _into_room(eng, here, theirs)
        if room < rules.room:
            return
        ahead = here[0] + way * min(rules.furthest, rules.effort * float(eng.top[i]) * seconds)
        clean, effort = False, rules.effort
    else:
        clean = x > LENGTH / 2 and bool(through.clean_through(
            eng, here, np.zeros(1), men, theirs)[0])
        way = eng.vel[i] * eng.attack_dir[team] / pace
        goal = np.array([LENGTH - x, MID_Y - y])
        goal /= max(float(norm(goal)), 1e-6)
        lean = running.leans[clean]
        way = (1 - lean) * way + lean * goal
        ahead = here[0] + way * (running.through if clean else running.ahead * pace)
        effort = min(running.effort, pace / max(float(eng.top[i]), 1e-6))
        if clean:  # he looks up again before he gets there, as he does on any run
            eng.decide_at = min(eng.decide_at, eng.t + eng.defs.choosing.carries.again[1])
    spot = (clamp(ahead[0], 2.0, LENGTH - 2.0), clamp(ahead[1], 2.0, WIDTH - 2.0))
    eng.carry_target = np.array(eng.to_pitch(team, *spot), dtype=np.float64)
    eng.carry_urgent = clean
    eng.carry_effort = effort


def _into_room(eng: "MatchEngine", here: np.ndarray, theirs: np.ndarray
               ) -> tuple[np.ndarray, float]:
    """The best way for the man on the ball to take it while he looks up, forward and infield
    rather than back, and how much room there is that way."""
    x, y = here[0].tolist()
    angles = math.atan2((MID_Y - y) * 0.1, 8.0) + _WAYS
    ways = np.column_stack((np.cos(angles), np.sin(angles)))
    room = np.sqrt(((here + 5.0 * ways)[:, None, :] - theirs[None, :, :]) ** 2 @ np.ones(2)
                   ).min(axis=1, initial=99.0)
    inside = eng.defs.choosing.strolls.inside * _infield(
        eng.defs.choosing.carries.central, y, y + 5.0 * ways[:, 1])
    k = int(np.argmax(np.minimum(room, 9.0) + 3.0 * ways[:, 0] + inside))
    return ways[k], float(room[k])


def _walks_on(eng: "MatchEngine", i: int, team: int) -> None:
    """He has got to where he was taking it and hasn't made up his mind: he walks on with it into
    the room there is, or away from whoever's near. Nobody stands over the ball for seconds."""
    if eng.in_hands or eng.group[i] is PositionGroup.GK or eng.t < eng.act_from:
        return
    rules = eng.defs.choosing.strolls
    if eng.carry_target is not None and math.hypot(
            *(eng.carry_target - eng.pos[i]).tolist()) > rules.nearly:
        return
    x, y = eng.to_att(team, float(eng.pos[i, 0]), float(eng.pos[i, 1]))
    here = np.array([[x, y]])
    way, _ = _into_room(eng, here, eng.att_pos(team, eng.outfield_indices(1 - team)))
    ahead = here[0] + way * rules.further
    spot = (clamp(ahead[0], 2.0, LENGTH - 2.0), clamp(ahead[1], 2.0, WIDTH - 2.0))
    eng.carry_target = np.array(eng.to_pitch(team, *spot), dtype=np.float64)
    eng.carry_urgent = False
    eng.carry_effort = rules.walks


def _infield(central: float, y: float, to: np.ndarray) -> np.ndarray:
    """How much going from ``y`` across to each of ``to`` brings him in off the wing: nothing in
    the middle of the pitch, and more the wider he is."""
    was = max(0.0, abs(y - MID_Y) - central)
    result: np.ndarray = (was**2 - np.maximum(0.0, np.abs(to - MID_Y) - central) ** 2) / 100
    return result


def breaks(eng: "MatchEngine", team: int) -> float:
    """x how keenly ``team`` goes forward on a counter: a fast tempo's, and more for a side that
    waits deep, as it's set up for them (tactics.yaml)."""
    return float(eng.effect(team, "tempo").breaks * eng.effect(team, "line").breaks)


def _countering(eng: "MatchEngine", team: int, bx: float) -> bool:
    """Is ``team`` on a counter (Phase E)? It won the ball in its own half within the counter
    window, and fewer than ``counter_unset`` outfield opponents are goal-side of the ball
    (tactics.yaml transition)."""
    start = eng.possession_start
    rules = eng.defs.tactics.transition
    window = rules.counter_window * eng.effect(team, "tempo").breaks
    if (start is None or start[0] != team or start[3] not in COUNTER_SOURCES
            or start[2] >= LENGTH / 2 or eng.t - start[1] >= window):
        return False
    opps = eng.att_pos(team, eng.outfield_indices(1 - team))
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
    if own_man.playing(eng, i):
        own_man.on_the_ball(eng)
        return
    opps = eng.outfield_indices(1 - int(eng.team_of[i]))
    gaps = norms(eng.pos[opps] - eng.pos[i], axis=1)
    if not eng.in_hands and (duels.contest(eng, i, opps, gaps) or duels.smother(eng, i)):
        return
    turn(eng, i, int(eng.team_of[i]))
    if eng.t >= eng.decide_at or (
            eng.t >= eng.act_from and not eng.taking_on and not eng.in_hands
            and _hurried(eng, i, opps, gaps)):
        decide(eng, i)
    else:
        if eng.t >= eng.look_at:
            decide(eng, i, look=True)
        if eng.owner == i:
            _walks_on(eng, i, int(eng.team_of[i]))


def _hurried(eng: "MatchEngine", i: int, opps: np.ndarray, gaps: np.ndarray) -> bool:
    """Is an opponent about to get to the man on the ball? Then he moves it on before he does,
    if he has seen him: one who comes at him from behind is on him before he knows it."""
    rules = eng.defs.duels.pressed
    near = [(int(opps[n]), away) for n, away in enumerate(gaps.tolist()) if away < rules.within]
    if not near:
        return False
    rash, calm = rules.contact
    waits = rash + (calm - rash) * eng.judges(i, "composure") / 100
    facing_x, facing_y = math.cos(eng.facing), math.sin(eng.facing)
    (x, y), (vx, vy) = eng.pos[i].tolist(), eng.vel[i].tolist()
    for who, away in near:
        (his_x, his_y), (his_vx, his_vy) = eng.pos[who].tolist(), eng.vel[who].tolist()
        dx, dy = his_x - x, his_y - y
        far = max(away, 1e-6)
        seen = (dx * facing_x + dy * facing_y) / far > math.cos(math.radians(rules.sees))
        closing = (dx * (vx - his_vx) + dy * (vy - his_vy)) / far
        if away - 1.0 < (waits if seen else 0.0) * max(closing, 0.8):
            return True
    return False


def sees(eng: "MatchEngine", i: int, runner: int) -> bool:
    """Has the man on the ball, ``i``, seen ``runner`` go? He gets one chance at each run, better
    the better his vision, and worse while he's busy with the ball or an opponent (attack.yaml
    seeing)."""
    run = eng.run_no[runner]
    found = eng.seen.get((i, runner))
    if found is None or found[0] != run:
        rules = eng.defs.attack.seeing
        chance = rules.base + rules.vision * eng.a(i, "vision") / 100
        opps = eng.outfield_indices(1 - int(eng.team_of[i]))
        if eng.t < eng.act_from or float(np.min(norms(eng.pos[opps] - eng.pos[i], axis=1),
                                                initial=99.0)) < rules.tight:
            chance *= rules.busy
        found = eng.seen[(i, runner)] = (run, bool(eng.rng.random() < chance))
    return found[1]


def call_for_it(eng: "MatchEngine", i: int, runner: int, soon: float) -> None:
    """``runner`` has set off, and wants the ball in ``soon`` seconds. If the man on the ball
    sees him go, he looks for that pass then, whatever else he was about to do."""
    if sees(eng, i, runner):
        eng.look_at = min(eng.look_at, eng.t + soon)


# --- decisions -------------------------------------------------------------------------


def decide(eng: "MatchEngine", i: int, mode: str | None = None, look: bool = False) -> None:
    """Choose and start the owner's next action. ``mode`` restricts options at restarts. With
    ``look`` he's only looking for a run he has seen (call_for_it): unless that ball, or a shot,
    is what he picks, he carries on as he was."""
    eng.look_at = math.inf
    first, eng.first_time = eng.first_time, False
    team = int(eng.team_of[i])
    pts = eng.att_points(team, eng.pos)
    vel = eng.vel * eng.attack_dir[team]
    bx, by = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    ball = np.array([bx, by])
    mates = [int(j) for j in eng.team_indices(team) if j != i]
    opps = eng.team_indices(1 - team)
    opp_pts = pts[opps]
    rules = eng.defs.choosing
    nearest = float(np.min(norms(opp_pts - ball, axis=1))) if len(opps) else 99.0
    pressure = clamp((rules.presses - nearest) / rules.presses, 0, 1)
    line = offside_line(opp_pts, bx)
    unit = _unit(eng, i, team)
    options: list[Option] = []

    facing = eng.facing if eng.attack_dir[team] > 0 else angle(eng.facing + math.pi)
    faces_goal = abs(angle(math.atan2(MID_Y - by, LENGTH - bx) - facing)) < math.radians(
        eng.defs.duels.facing.shoots)
    away = math.hypot(LENGTH - bx, MID_Y - by)
    if (away < eng.defs.shooting.free_kick.furthest if mode == "free_kick"
            else mode is None and bx > 66 and faces_goal):
        # He sees the chance as the shot will play it: the place, the man closing him down,
        # and the bodies between him and the goal (start_shot).
        xg = (free_kick_xg(eng, away) if mode == "free_kick"
              else shot_chance(eng, i, team, bx, by).xg)
        if xg >= rules.shots.least:
            options.append((_shot_pull(eng, i, team, bx, by, xg), "shot", None))

    passes = _pass_options(eng, i, team, mates, pts, vel, ball, opps, opp_pts, pressure, line,
                           mode, unit, first)
    if mode is None:  # not one that's behind him
        sees = math.radians(eng.defs.duels.facing.passes)
        passes = [o for o in passes if isinstance(o[2], PassOption) and abs(angle(math.atan2(
            o[2].target[1] - by, o[2].target[0] - bx) - facing)) < sees]
    options += passes

    if mode is None and first:  # nothing on first time: he takes a touch
        options.append((rules.first_time.touch, "touch", None))
    elif mode is None:
        carries = _carry_options(eng, i, team, ball, pressure, unit)
        if options and options[0][1] == "shot" and away < rules.carries.in_range.within:
            carries = _for_a_better_shot(eng, i, team, ball, carries, xg)
        options += carries

    if not options:
        return
    options = own_man.asked(eng, i, options)
    if eng.lively:
        options = own_man.livens(eng, i, options, bx)
    pulls = np.array([pull for pull, _, _ in options])
    weights = np.exp((pulls - pulls.max()) / _guesswork(eng, i, team, pressure))
    choice = options[int(eng.rng.choice(len(options), p=weights / weights.sum()))]
    if look and choice[1] != "shot" and getattr(choice[2], "seconds", None) is None:
        return
    if eng.debug:
        eng.decision_debug = _decision_debug(eng, i, team, options, pulls, choice)
    _, kind, payload = choice
    if kind == "shot":
        start_shot(eng, i, free_kick=mode == "free_kick", first=first)
    elif kind == "touch":
        _settles(eng, i)
        delay = _takes(eng, i, team, "touch")
        eng.decide_at = eng.t + delay
        _takes_it_on(eng, i, team, delay)
    elif isinstance(payload, PassOption):
        start_pass(eng, i, payload.receiver, payload.target, payload.lofted,
                   "throw" if mode == "throw" else kind, pressure, payload.estimate,
                   payload.seconds, first=first,
                   **own_man.served(eng, payload.receiver, payload.target, payload.lofted))
    elif isinstance(payload, CarryOption):
        if payload.target != (float(bx), float(by)):  # shielding isn't a carry
            eng.emit("carry", team, i, urgent=payload.urgent, xa=round(float(bx), 1),
                     to_xa=round(payload.target[0], 1), to_ya=round(payload.target[1], 1))
        carry = np.array(eng.to_pitch(team, *payload.target), dtype=np.float64)
        eng.carry_target = carry
        eng.carry_urgent = payload.urgent
        eng.carry_effort = payload.effort
        eng.taking_on = payload.at_a_man
        if payload.target != (float(bx), float(by)):  # a keeper puts it down to run with it
            eng.in_hands = False
        eng.act_from = eng.t + rules.carries.before
        eng.target[i] = carry
        eng.urgent[i] = payload.urgent
        eng.effort[i] = payload.effort
        soon = rules.carries.in_range
        eng.decide_at = eng.t + (min(soon.again, rules.carries.again[1]) if away < soon.within
                                 else rules.carries.again[payload.urgent])


def _rushed(eng: "MatchEngine", rating: float) -> float:
    """x what a fast tempo costs a man with this ``rating``: not much for the best, and a lot for
    somebody who needs his time."""
    poor, sharp = eng.defs.tactics.demands.rushed
    return poor + (sharp - poor) * rating / 100


def _unit(eng: "MatchEngine", i: int, team: int) -> float:
    """How many goals of worth add 1 to a pull for player ``i`` now: fewer for a better
    decision-maker, who thinks more of what a ball could lead to."""
    rules = eng.defs.choosing
    poor, sharp = rules.worth
    return float(poor + (sharp - poor) * eng.judges(i, "decisions") / 100
                 + rules.tired * (1 - float(eng.stamina[i]))
                 + eng.effect(team, "tempo").care * _rushed(eng, eng.judges(i, "decisions")))


def _guesswork(eng: "MatchEngine", i: int, team: int, pressure: float) -> float:
    """How much of player ``i``'s choice is chance: 1 for an average one, more for a poor
    decision-maker, a tired one, and one with the crowd against him and a man on him."""
    rules, home = eng.defs.choosing.guesswork, eng.defs.home_advantage
    poor, sharp = rules.decisions
    chance = (poor + (sharp - poor) * eng.judges(i, "decisions") / 100
              + rules.tired * (1 - float(eng.stamina[i])))
    crowd = home.crowd.decisions * eng.crowd * pressure + home.familiarity.decisions
    return float(chance * eng.venue_bias(team, crowd))


def _shot_pull(eng: "MatchEngine", i: int, team: int, bx: float, by: float, xg: float) -> float:
    """How much player ``i`` fancies a shot from (bx, by) with this chance of scoring."""
    rules = eng.defs.choosing
    shots, leans = rules.shots, rules.leanings
    poor, sharp = shots.per_log
    per_log = poor + (sharp - poor) * eng.judges(i, "decisions") / 100
    pull = shots.tenth + per_log * math.log(10 * xg) - shots.wide * abs(by - MID_Y)
    pull += leans.shoots * (eng.role[i].on_ball.shoot_bias
                            + eng.effect(team, "mentality").shoot_preference)
    if math.hypot(LENGTH - bx, MID_Y - by) > shots.far:
        pull += leans.long_shots * (eng.a(i, "long_shots") - 65.0)
    return float(pull)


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
                  pressure: float, line: float, mode: str | None, unit: float,
                  first: bool) -> list[Option]:
    bx, by = ball
    asked = eng.effect(team, "passing")
    directness = asked.directness
    crossing = eng.defs.passing.cross
    from_wide = mode == "into_box" or (
        mode in (None, "corner", "long_throw") and abs(by - MID_Y) > crossing.wide
        and bx > (crossing.set_piece if mode else crossing.start))
    receivers: list[int] = []
    points: list[tuple[float, float]] = []
    kinds: list[str] = []
    raised: list[bool] = []
    air, ranges = eng.defs.passing.air, eng.defs.passing.ranges
    furthest = (ranges.throw if mode == "throw" else ranges.long_throw if mode == "long_throw"
                else ranges.usual)
    for j in mates:
        jx, jy = pts[j]
        distance = math.hypot(jx - bx, jy - by)
        if distance < 3.0 or distance > furthest:
            continue
        if mode == "kickoff" and jx > bx:
            continue
        if eng.group[j] is PositionGroup.GK and distance > ranges.to_keeper:
            continue  # no long back-passes to the keeper
        lead = min(1.0, distance / 18) * 0.6
        # Along the ground, over the top of anyone in the way, or either.
        ways = [False] if distance <= air.never else [True] if distance >= air.always \
            else [False, True]
        for high in ways:
            if high and (jx < bx - 5 or eng.group[j] is PositionGroup.GK):
                continue  # nobody chips a ball back towards his own goal
            receivers.append(j)
            points.append((jx + vel[j, 0] * lead, jy + vel[j, 1] * lead))
            kinds.append("pass")
            raised.append(high)
        if from_wide:
            aim = cross_to(eng, j, float(jx), float(jy), mode)
            if aim is not None:
                receivers.append(j)
                points.append(aim)
                kinds.append("cross")
                raised.append(True)
    if mode in ("corner", "long_throw", "into_box"):
        keep = [k for k, kind in enumerate(kinds) if kind == "cross"]
        if not keep and mode != "into_box":
            keep = [k for k, j in enumerate(receivers) if pts[j][0] > LENGTH - 20]
        receivers = [receivers[k] for k in keep]
        points = [points[k] for k in keep]
        kinds = ["cross"] * len(keep)
        raised = [True] * len(keep)
    # Balls for a man to run on to: whoever is going forward, if the man on the ball has seen him.
    balls: list[through.Ball] = []
    if mode is None:
        going = [j for j in mates if eng.intent[j].forward and sees(eng, i, j)]
        # And a long one over the top for a man up against their last line, who sets off for it
        # as it's hit.
        shoulder = eng.defs.passing.through.shoulder
        up = [j for j in mates if not eng.intent[j].forward and pts[j][0] > line - shoulder.within
              and math.hypot(pts[j][0] - bx, pts[j][1] - by) > shoulder.beyond]
        if going or up:
            balls = through.best_balls(eng, i, team, going, up, pts, vel, ball, opps, opp_pts,
                                       pressure, first)
    if not receivers and not balls:
        return []

    countering = mode is None and _countering(eng, team, bx)
    rules = eng.defs.choosing
    leans, reply = rules.leanings, eng.defs.worth.reply
    theirs = eng.att_pos(team, eng.outfield_indices(1 - team))[:, 0]
    now = float(threat(eng.defs.worth, bx, by, theirs))
    passes = rules.passes
    near, ahead, long, over, back = (float(np.interp(bx, passes.zones, each)) for each in (
        passes.near, passes.ahead, passes.long, passes.over, passes.back))
    if mode in ("throw", "kickoff"):
        near = passes.throws
    if mode == "throw":  # it goes in the air whichever way he throws it
        ahead = long = over = back = 0.0
    if countering:  # nobody waits for a better one
        ahead, back = max(ahead, 0.0), 0.0
    near -= leans.longer * directness
    # A good judge looks up the pitch first, and a poor one plays it back to be safe.
    judges = leans.ahead * (eng.judges(i, "decisions") - leans.usual) if mode is None else 0.0
    # None are offside from a throw-in, a goal kick or a corner.
    offside = np.zeros(len(pts), dtype=bool) if mode in (
        "throw", "long_throw", "corner", "goal_kick") else sees_offside(eng, i, pts[:, 0], bx, line)

    def pull(success: np.ndarray, value: np.ndarray, target: np.ndarray, length: np.ndarray,
             lofted: np.ndarray, gaps: np.ndarray | None = None) -> np.ndarray:
        # A pass that fails is lost where it fails, not at the passer's feet: a ball in the air
        # where it comes down, a ground pass on its way. So a long ball out of trouble risks the
        # ball far from our goal.
        lost_at = np.where(lofted[:, None], target, (target + ball) / 2)
        loss = loss_cost(eng.defs.worth, lost_at[:, 0], lost_at[:, 1])
        room = 1.0 if gaps is None else _room(eng, gaps)
        gains = success * (value * room - reply) - (1 - success) * loss
        gains += leans.risk * eng.role[i].on_ball.pass_risk * (value - now)
        forward = (target[:, 0] - bx) / 10
        result: np.ndarray = (gains / unit + passes.safe * success
                              - near * (clip(length, passes.closest, passes.far)
                                        - passes.usual) / 10
                              - passes.cramped * np.maximum(passes.closest - length, 0.0)
                              + np.where(lofted, long * np.maximum(length - passes.far, 0.0) / 10
                                         + over * np.maximum(forward - passes.over_from / 10, 0.0),
                                         ahead * np.maximum(forward, 0.0))
                              + back * np.maximum(-forward - 1.0, 0.0)
                              - passes.crowded * _in_the_middle(target)
                              + (leans.forward * directness + judges) * forward)
        if gaps is not None:
            space = passes.room
            result += asked.wary * passes.free * (clip(gaps, space.least, space.most)
                                                  - space.usual)
        if countering:  # the defence isn't set: get it forward while it's on
            result += breaks(eng, team) \
                * eng.defs.tactics.transition.counter_forward * np.maximum(forward, 0.0)
        return result

    options: list[Option] = []
    if receivers:
        target = np.array(points)
        length = np.maximum(norms(target - ball, axis=1), 1e-6)
        lofted = np.array(raised)
        success = estimate(eng, i, team, receivers, kinds, target, length, lofted,
                           ball, opps, opp_pts, pts, pressure, mode, first)
        value = threat(eng.defs.worth, target[:, 0], target[:, 1], theirs)
        crosses = np.array(kinds) == "cross"
        value = np.where(crosses, value * crossing.value, value)
        gaps = _gaps(target, opp_pts)
        pulls = pull(success, value, target, length, lofted, np.where(crosses, 99.0, gaps))
        up_high = np.flatnonzero(lofted & ~crosses & (target[:, 0] > bx))
        if mode in (None, "goal_kick", "free_kick") and len(up_high) and len(opps):
            # Up to somebody who'll win it, if that's what the side does.
            marker = norms(target[up_high, None, :] - opp_pts[None, :, :],
                           axis=2).argmin(axis=1)
            better = (eng.in_the_air[np.array(receivers)[up_high]]
                      - eng.in_the_air[opps[marker]])
            most = eng.defs.tactics.demands.header
            pulls[up_high] += asked.high + asked.heads * clip(better / 10, -most, most)
        if mode is None and crosses.any():
            # Whether he puts one in at all, and then which of them he aims for.
            # (The more he guesses, the less the pulls between them count: decide.)
            guess = _guesswork(eng, i, team, pressure)
            among = (pulls[crosses] - pulls[crosses].max()) / guess
            keen = rules.crosses.base + rules.crosses.per_10m * (bx - 90.0) / 10 \
                + rules.crosses.per_man * int(crosses.sum()) \
                + leans.crosses * eng.role[i].on_ball.cross_bias \
                + eng.effect(team, "width").crosses
            pulls[crosses] = keen + guess * (among - math.log(float(np.exp(among).sum())))
        for k, j in enumerate(receivers):
            if offside[j]:
                continue  # he sees the offside and doesn't play it
            options.append((float(pulls[k]), kinds[k],
                            PassOption(j, (float(target[k, 0]), float(target[k, 1])),
                                       bool(lofted[k]), float(success[k]))))
    if balls:
        target = np.array([b.target for b in balls])
        pulls = pull(np.array([b.success for b in balls]),
                     np.array([b.value for b in balls]) + reply, target,
                     norms(target - ball, axis=1), np.array([b.lofted for b in balls]))
        for k, b in enumerate(balls):
            if not offside[b.runner]:
                # Only a ball past their last line for a man on the run is a through ball.
                kind = "through" if b.target[0] > line - 1.0 and not b.standing else "pass"
                options.append((float(pulls[k]), kind,
                                PassOption(b.runner, b.target, b.lofted, b.success, b.seconds)))
    # A clearance is the last resort: heavy pressure close to our own goal. They'll have it back
    # more often than not, but a long way from there.
    away = rules.clearing
    if mode is None and bx < away.within and pressure > away.pressed:
        clear_to = (bx + away.length, clamp(by + eng.rng.normal(0, away.wide), 4, 64))
        kept = away.kept
        gains = kept * (float(threat(eng.defs.worth, *clear_to)) - reply) \
            - (1 - kept) * float(loss_cost(eng.defs.worth, *clear_to))
        options.append((gains / unit + passes.safe * kept + away.pull,
                        "clearance", PassOption(-1, clear_to, True, kept)))
    return options


def sees_offside(eng: "MatchEngine", i: int, xs: np.ndarray, ball_x: float,
                 line: float) -> np.ndarray:
    """Which of the men at ``xs`` (attacking frame) player ``i`` can see are offside, with the ball
    at ``ball_x``. Offside (Law 11) is judged on where a man is when the ball is played. He notices
    anyone offside by more than his blind spot, which good decision-makers keep small: only
    marginal ones slip past him (and the assistant referee flags them)."""
    blind = eng.defs.passing.offside_blind_spot * (1 - eng.judges(i, "decisions") / 100)
    result: np.ndarray = (xs > line + 0.3 + blind) & (xs > ball_x) & (xs > LENGTH / 2)
    return result


def _in_the_middle(target: np.ndarray) -> np.ndarray:
    """Which of these points (attacking frame) are in the box in front of goal?"""
    result: np.ndarray = (target[:, 0] > LENGTH - BOX_DEPTH) & (
        np.abs(target[:, 1] - MID_Y) < SIX_HALF)
    return result


def cross_to(eng: "MatchEngine", j: int, x: float, y: float,
              mode: str | None) -> tuple[float, float] | None:
    """Where a cross for ``j`` would be aimed (attacking frame), if he's one to aim for: at the
    spot he's going for in the box, as far towards it as he'll get in time."""
    run = eng.runs_in.get(j) if mode is not None else None
    if mode == "into_box" and run is None:
        return None
    if run is not None:  # a set piece: where he's to meet it
        return eng.to_att(int(eng.team_of[j]), *run)
    if mode is None and eng.intent[j] is Intent.BOX:
        sx, sy = eng.spot[j].tolist()
        gap = math.hypot(sx - x, sy - y)
        share = min(1.0, float(run_distance(eng, j, 1.5)) / max(gap, 1e-6))
        x, y = x + share * (sx - x), y + share * (sy - y)
    rules = eng.defs.passing.cross
    if mode is not None:
        x = min(x, LENGTH - rules.corner_out)
    if x > LENGTH - rules.deep and abs(y - MID_Y) < rules.across:
        return x, y
    return None


def _gaps(points: np.ndarray, opp_pts: np.ndarray) -> np.ndarray:
    """How far each of ``points`` is from the nearest of ``opp_pts``."""
    if not len(opp_pts):
        return np.full(len(points), math.inf)
    rel = points[:, None, :] - opp_pts[None, :, :]
    result: np.ndarray = np.sqrt((rel * rel).sum(axis=2)).min(axis=1)
    return result


def _room(eng: "MatchEngine", gaps: np.ndarray) -> np.ndarray:
    """How much of the worth of having the ball somewhere is left with the nearest opponent this
    far away (passing.yaml room)."""
    rules = eng.defs.passing.room
    result: np.ndarray = rules.tight + (1 - rules.tight) * np.minimum(gaps / rules.clear, 1.0)
    return result


_WAYS = np.radians(np.array([0.0, 20.0, -20.0, 45.0, -45.0, 80.0, -80.0]))  # round his line to goal


def _carry_options(eng: "MatchEngine", i: int, team: int, ball: np.ndarray,
                   pressure: float, unit: float) -> list[Option]:
    """Running with it: the best few ways he could go, from straight on to almost square, and
    standing over it. A way with room is almost free; one with a man in it is worth what the duel
    with him would be. Clean through, he keeps going until he's close enough to shoot."""
    bx, by = float(ball[0]), float(ball[1])
    role = eng.role[i]
    options: list[Option] = []
    toward_goal = by + (MID_Y - by) * (0.35 if bx > 70 else 0.1)
    # Keepers never challenge a carrier (duels.contest), so only outfield players are in his way.
    opps = eng.outfield_indices(1 - team)
    opp_pts = eng.att_pos(team, opps)
    dribble = duels.dribble_score(eng, i)
    angles = math.atan2(toward_goal - by, 8.0) + _WAYS
    aims = np.column_stack((clip(bx + 8.0 * np.cos(angles), 2.0, LENGTH - 2.0),
                            clip(by + 8.0 * np.sin(angles), 3.0, WIDTH - 3.0)))
    steps = aims - ball
    steps /= np.maximum(norms(steps, axis=1), 1e-6)[:, None]
    probes = ball + steps * 4.0
    rules = eng.defs.duels.carrying
    choosing = eng.defs.choosing
    carries, safe = choosing.carries, choosing.passes.safe
    clean = np.zeros(len(aims), dtype=bool)
    # What it gets him before he decides again, a second or so on, with whoever's near him now
    # still there.
    away = norms(opp_pts - ball, axis=1)
    near = float(np.min(away, initial=99.0))
    others = max(0, duels.crowd(eng, away))
    gets = ball + steps * rules.gains
    room = _room(eng, np.minimum(_gaps(gets, opp_pts), near + 1.0))
    value = threat(eng.defs.worth, gets[:, 0], gets[:, 1], opp_pts[:, 0]) * room
    if bx > LENGTH / 2:
        clean = through.clean_through(eng, aims, norms(aims - ball, axis=1)
                                      / eng.defs.passing.through.finish.runs,
                                      opps, opp_pts, ball)
        value = np.where(clean, np.maximum(value, through.prospect(eng, aims)), value)
    if len(opps):
        gaps = np.sqrt(((probes[:, None, :] - opp_pts[None, :, :]) ** 2).sum(axis=2))
        nearest = gaps.argmin(axis=1).tolist()
        blockers = gaps.min(axis=1).tolist()
    else:
        nearest, blockers = [0] * len(aims), [20.0] * len(aims)
    cost = float(loss_cost(eng.defs.worth, bx, by))
    reply = eng.defs.worth.reply
    past_him = _past_the_keeper(eng, i, team, gets)
    inside = carries.inside * _infield(carries.central, by, aims[:, 1])
    # With somebody at his shoulder he can lose it whichever way he goes.
    keeps = rules.keeps - rules.shadowed * (1 + others) * clamp(
        (rules.within - near) / (0.5 * rules.within), 0.0, 1.0)
    # On a break he runs at the space in front of them, flat out.
    breaking = _countering(eng, team, bx)
    go = eng.defs.tactics.transition.counter_runs * breaks(eng, team) \
        * np.maximum(gets[:, 0] - bx, 0.0) / 10 if breaking else np.zeros(len(aims))
    for n, blocker in enumerate(blockers):
        free = blocker > rules.clear
        p_keep = keeps  # open grass is almost free
        if not free:
            # Running at a defender: his chance of getting past, as the duel would settle it
            # (his dribbling against the defender's tackling), if he's right there, and more
            # like open grass the further he is from the way he's going.
            k = int(opps[nearest[n]])
            tackle = duels.tackle_score(eng, k, near_own_goal=probes[n, 0] > LENGTH - 35)
            past = float(_sigmoid((dribble - tackle) / 12 - eng.defs.duels.take_on_edge
                                  - eng.defs.duels.crowd.edge * others))
            wide_of = clamp((blocker - rules.met) / (rules.clear - rules.met), 0.0, 1.0)
            p_keep = past + (p_keep - past) * wide_of
        p_keep *= float(past_him[n])
        gains = p_keep * (float(value[n]) - reply) - (1 - p_keep) * cost
        at_him = blocker < rules.met
        pull = (gains / unit + safe * p_keep + carries.runs + carries.at_a_man * at_him
                + float(inside[n]) + float(go[n])
                + choosing.leanings.dribble * role.on_ball.dribble_bias)
        options.append((pull, "carry", CarryOption(
            (float(aims[n, 0]), float(aims[n, 1])),
            at_him or bool(clean[n]) or (breaking and free), at_him,
            rules.effort if free else rules.quicker)))
    options.sort(key=lambda option: -option[0])
    del options[3:]
    # Shielding: keep the ball and wait for support (not an option in the final third,
    # where standing still just lets the defence organise).
    if bx < 70:
        keep = 1 - 0.7 * pressure
        here = float(threat(eng.defs.worth, bx, by, opp_pts[:, 0])) * float(
            _room(eng, np.array([near]))[0]) - reply
        gains = keep * here - (1 - keep) * cost
        options.append((gains / unit + safe * keep + carries.waits, "carry",
                        CarryOption((bx, by), False)))
    return options


def _for_a_better_shot(eng: "MatchEngine", i: int, team: int, ball: np.ndarray,
                       options: list[Option], xg: float) -> list[Option]:
    """With a shot worth ``xg`` on, ``i`` takes it on only for a better one: each way he could go is
    worth no more than the shot at the end of it, if he still has it by then."""
    at_once, better = eng.defs.choosing.carries.in_range.later
    result: list[Option] = []
    for pull, kind, payload in options:
        way = np.array(payload.target) - ball if isinstance(payload, CarryOption) else ball * 0
        far = float(norm(way))
        if far > 1e-6:
            spot = ball + way * min(1.0, eng.defs.duels.carrying.gains / far)
            x, y = spot.tolist()
            there = shot_chance(eng, i, team, x, y).xg * float(
                _past_the_keeper(eng, i, team, spot[None])[0])
            pull = min(pull, _shot_pull(eng, i, team, x, y, max(there, 1e-3))
                       - at_once - better * xg)
        result.append((pull, kind, payload))
    return result


def _past_the_keeper(eng: "MatchEngine", i: int, team: int, spots: np.ndarray) -> np.ndarray:
    """How likely ``i`` is to still have the ball at each of ``spots``, for all their keeper can do:
    the closer he takes it to him in his box, the surer he goes down at his feet."""
    keeper = eng.keeper(1 - team)
    if keeper is None or eng.t < eng.tackle_ready[keeper] or float(
            spots[:, 0].max()) < LENGTH - BOX_DEPTH:
        return np.ones(len(spots))
    rules = eng.defs.duels.smothers
    away = norms(spots - eng.att_points(team, eng.pos[[keeper]])[0], axis=1)
    near = clip(1 - (away - rules.reach) / rules.sees, 0.0, 1.0)
    result: np.ndarray = 1 - near * (rules.fouls + duels.smother_chance(eng, keeper, i))
    return result


# --- passes ----------------------------------------------------------------------------


def pass_error(eng: "MatchEngine", team: int, skill: Any, pressure: float, fatigue: float,
               distance: Any, lofted: Any, composure: float, crowd: bool = True,
               first_touch: float | None = None, still: bool = False) -> tuple[Any, Any]:
    """How far a pass can go astray: the spread of its direction (radians) and of its length
    (a fraction of it), from the passer's skill, pressure (and his composure under it),
    fatigue, the distance, the ball's flight, the tempo and the crowd (passing.yaml
    ``execution``). A ball in the air goes astray more with distance than one on the ground, and
    one played first time (``first_touch``: his rating for it) more than one he has controlled.
    A ``still`` one, at a restart, goes less astray than any.
    One model for the pass itself and for the passer's estimate of it (which leaves out the
    crowd: that's stress he doesn't allow for). Works on single passes and on arrays alike."""
    ex = eng.defs.passing.execution
    calm = (1 - ex.composure) + ex.composure * 2 * (1 - composure / 100)
    beyond = np.maximum(0.0, distance - 15)
    spread = (ex.base + ex.skill * (1 - skill / 100) ** ex.curve + ex.pressure * pressure * calm
              + ex.fatigue * fatigue + (ex.per_metre + ex.lofted_per_metre * lofted) * beyond
              + ex.lofted * lofted)
    # Hurried passes go astray more, the less calm he is.
    spread = spread * (1 + eng.effect(team, "tempo").hurry * _rushed(eng, composure))
    if first_touch is not None:
        spread = spread * (1 + ex.first_time * put_off(eng, first_touch))
    if crowd:
        home = eng.defs.home_advantage
        spread = spread * eng.venue_bias(team, home.crowd.execution * eng.crowd * pressure)
        if home.familiarity.execution:
            spread = spread * eng.venue_bias(team, home.familiarity.execution)
    if still:
        spread = spread * ex.still
    length_spread = (ex.length_skill * (1.2 - skill / 100)
                     + (ex.length_per_metre + ex.lofted_length_per_metre * lofted) * distance)
    return spread, length_spread


def mishits(eng: "MatchEngine", skill: Any, pressure: float, composure: float,
            lofted: Any) -> Any:
    """How often a passer gets one badly wrong: it goes astray ``mishits.worse`` times as far as
    his passes do. More often with less skill, with an opponent on him (his composure decides
    what that costs) and with a ball in the air."""
    ex = eng.defs.passing.execution
    calm = (1 - ex.composure) + ex.composure * 2 * (1 - composure / 100)
    chance = ex.mishits.chance * ((120.0 - skill) / 50.0) ** 2
    chance = chance * (1 + ex.mishits.pressure * pressure * calm) * (1 + ex.mishits.lofted * lofted)
    return clip(chance, 0.0, 0.5)


def strikes_it_right(eng: "MatchEngine", wrong: Any, wide: Any, long: Any, aside: Any,
                     along: Any) -> Any:
    """The chance a pass lands near enough to where it was meant to for its man to adjust to it:
    within ``aside`` m to either side and ``along`` m short or long, when it goes ``wide`` and
    ``long`` m astray (its spreads), and ``wrong`` of them are badly struck."""
    worse = eng.defs.passing.execution.mishits.worse
    side = aside / (SQRT2 * np.maximum(wide, 1e-6))
    way = along / (SQRT2 * np.maximum(long, 1e-6))
    return (1 - wrong) * erf(side) * erf(way) + wrong * erf(side / worse) * erf(way / worse)


def pass_skill(eng: "MatchEngine", i: int, kind: str, distance: float) -> float:
    """How well player ``i`` strikes a ball of this ``kind`` over this ``distance``."""
    rules = eng.defs.passing.execution
    if kind == "throw":
        return rules.throw_in
    if kind == "cross":
        return eng.skill(i, {"throw_in": "long_throw", "corner": "corner"}.get(
            eng.taking_restart or "", "cross"))
    if eng.group[i] is PositionGroup.GK:
        if eng.in_hands and distance <= rules.keeper_throws:
            return eng.skill(i, "keeper_throw")
        return eng.skill(i, "keeper_kick" if distance > rules.long else "keeper_pass")
    length = "long" if distance > rules.long else "short"
    return eng.skill(i, f"{'through' if kind == 'through' else 'pass'}_{length}")


def through_skill(eng: "MatchEngine", i: int, distance: Any) -> Any:
    """``pass_skill`` for through balls over all these distances at once."""
    rules = eng.defs.passing.execution
    near, throws = rules.long, max(rules.long, rules.keeper_throws)
    return np.where(distance <= near, pass_skill(eng, i, "through", near), np.where(
        distance <= throws, pass_skill(eng, i, "through", throws),
        pass_skill(eng, i, "through", throws + 1.0)))


def ground_pace(eng: "MatchEngine", target_x: Any, ball_x: float, distance: Any) -> Any:
    """m/s a pass along the ground reaches its man at. Towards our own goal it's played softly;
    further out, longer passes are struck to arrive with more pace (passing.yaml ``pace``)."""
    pace = eng.defs.passing.pace
    return np.where((target_x < pace.back_zone) & (target_x < ball_x), pace.arrive_back,
                    pace.arrive + pace.arrive_per_metre * distance)


def flight_time(eng: "MatchEngine", distance: Any) -> Any:
    """Seconds a ball played in the air over ``distance`` takes to come down."""
    rules = eng.defs.passing.flight
    return clip(rules.base + distance / rules.pace, rules.least, rules.most)


def _take_chance(eng: "MatchEngine", interceptions: Any, anticipation: Any, away: Any,
                 speed: Any, lofted: Any, scale: Any = None) -> Any:
    """An opponent's chance of taking a pass within his reach: his interceptions and
    anticipation, how far from its path he is (``away``, as a share of his reach), its pace, and
    whether it's in the air. A ball going slowly past him is his more often than not. ``scale``
    is how readily: intercept_scale, or more for the man who has gone to cut it out. One model for
    the ball (resolve_loose_or_pass) and the passer's estimate."""
    p = 0.18 + 0.4 * interceptions / 100 + 0.1 * anticipation / 100
    p = p * np.exp(-((away / eng.defs.passing.in_its_way) ** 2))
    p = p * (eng.defs.passing.intercept_scale if scale is None else scale)
    p = p * clip(1.2 - speed / 25, 0.4, 1.0)
    slow = eng.defs.passing.slow_ball
    share = clip((slow.fast - speed) / (slow.fast - slow.slow), 0.0, 1.0)
    p = p + share * np.maximum(0.0, slow.takes * np.sqrt(np.maximum(0.0, 1 - away)) - p)
    return np.where(lofted, p * 0.7, p)


def average_take(eng: "MatchEngine", speed: np.ndarray, scale: float | np.ndarray) -> np.ndarray:
    """An average defender's chance of taking a ball that comes right to him at ``speed``."""
    result: np.ndarray = _take_chance(eng, 65.0, 65.0, 0.0, speed, False, scale)
    return result


def estimate(eng: "MatchEngine", i: int, team: int, receivers: list[int], kinds: list[str],
             target: np.ndarray, length: np.ndarray, lofted: np.ndarray, ball: np.ndarray,
             opps: np.ndarray, opp_pts: np.ndarray, pts: np.ndarray, pressure: float,
             mode: str | None = None, first: bool = False) -> np.ndarray:
    """The passer's estimate of each pass: nobody cuts it out on the way (lanes.taken, as it
    will be played) or gets up under one in the air, he strikes it well enough, and the man it's
    for gets to it and gets it under control with whoever is closing him down."""
    rules, control = eng.defs.passing, eng.defs.passing.control
    unit = (target - ball) / length[:, None]
    friction = eng.roll_friction
    arrives = ground_pace(eng, target[:, 0], float(ball[0]), length)
    struck = np.sqrt(arrives**2 + 2 * friction * length)
    flight = flight_time(eng, length)
    seconds = np.where(lofted, flight, (struck - arrives) / friction)
    cross = np.array([kind == "cross" for kind in kinds])
    clear = np.ones(len(target))
    marker = closes = np.full(len(target), 20.0)
    if len(opps):
        ground, raised = np.flatnonzero(~lofted), np.flatnonzero(lofted & ~cross)
        if len(ground):
            slows = (struck[ground, None] ** 2
                     - 2 * friction * length[ground, None] * _LANE[None, :])
            times = (struck[ground, None] - np.sqrt(slows)) / friction
            clear[ground] = np.prod(1 - lanes.taken(
                eng, team, ball, unit[ground], struck[ground], times, target[ground], opps,
                opp_pts), axis=1)
        way = target[:, None, :] - opp_pts[None, :, :]
        gaps = norms(way, axis=2)
        going = eng.vel[opps] * eng.attack_dir[team]
        pace = (way * going).sum(axis=2) / np.maximum(gaps, 1e-6)  # each is on his way already
        runs = run_distance(eng, opps[None, :], seconds[:, None] - eng.reads_pass[opps][None, :],
                            pace)
        marker = gaps.min(axis=1)
        reaching = np.maximum(0.0, gaps - rules.estimate.closing * runs)
        closes = reaching.min(axis=1)
        marked = _marker_factor(eng, opps[reaching.argmin(axis=1)])  # by whom
        if len(raised):  # it can hit a man on its way up, and with one under it it's a header
            hit = np.prod(1 - lanes.blocked(
                eng, ball, unit[raised], length[raised] / flight[raised], target[raised], opps,
                opp_pts), axis=1)
            there = _sigmoid((runs[raised] + rules.estimate.under - gaps[raised])
                             / rules.through.scale)
            clear[raised] = hit * (1 - np.max(there, axis=1) * (1 - rules.through.header))
        if cross.any():  # a cross is blocked at his foot, or not at all, and then it's a fight
            near_him = eng.att_pos(team, eng.outfield_indices(1 - team))
            clear[cross] = 1.0 if mode is not None else 1 - eng.defs.defending.cross_block.chance \
                * lanes.at_his_foot(eng, ball, unit[cross], near_him).any(axis=1)
    touch = np.array([_touch(eng, j) for j in receivers])
    close = clip(1 - closes / control.pressure_radius, 0.0, 1.0)
    most = np.where(lanes.into_box(target), rules.box.marked, control.pressure_penalty)
    keeps = np.maximum(control.least,
                       (1 - slips(eng, touch))
                       * (1 - most * close * marked * put_off(eng, touch)))
    free, pressed = rules.estimate.regather  # a heavy touch he gets back
    keeps = keeps + (1 - keeps) * (free + (pressed - free) * close)
    skill = np.array([pass_skill(eng, i, "throw" if mode == "throw" else kind, float(far))
                      for kind, far in zip(kinds, length, strict=True)])
    spread, length_spread = pass_error(
        eng, team, skill, pressure, 1 - float(eng.stamina[i]), length, lofted,
        eng.a(i, "composure"), crowd=False,
        first_touch=eng.a(i, "first_touch") if first else None,
        still=mode in ("corner", "free_kick", "into_box", "goal_kick", "kickoff"))
    struck_right = strikes_it_right(
        eng, mishits(eng, skill, pressure, eng.a(i, "composure"), lofted),
        length * spread, length * length_spread,
        CONTROL_RADIUS + rules.estimate.bends * seconds,
        CONTROL_RADIUS + rules.estimate.adjusts * seconds)
    # With room round him he gets to one that isn't.
    clear_by, gets = rules.estimate.strays
    struck_right += (1 - struck_right) * gets * clip(closes / clear_by, 0.0, 1.0)
    speed = np.array([eng.max_speed[j] for j in receivers]) * 0.9
    gap = norms(np.array([pts[j] for j in receivers]) - target, axis=1)
    reaches = np.exp(-np.maximum(0.0, gap - speed * seconds) / 2.5)
    # A cross is a fight for it in the box.
    contest = np.where(cross, 0.5 + 0.5 * _sigmoid((marker - gap + 1.0) * 0.8), 1.0)
    success: np.ndarray = clip(clear * keeps * struck_right * reaches * contest, 0.02, 0.98)
    return success


def start_pass(eng: "MatchEngine", i: int, j: int, target: tuple[float, float], lofted: bool,
               kind: str, pressure: float = 0.0, estimate: float = 1.0,
               seconds: float | None = None, first: bool = False, strays: float = 1.0,
               arrives: float | None = None) -> None:
    """Player ``i`` plays it to ``j``. ``strays``: x how far off it goes, and ``arrives``: how fast
    it's to get there (m/s), for somebody who has aimed it himself (own_man.py)."""
    team = int(eng.team_of[i])
    bx, by = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    tx, ty = target
    distance = max(math.hypot(tx - bx, ty - by), 0.5)
    skill = pass_skill(eng, i, kind if seconds is None else "through", distance)
    fatigue = 1 - float(eng.stamina[i])
    spread, length_spread = pass_error(
        eng, team, skill, pressure, fatigue, distance, lofted, eng.a(i, "composure"),
        first_touch=eng.a(i, "first_touch") if first else None,
        still=eng.taking_restart not in (None, "throw_in"))
    spread, length_spread = strays * spread, strays * length_spread
    if strays == 1.0 and eng.rng.random() < mishits(
            eng, skill, pressure, eng.a(i, "composure"), lofted):
        spread *= eng.defs.passing.execution.mishits.worse
        length_spread *= eng.defs.passing.execution.mishits.worse
    angle_error = eng.rng.normal(0, spread)
    length_error = clamp(eng.rng.normal(1.0, length_spread), 0.5, 1.6)
    angle = math.atan2(ty - by, tx - bx) + angle_error
    reach = distance * length_error
    ax, ay = bx + math.cos(angle) * reach, by + math.sin(angle) * reach
    aim = np.array(eng.to_pitch(team, ax, ay))
    direction = aim - eng.ball
    direction /= max(float(norm(direction)), 1e-6)
    if lofted:
        flight = float(flight_time(eng, reach))
        way, up = direction * reach / flight, 9.81 * flight / 2
    else:
        # One for a man to run on to is weighted to get there when he does.
        arrive = arrives if arrives is not None else _hits_it(
            eng, i, team, (bx, by), (tx, ty), distance)
        struck = (math.sqrt(arrive**2 + 2 * eng.roll_friction * reach) if seconds is None
                  else reach / seconds + eng.roll_friction * seconds / 2)
        way, up = direction * min(struck, eng.defs.passing.pace.hardest), 0.0
    on_its_way(eng, i, j, (float(aim[0]), float(aim[1])), way, up, 0.1 if lofted else 0.0,
               kind=kind, lofted=lofted, intended=eng.to_pitch(team, tx, ty), length=distance,
               estimate=estimate, run_on=seconds is not None, first=first)
    if kind == "cross" and eng.taking_restart is None and _cross_blocked(eng, team, direction):
        return
    passer = eng.players[i].player.short_name
    if kind == "through" and j >= 0:
        plays = "lifts it over the top" if lofted else "slides it through"
        eng.commentate(team, f"{passer} {plays} for {eng.players[j].player.short_name}", gap=2.0)
    elif kind == "cross":
        eng.commentate(team, f"{passer} whips a cross into the box", gap=2.0)
    elif kind == "clearance":
        eng.commentate(team, f"{passer} clears the danger", gap=4.0)
    if j >= 0:
        check_offside(eng, i, j, team, bx)


def _hits_it(eng: "MatchEngine", i: int, team: int, ball: tuple[float, float],
             target: tuple[float, float], distance: float) -> float:
    """How fast (m/s) player ``i``'s pass along the ground is to reach its man. Some are drilled and
    some rolled (passing.yaml ``pace.varies``); with somebody who might cut it out, he picks the
    better of two ways of hitting it, if he sees the danger."""
    rules = eng.defs.passing.pace
    friction = eng.roll_friction
    ways = float(ground_pace(eng, target[0], ball[0], distance)) * np.exp(
        rules.varies * eng.rng.normal(size=2))
    ways = np.minimum(ways, math.sqrt(max(rules.hardest**2 - 2 * friction * distance, 1.0)))
    opps = eng.team_indices(1 - team)
    blind, sharp = rules.sees_danger
    sees_it = eng.rng.random() < blind + (sharp - blind) * eng.judges(i, "decisions") / 100
    if not len(opps) or not sees_it:
        return float(ways[0])
    struck = np.sqrt(ways**2 + 2 * friction * distance)
    times = (struck[:, None] - np.sqrt(
        struck[:, None] ** 2 - 2 * friction * distance * _LANE[None, :])) / friction
    start, end = np.array(ball), np.tile(target, (2, 1))
    cut = 1 - np.prod(1 - lanes.taken(
        eng, team, start, (end - start) / distance, struck, times, end, opps,
        eng.att_pos(team, opps)), axis=1)
    return float(ways[1] if cut[0] - cut[1] > rules.safer_by else ways[0])


def on_its_way(eng: "MatchEngine", i: int, j: int, aim: tuple[float, float], way: np.ndarray,
               up: float, height: float, *, kind: str, lofted: bool,
               intended: tuple[float, float], length: float, estimate: float = 1.0,
               run_on: bool = False, first: bool = False, headed: bool = False) -> None:
    """The ball leaves player ``i`` for ``j`` (-1 for nobody): it goes ``way`` (m/s) and ``up``
    from ``height``, and comes down at ``aim``."""
    team = int(eng.team_of[i])
    x, _ = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    eng.ball_v = way
    eng.ball_vz = up
    eng.ball_z = height
    eng.owner = -1
    eng.state = "pass"
    eng.last_touch = i
    eng.carry_target = None
    meant = (float(intended[0]), float(intended[1]))
    into_box = in_box(*eng.to_att(team, *meant))
    read_at = eng.t + (_read_delay(eng, j) if j >= 0 else 0.0)
    eng.pass_info = PassInfo(i, j, aim, lofted, kind, tried={i}, estimate=estimate,
                             restart=eng.taking_restart, intended=meant, read_at=read_at,
                             run_on=run_on, at=eng.t, into_box=into_box)
    eng.emit("pass", team, i, kind=kind, lofted=lofted, estimate=round(estimate, 3),
             length=round(length, 1), xa=round(x, 1), receiver=j, restart=eng.taking_restart,
             first=first, headed=headed)
    if kind != "clearance":
        eng.stats[team].passes += 1
        eng.lines[eng.players[i].player_id].passes += 1
        if eng.possessions and eng.possessions[-1].team == team:
            eng.possessions[-1].passes += 1
    if j >= 0:
        # He sets off for where the pass was meant to go; he reads its real path only after
        # his read delay (behaviours._meet_ball).
        eng.target[j] = meant
        eng.urgent[j] = True


def _cross_blocked(eng: "MatchEngine", team: int, direction: np.ndarray) -> bool:
    """A defender close to a cross's line as it's struck may get something on it: behind for a
    corner, out for a throw-in, or loose."""
    rules = eng.defs.defending.cross_block
    opps = eng.outfield_indices(1 - team)
    if not len(opps):
        return False
    near = np.flatnonzero(lanes.at_his_foot(eng, eng.ball, direction[None, :], eng.pos[opps])[0])
    if not len(near):
        return False
    k = int(opps[near[np.argmin((eng.pos[opps[near]] - eng.ball) @ direction)]])
    chance = rules.chance + rules.per_point * (eng.a(k, "def_positioning") - 60.0)
    if eng.rng.random() >= chance:
        return False
    roll = float(eng.rng.random())
    how = "corner" if roll < rules.corner else "throw" if roll < rules.corner + rules.throw \
        else "loose"
    eng.emit("cross_block", 1 - team, k, how=how)
    eng.pass_info = None
    eng.last_touch = k
    x, y = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    if how == "corner":
        eng._announce("corner", team, f"{eng.players[k].player.short_name} blocks the cross: "
                                      f"corner to {eng.sheets[team].name}")
        _behind(eng, team)
        return True
    if how == "throw":
        eng.award_restart("throw_in", team, eng.to_pitch(
            team, min(x, LENGTH - 1.0), 0.0 if y < MID_Y else WIDTH))
        return True
    angle = math.atan2(-float(direction[1]), -float(direction[0])) + float(
        eng.rng.normal(0, rules.turns))
    runs_loose(eng, k, np.array([math.cos(angle), math.sin(angle)])
               * float(eng.rng.uniform(*rules.comes_off)), up=float(eng.rng.uniform(*rules.lift)),
               height=0.1)
    return True


def _read_delay(eng: "MatchEngine", j: int) -> float:
    """Seconds before receiver ``j`` has read where a pass is really going: quicker with better
    anticipation (passing.yaml ``control.read_delay``, best to worst)."""
    best, worst = eng.defs.passing.control.read_delay
    return worst - (worst - best) * eng.judges(j, "anticipation") / 100


def check_offside(eng: "MatchEngine", i: int, j: int, team: int, ball_x: float) -> None:
    rx, ry = eng.to_att(team, float(eng.pos[j, 0]), float(eng.pos[j, 1]))
    opp_pts = eng.att_pos(team, eng.team_indices(1 - team))
    info = eng.pass_info
    if info is not None and (info.kind == "throw" or info.restart in NO_OFFSIDE):
        return  # no offside from a throw-in, goal kick or corner (Law 11)
    line = offside_line(opp_pts, ball_x)
    if rx > line + 0.3 and rx > ball_x and rx > 52.5:
        eng.stats[team].offsides += 1
        # Measurement only: which pass, from which restart, to a runner or a man standing there.
        eng.emit("offside", team, j, pass_kind=info.kind if info is not None else None,
                 restart=info.restart if info is not None else None,
                 running=eng.intent[j].forward, margin=round(rx - line, 2))
        eng._announce("offside", team, f"Offside: {eng.players[j].player.name}")
        eng.award_restart("free_kick", 1 - team, (float(eng.pos[j, 0]), float(eng.pos[j, 1])),
                          "offside")


def resolve_loose_or_pass(eng: "MatchEngine") -> None:
    info = eng.pass_info
    if info is not None and info.kind == "cross" and aerial.cross(eng, info):
        return
    if info is not None and info.lofted and info.kind in ("pass", "through") \
            and aerial.high_ball(eng, info):
        return
    keeping = eng.defs.defending.keeper
    over_heads = eng.ball_z > TOUCH_HEIGHT
    if eng.ball_z > max(TOUCH_HEIGHT, keeping.hands):
        return
    distances = _path_distance(eng)
    if not _within_reach(eng, distances):
        _stops(eng, info)
        return
    path = np.array(distances)
    reach = np.full(len(path), 0.0 if over_heads else CONTROL_RADIUS)
    for side in (0, 1):
        keeper = eng.keeper(side)
        his_feet = info is not None and info.kind != "clearance" \
            and int(eng.team_of[info.passer]) == side  # his own side's pass (Law 12)
        if keeper is not None and not his_feet and in_own_box(
                *eng.to_att(side, float(eng.ball[0]), float(eng.ball[1]))):
            reach[keeper] = KEEPER_REACH
    unread = np.zeros(len(path), dtype=bool)
    if info is not None:  # an opponent who hasn't read it yet only has it hit him
        unread = (eng.team_of != eng.team_of[info.passer]) & (
            eng.t - info.at < eng.reads_pass)
        ahead = (eng.pos - eng.prev_ball) @ eng.ball_v > 0.1 * float(norm(eng.ball_v))
        blocks = eng.defs.passing.box if info.into_box else eng.defs.passing.blocked
        reach[unread] = np.where(ahead[unread] & (not over_heads), blocks.reach, 0.0)
        if info.receiver >= 0 and _on_course(eng, info):  # his team-mates leave it for him
            others = eng.team_of == eng.team_of[info.passer]
            others[info.receiver] = False
            if own_man.playing(eng, eng.own.i if eng.own is not None else -1):
                others[eng.own.i] = False  # type: ignore[union-attr]  # (it's his to say)
            if not chase.going_in(eng, int(eng.team_of[info.passer])):  # but not into their own net
                reach[others] = 0.0
    else:  # nobody can play a ball that has only just come off somebody
        reach[eng.t - eng.loose_at < eng.reads_loose] = 0.0
    if eng.own is not None and eng.own.on and not over_heads:
        me = eng.own.i
        reach[me] = eng.defs.own_man.touches.his
        if info is not None and eng.team_of[me] != eng.team_of[info.passer] \
                and eng.t - info.at < eng.defs.own_man.touches.sees:
            reach[me] = 0.0  # it's gone by him before he could move a foot
        unread[me] = False
    # A player whose heavy touch has just got away from him can't touch it again yet.
    near = np.flatnonzero(eng.active & (path < reach) & (eng.touch_ready <= eng.t))
    if len(near):
        order = near[np.argsort(path[near])]
        speed = float(norm(eng.ball_v))
        for c in (int(x) for x in order):
            away = min(1.0, float(path[c] / reach[c]))
            if info is not None and c in info.tried:
                continue
            if info is not None and unread[c]:
                if info.kind == "cross":
                    continue  # blocked as it was struck, or not at all (_cross_blocked)
                info.tried.add(c)
                if eng.rng.random() < blocks.chance:
                    _blocked(eng, c)
                    return
                continue
            floor = TAKE_FLOOR  # an opponent in reach always has some chance of a pass
            keeper_home = eng.group[c] is PositionGroup.GK and in_own_box(
                *eng.to_att(int(eng.team_of[c]), float(eng.ball[0]), float(eng.ball[1])))
            if info is not None:
                info.tried.add(c)  # he gets one go at it
                same = eng.team_of[c] == eng.team_of[info.passer]
                # Keepers gather balls in their own box almost every time; but one from his own
                # side he has to play with his feet (Law 12).
                if keeper_home and not (same and info.kind != "clearance"):
                    if eng.rng.random() < gathers(eng, c):
                        _take(eng, c, info)
                    else:
                        _spills(eng, c, info)
                    return
                if not same and _comes_out_for(eng, c):
                    _take(eng, c, info)
                    return
                if same:
                    first_touch(eng, c, info)
                    return
                else:
                    rules = eng.defs.passing
                    goes = c == eng.shapes[int(eng.team_of[c])].cuts_out
                    scale = rules.box.cuts if info.into_box else rules.intercept_scale
                    p = float(_take_chance(
                        eng, eng.a(c, "interceptions"), eng.a(c, "anticipation"), away,
                        speed, info.lofted, max(scale, rules.goes_for_it) if goes else scale))
                    floor *= scale  # the scale covers it too
            else:
                same = False
                loose = eng.defs.passing.loose_ball
                p = 0.55 + 0.35 * eng.a(c, "first_touch") / 100
                p *= clip((loose.wild - speed) / (loose.wild - loose.calm), loose.least, 1.0)
                if keeper_home:
                    p = 0.95
                elif _comes_out_for(eng, c):
                    p = 1.0
            p = max(p, own_man.reaches(eng, c, float(path[c])) * (info is not None or c == (
                eng.own.i if eng.own is not None else -1)))
            if eng.rng.random() < max(floor if info is not None else 0.0, p):
                if info is not None and not same and info.kind != "clearance" \
                        and not _keeps_it(eng, c, away):
                    _gets_something_on_it(eng, c, info)
                else:
                    _take(eng, c, info)
                return
    _stops(eng, info)


def _stops(eng: "MatchEngine", info: PassInfo | None) -> None:
    """A pass nobody has got to that has all but stopped rolling is anybody's."""
    if eng.state == "pass" and float(norm(eng.ball_v)) < 1.0 and eng.ball_z <= 0:
        eng.state = "loose"
        eng.stopped_pass = (info, eng.t) if info is not None else None
        eng.pass_info = None


def _within_reach(eng: "MatchEngine", distances: list[float]) -> bool:
    """Could anybody get to a ball that has come this near to each player? Most of the time
    nobody can, and there's no more to work out."""
    nearest = min(distances)
    if nearest >= KEEPER_REACH:
        return False
    rules = eng.defs.passing
    return nearest < max(CONTROL_RADIUS, rules.blocked.reach, rules.box.reach) or any(
        keeper is not None and distances[keeper] < KEEPER_REACH
        for keeper in (eng.keeper(0), eng.keeper(1)))


def gathers(eng: "MatchEngine", keeper: int) -> float:
    """How often a keeper gets hold of a ball within his reach in his own box."""
    return 0.93 + 0.06 * eng.a(keeper, "gk_handling") / 100


def _comes_out_for(eng: "MatchEngine", c: int) -> bool:
    """Is ``c`` a keeper out of his box for this ball, and does he get to it? Nearly always."""
    if eng.group[c] is not PositionGroup.GK or not eng.urgent[c]:
        return False
    least, most = eng.defs.defending.keeper.gets
    return bool(eng.rng.random() < least + (most - least) * eng.a(c, "gk_rushing_out") / 100)


def _spills(eng: "MatchEngine", c: int, info: PassInfo) -> None:
    """The keeper gets his hands to it and can't hold it: it drops in front of him."""
    team = int(eng.team_of[c])
    if int(eng.team_of[info.passer]) != team:
        _won_off_them(eng, c, info)
    rules = eng.defs.defending.keeper.spills
    angle = float(eng.rng.normal(0, rules.turns))
    runs_loose(eng, c, np.array([math.cos(angle) * eng.attack_dir[team], math.sin(angle)])
               * float(eng.rng.uniform(*rules.pace)), height=0.5)
    eng.stopped_pass = None
    eng.touch_ready[c] = eng.t + eng.defs.passing.control.retouch_lockout
    eng.emit("heavy_touch", team, c)


def _on_course(eng: "MatchEngine", info: PassInfo) -> bool:
    """Is a pass still on its way to where it was going, and not there yet?"""
    left = np.array(info.target) - eng.ball
    return float(left @ eng.ball_v) > eng.defs.passing.target_area * float(norm(eng.ball_v))


def _touch(eng: "MatchEngine", i: int) -> float:
    """Player ``i``'s first touch: a keeper's is the rating for playing with his feet."""
    return eng.a(i, "gk_kicking" if eng.group[i] is PositionGroup.GK else "first_touch")


def slips(eng: "MatchEngine", first_touch: Any) -> Any:
    """How often a player with this first touch miscontrols a ball with nobody near him."""
    return eng.defs.passing.control.slips * ((120.0 - first_touch) / 50.0) ** 2


def put_off(eng: "MatchEngine", first_touch: Any) -> Any:
    """How much of what an opponent on him, or no time, costs a touch a player with this
    ``first_touch`` pays: 1 for an average one."""
    poor, good = eng.defs.passing.control.pressure_touch
    return poor + (good - poor) * first_touch / 100


def first_touch(eng: "MatchEngine", c: int, info: PassInfo) -> None:
    """Player ``c`` takes a pass from his own side, or miscontrols it: his first touch, how hard
    it comes at him, and whoever is on him."""
    touch = _touch(eng, c)
    p = 1 - float(slips(eng, touch))
    if c != info.receiver:
        p *= eng.defs.passing.control.teammate
    familiar = eng.defs.home_advantage.familiarity.control
    if familiar:  # at home a little surer, away a little less (2 - the bias)
        p *= 2 - eng.venue_bias(int(eng.team_of[c]), familiar)
    p *= 1 - max(0.0, float(norm(eng.ball_v)) - 15) / 30
    p *= 1 - _touch_pressure(eng, c, info.into_box) * put_off(eng, touch)
    info.tried.add(c)  # one touch: a miscontrol leaves the ball loose
    if eng.rng.random() < max(eng.defs.passing.control.least, p):
        _take(eng, c, info)
    else:
        _heavy_touch(eng, c, info)


def runs_loose(eng: "MatchEngine", by: int, way: np.ndarray, up: float = 0.0,
               height: float = 0.0) -> None:
    """The ball comes off player ``by`` and is anybody's, once they've seen where it's going
    (defending.yaml ``reading.loose``)."""
    eng.ball_v = way
    eng.ball_vz = up
    eng.ball_z = height
    eng.last_touch = by
    eng.owner = -1
    eng.state = "loose"
    eng.pass_info = None
    eng.loose_at = eng.t
    eng.rebound = False


def _comes_off(eng: "MatchEngine", c: int, turned: float, spread: float, pace: float) -> None:
    """The ball comes off player ``c`` and runs loose: ``turned`` from the way it was going, give
    or take ``spread`` (radians), at ``pace`` (m/s); or out, near a touchline."""
    if goes_out(eng, c):
        return
    angle = (math.atan2(float(eng.ball_v[1]), float(eng.ball_v[0])) + turned
             + float(eng.rng.normal(0, spread)))
    runs_loose(eng, c, np.array([math.cos(angle), math.sin(angle)]) * pace)


def goes_out(eng: "MatchEngine", c: int) -> bool:
    """A ball that comes off player ``c`` near a touchline often runs out over it, whether he
    meant it to or not (passing.yaml ``touchline``). True if this one does."""
    rules = eng.defs.passing.touchline
    y = float(eng.ball[1])
    away = max(min(y, WIDTH - y), 0.0)
    if eng.rng.random() >= rules.share * math.exp(-away / rules.falls):
        return False
    pace = math.sqrt(2 * eng.roll_friction * away) + float(eng.rng.uniform(*rules.pace))
    angle = (-math.pi / 2 if y < MID_Y else math.pi / 2) + float(eng.rng.normal(0, rules.turns))
    runs_loose(eng, c, np.array([math.cos(angle), math.sin(angle)]) * pace)
    return True


def _blocked(eng: "MatchEngine", c: int) -> None:
    """A pass struck straight at opponent ``c`` comes off him, back or to one side."""
    rules = eng.defs.passing.blocked
    _comes_off(eng, c, math.pi, rules.turns, float(eng.rng.uniform(*rules.comes_off)))
    eng.touch_ready[c] = eng.t + eng.defs.passing.control.retouch_lockout
    eng.emit("pass_block", int(eng.team_of[c]), c)


def _keeps_it(eng: "MatchEngine", c: int, away: float) -> bool:
    """Does opponent ``c``, getting to a pass, bring it under control? Less often the further he
    had to stretch for it (``away``, 0 to 1) and the worse his first touch. (Near a touchline
    it often runs out first: _gets_something_on_it.)"""
    stretched, square = eng.defs.passing.cut_out.keeps
    chance = stretched + (square - stretched) * math.sqrt(1 - away)
    return bool(eng.rng.random() < chance * (0.3 + eng.a(c, "first_touch") / 100))


def _gets_something_on_it(eng: "MatchEngine", c: int, info: PassInfo) -> None:
    """Opponent ``c`` cuts a pass out but can't hold it: it runs on loose, turned a little."""
    rules = eng.defs.passing.cut_out
    _won_off_them(eng, c, info)
    share = float(eng.rng.uniform(*rules.runs_on))
    _comes_off(eng, c, 0.0, rules.turns, max(rules.slowest, share * float(norm(eng.ball_v))))
    eng.stopped_pass = None
    eng.touch_ready[c] = eng.t + eng.defs.passing.control.retouch_lockout


def _touch_pressure(eng: "MatchEngine", c: int, into_box: bool = False) -> float:
    """How much the nearest opponent puts a player taking the ball off: the full control penalty
    for one right on him, or what it is for a ball into their box (passing.yaml ``box.marked``)."""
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
    most = eng.defs.passing.box.marked if into_box else control.pressure_penalty
    return most * closeness * float(_marker_factor(eng, k))


def _marker_factor(eng: "MatchEngine", k: Any) -> Any:
    """How much more (or less) than an average marker opponent ``k`` (or an array of them)
    puts a player receiving the ball off: his marking (defending.yaml touch_pressure)."""
    rules = eng.defs.defending.touch_pressure
    marking = eng.attr[k, ATTR_INDEX["marking"]]
    return clip(1 + rules.per_point * (marking - rules.reference), 0.0, rules.most)


def _heavy_touch(eng: "MatchEngine", c: int, info: PassInfo) -> None:
    """A poor first touch: the ball gets away from him, much the way it was going. A keeper in his
    own box has his body behind it, so it comes back off him."""
    control = eng.defs.passing.control
    ball = eng.to_att(int(eng.team_of[c]), float(eng.ball[0]), float(eng.ball[1]))
    behind_it = eng.group[c] is PositionGroup.GK and in_own_box(*ball)
    turned, spread = ((math.pi, eng.defs.defending.keeper.spills.turns) if behind_it
                      else (0.0, control.heavy_touch_turns))
    _comes_off(eng, c, turned, spread,
               float(eng.rng.uniform(*control.heavy_touch_speed)))
    eng.touch_ready[c] = eng.t + control.retouch_lockout
    eng.stopped_pass = (info, eng.t)  # still a completed pass if a teammate gathers it
    eng.emit("heavy_touch", int(eng.team_of[c]), c)


def _path_distance(eng: "MatchEngine") -> list[float]:
    """Each player's distance to the ball's path during the last tick, so a fast ball can't
    skip past a player between two ticks."""
    (x0, y0), (x1, y1) = eng.prev_ball.tolist(), eng.ball.tolist()
    along, across = x1 - x0, y1 - y0
    length_sq = along * along + across * across
    if length_sq < 1e-9:  # it's lying still
        x0, y0, along, across, length_sq = x1, y1, 0.0, 0.0, 1.0
    distances = []
    for x, y in eng.pos.tolist():
        t = clamp(((x - x0) * along + (y - y0) * across) / length_sq, 0.0, 1.0)
        dx, dy = x - (x0 + t * along), y - (y0 + t * across)
        distances.append(math.sqrt(dx * dx + dy * dy))
    return distances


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
                completes(eng, info, c)
            how = "pass"
        elif passer_team != team:
            how = _won_off_them(eng, c, info)
    if how != "pass" and _clears_first_time(eng, c):
        _clear(eng, c, headed=eng.ball_z > 1.2)
        return
    gain_possession(eng, c, how=how)


def completes(eng: "MatchEngine", info: PassInfo, by: int) -> None:
    """The pass has found a team-mate, ``by``."""
    team = int(eng.team_of[info.passer])
    eng.stats[team].passes_completed += 1
    eng.lines[eng.players[info.passer].player_id].passes_completed += 1
    eng.last_completed_pass = (info.passer, by, eng.t)
    eng.emit("pass_result", team, info.passer, result="complete", kind=info.kind, by=by)


def _won_off_them(eng: "MatchEngine", c: int, info: PassInfo) -> str:
    """The other side's pass is over: opponent ``c`` got to it. An interception if it was still
    on its way when he did; if it was overhit or off target, so that it came to him, Opta's ball
    recovery."""
    team = int(eng.team_of[c])
    won_at, _ = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    # A clearance isn't a pass, and a ball that comes down to him he has only picked up.
    how = "interception" if (info.kind != "clearance" and not info.lofted
                             and cut_out(eng, info)) else "recovery"
    if how == "interception":
        eng.lines[eng.players[c].player_id].interceptions += 1
        eng.commentate(team, f"{eng.players[c].player.short_name} reads it and intercepts")
    eng.emit("pass_result", 1 - team, info.passer,
             result="intercepted" if how == "interception" else "recovered", kind=info.kind,
             by=c, by_xa=round(won_at, 1))
    return how


def _clears_first_time(eng: "MatchEngine", c: int) -> bool:
    """Does player ``c``, reaching a ball that wasn't passed to him, clear it first time? Only in
    his own danger zone with an attacker closing in: likelier in his box (or for a keeper out of
    it), the closer the attacker, and the less composed he is (defending.yaml clearances)."""
    rules = eng.defs.defending.clearances
    team = int(eng.team_of[c])
    x, y = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    base = rules.box if in_own_box(x, y) else rules.third if x < 35 else 0.0
    if eng.group[c] is PositionGroup.GK:  # out of his box, he doesn't hang about
        base = 0.0 if in_own_box(x, y) else 1.0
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


def _clear(eng: "MatchEngine", k: int, headed: bool = False) -> None:
    """``k`` clears it: a header doesn't go as far as a kick."""
    team = int(eng.team_of[k])
    rules = eng.defs.defending.clearances
    x, y = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    behind = x < rules.behind_within and eng.rng.random() < rules.behind
    if behind:  # nothing else on: behind for a corner, wide of his own goal
        side = 1.0 if y >= MID_Y else -1.0
        out = np.array(eng.to_pitch(team, 0.0, MID_Y + side * float(
            eng.rng.uniform(GOAL_HALF + 3.0, 22.0)))) - eng.ball
        angle = math.atan2(float(out[1]), float(out[0]) * eng.attack_dir[team])
    elif eng.rng.random() < rules.wide:  # put it out wide, nearly always the side he's on
        side = 1.0 if y >= MID_Y else -1.0
        if eng.rng.random() >= rules.near_side:
            side = -side
        angle = float(eng.rng.uniform(*rules.wide_turns)) * side * eng.attack_dir[team]
    else:
        angle = float(eng.rng.normal(0, rules.turns))
    direction = np.array([math.cos(angle) * eng.attack_dir[team], math.sin(angle)])
    hit = rules.headed if headed else rules.kicked
    runs_loose(eng, k, direction * float(eng.rng.uniform(*hit.pace)),
               up=float(eng.rng.uniform(*hit.lift)), height=2.0 if headed else 0.3)
    eng.emit("clearance", team, k, headed=headed)


# --- shots -----------------------------------------------------------------------------


def shot_chance(eng: "MatchEngine", i: int, team: int, bx: float, by: float,
                header: bool = False) -> ShotChance:
    """Player ``i``'s shot from (bx, by) (attacking frame): the pressure on him, its chance of
    scoring for an average shooter against an average keeper (the fitted model in
    shooting.yaml: the place, a header, the defenders in the way, the pressure, a keeper who's
    nowhere near it), and his chance of having it blocked."""
    distance = math.hypot(LENGTH - bx, MID_Y - by)
    opps = eng.outfield_indices(1 - team)
    opp_pts = eng.att_pos(team, opps)
    pressure = shot_pressure(eng, i, team, bx, by)
    fit = eng.defs.shooting.chance
    cone = min(_defenders_in_cone(bx, by, opp_pts), fit.cone_max)
    covered = 0.0
    keeper = eng.keeper(1 - team)
    if keeper is not None:
        kx, ky = eng.to_att(team, float(eng.pos[keeper, 0]), float(eng.pos[keeper, 1]))
        covered = goal_covered(bx, by, kx, ky, KEEPER_DIVE)
    z = (fit.intercept + fit.angle * goal_angle(bx, by) + fit.distance * distance
         + fit.header * header + fit.cone * cone + fit.closeness * pressure
         + fit.beaten * (covered <= fit.beaten_below))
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
    chance = clip((rules.header if header else 1.0)
                  * (rules.chance + rules.chance_per_point
                     * (eng.attr[opps, ATTR_INDEX["bravery"]] - rules.reference)),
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
    gaps = norms(eng.att_pos(team, opps) - np.array([bx, by]), axis=1)
    k = int(opps[int(np.argmin(gaps))])
    closeness = clamp((rules.radius - float(np.min(gaps))) / rules.radius, 0, 1)
    closer = eng.skill(k, "closes_a_shot")
    composure = (rules.composure_nerveless - eng.a(i, "composure")) / (
        rules.composure_nerveless - rules.composure_reference)
    return closeness * composure * max(0.0, 1 + rules.per_point * (closer - rules.reference))


def save_skill(eng: "MatchEngine", keeper: int, distance: float, alone: bool) -> float:
    """How good ``keeper`` is at a shot from ``distance`` m: reflexes from close in, his dive and
    where he stands from further out, and one on ones with a man clean through (``alone``)."""
    rules = eng.defs.shooting.keeping
    if alone:
        return eng.skill(keeper, "save_alone")
    out = clamp((distance - rules.close) / (rules.far - rules.close), 0.0, 1.0)
    return ((1 - out) * eng.skill(keeper, "save_close") + out * eng.skill(keeper, "save_far"))


def free_kick_xg(eng: "MatchEngine", distance: float) -> float:
    """The chance of scoring direct from a free kick this far (m) out, the wall and all."""
    over = eng.defs.shooting.free_kick
    return max(over.least, over.xg - over.per_metre * max(distance - over.within, 0.0))


def start_shot(eng: "MatchEngine", i: int, header: bool = False, penalty: bool = False,
               free_kick: bool = False, first: bool = False,
               placed: "own_man.Placed | None" = None) -> None:
    """Player ``i`` goes for goal: with his head, from the spot, from a free kick, or with his
    foot (``first``: as the ball comes to him; ``placed``: where somebody playing him put it)."""
    team = int(eng.team_of[i])
    bx, by = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    distance = math.hypot(LENGTH - bx, MID_Y - by)
    opps = eng.team_indices(1 - team)
    opp_pts = eng.att_pos(team, opps)
    # A penalty or a direct free kick is struck unchallenged (the wall is in the free kick's
    # expected goals); anything else is the chance decide weighed up.
    chance = (ShotChance(0.0, 0, 0.0, 0, 0.0) if (penalty or free_kick)
              else shot_chance(eng, i, team, bx, by, header=header))
    pressure = chance.pressure
    keeper = eng.keeper(1 - team)
    shooting = eng.defs.shooting
    if penalty:
        xg = shooting.penalty.xg
        p_goal = penalty_probability(eng.players[i].player,
                                     eng.players[keeper].player if keeper is not None else None)
        p_on = shooting.penalty.on_target
    else:
        # His skill for the shot, against what the shot model stands for (shooting.yaml
        # reference): an average shooter and keeper score the chance's xG, better ones more.
        ref = shooting.reference
        kind = ("header" if header else "free_kick" if free_kick
                else "long_shot" if distance > shooting.long
                else "first_time" if first else "shot")
        better = (eng.skill(i, kind) - getattr(ref, kind)) / 10
        xg = free_kick_xg(eng, distance) if free_kick else chance.xg
        on = shooting.on_target
        at, per_metre = on.header if header else on.foot
        p_on = max(on.least, at - per_metre * max(distance - on.close, 0.0)
                   - on.pressed * min(pressure, 1.0) * header + on.per_ten * better)
        keep = shooting.keeping
        alone = chance.cone == 0 and distance < keep.alone and not (header or free_kick)
        saves = (save_skill(eng, keeper, distance, alone) - ref.keeper) / 10 \
            if keeper is not None else -keep.nobody
        # The xG has blocks in it; a shot that gets through scores that much more often.
        p_goal = min(0.95, xg / (1 - chance.block)
                     * math.exp(shooting.finishing * better - keep.per_ten * saves))
    if eng.lively and not penalty:
        p_goal = min(0.9, p_goal * own_man.eager(eng, eng.defs.own_man.short.scores))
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
    if placed is not None:  # he said where it's to go, and it has been seen what comes of it
        outcome = placed.outcome

    # Where the ball goes (attacking frame, on the goal line).
    if placed is not None:
        ty, tz = placed.y, placed.z
    elif outcome == "off":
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
            if window is None:  # nothing on target would be within his reach: it goes wide
                outcome = "off"
                ty = MID_Y + math.copysign(GOAL_HALF + float(eng.rng.uniform(0.3, 2)), ty - MID_Y)
            else:  # a saved shot is one he can reach: the same draw, placed in his window
                low, high = window
                ty = low + (ty - (MID_Y - GOAL_HALF + 0.3)) / (2 * GOAL_HALF - 0.6) * (high - low)
    speed = 22.0 if penalty else (13.0 if header else 17.0 + 13.0 * eng.a(i, "shot_power") / 100)
    if placed is not None:
        speed = placed.pace
    aim = np.array(eng.to_pitch(team, LENGTH + 0.02, ty))  # (just over the line)
    direction = aim - eng.ball
    travel = max(float(norm(direction)), 0.5)
    direction /= travel
    flight = travel / speed
    eng.ball_v = direction * speed
    eng.ball_z = 0.5 if header else 0.1
    # As the ball flies, tick by tick (engine._ball_tick), so that it crosses the line at tz.
    eng.ball_vz = (tz - eng.ball_z) / flight + 0.5 * 9.81 * (flight - TICK)
    if placed is not None and tz < eng.defs.own_man.shots.along:  # along the ground
        eng.ball_z = eng.ball_vz = 0.0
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
        if placed is not None:
            resolve = placed.at
    eng.owner = -1
    eng.state = "shot"
    eng.last_touch = i
    eng.carry_target = None
    eng.shot_info = ShotInfo(i, outcome, xg, keeper, resolve, header=header, penalty=penalty)
    outfield = [k for k, j in enumerate(opps.tolist()) if j != keeper]
    ball = np.array([bx, by])
    eng.emit(
        "shot", team, i, xg=round(xg, 4), odds=round((1 - block_chance) * p_goal, 4),
        outcome=outcome, header=header, penalty=penalty,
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
    return reachable(bx, by, *eng.to_att(team, *eng.pos[keeper].tolist()))


def reachable(bx: float, by: float, kx: float, ky: float) -> tuple[float, float] | None:
    """That stretch for a keeper at (kx, ky)."""
    found = within_his_dive(bx, by, kx, ky, KEEPER_DIVE)
    if found is None:
        return None
    ahead = LENGTH - bx
    return by + math.tan(found[0]) * ahead, by + math.tan(found[1]) * ahead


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
    since = info.travelled - info.resolve_distance
    if since < 0:
        return
    if since > 0:  # it happens where they meet, not where the ball would have got to by now
        speed = max(float(norm(eng.ball_v)), 1e-6)
        eng.ball = eng.ball - eng.ball_v / speed * since
        eng.ball_z = max(0.0, eng.ball_z - eng.ball_vz * since / speed)
    team = int(eng.team_of[info.shooter])
    if info.outcome == "blocked":
        eng.shot_info = None
        blockers = eng.outfield_indices(1 - team)  # only outfield players block (shot_chance)
        blocker = int(blockers[np.argmin(norms(eng.pos[blockers] - eng.ball, axis=1))])
        blocked = eng.defs.shooting.blocked
        roll = float(eng.rng.random())
        cleared = roll < blocked.cleared
        behind = not cleared and roll < blocked.cleared + blocked.corner
        eng.emit("block", 1 - team, blocker,
                 how="cleared" if cleared else "corner" if behind else "loose")
        if cleared:  # the blocker gets it away
            eng._announce("block", 1 - team, f"Blocked by {eng.players[blocker].player.name}")
            _clear(eng, blocker)
        elif behind:
            eng._announce("block", 1 - team, "Blocked, out for a corner")
            _behind(eng, team)
        else:  # a genuine loose rebound, back out towards the edge of the box
            eng._announce("block", 1 - team, "Blocked!")
            angle = float(eng.rng.normal(0, blocked.spread))
            back = -eng.attack_dir[team]
            direction = np.array([math.cos(angle) * back, math.sin(angle)])
            runs_loose(eng, blocker, direction * float(eng.rng.uniform(*blocked.pace)),
                       up=float(eng.rng.uniform(*blocked.lift)))
            eng.rebound = True
        return
    keeper = info.keeper
    eng.shot_info = None
    if keeper is None:
        eng.state = "loose"
        return
    eng.lines[eng.players[keeper].player_id].saves += 1
    kname = eng.players[keeper].player.name
    # The longer he had to see it, and the better his hands, the more of them he holds.
    saved = eng.defs.shooting.saved
    seen = info.resolve_distance / max(float(norm(eng.ball_v)), 1e-6)
    good = (eng.a(keeper, "gk_handling") - eng.defs.shooting.reference.keeper) / 100
    reach = eng.ball - eng.pos[keeper]
    distance = float(norm(reach))
    held = eng.rng.random() < min(saved.most, saved.holds[0] + saved.holds[1] * seen
                                  + saved.handling * good)
    if held and distance <= KEEPER_DIVE + KEEPER_GRASP:  # further off he only gets fingers to it
        # The keeper dives (at most KEEPER_DIVE metres) and the ball ends up in his hands.
        if distance > 1e-6:
            eng.pos[keeper] = eng.pos[keeper] + reach / distance * min(distance, KEEPER_DIVE)
        eng.emit("save", 1 - team, keeper, how="catch",
                 teleported=round(max(0.0, distance - KEEPER_DIVE), 1),
                 z=round(max(eng.ball_z, 0.0), 1))
        eng._announce("save", 1 - team, f"Saved by {kname}")
        eng.ball = eng.pos[keeper].copy()
        gain_possession(eng, keeper, how="save")
        return
    eng.last_touch = keeper
    if eng.rng.random() < saved.corner:
        eng.emit("save", 1 - team, keeper, how="tip", teleported=0.0,
                 z=round(max(eng.ball_z, 0.0), 1))
        eng._announce("save", 1 - team, f"{kname} tips it behind for a corner!")
        _behind(eng, team)
        return
    eng.emit("save", 1 - team, keeper, how="parry", teleported=0.0,
             z=round(max(eng.ball_z, 0.0), 1))
    eng._announce("save", 1 - team, f"{kname} parries it away!")
    back = -eng.attack_dir[team]  # away from the goal being attacked
    side = 1.0 if float(eng.ball[1]) >= MID_Y else -1.0  # keepers push shots wide
    runs_loose(eng, keeper, np.array([back * float(eng.rng.uniform(*saved.out)),
                                      side * float(eng.rng.uniform(*saved.aside))]),
               up=float(eng.rng.uniform(*saved.lift)))
    eng.rebound = True


def _behind(eng: "MatchEngine", team: int) -> None:
    """The ball goes behind off a defender or the keeper: a corner to ``team``, on the side it
    went."""
    eng.stats[team].corners += 1
    eng.award_restart("corner", team, eng.to_pitch(
        team, LENGTH, 0.0 if eng.to_att(team, *eng.ball.tolist())[1] < MID_Y else WIDTH))


# --- substitutions and ratings ---------------------------------------------------------


def ai_substitutions(eng: "MatchEngine", team: int) -> None:
    if eng.subs_used[team] >= MAX_SUBS or not eng.bench[team]:
        return
    waiting = eng.pending_for(team)
    going = {off for off, _ in waiting}
    coming = {on for _, on in waiting}
    tired = sorted((int(i) for i in eng.team_indices(team)
                    if eng.group[i] is not PositionGroup.GK and eng.stamina[i] < 0.62
                    and i != eng.owner and eng.players[i].player_id not in going
                    and not own_man.is_his(eng, i)),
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
