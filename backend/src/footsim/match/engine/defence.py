"""What a side does while the other has the ball (shape.yaml, defending.yaml).

It stands in three lines placed from the ball (``lines``), the back one dropping off a man with
time to pick a pass and stepping up on one who's shut down. From there:

  - one man goes to the ball, showing it away from the middle, with another behind him near our
    goal, or when pressing high, or just after losing it;
  - each attacker in reach has one marker, who stays with him from look to look and hands him
    over only to somebody much better placed. How close he stays is his marking, and he stands
    off further from the ball;
  - when his man runs in behind, a marker goes with him once he has noticed (concentration,
    anticipation, positioning): the moment a run in behind is trying to win;
  - the keeper sets his angle, sweeps up a ball he'll reach first, and comes out to a man clean
    through.

Everything here is in the defending side's own frame (x from its own goal).
"""

import math
from collections.abc import Iterable
from statistics import median
from typing import TYPE_CHECKING

import numpy as np
import numpy.typing as npt

from footsim.defs.positions import PositionGroup
from footsim.match.engine import chase, own_man
from footsim.match.engine.attack import X_BACK, X_FRONT, phase_mix
from footsim.match.engine.layout import Layout
from footsim.match.engine.movement import run_distance
from footsim.match.engine.pitch import (
    BOX_DEPTH,
    BOX_HALF,
    GOAL_HALF,
    GOAL_HEIGHT,
    LENGTH,
    MID_Y,
    clamp,
    norm,
    norms,
)
from footsim.match.engine.state import UPDATE, Intent

if TYPE_CHECKING:
    from footsim.defs.match import LineEffect
    from footsim.match.engine.engine import MatchEngine

Array = npt.NDArray[np.float64]

X_MID = 0.42  # formation x of the midfield line (central midfielders .40, wide ones .44)
FULL_SIDE = 10  # outfield players
_SOON = np.arange(0.1, 4.6, 0.1)  # s from now: where a keeper looks at the ball's path


# --- the shape ---------------------------------------------------------------------------


def lines(eng: "MatchEngine", bx: float, line: "LineEffect", tired: float = 0.0,
          step: float = 0.0) -> tuple[float, float, float]:
    """Out of possession, with the ball ``bx`` m from our goal: our back line, midfield and
    forwards, in m from our goal (shape.yaml defending). The back line stands at the ``line``
    instruction's share of the ball's distance, moved by its ``step`` up or back, and the other
    two at their gaps in front of it, which open up on a ``tired`` side (shape.yaml fatigue)."""
    rules = eng.defs.shape.defending
    loosen = 1 + eng.defs.shape.fatigue.gap * tired
    back = max(min(rules.back_base + line.share * bx, line.most) + step, rules.back_least)
    mid = back + rules.mid_gap.at(bx) * loosen
    return back, mid, mid + rules.front_gap.at(bx) * loosen


def line_x(form: Iterable[float], back: float, mid: float, front: float) -> list[float]:
    """Formation x (0-1) on the pitch between the three lines: X_BACK on the back line,
    X_MID on the midfield, X_FRONT on the forwards, straight in between (and beyond)."""
    return [back + (x - X_BACK) * (mid - back) / (X_MID - X_BACK) if x <= X_MID
            else mid + (x - X_MID) * (front - mid) / (X_FRONT - X_MID) for x in form]


def _stays_up(eng: "MatchEngine", team: int, layout: Layout) -> list[int]:
    """The rows of those who stay up the pitch however far back the side is: as many as its way of
    passing asks for (tactics.yaml outlets), but nobody can spare a second one with a man sent
    off."""
    wanted = eng.effect(team, "passing").outlets
    return layout.outlets[:wanted if len(layout.outfield) >= FULL_SIDE else min(wanted, 1)]


