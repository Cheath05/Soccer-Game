"""Off-ball movement: where each player without the ball wants to be.

Every few ticks each side recomputes its players' targets. While play is live, everyone has a
place in his side's shape, which follows the ball (eased, so nobody's place jumps when the ball
does), and the side with the ball works from there in attack.py, the side without it in
defence.py. While a restart is set up, set_pieces.py says where everyone goes, and for a few
seconds after a ball into the box from one, everyone stays in it.

Just after losing the ball players need a moment to react (``_react``), and whoever a pass is for
goes to meet it (``_meet_ball``).
"""

import math
from functools import cache
from typing import TYPE_CHECKING

import numpy as np

from footsim.defs.formations import Phase
from footsim.defs.positions import PositionGroup
from footsim.match.engine import attack, chase, defence, set_pieces
from footsim.match.engine.movement import NONE
from footsim.match.engine.pitch import LENGTH, MID_Y, WIDTH, clip, norm, norms
from footsim.match.engine.state import TAKER_REACH, UPDATE, Restart

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

# Nobody's place in the shape is nearer the edge of the pitch than this.
_LEAST = np.tile([1.0, 1.5], (11, 1))
SPREADS = 2  # goes at finding everybody room
_MOST = np.tile([LENGTH - 1.0, WIDTH - 1.5], (11, 1))


def update_targets(eng: "MatchEngine") -> None:
    eng.urgent.fill(False)
    eng.effort.fill(0.0)
    eng.running.fill(False)
    eng.settle.fill(False)
    if eng.owner < 0 and eng.state in ("pass", "loose"):
        chase.reckon(eng)
    # The side with the ball first: the other one answers what it's doing now, whichever is home.
    first = _side_on_it(eng)
    for team in (first, 1 - first):
        _team(eng, team, team == first)
    if eng.restart is not None and eng.restart.taker is not None:
        _taker(eng, eng.restart, eng.restart.taker)
    if eng.owner >= 0:
        eng.target[eng.owner] = eng.carry_target if eng.carry_target is not None else eng.pos[
            eng.owner]
        eng.urgent[eng.owner] = eng.carry_urgent
        eng.effort[eng.owner] = eng.carry_effort


def _side_on_it(eng: "MatchEngine") -> int:
    """The side with the ball. While it runs loose that's still the one that last had it: a block,
    a save or a tackle that pokes it away doesn't turn everybody round until somebody has it."""
    if eng.state == "loose" and eng.possession_start is not None:
        return eng.possession_start[0]
    return eng.possession_team() or 0


def _taker(eng: "MatchEngine", restart: Restart, i: int) -> None:
    """The taker goes to the ball and stops on it. He jogs over while there's time, and runs
    only if jogging would get him there too late. Once he's on the ball there's nothing to
    hurry for: he takes it from where he stands (restarts.tick)."""
    eng.target[i] = restart.spot
    eng.settle[i] = True
    jog = eng.defs.movement.gaits.jog
    eng.effort[i] = jog
    distance = float(norm(eng.pos[i] - np.array(restart.spot)))
    arrival = (eng.t + distance / max(jog * float(eng.top[i]), 0.5)
               + eng.defs.restarts.taker_hurry_margin)
    eng.urgent[i] = distance > TAKER_REACH and arrival >= restart.ready_at


def _reference(eng: "MatchEngine", team: int) -> tuple[float, float]:
    """Where the side takes the ball to be: a little ahead of where it is, as it moves."""
    x, y = float(eng.ball[0]), float(eng.ball[1])
    shape = eng.defs.shape
    if eng.state == "pass" and eng.pass_info is not None:
        tx, ty = eng.pass_info.target
        x, y = x + shape.leads_pass * (tx - x), y + shape.leads_pass * (ty - y)
    elif eng.state in ("owned", "loose"):
        x, y = x + shape.lead * float(eng.ball_v[0]), y + shape.lead * float(eng.ball_v[1])
    return eng.to_att(team, min(max(x, 0.0), LENGTH), min(max(y, 0.0), WIDTH))


@cache
def _follows(up: float, across: float) -> np.ndarray:
    """How much of the way to where it's going each of eleven men's places eases over in one
    update, in so many seconds up the pitch and across it."""
    return np.tile(1 - np.exp(-UPDATE / np.array([up, across])), (11, 1))


