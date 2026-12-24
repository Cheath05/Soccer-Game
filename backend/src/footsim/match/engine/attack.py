"""What a side does off the ball while it has it (attack.yaml).

Everyone has a place in the side's shape, which follows the ball up the pitch and changes from
one phase to the next (``places``). On top of that each player has something to do, for a few
seconds at a time (``Intent``): most hold their place and find a yard of room round it, the
nearest of them close enough to give the man on the ball a pass; some run in behind, overlap,
underlap or arrive late; some drop, go wide or come inside; and with the ball wide near goal,
some get in the box. How often each man goes comes from his role's taste for it, his off_ball
and the side's instructions, and a side never sends so many that nobody's left behind the ball.

A run in behind is timed: he sets off short of the offside line, aims at a gap between two
defenders, and wants the ball as he gets there. If the man on the ball sees him go (his
vision), he looks for that pass then (actions.decide). If it doesn't come, he checks his run.

Everything here is in the side's attacking frame (x from its own goal).
"""

import math
from typing import TYPE_CHECKING

import numpy as np
import numpy.typing as npt

from footsim.defs.formations import Phase
from footsim.defs.roles import RunType
from footsim.match.engine import actions
from footsim.match.engine.layout import RUN_TYPES, Layout
from footsim.match.engine.pitch import (
    LENGTH,
    MID_Y,
    WIDTH,
    clamp,
    clip,
    lane_clearance,
    norms,
    offside_line,
)
from footsim.match.engine.state import Intent

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

Array = npt.NDArray[np.float64]

X_BACK, X_FRONT = 0.18, 0.70  # formation x of the back line and the strikers
INTENT = {run: Intent[run.name] for run in RunType}
RUN = {Intent[run.name]: run for run in RunType}
BEHIND, OVERLAP, UNDERLAP, ARRIVE, DROP, WIDE, INVERT = (RUN_TYPES.index(run) for run in (
    RunType.IN_BEHIND, RunType.OVERLAP, RunType.UNDERLAP, RunType.ARRIVE_LATE,
    RunType.DROP_DEEP, RunType.DRIFT_WIDE, RunType.INVERT))
_ANGLES = np.linspace(0, 2 * np.pi, 8, endpoint=False)
_RING = np.column_stack((np.cos(_ANGLES), np.sin(_ANGLES)))
_SHOWS = np.array([-0.7, 0.0, 0.7])  # radians either side of the line to his place he shows for it


# --- the shape ---------------------------------------------------------------------------


def places(eng: "MatchEngine", team: int, layout: Layout, bx: float, by: float
           ) -> tuple[Array, tuple[float, float], float]:
    """Everyone's place with the ball at (bx, by): the back line trails it, or comes up to meet
    their forwards; ours stand ``length`` further up, less the nearer the ball is to goal, or
    nearer their last line; and the formation is stretched between them. Also those two lines and
    the width."""
    rules = eng.defs.attack.shape
    push = eng.effect(team, "mentality").push
    low, high = rules.back
    far, near = rules.trail
    up = clamp((bx - 18.0) / 58.0, 0.0, 1.0)
    back = bx - (far + (near - far) * up)
    theirs = eng.att_points(team, eng.pos[eng.outfield_indices(1 - team)])[:, 0]
    if len(theirs) > 2:
        back = max(back, float(np.partition(theirs, 1)[1]) - rules.meets)
    back = clamp(back + push, low, high + push)
    long, short = rules.length
    front = back + long + (short - long) * up + push * 0.5
    line = offside_line(eng.att_points(team, eng.pos[eng.team_indices(1 - team)]), bx)
    front = min(front + rules.pins * clamp(line - 1.0 - front, 0.0, rules.reach), rules.front)
    width = float(eng.effect(team, "width").width)
    form = phase_mix(layout, rules.phases, bx)
    result = np.empty_like(form)
    result[:, 0] = back + (form[:, 0] - X_BACK) * (front - back) / (X_FRONT - X_BACK)
    result[:, 1] = MID_Y + (form[:, 1] - 0.5) * width + (by - MID_Y) * rules.shift
    return result, (back, front), width