def places(eng: "MatchEngine", team: int, layout: Layout, bx: float, by: float
           ) -> tuple[Array, tuple[float, float, float], float]:
    """Everyone's place with the ball at (bx, by), the three lines and the width. The side is
    much narrower than with the ball, more so the nearer it is, slides across with it, and gives
    up some more of its width when it's at a touchline: the far full-back tucks in."""
    three = lines(eng, bx, eng.effect(team, "line"), eng.tiredness(team), eng.shapes[team].step)
    rules = eng.defs.shape.defending
    width = rules.width.at(bx) * eng.effect(team, "width").defends
    width *= 1 - eng.defs.defending.squeeze * min(abs(by - MID_Y) / MID_Y, 1.0)
    form, across = phase_mix(layout.places, rules.phases, bx).T.tolist()
    if bx < rules.drop_within:  # wide players into the midfield line
        form = list(map(min, form, layout.furthest))
    xs = line_x(form, *three)
    for k in _stays_up(eng, team, layout):  # for when we win it
        xs[k] = max(xs[k], rules.outlet.at(bx))
    low, high = rules.slides
    slides = [low + (high - low) * clamp((x - X_BACK) / (X_MID - X_BACK), 0.0, 1.0) for x in form]
    ys = [MID_Y + (y - 0.5) * width + (by - MID_Y) * slide
          for y, slide in zip(across, slides, strict=True)]
    return np.array([xs, ys]).T, three, width


# --- each update -------------------------------------------------------------------------


def update(eng: "MatchEngine", team: int, idx: np.ndarray, layout: Layout, place: Array,
           three: tuple[float, float, float], ball: tuple[float, float]) -> Array:
    """Where each of ``idx`` wants to be now, with the other side on the ball."""
    rules = eng.defs.defending
    shape = eng.shapes[team]
    players = idx.tolist()
    own = eng.att_pos(team, idx)
    opps = eng.team_indices(1 - team)
    opp_pts = eng.att_pos(team, opps)
    bx, by = ball
    _step(eng, team, layout, own, bx, by)
    targets = place.copy()
    if shape.looks % rules.assign.think_every == 0:
        _assign(eng, team, players, layout, place, own, opps, opp_pts, three, bx, by)
    shape.looks += 1
    pressing = _press(eng, team, players, layout, targets, own, bx, by)
    shape.busy = tuple(players[k] for k in pressing)
    stands = place[:, 0].tolist()
    back = median(stands[k] for k in layout.back_line) if layout.back_line else three[0]
    _mark(eng, team, players, layout, targets, back, pressing, bx, by)
    _get_back(eng, players, layout, targets, own, bx)
    if layout.keeper >= 0:
        _keeper(eng, team, players, layout, targets, own, bx, by)
    return targets


def stop(eng: "MatchEngine", team: int) -> None:
    """The side has won the ball: nobody's marking any more."""
    shape = eng.shapes[team]
    shape.presser = -1
    shape.busy = ()
    for i in eng.team_indices(team).tolist():
        eng.mark[i] = -1


def _step(eng: "MatchEngine", team: int, layout: Layout, own: Array, bx: float,
          by: float) -> None:
    """The back line drops off when the man on the ball has time to play it in behind, and steps
    up when he's shut down or the ball goes back."""
    rules = eng.defs.defending.line
    line = eng.effect(team, "line")
    shape = eng.shapes[team]
    wanted = 0.0
    if eng.owner >= 0 and layout.outfield:
        nearest = float(norms(own[layout.outfield] - np.array([bx, by]), axis=1).min())
        if nearest > rules.open:
            wanted = -line.drop
        elif nearest < rules.shut:
            wanted = line.step
    elif eng.state == "pass" and float(eng.ball_v[0]) * eng.attack_dir[team] > rules.back_pass:
        wanted = line.step  # it's going back towards their goal
    shape.step += clamp(wanted - shape.step, -rules.drops_at * UPDATE, rules.steps_at * UPDATE)


# --- marking ------------------------------------------------------------------------------