def _team(eng: "MatchEngine", team: int, attacking: bool) -> None:
    idx = eng.team_indices(team)
    if len(idx) == 0:
        return
    layout = eng.layout(team)
    restart = eng.restart
    shape = eng.shapes[team]
    shape.cuts_out = -1
    if attacking != shape.attacking:
        shape.attacking = attacking
        shape.looks = 0  # think afresh
        shape.turned_at = eng.t
        eng.minded[eng.team_indices(team)] = False  # from however he's running now
        shape.thought_at = eng.t
        (defence if attacking else attack).stop(eng, team)
    ball = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    # While a restart is set up, shape up around where the ball will be put back into play.
    bx, by = eng.to_att(team, *restart.spot) if restart is not None else _reference(eng, team)
    kickoff = restart is not None and restart.kind == "kickoff"
    three: tuple[float, float, float] | None = None
    if kickoff:
        back, front = eng.defs.shape.kickoff
        width = eng.defs.shape.defending.width.at(LENGTH)
        form = layout.places[Phase.PROGRESSION if attacking else Phase.DEF_MID]
        places = np.empty_like(form)
        places[:, 0] = back + (form[:, 0] - attack.X_BACK) * (front - back) / (
            attack.X_FRONT - attack.X_BACK)
        places[:, 1] = MID_Y + (form[:, 1] - 0.5) * width
        if layout.keeper >= 0:
            places[layout.keeper] = defence.keeper_spot(eng, bx, by)
    elif attacking:
        places, (back, front), width = attack.places(eng, team, layout, bx, by)
    else:
        places, three, width = defence.places(eng, team, layout, bx, by)
        back, front = three[0], three[2]
    places = clip(places, _LEAST[:len(places)], _MOST[:len(places)])
    if eng.debug:
        eng.shape_debug[team] = {
            "phase": "set_piece" if restart is not None else _phase(eng, bx, attacking).value,
            "attacking": attacking, "width": round(float(width), 1),
            "back": round(eng.to_pitch(team, back, MID_Y)[0], 1),
            "mid": round(eng.to_pitch(team, three[1], MID_Y)[0], 1) if three else None,
            "front": round(eng.to_pitch(team, front, MID_Y)[0], 1),
            "pressers": [], "offside": None,
        }

    if restart is not None:
        eng.offset[idx] = 0.0
        eng.offset_until[idx] = 0.0
        if layout.keeper >= 0 and not kickoff:
            places[layout.keeper] = ((attack.keeper_x(eng, back), MID_Y) if attacking
                                     else defence.keeper_spot(eng, bx, by))
        eng.place[idx] = eng.att_points(team, places)
        set_pieces.arrange(eng, team, idx, places, attacking)
        eng.shapes[team].busy = ()
        eng.minded[idx] = False
        eng.target[idx] = eng.att_points(team, places)
        return
    # Everyone's place follows the ball with a little lag: least when he has to drop back with it.
    rules = eng.defs.shape.defending
    settled = eng.att_points(team, eng.place.take(idx, axis=0))
    way = places - settled
    # And the side that has just won it, or a man going up the pitch, waits to see it's really won
    # before he goes: only dropping back is at once.
    since = eng.t - shape.turned_at
    waits = 1.0 + eng.defs.shape.sure.slower * max(0.0, 1.0 - since / eng.defs.shape.sure.within)
    if attacking:
        ease = eng.defs.attack.shape.ease
        settled += way * _follows(ease, ease)[:len(way)] / waits
    else:
        up = _follows(rules.ease_up, rules.ease_up)[:len(way)] / waits
        settled += way * np.where(way < NONE, _follows(rules.ease, rules.ease_up)[:len(way)], up)
    eng.place[idx] = eng.att_points(team, settled)

    if eng.t < eng.box_until and _box_is_live(eng):
        targets = _stay_in_the_box(eng, team, idx, attacking)
    elif attacking:
        targets = attack.update(eng, team, idx, layout, settled, back, ball)
    else:
        assert three is not None
        targets = defence.update(eng, team, idx, layout, settled, three, ball)
        _react(eng, idx, targets, team)
    if eng.state == "pass" and eng.pass_info is not None and eng.pass_info.kind == "cross":
        _attack_the_cross(eng, team, idx, targets, attacking)
    receiver = (eng.pass_info.receiver if eng.state == "pass" and eng.pass_info is not None
                else -1)
    packed = eng.t < eng.box_until
    _spread(eng, idx, targets, receiver, attacking,
            0.0 if packed else LENGTH - bx if attacking else bx)
    _steps_away(eng, team, idx, targets)
    if not packed:
        _make_up_his_mind(eng, team, idx, targets, attacking, bx, receiver)
    else:
        eng.minded[idx] = False
    eng.target[idx] = eng.att_points(team, targets)
    if receiver >= 0 and int(eng.team_of[receiver]) == team:
        assert eng.pass_info is not None
        eng.target[receiver] = _meet_ball(eng, receiver)
        eng.urgent[receiver] = True
        # He gets to the ball's line and waits there, not past it, unless it's played for him
        # to run on to.
        eng.settle[receiver] = not eng.pass_info.run_on
        eng.running[receiver] = False
    elif attacking and receiver < 0 and eng.state in ("loose", "pass"):
        # Our loose ball: whoever gets there first goes to get it.
        men = eng.outfield_indices(team)
        if len(men):
            chaser = int(men[eng.meet_at[men].argmin()])
            eng.target[chaser] = eng.meet_spot[chaser]
            eng.urgent[chaser] = True
            eng.running[chaser] = False
    if attacking and layout.keeper >= 0 and receiver != int(idx[layout.keeper]):
        # Off one of ours it can still be going into our goal, or running loose near it.
        keeper = int(idx[layout.keeper])
        fetches = defence.goes_for_it(eng, team, keeper)
        if fetches is not None:
            eng.target[keeper] = eng.to_pitch(team, *fetches)
            eng.urgent[keeper] = True
            eng.settle[keeper] = True  # there to meet it, not run past it