def phase_mix(layout: Layout, centres: dict[Phase, float], bx: float) -> Array:
    """The formation with the ball at ``bx``: a mix of the two phases it lies between."""
    before, at = None, 0.0
    for phase, centre in centres.items():
        if bx <= centre:
            if before is None:
                return layout.places[phase]
            share = (bx - at) / (centre - at)
            return (1 - share) * layout.places[before] + share * layout.places[phase]
        before, at = phase, centre
    assert before is not None
    return layout.places[before]


def margin(eng: "MatchEngine", i: int) -> float:
    """m short of the offside line player ``i`` keeps himself: the better his off_ball, the finer
    he judges it."""
    raw, sharp = eng.defs.attack.behind.margin
    return raw + (sharp - raw) * eng.a(i, "off_ball") / 100


# --- each update -------------------------------------------------------------------------


def update(eng: "MatchEngine", team: int, idx: np.ndarray, layout: Layout, place: Array,
           back: float, ball: tuple[float, float]) -> Array:
    """Where each of ``idx`` wants to be now, with his side on the ball."""
    rules = eng.defs.attack
    shape = eng.shapes[team]
    bx, by = ball
    players = idx.tolist()
    own = eng.att_points(team, eng.pos[idx])
    opps = eng.team_indices(1 - team)
    opp_pts = eng.att_points(team, eng.pos[opps])
    line = offside_line(opp_pts, bx)
    carrier = eng.owner if eng.owner >= 0 and int(eng.team_of[eng.owner]) == team else -1
    if eng.debug:
        eng.shape_debug[team]["offside"] = round(eng.to_pitch(team, line, MID_Y)[0], 1)
    for i in players:
        if eng.intent[i] and eng.t >= eng.until[i]:
            finish(eng, i)
    if carrier >= 0 and (carrier != shape.carrier or shape.looks % rules.think_every == 0):
        _think(eng, team, players, layout, place, own, opp_pts, line, bx, by, carrier)
        shape.thought_at = eng.t
    shape.looks += 1
    shape.carrier = carrier

    targets: Array = place + eng.offset[idx]
    _hold_width(eng, team, players, layout, targets, bx, by)
    waiting = line - eng.margin[idx]  # nobody waits offside
    np.minimum(targets[:, 0], waiting, out=targets[:, 0])
    if layout.keeper >= 0:
        targets[layout.keeper] = (clamp(back - 18, 4, 18), MID_Y + (by - MID_Y) * 0.2)
    side = 1.0 if by >= MID_Y else -1.0
    for k, i in enumerate(players):
        intent = eng.intent[i]
        if not intent or i == carrier:
            continue
        limit = float(waiting[k])
        x, y = float(own[k, 0]), float(own[k, 1])
        sx, sy = eng.spot[i]
        effort = 0.0 if intent is Intent.BOX else rules.runs[RUN[intent]].effort
        checked = True
        if intent is Intent.IN_BEHIND:
            # Flat out through the line until the moment he wanted it has gone; then he checks
            # his run and gets back onside.
            checked = eng.t > eng.wants_it[i]
            targets[k] = (min(sx, limit) if checked else sx, sy)
        elif intent in (Intent.OVERLAP, Intent.UNDERLAP):
            out = MID_Y - 4.0 if intent is Intent.OVERLAP else 13.0
            eng.spot[i] = (min(bx + 22.0, LENGTH - 4.0), MID_Y + side * out)
            targets[k] = (min(bx + 11.0, limit), MID_Y + side * out)
        elif intent is Intent.ARRIVE_LATE:
            targets[k] = (min(sx, limit), sy)
        elif intent is Intent.BOX:
            # He waits a little short of his spot and goes as the ball's about to come in.
            goes = carrier >= 0 and eng.decide_at - eng.t < rules.box.darts
            targets[k] = (min(sx - (0.0 if goes else rules.box.waits), limit), sy)
            far = abs(sx - x) + abs(sy - y) > 8.0
            effort = 1.0 if goes else 0.88 if far else 0.0
        else:
            targets[k] = (min(sx, limit), sy)
        if effort >= 0.99:
            eng.urgent[i] = True
        else:
            eng.effort[i] = effort
        eng.running[i] = intent.forward and checked
    if eng.state == "shot":
        _follow_in(eng, players, layout, targets, own)
    # Anyone caught beyond their last line gets back onside.
    for k in np.flatnonzero(own[:, 0] > max(line, bx) - 0.2).tolist():
        i = players[k]
        if i != carrier and not (eng.intent[i] is Intent.IN_BEHIND and not eng.running[i]):
            eng.effort[i] = max(float(eng.effort[i]), 0.6)
    # A man out of his place gets back to it at the pace that takes.
    gaps = norms(targets - own, axis=1)
    pace = gaps / (rules.shape.catch_up * eng.top[idx])
    for k in np.flatnonzero(pace > eng.defs.movement.gaits.jog).tolist():
        i = players[k]
        if not eng.intent[i]:
            eng.effort[i] = max(float(eng.effort[i]), min(0.95, float(pace[k])))
    return targets