def _assign(eng: "MatchEngine", team: int, players: list[int], layout: Layout, place: Array,
            own: Array, opps: np.ndarray, opp_pts: Array, three: tuple[float, float, float],
            bx: float, by: float) -> None:
    """Who has whom. The most dangerous attackers are picked up first (a man running in behind
    before anyone), each by the nearest free man whose zone he's in; whoever had him before keeps
    him unless somebody else is much closer."""
    rules = eng.defs.defending.assign
    before = [eng.mark[i] for i in players]
    for i in players:
        eng.mark[i] = -1
    everyone = bx < LENGTH / 2 or eng.effect(team, "pressing").all_mark
    # The man going to the ball and whoever's covering him have their hands full.
    up = _stays_up(eng, team, layout)[1:]  # the first is a striker, who marks nobody anyway
    takers = [k for k in own_man.but_him(
                  eng, players, layout.markers + (layout.forwards if everyone else []))
              if players[k] not in eng.shapes[team].busy and (bx >= LENGTH / 2 or k not in up)]
    if not takers or not len(opps):
        return
    reach = three[1] + rules.reach_up
    carrier = eng.owner
    men = []
    for n, (o, (x, y)) in enumerate(zip(opps.tolist(), opp_pts.tolist(), strict=True)):
        if o == carrier or eng.group[o] is PositionGroup.GK or x > reach:
            continue
        danger = x + rules.from_ball * math.hypot(x - bx, y - by)
        if Intent(eng.intent[o]).forward:
            danger -= rules.runner
        men.append((danger, n, o))
    if not men:
        return
    men.sort()
    rows = np.array([n for _, n, _ in men])
    pts = opp_pts[rows]
    zone = norms(place[takers][:, None, :] - pts[None], axis=2)
    cost = (zone + rules.now * norms(own[takers][:, None, :] - pts[None], axis=2)).tolist()
    zones = zone.tolist()
    free = list(range(len(takers)))
    for m, (_, _, o) in enumerate(men):
        best, best_cost = -1, 1e9
        for r in free:
            had = before[takers[r]] == o
            if zones[r][m] > rules.zone + (rules.stick if had else 0.0):
                continue
            c = cost[r][m] - (rules.stick if had else 0.0)
            if c < best_cost:
                best, best_cost = r, c
        if best >= 0:
            free.remove(best)
            eng.mark[players[takers[best]]] = o


def _mark(eng: "MatchEngine", team: int, players: list[int], layout: Layout, targets: Array,
          back: float, pressing: list[int], bx: float, by: float) -> None:
    """Move each marker towards his man: goal-side and a little ball-side of him, closer the
    better he marks and the nearer the ball. And once he sees his man run in behind, go with him.
    ``back``: where the back line stands."""
    rules = eng.defs.defending
    marking, tracking = rules.marking, rules.tracking
    rows = [k for k in layout.outfield if eng.mark[players[k]] >= 0 and k not in pressing]
    # One man at a time, in plain numbers: there are too few of them for NumPy to be quicker.
    men = [eng.mark[players[k]] for k in rows]
    where = eng.att_pos(team, men).tolist() if men else []
    way = (eng.vel[men] * eng.attack_dir[team]).tolist()
    slow, quick = marking.ahead
    near, away = marking.within
    for k, man, (mx, my), (vx, vy) in zip(rows, men, where, way, strict=True):
        i = players[k]
        rating = eng.a(i, "marking")
        ahead = slow + (quick - slow) * rating / 100
        ax, ay = mx + vx * ahead, my + vy * ahead
        dy = MID_Y - ay
        far = max(math.sqrt(ax * ax + dy * dy), 1e-6)
        gx, gy = -ax / far, dy / far  # towards our goal from him
        tx, ty = bx - ax, by - ay
        off = max(math.sqrt(tx * tx + ty * ty), 1e-6)
        tx, ty = tx / off, ty / off  # towards the ball
        skill = rating - marking.reference
        side = max(marking.goal_side_min, marking.goal_side - marking.goal_side_per_point * skill)
        side *= min(marking.loosest,
                    1 + marking.loosens * max(0.0, off - marking.loosens_from) / 10.0)
        spot_x = ax + (gx + marking.ball_side * tx) * side
        spot_y = ay + (gy + marking.ball_side * ty) * side
        role = eng.role[i].defending
        weight = clamp(marking.commitment + marking.commitment_per_point * skill
                       + marking.tracks * role.track_runners + marking.near_goal
                       * clamp((away - far) / (away - near), 0.0, 1.0),
                       0.0, marking.commitment_max)
        if eng.lively:
            weight *= own_man.eager(eng, eng.defs.own_man.short.marks)
        x, y = targets[k].tolist()
        x += weight * (spot_x - x)
        # The back line stays a line: a defender doesn't sink behind it after a man standing
        # offside, and one told to hold it doesn't follow his man far out of it.
        if k in layout.back_line:
            holds, follows = marking.steps_out
            x = clamp(x, back - marking.sinks, back + (holds if role.hold_line else follows))
        targets[k] = (x, y + weight * (spot_y - y))
        if not eng.intent[man].forward:
            continue
        if eng.tracked[i] != (man, eng.run_no[man]):  # his man has just gone
            eng.tracked[i] = (man, eng.run_no[man])
            eng.track_at[i] = eng.t + _notices(eng, i)
        if eng.t >= eng.track_at[i] and vx < -tracking.running:
            targets[k] = (max(1.0, mx + vx * tracking.ahead + gx * tracking.goal_side),
                          my + vy * tracking.ahead + gy * tracking.goal_side)
            # As fast as it takes: his man's pace, and what he has to make up on him.
            behind = math.dist(targets[k], eng.att_pos(team, [i])[0])
            _hurries(eng, i, math.hypot(vx, vy) + max(0.0, behind - tracking.close)
                     / tracking.closes, deep=bx < eng.defs.defending.press.danger)
    # A centre-back with nobody to mark covers behind the other one.
    spare = [k for k in layout.centre_backs if eng.mark[players[k]] < 0 and k not in pressing]
    if spare and len(spare) < len(layout.centre_backs):
        for k in spare:
            targets[k, 0] = max(1.0, targets[k, 0] - tracking.covers)
            targets[k, 1] += (by - targets[k, 1]) * tracking.covers_across