def _make_up_his_mind(eng: "MatchEngine", team: int, idx: np.ndarray, targets: np.ndarray,
                      attacking: bool, bx: float, receiver: int) -> None:
    """A man with nothing to hurry for doesn't turn on his heel when his place moves: where he's
    going shifts over a second or so, starting from where he's already on his way to. (Defenders
    near their own goal are quicker about it.)"""
    rules = eng.defs.shape.minds
    near, far = rules.between
    slow = rules.attacking if attacking else (
        rules.near_goal + (rules.defending - rules.near_goal)
        * min(max((bx - near) / (far - near), 0.0), 1.0))
    at_once = eng.urgent.take(idx) | eng.running.take(idx)
    keeper = eng.layout(team).keeper
    if keeper >= 0:
        at_once[keeper] = True
    for i in (*eng.shapes[team].busy, receiver, eng.owner):
        if i >= 0:
            at_once |= idx == i
    before = eng.att_points(team, np.where(
        eng.minded.take(idx)[:, None], eng.aim.take(idx, axis=0),
        eng.pos.take(idx, axis=0) + eng.vel.take(idx, axis=0) * rules.runs_on))
    if not attacking and eng.t - eng.shapes[team].turned_at < eng.defs.shape.sure.within:
        at_once |= targets[:, 0] < before[:, 0]  # we've just lost it: back, now
    share = 1.0 - math.exp(-UPDATE / max(slow, 1e-6))
    raw = targets[:, 0].copy()
    targets[:] = np.where(at_once[:, None], targets, before + (targets - before) * share)
    if attacking:  # but he's quicker to stay onside
        past = targets[:, 0] - np.maximum(raw, eng.shapes[team].last_line - eng.margin[idx])
        late = math.exp(-UPDATE / rules.onside)
        targets[:, 0] -= np.where(at_once, 0.0, np.maximum(past, 0.0) * (1.0 - late))
    eng.aim[idx] = eng.att_points(team, targets)
    eng.minded[idx] = ~at_once