def _follow_in(eng: "MatchEngine", players: list[int], layout: Layout, targets: Array,
               own: Array) -> None:
    """A shot's on its way: the nearest men follow it in, in case it comes back out."""
    rules = eng.defs.attack.rebounds
    away = norms(own - np.array([LENGTH, MID_Y]), axis=1).tolist()
    shooter = eng.shot_info.shooter if eng.shot_info is not None else -1
    near = sorted((k for k in layout.outfield
                   if away[k] < rules.within and players[k] != shooter), key=lambda k: away[k])
    for n, k in enumerate(near[:rules.men]):
        side = 1.0 if own[k, 1] >= MID_Y else -1.0
        targets[k] = (LENGTH - rules.to, MID_Y + side * (2.5 + 2.0 * n))
        eng.urgent[players[k]] = True


def finish(eng: "MatchEngine", i: int) -> None:
    """Player ``i``'s run (or job) is over: back to his place, and a rest before the next."""
    run = RUN.get(Intent(eng.intent[i]))
    if run is not None:
        low, high = eng.defs.attack.runs[run].rest
        eng.ready[i] = eng.t + low + (high - low) * float(eng.rng.random())
        eng.margin[i] = margin(eng, i)
    eng.intent[i] = Intent.HOLD


def stop(eng: "MatchEngine", team: int) -> None:
    """The side has lost the ball: nobody's running for it any more."""
    for i in eng.team_indices(team).tolist():
        eng.intent[i] = Intent.HOLD
        eng.offset[i] = 0.0
        eng.offset_until[i] = 0.0


def _hold_width(eng: "MatchEngine", team: int, players: list[int], layout: Layout,
                targets: Array, bx: float, by: float) -> None:
    """Somebody always stretches them on each wing: the full-back while the side is building from
    the back, and the man furthest forward there once it's up the pitch, or the full-back again
    when he has gone inside or in behind. With the ball over on the other side he comes in a few
    metres. The other man on that wing doesn't stand out there with him: he comes inside, further
    the further away the ball is."""
    touch = eng.effect(team, "width").touch
    tucks = eng.defs.attack.shape.tucks
    building, forward = tucks.takes_over
    up = clamp((bx - building) / (forward - building), 0.0, 1.0)
    for side, front, back in ((-1.0, layout.front_wide[0], layout.back_wide[0]),
                              (1.0, layout.front_wide[1], layout.back_wide[1])):
        away = clamp((by - MID_Y) * -side / 25.0, 0.0, 1.0)  # how far over the ball is
        wide = MID_Y + side * (MID_Y - touch - tucks.over * away)
        inside = MID_Y + side * (tucks.inside + tucks.follows * (by - MID_Y) * side)
        # How much of the width each of them holds: all of it if there's only one of them.
        holds = 1.0 if back < 0 else 0.0 if front < 0 or eng.intent[players[front]] else up
        for k, part in ((front, holds), (back, 1.0 - holds)):
            if k < 0 or (k == back and back == front) or eng.intent[players[k]]:
                continue
            spot = part * wide + (1 - part) * inside
            targets[k, 1] += (spot - targets[k, 1]) * (part + (1 - part) * tucks.share)
            if k == back:
                targets[k, 0] += 5.0 * part * up


# --- deciding who does what --------------------------------------------------------------