def _hurries(eng: "MatchEngine", i: int, needs: float, *, deep: bool) -> None:
    """Player ``i`` runs at ``needs`` m/s, or flat out if that's nearly as fast as he goes or his
    goal is near (``deep``)."""
    share = needs / float(eng.top[i])
    if deep or share >= eng.defs.defending.tracking.flat_out:
        eng.urgent[i] = True
    else:
        eng.effort[i] = max(float(eng.effort[i]), share)


def _notices(eng: "MatchEngine", i: int) -> float:
    """Seconds before defender ``i`` sees that his man has gone."""
    rules = eng.defs.defending.tracking
    alert = eng.judging(i, "notices") / 100
    alert *= 1 - rules.tired * (1 - float(eng.stamina[i]))
    slow, quick = rules.notices
    return slow + (quick - slow) * alert


# --- the ball -----------------------------------------------------------------------------


def _press(eng: "MatchEngine", team: int, players: list[int], layout: Layout, targets: Array,
           own: Array, bx: float, by: float) -> list[int]:
    """Who goes to the ball, and who covers him: their rows. With the ball at somebody's feet
    it's the nearest man (a pressing role from further off), if it's within the side's trigger. A
    pass is met by whoever can get to it before the man it's for, or else closed down where he'll
    take it; a loose ball is anyone's."""
    rules = eng.defs.defending.press
    press = eng.effect(team, "pressing")
    shape = eng.shapes[team]
    trigger = press.trigger * (1 - eng.defs.shape.fatigue.press * eng.tiredness(team))
    pressers = press.pressers
    outfield = own_man.but_him(eng, players, layout.outfield)
    if not outfield:
        return []
    px, py = bx, by
    going = []
    if eng.owner < 0:
        if eng.state not in ("pass", "loose"):
            return []
        info = eng.pass_info
        receiver = info.receiver if eng.state == "pass" and info is not None else -1
        first = min(outfield, key=lambda k: eng.meet_at[players[k]])
        i = players[first]
        rival = float(eng.meet_at[receiver]) if receiver >= 0 else math.inf
        # His ball, if he gets there first; and one in the air is worth going up for if he's
        # there not long after him.
        late = rules.goes_up if eng.state == "pass" and eng.ball_z > 0.5 else rules.beats
        if float(eng.meet_at[i]) < rival + late:
            targets[first] = eng.to_att(team, *eng.meet_spot[i].tolist())
            eng.urgent[i] = True
            going.append(first)
            shape.cuts_out = i
            if receiver < 0:
                shape.presser = i
                if bx < rules.danger:  # and somebody behind him, near our goal
                    _cover(eng, players, outfield, targets, own, going, *targets[first].tolist())
                return going
            pressers -= 1
        assert info is not None
        coming_down = info.lofted and eng.ball_z > 1.0 and not info.run_on
        px, py = eng.to_att(team, *(info.target if coming_down
                                    else eng.meet_spot[receiver].tolist()))
        trigger *= rules.travelling  # they close while it travels
    since = eng.t - eng.turnover_at
    if since < press.hunt:  # we've just lost it: the nearest men go straight after it
        trigger, pressers = max(trigger, rules.hunts), max(pressers, press.hunters)
    if px < rules.danger:  # near our goal it's always engaged, with a second man covering
        trigger = max(trigger, rules.danger_within)
        pressers = max(pressers, rules.danger_men)
    if own_man.helped(eng, team):
        helps = eng.defs.own_man.helped
        trigger, pressers = max(trigger, helps.trigger), max(pressers, helps.pressers)
    elif pressers <= 0 or (px > press.starts and since >= press.hunt):
        shape.presser = -1  # too far from our goal: they hold their shape and let them have it
        return going
    point = np.array([px, py])
    gaps = norms(own - point, axis=1).tolist()
    # How far each of them goes for it: his role, and how much running he has in him. Near our goal
    # everybody does.
    keen = {k: (1 + eng.role[players[k]].defending.press_bias * rules.bias)
            * (1.0 if px < rules.danger else float(eng.presses[players[k]])) for k in outfield}
    order = sorted((k for k in outfield if k not in going), key=lambda k: (
        gaps[k] / keen[k] - (rules.stick if players[k] == shape.presser else 0.0)))
    if not order:
        return going
    first = order[0]
    if gaps[first] > trigger * keen[first]:
        shape.presser = -1
        return going
    goal = math.hypot(px, MID_Y - py)
    gx, gy = -px / max(goal, 1e-6), (MID_Y - py) / max(goal, 1e-6)
    if abs(py - MID_Y) > rules.central:  # stand to the inside: show him down the line
        gy += rules.inside * (1.0 if py < MID_Y else -1.0)
        length = math.hypot(gx, gy)
        gx, gy = gx / length, gy / length
    i = players[first]
    if eng.owner >= 0:  # meet a man running with it where he'll be
        vx, vy = (eng.vel[eng.owner] * eng.attack_dir[team]).tolist()
        px, py = px + rules.meets * vx, py + rules.meets * vy
    # He holds the carrier up from a few metres off, nearer the nearer our goal is, and goes in
    # for the ball every now and then: more often in a side that presses.
    # Near our goal every side does it alike.
    closes, commits = (1.0, 1.0) if px < rules.danger else (press.closes, press.commits)
    away = max(rules.close, rules.stand_off.at(px) * closes)
    if eng.t >= shape.goes_in and gaps[first] < away + rules.from_near and eng.owner >= 0:
        calm, fierce = rules.aggression
        rate = rules.commits * commits \
            * (calm + (fierce - calm) * eng.a(i, "aggression") / 100)
        if eng.rng.random() < rate * UPDATE:
            shape.goes_in = eng.t + rules.lasts
            shape.goes_in_on = eng.owner
    going_in = eng.t < shape.goes_in and shape.presser == i and shape.goes_in_on == eng.owner
    if going_in:
        away = rules.close
    elif eng.owner >= 0:  # once he's nearer than that he stays there: he doesn't back off again
        away = max(rules.close, min(away, gaps[first]))
    targets[first] = (px + gx * away, py + gy * away)
    his = float(eng.pace[eng.owner]) if eng.owner >= 0 else 0.0
    if going_in or since < press.hunt:
        eng.urgent[i] = True
    elif gaps[first] > away + rules.steady:
        # He gets there quickly but under control, slowing as he comes up to him: at once near
        # our goal, and as fast as it takes further up.
        _hurries(eng, i, his + (gaps[first] - away) / rules.arrives, deep=px < rules.danger)
        eng.settle[i] = True
    else:  # close enough: he stays on his feet, and with him
        eng.effort[i] = min(rules.stays, max(float(eng.rates.jog),
                                             his / float(eng.top[i]) + rules.shuffles)
                            ) if px >= rules.danger else rules.stays
    shape.presser = i
    going.append(first)
    for _ in range(pressers - 1):
        if not _cover(eng, players, outfield, targets, own, going, px, py):
            break
    if eng.debug:
        eng.shape_debug[team]["pressers"] = [players[k] for k in going]
    return going