def _spread(eng: "MatchEngine", idx: np.ndarray, targets: np.ndarray, receiver: int,
            attacking: bool, to_goal: float) -> None:
    """Two men of one side don't stand on the same spot: whoever isn't going for the ball, or flat
    out after somebody, leaves the other a few metres, fewer with the ball near the goal
    (``to_goal`` m from it), where both sides are packed. (Never up the pitch when they have the
    ball: he might be waiting on their last line.)"""
    room = eng.defs.shape.room.at(to_goal)
    stays = eng.urgent[idx] | (idx == receiver) | (idx == eng.owner)
    share = np.where(stays[:, None], 0.0, np.where(stays, 1.0, 0.5))
    # Two on the very same spot go either way, up and down the pitch and across it by turns.
    k = np.arange(len(idx))
    turn = np.sign(k[:, None] - k)
    for _ in range(SPREADS):  # making room for one can crowd another
        x, y = targets[:, 0], targets[:, 1]
        dx, dy = x[:, None] - x, y[:, None] - y
        square = dx * dx + dy * dy
        if np.count_nonzero(square < room * room) == len(idx):  # nobody but each man and himself
            return
        gaps = np.sqrt(square)
        same, far = gaps < 0.1, np.maximum(gaps, 0.1)
        gives = np.maximum(room - gaps, 0.0) * share
        on = np.where(same, turn * 0.6, dx / far) * gives
        if attacking:  # the one further back makes all of it
            on = np.where(share > 0.5, 1.0, 2.0) * np.minimum(on, NONE)
        targets[:, 0] += on.sum(axis=1)
        targets[:, 1] += (np.where(same, turn * 0.8, dy / far) * gives).sum(axis=1)


def _steps_away(eng: "MatchEngine", team: int, idx: np.ndarray, targets: np.ndarray) -> None:
    """A man right beside a team-mate whose place is somewhere else gets away from him at a jog,
    however near it is: he doesn't stroll off."""
    room = eng.defs.shape.room.base
    own = eng.att_pos(team, idx)
    x, y = own[:, 0], own[:, 1]
    dx, dy = x[:, None] - x, y[:, None] - y
    square = dx * dx + dy * dy
    if np.count_nonzero(square < room * room) == len(idx):
        return
    # How far each one's place is from where the other is now.
    tx, ty = targets[:, 0][:, None] - x, targets[:, 1][:, None] - y
    leaves = (square < room * room) & (tx * tx + ty * ty > square) & (tx * tx + ty * ty > 1.0)
    np.fill_diagonal(leaves, val=False)
    k = idx[leaves.any(axis=1)]
    eng.effort[k] = np.maximum(eng.effort[k], eng.rates.jog)


def _phase(eng: "MatchEngine", ball_x: float, attacking: bool) -> Phase:
    """The phase whose shape the side is nearest to (for the debug overlay)."""
    centres = (eng.defs.attack.shape.phases if attacking
               else eng.defs.shape.defending.phases)
    return min(centres, key=lambda phase: abs(centres[phase] - ball_x))


def _react(eng: "MatchEngine", idx: np.ndarray, targets: np.ndarray, team: int) -> None:
    """Just after losing the ball players need a moment to react: until then they carry on
    with what they were doing (a full-back caught upfield really is caught). The men nearest
    the ball counter-press at once."""
    since = eng.t - eng.turnover_at
    rules = eng.defs.tactics.transition
    low, high = rules.reaction
    if since >= high:
        return
    away = norms(eng.pos.take(idx, axis=0) - eng.ball, axis=1)
    nearest = away.argsort(kind="stable")[:rules.at_once].tolist()
    for k, i in enumerate(idx.tolist()):
        if k in nearest or eng.group[i] is PositionGroup.GK:
            continue
        alertness = eng.judging(i, "switches") / 100
        alertness *= 1 - rules.reaction_fatigue * (1 - float(eng.stamina[i]))
        if since < low + (high - low) * (1 - alertness):
            ahead = eng.pos[i] + eng.vel[i] * rules.runs_on
            targets[k] = eng.to_att(team, float(ahead[0]), float(ahead[1]))
            eng.urgent[i] = False
            eng.effort[i] = min(rules.runs_on_effort,
                                float(eng.pace[i]) / max(float(eng.top[i]), 1e-6))
            if eng.debug and i in eng.shape_debug[team].get("pressers", []):
                eng.shape_debug[team]["pressers"].remove(i)


def _meet_ball(eng: "MatchEngine", i: int) -> np.ndarray:
    """Where a pass receiver should go: to where he can first take it, once he has read it.
    Until then he goes where it was meant to go."""
    info = eng.pass_info
    assert info is not None
    if info.intended is not None and eng.t < info.read_at:
        return np.array(info.intended)
    if info.lofted and eng.ball_z > 1.0 and not info.run_on:
        return np.array(info.target)
    spot: np.ndarray = eng.meet_spot[i]
    if not info.run_on and not info.lofted and info.intended is not None:
        waits = _lets_it_come(eng, i, np.array(info.intended))
        if waits is not None:
            return waits
    return spot