def _think(eng: "MatchEngine", team: int, players: list[int], layout: Layout, place: Array,
           own: Array, opp_pts: Array, line: float, bx: float, by: float, carrier: int) -> None:
    rules = eng.defs.attack
    pts = own.tolist()
    gaps = norms(opp_pts - np.array([bx, by]), axis=1) if len(opp_pts) else np.full(1, 99.0)
    pressed = float(gaps.min()) < 1.8
    if bx > rules.box.close or (bx > rules.box.start and abs(by - MID_Y) > rules.box.wide):
        _fill_box(eng, team, players, layout, pts, line, by, carrier)
    _send_runners(eng, team, players, layout, place, pts, opp_pts, line, bx, by, carrier, pressed)
    _find_space(eng, team, players, layout, place, own, opp_pts, line, bx, by, carrier)


def _send_runners(eng: "MatchEngine", team: int, players: list[int], layout: Layout,
                  place: Array, pts: list[list[float]], opp_pts: Array, line: float, bx: float,
                  by: float, carrier: int, pressed: bool) -> None:
    """Who goes, and where. Each man goes at most one way at a time, at a rate."""
    rules = eng.defs.attack
    mentality = eng.effect(team, "mentality")
    width, passing = eng.effect(team, "width"), eng.effect(team, "passing")
    countering = actions._countering(eng, team, bx)
    seconds = min(1.0, eng.t - eng.shapes[team].thought_at)
    gone = [i for i in players if Intent(eng.intent[i]).forward]
    room = mentality.runners + (2 if countering else 0) - len(gone)
    at_home = sum(1 for k in layout.outfield if pts[k][0] < bx - 1.0
                  and not Intent(eng.intent[players[k]]).forward)
    keenness = seconds * mentality.runs * (rules.counter if countering else 1.0) \
        * (rules.pressed if pressed else 1.0)
    side = 1.0 if by >= MID_Y else -1.0
    wide = abs(by - MID_Y)
    rolls = eng.rng.random(len(players)).tolist()
    space_behind = LENGTH - line
    places = place.tolist()
    low, high = rules.off_ball
    # The furthest forward first: they're who a side with one runner wants running.
    for k in sorted(layout.outfield, key=lambda k: -places[k][0]):
        i = players[k]
        if i == carrier or eng.intent[i] or eng.t < eng.ready[i] or eng.wind[i] < rules.wind:
            continue
        taste = layout.taste[k]
        x, y = pts[k]
        distance = math.hypot(x - bx, y - by)
        chances: list[tuple[float, int]] = []
        covered = at_home - (x < bx - 1.0) >= mentality.rest
        if room > 0:
            if (taste[BEHIND] and bx > rules.behind.ball and x > bx - 4.0 and 6.0 < distance < 50.0
                    and -0.3 < line - x < rules.behind.start and space_behind > rules.behind.room):
                chances.append((taste[BEHIND] * passing.behind, BEHIND))
            if covered:
                near_side = layout.flank[k] == int(side)
                if (taste[OVERLAP] and near_side and k in layout.back_wide and bx > 38.0
                        and x < bx + 4.0 and 6.0 < wide < 30.0 and distance < 32.0):
                    chances.append((taste[OVERLAP] * width.overlap, OVERLAP))
                if (taste[UNDERLAP] and wide > 17.0 and (y - MID_Y) * side > -6.0 and bx > 38.0
                        and x < bx + 5.0 and distance < 30.0):
                    chances.append((taste[UNDERLAP] * width.underlap, UNDERLAP))
                if taste[ARRIVE] and bx > 68.0 and bx - 24.0 < x < line - 3.0:
                    chances.append((taste[ARRIVE], ARRIVE))
        if taste[DROP] and bx < 74.0 and x - bx > 14.0:
            chances.append((taste[DROP] * passing.drop, DROP))
        if taste[WIDE] and 30.0 < bx < 85.0 and abs(y - MID_Y) < 14.0 and wide > 4.0:
            chances.append((taste[WIDE], WIDE))
        if taste[INVERT] and bx > 40.0 and layout.flank[k] and abs(y - MID_Y) > 14.0:
            chances.append((taste[INVERT] * width.invert, INVERT))
        if not chances:
            continue
        keen = keenness * (low + (high - low) * eng.a(i, "off_ball") / 100)
        roll = rolls[k]
        for share, what in chances:
            roll -= keen * share * rules.runs[RUN_TYPES[what]].rate
            if roll < 0:
                _set_off(eng, i, what, x, y, line, bx, by, side, opp_pts, carrier)
                if what <= ARRIVE:
                    room -= 1
                    at_home -= x < bx - 1.0
                break