def _cover(eng: "MatchEngine", players: list[int], outfield: list[int], targets: Array,
           own: Array, going: list[int], px: float, py: float) -> bool:
    """One more man behind those already going to the ball: between it and our goal, a few metres
    off. Whoever was at it already goes on with it unless somebody else is much nearer. True if
    there was one near enough."""
    busy = eng.shapes[int(eng.team_of[players[0]])].busy
    rules = eng.defs.defending.press.cover
    goal = max(math.hypot(px, MID_Y - py), 1e-6)
    others = len(going) - 1
    deep = min(rules.behind + rules.further * others, 0.8 * goal)  # in front of it, not in it
    spot = np.array([px - px / goal * deep, py + (MID_Y - py) / goal * deep])
    spot[1] += (-1.0) ** len(going) * rules.apart * others
    free = [k for k in outfield if k not in going]
    if not free:
        return False
    away = norms(own - spot, axis=1).tolist()
    k = min(free, key=lambda k: away[k] - (rules.stick if players[k] in busy else 0.0))
    gap = away[k]
    if gap > rules.within:
        return False
    targets[k] = spot
    eng.effort[players[k]] = max(rules.effort, min(1.0, gap / rules.flat_out))
    going.append(k)
    return True


def _get_back(eng: "MatchEngine", players: list[int], layout: Layout, targets: Array, own: Array,
              bx: float) -> None:
    """A man out of his place gets back to it, in a hurry if it's behind him and the ball's near
    our goal, and the more he works for the side. Going across, or back up the pitch, he takes his
    time."""
    rules = eng.defs.defending.catch_up
    first, last = rules.between
    seconds = rules.near + (rules.far - rules.near) * clamp((bx - first) / (last - first), 0.0, 1.0)
    idx = np.array(players)
    way = targets - own
    gaps = norms(way, axis=1)
    back = way[:, 0] < -rules.behind * gaps
    pace = gaps / (np.where(back, 1.0, rules.easy) * seconds * eng.works[idx] * eng.top[idx])
    rates = eng.rates
    easy = np.minimum(rates.jog, rates.walk + rates.per_metre * gaps)
    for k in (pace > easy).nonzero()[0].tolist():
        i = players[k]
        if k == layout.keeper or eng.urgent[i]:
            continue
        if pace[k] >= 0.97:
            eng.urgent[i] = True
        else:
            eng.effort[i] = max(float(eng.effort[i]), float(pace[k]))