def _lets_it_come(eng: "MatchEngine", i: int, there: np.ndarray) -> np.ndarray | None:
    """Where receiver ``i`` waits for a ground pass meant for him at ``there``, with nobody near
    enough to nip in: where it passes closest to that. None if he had better go and meet it (an
    opponent could get to it first, or it won't come that far)."""
    speed = float(norm(eng.ball_v))
    if speed < 1.0:
        return None
    way = eng.ball_v / speed
    along = float((there - eng.ball) @ way)
    left = speed * speed - 2.0 * eng.roll_friction * along
    if along <= 0.0 or left <= 1.0:
        return None
    comes = (speed - math.sqrt(left)) / eng.roll_friction  # s until it's there
    opps = eng.team_indices(1 - int(eng.team_of[i]))
    if float(np.min(eng.meet_at[opps])) < comes + eng.defs.passing.control.lets_it_come:
        return None
    waits: np.ndarray = eng.ball + way * along
    return waits


# --- the box ------------------------------------------------------------------------------


def _box_is_live(eng: "MatchEngine") -> bool:
    """After a set piece into the box: is the ball still round there?"""
    if eng.restart is not None or eng.state == "dead":
        return False
    if eng.runs_in and eng.state == "pass" and eng.pass_info is not None \
            and eng.pass_info.kind == "cross":
        return True  # still on its way there
    x = eng.to_att(eng.box_team, float(eng.ball[0]), 0.0)[0]
    return x > LENGTH - eng.defs.restarts.second_phase_range


def _stay_in_the_box(eng: "MatchEngine", team: int, idx: np.ndarray,
                     attacking: bool) -> np.ndarray:
    """A ball has come in from a corner, a long throw or a free kick: everyone stays there until
    it's cleared or a few seconds have gone, except whoever goes to the ball and the keeper. The
    runners run in to meet it as it's struck, and their markers go back with them, once they've
    seen where it's going. Otherwise each edges towards the ball, on his toes: nobody's rooted to
    the spot."""
    rules, layout = eng.defs.restarts, eng.layout(team)
    info = eng.pass_info if eng.state == "pass" else None
    crossed = info is not None and info.kind == "cross"
    own = eng.att_pos(team, idx)
    way = np.array(eng.to_att(team, *(eng.ball.tolist() if info is None else info.target))) - own
    gaps = norms(way, axis=1)
    edges = clip(gaps - rules.edges_to, 0.0, rules.edges) / np.maximum(gaps, 1e-6)
    targets: np.ndarray = own + way * edges[:, None]
    for k, i in enumerate(idx.tolist()):
        run = eng.runs_in.get(i) if crossed else None
        if run is not None and (team == eng.box_team
                                or eng.t - eng.free_since >= eng.reads_pass[i]):
            targets[k] = eng.to_att(team, *run)
            eng.urgent[i] = eng.settle[i] = True
    at = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    if not attacking:
        defence._press(eng, team, idx.tolist(), layout, targets, own, *at)
        if layout.keeper >= 0:
            defence._keeper(eng, team, idx.tolist(), layout, targets, own, *at)
    elif layout.keeper >= 0:
        targets[layout.keeper] = (rules.keeper_stays, MID_Y) \
            if team == eng.box_team else defence.keeper_spot(eng, *at)
    return targets


def _attack_the_cross(eng: "MatchEngine", team: int, idx: np.ndarray, targets: np.ndarray,
                      attacking: bool) -> None:
    """A cross is in the air: once they've read it, the men nearest to where it's dropping go for
    it (a couple of each side, as well as the man it's for)."""
    info = eng.pass_info
    assert info is not None
    landing = np.array(info.target)
    away = norms(eng.pos[idx] - landing, axis=1)
    reach = eng.defs.passing.cross.contest
    going = 0
    for k in np.argsort(away, kind="stable").tolist():
        i = int(idx[k])
        if away[k] > reach or going >= eng.defs.passing.cross.contesters:
            return
        if eng.group[i] is PositionGroup.GK or i == info.receiver:
            continue
        going += 1
        if eng.t - eng.free_since < eng.reads_pass[i]:
            continue
        targets[k] = eng.to_att(team, float(landing[0]), float(landing[1]))
        eng.urgent[i] = True
        eng.settle[i] = True