def _set_off(eng: "MatchEngine", i: int, what: int, x: float, y: float, line: float, bx: float,
             by: float, side: float, opp_pts: Array, carrier: int) -> None:
    """Player ``i`` starts a run: where to, and for how long."""
    rules = eng.defs.attack
    run = RUN_TYPES[what]
    low, high = rules.runs[run].lasts
    lasts = low + (high - low) * float(eng.rng.random())
    raw = 1 - eng.a(i, "off_ball") / 100
    eng.intent[i] = INTENT[run]
    eng.run_no[i] += 1
    eng.offset[i] = 0.0
    if what == BEHIND:
        r = rules.behind
        eng.margin[i] = margin(eng, i) + r.slip * raw * float(eng.rng.normal())
        gap = _channel(opp_pts, line, x, y, r.outside, eng.rng.normal(0, 4.0 * raw))
        eng.spot[i] = (min(line + r.beyond, LENGTH - 6.0), gap + (MID_Y - gap) * 0.25)
        # When he'll be where he wants it: a little short of the line, at a run.
        away = max(0.0, line - r.release - x)
        lead = math.hypot(eng.spot[i, 0] - x, eng.spot[i, 1] - y) / max(eng.spot[i, 0] - x, 1.0)
        until = r.starts + away * min(lead, 1.6) / max(r.pace * float(eng.top[i]), 1.0)
        lasts = max(lasts, until + 0.8)
        eng.wants_it[i] = eng.t + until + r.waits
        actions.call_for_it(eng, carrier, i, until)
    elif what == ARRIVE:
        eng.spot[i] = (LENGTH - 11.5, MID_Y - side * float(eng.rng.uniform(-3.0, 6.0)))
        actions.call_for_it(eng, carrier, i, 0.9)
    elif what in (OVERLAP, UNDERLAP):
        actions.call_for_it(eng, carrier, i, 1.4)
    elif what == DROP:
        eng.spot[i] = (max(bx + 9.0, x - 13.0), y + (by - y) * 0.35)
    elif what == WIDE:
        eng.spot[i] = (clamp(bx + 10.0, 20.0, 92.0), MID_Y + side * 26.0)
    else:  # inside from the wing
        out = 1.0 if y > MID_Y else -1.0
        eng.spot[i] = (min(line - 5.0, max(x, bx + 6.0)), MID_Y + out * 11.0)
    eng.until[i] = eng.t + lasts


def _channel(opp_pts: Array, line: float, x: float, y: float, outside: float,
             misread: float) -> float:
    """The y he runs through their last line at: the widest gap between two of its defenders
    (or outside the last one) that isn't far from him."""
    last = sorted(float(p[1]) for p in opp_pts if line - 7.0 < p[0] < LENGTH - 7.0)
    if not last:
        return y
    gaps = [((a + b) / 2, b - a) for a, b in zip(last, last[1:], strict=False)]
    gaps += [(max(4.0, last[0] - outside), min(14.0, 2 * last[0])),
             (min(WIDTH - 4.0, last[-1] + outside), min(14.0, 2 * (WIDTH - last[-1])))]
    return clamp(max(gaps, key=lambda g: min(g[1], 14.0) - 0.9 * abs(g[0] - y))[0] + misread,
                 4.0, WIDTH - 4.0)