# --- the keeper ---------------------------------------------------------------------------


def _keeper(eng: "MatchEngine", team: int, players: list[int], layout: Layout, targets: Array,
            own: Array, bx: float, by: float) -> None:
    rules = eng.defs.defending.keeper
    k = layout.keeper
    i = players[k]
    if eng.state == "shot" and eng.shot_info is not None and eng.shot_info.keeper == i:
        targets[k] = eng.to_att(team, *eng.target[i].tolist())  # going for the shot
        eng.urgent[i] = True
        eng.settle[i] = eng.shot_info.outcome != "saved"  # or standing where he was
        return
    fetches = goes_for_it(eng, team, i)
    if fetches is not None:
        targets[k] = fetches
        eng.urgent[i] = True
        return
    lean = phase_mix(layout.keeper_leans, eng.defs.shape.defending.phases, bx)
    targets[k] = keeper_spot(eng, bx, by, lean * LENGTH)
    # Quickly across his goal when the ball is, and walking about when it's a long way off.
    gap = float(norm(targets[k] - own[k]))
    gaits = eng.defs.movement.gaits
    pace = gap / (rules.sets * float(eng.top[i]))
    if pace > min(gaits.jog, gaits.walk + gaits.per_metre * gap):
        eng.effort[i] = min(1.0, pace)
    if eng.owner >= 0 and bx < rules.closes and abs(by - MID_Y) < rules.closes_wide:
        # Is he clean through? Nobody but the keeper on his way to goal.
        far = max(math.hypot(bx, by - MID_Y), 1e-6)
        rel = own[layout.outfield] - (bx, by)
        along = (rel[:, 0] * -bx + rel[:, 1] * (MID_Y - by)) / far
        across = np.abs(rel[:, 0] * (MID_Y - by) + rel[:, 1] * bx) / far
        if not ((along > 0.5) & (along < far) & (across < rules.clear)).any():
            low, high = rules.halfway
            share = low + (high - low) * eng.a(i, "gk_one_on_ones") / 100
            if far < rules.rushes:
                share = 1.0
            targets[k] = (bx * share, MID_Y + (by - MID_Y) * share)
            eng.urgent[i] = True


def goes_for_it(eng: "MatchEngine", team: int, i: int) -> tuple[float, float] | None:
    """Where ``team``'s keeper ``i`` goes for a ball nobody has, if he does: the handiest place on
    its way that he's sure to be at before any of them, better in his own box, where he can use his
    hands. He leaves it to a team-mate who's there first, but one on its way into our goal he goes
    for whatever happens. None if he'd better stay where he is."""
    if eng.owner >= 0 or eng.state not in ("pass", "loose") or eng.restart is not None:
        return None
    ours = eng.state == "pass" and eng.pass_info is not None \
        and int(eng.team_of[eng.pass_info.passer]) == team
    if ours and float(eng.ball_v[0]) * eng.attack_dir[team] >= 0 \
            and eng.to_att(team, float(eng.ball[0]), 0.0)[0] > 0:
        return None  # it's for somebody else, and it isn't going towards our goal
    rules = eng.defs.defending.keeper
    speed = float(norm(eng.ball_v))
    along, high = chase.path(eng, _SOON)
    spots = eng.ball + eng.ball_v / max(speed, 1e-6) * along[:, None]
    at = eng.att_points(team, spots)
    over = (at[:, 0] <= 0.0).nonzero()[0]
    going_in = bool(len(over)) and abs(float(at[over[0], 1]) - MID_Y) < GOAL_HALF + 0.5 \
        and float(high[over[0]]) < GOAL_HEIGHT + 0.3
    if ours and not going_in:
        return None  # it's for somebody else
    hands = (at[:, 0] < BOX_DEPTH) & (np.abs(at[:, 1] - MID_Y) < BOX_HALF)
    way = spots - eng.pos[i]
    need = norms(way, axis=1)
    pace = (way @ eng.vel[i]) / np.maximum(need, 1e-6)
    wait = max(0.0, float(chase.reaction(eng)[i]) - (eng.t - eng.free_since))
    can = chase.REACH + run_distance(eng, i, _SOON - wait, pace)
    there = ((at[:, 0] > 0.3) & (high <= np.where(hands, rules.hands, chase.HEAD))
             & (np.hypot(at[:, 0], at[:, 1] - MID_Y) < rules.sweeps) & (can >= need))
    slow, quick = rules.sure
    sure = slow + (quick - slow) * eng.a(i, "gk_rushing_out") / 100
    margin = sure + rules.surer * ~hands
    safe = there & (_SOON + margin < _theirs(eng, team, spots, high)) if there.any() else there
    if safe.any():
        n = int(np.argmin(np.where(safe, need + rules.outside * ~hands, np.inf)))
        mates = eng.outfield_indices(team)
        first = float(np.min(eng.meet_at[mates], initial=math.inf))
        if not going_in and first < _SOON[n] - (rules.leaves if hands[n] else 0.0):
            return None
    elif going_in:  # he may not get there, but he has to try
        n = int(np.argmax(there)) if there.any() else int(over[0])
    else:
        return None
    return max(float(at[n, 0]), 0.5), float(at[n, 1])


def _theirs(eng: "MatchEngine", team: int, spots: Array, high: Array) -> float:
    """How soon (s from now) the first of them can be at the ball, on its way through ``spots`` at
    each of ``_SOON``. By the same clock as the keeper's own run: ``eng.meet_at`` rounds a man's up
    to its next step, as much as 0.9 s, so he set off for balls they were going to get to first."""
    rivals = eng.outfield_indices(1 - team)
    if not len(rivals):
        return math.inf
    way = spots[None, :, :] - eng.pos[rivals][:, None, :]
    need = norms(way, axis=2)
    pace = (way @ eng.vel[rivals][:, :, None])[:, :, 0] / np.maximum(need, 1e-6)
    waits = np.maximum(0.0, chase.reaction(eng)[rivals] - (eng.t - eng.free_since))
    can = chase.REACH + run_distance(eng, rivals[:, None], _SOON - waits[:, None], pace)
    at = ((can >= need) & (high <= chase.HEAD)).any(axis=0)
    return float(_SOON[int(at.argmax())]) if at.any() else math.inf


def keeper_spot(eng: "MatchEngine", bx: float, by: float, further: float = 0.0
                ) -> tuple[float, float]:
    """On the line from the ball to the middle of the goal, further off his line the further
    away the ball is (and ``further`` still, m, if that's his role)."""
    dx, dy = max(bx, 0.0), by - MID_Y
    distance = max(math.hypot(dx, dy), 1.0)
    rules = eng.defs.defending.keeper.off_his_line
    depth = min(float(np.interp(distance, rules.ball, rules.out)) + further, 0.8 * distance)
    return max(depth * dx / distance, 0.5), MID_Y + depth * dy / distance