def _fill_box(eng: "MatchEngine", team: int, players: list[int], layout: Layout,
              pts: list[list[float]], line: float, by: float, carrier: int) -> None:
    """The ball's wide near goal: get men in for it, at the near post, the far post, the penalty
    spot and the edge of the box, whoever's nearest to each."""
    rules = eng.defs.attack.box
    side = 1.0 if by >= MID_Y else -1.0
    spots = [(LENGTH - 6.0, MID_Y + side * 4.5), (LENGTH - 6.5, MID_Y - side * 6.0),
             (LENGTH - 11.0, MID_Y - side * 1.0), (LENGTH - 17.0, MID_Y + side * 4.0)]
    wanted = spots[:eng.effect(team, "mentality").box]
    there = [i for i in players if eng.intent[i] is Intent.BOX]
    for i in there:  # those already in stay in, as long as the ball's still there
        eng.until[i] = eng.t + rules.lasts
        spot = min(wanted, key=lambda s: math.hypot(s[0] - eng.spot[i, 0], s[1] - eng.spot[i, 1]),
                   default=None)
        if spot is not None:
            wanted.remove(spot)
            eng.spot[i] = spot
    free = [k for k in layout.outfield if players[k] != carrier
            and eng.intent[players[k]] not in (Intent.BOX, Intent.IN_BEHIND, Intent.OVERLAP)
            and k not in layout.centre_backs and pts[k][0] > 62.0
            and not (layout.flank[k] == int(side) and k in layout.back_wide)]
    for spot in wanted:
        if not free:
            return
        k = min(free, key=lambda k: math.hypot(pts[k][0] - spot[0], pts[k][1] - spot[1])
                - 0.12 * pts[k][0])
        free.remove(k)
        i = players[k]
        eng.intent[i] = Intent.BOX
        eng.until[i] = eng.t + rules.lasts
        eng.spot[i] = spot
        eng.offset[i] = 0.0


def _find_space(eng: "MatchEngine", team: int, players: list[int], layout: Layout,
                place: Array, own: Array, opp_pts: Array, line: float, bx: float, by: float,
                carrier: int) -> None:
    """Men holding their places near the ball look for a yard round them: room from the nearest
    opponent, a clear pass to them, and not far to go. The nearest few also look at coming to
    the ball. Each keeps to what he finds for a couple of seconds; how well he judges it is his
    off_ball."""
    rules = eng.defs.attack.space
    if not len(opp_pts):
        return
    ball = np.array([bx, by])
    away = norms(place - ball, axis=1).tolist()
    idle = [k for k in layout.outfield if players[k] != carrier and not eng.intent[players[k]]
            and away[k] < rules.near]
    near = sorted(idle, key=lambda k: away[k])[:eng.effect(team, "passing").support]
    fresh = eng.shapes[team].carrier != carrier
    due = [k for k in idle if eng.t >= eng.offset_until[players[k]] or (fresh and k in near)]
    if not due:
        return
    ks = np.array(due)
    here = place[ks]
    angle = np.arctan2(here[:, 1] - by, here[:, 0] - bx)
    shows = angle[:, None] + _SHOWS
    spots = np.empty((len(due), 1 + len(_RING) + len(_SHOWS), 2))
    spots[:, 0] = here
    spots[:, 1:9] = here[:, None, :] + layout.reach[ks][:, None, None] * _RING[None]
    spots[:, 9:, 0] = bx + rules.support * np.cos(shows)
    spots[:, 9:, 1] = by + rules.support * np.sin(shows)
    spots[..., 0] = clip(spots[..., 0], 2.0, min(line - 0.5, LENGTH - 2.0))
    spots[..., 1] = clip(spots[..., 1], 2.0, WIDTH - 2.0)
    flat = spots.reshape(-1, 2)
    rel = flat[:, None, :] - opp_pts[None, :, :]
    room = np.sqrt((rel * rel).sum(axis=2)).min(axis=1).reshape(spots.shape[:2])
    lane = lane_clearance(ball, flat, opp_pts).reshape(room.shape)
    helping = np.array([k in near for k in due])
    drift = np.where(helping, rules.support_drift, rules.drift)[:, None] \
        * norms(spots - here[:, None, :], axis=2)
    travel = rules.travel * norms(spots - own[ks][:, None, :], axis=2)
    raw = np.array([1 - eng.a(players[k], "off_ball") / 100 for k in due])
    score = (np.minimum(room, rules.gap) + rules.lane * np.minimum(lane, 5.0) - drift - travel
             + rules.misjudged * raw[:, None] * eng.rng.standard_normal(room.shape))
    score[~helping, 9:] = -np.inf
    best = np.argmax(score, axis=1)
    low, high = rules.holds
    holds = low + (high - low) * eng.rng.random(len(due))
    for n, k in enumerate(due):
        i = players[k]
        eng.offset[i] = spots[n, best[n]] - here[n]
        eng.offset_until[i] = eng.t + holds[n]
