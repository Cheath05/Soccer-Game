"""The one man somebody plays himself, on a controller (own_man.yaml; docs/plans/player-career.md).

He runs where the stick says, as fast as his ratings let him, and what he does with the ball, or
to get it, is the player's to choose. How well it comes off is up to his ratings, by the same rules
as everybody else's: a pass goes astray, a shot is saved and a tackle is a foul as often as his
passing, finishing and tackling have it, for where he is and who's on him.

The pad is applied between two ticks (``take``), like any other command of a watched match, so a
match can be played again from its log. Then, each tick, ``before`` does what was pressed, ``on_the_
ball`` takes the place of his own decisions, and ``steers`` that of where he'd have run. His side
doesn't count on him to press, mark or chase (``but_him``), and hears him call (``asked``).

While ``hands`` are off him, and in every match nobody plays in, he's like all the others."""

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np

from footsim.defs.positions import PositionGroup
from footsim.match.engine import actions, duels
from footsim.match.engine.pitch import (
    GOAL_HALF,
    GOAL_HEIGHT,
    LENGTH,
    MID_Y,
    WIDTH,
    clamp,
    norm,
    norms,
    offside_line,
)
from footsim.match.engine.state import Intent

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

STRIKES = ("pass", "through", "lob", "shoot")  # cross, triangle, square, circle


@dataclass(frozen=True)
class Strike:
    """A button let go of: what he means to do with the ball."""

    what: str
    held: float  # 0 to 1: how full the bar was
    l1: bool
    r1: bool
    x: float  # the stick, as it was then
    y: float
    at: float  # when he may do it...
    until: float  # ...and until when he still means to


@dataclass(frozen=True)
class Placed:
    """Where a shot of his is meant to go, and what that does for its chances (start_shot)."""

    y: float  # attacking frame, where it's to cross the line...
    z: float
    scores: float  # x how often it's a goal
    misses: float  # share that miss because of how he went about it
    over: bool  # ...by going over
    pace: float


@dataclass
class OwnMan:
    i: int
    on: bool = False  # somebody's playing him now
    x: float = 0.0  # the stick, pitch coordinates, at most 1 long
    y: float = 0.0
    sprint: bool = False
    l1: bool = False
    l2: bool = False
    r1: bool = False
    pressed: list[tuple[str, str, float, bool, bool]] = field(default_factory=list)
    held: set[str] = field(default_factory=set)  # strikes being wound up
    contains: bool = False
    want: Strike | None = None
    call: str | None = None
    call_until: float = -1.0
    called_at: float = -99.0
    heard: int = -1  # the man on the ball who has heard it
    skill_until: float = -1.0
    skill_at: float = -99.0
    goes_in: tuple[float, bool] | None = None  # when, and whether he goes to ground
    slid: tuple[float, float, float] | None = None  # when he went to ground, and which way

    @property
    def stick(self) -> float:
        return math.hypot(self.x, self.y)


def playing(eng: "MatchEngine", i: int) -> bool:
    """Is player ``i`` being played by somebody?"""
    own = eng.own
    return own is not None and own.on and own.i == i


def is_his(eng: "MatchEngine", i: int) -> bool:
    """Is ``i`` the man somebody has come to play, whether or not he's playing him just now?"""
    return eng.own is not None and eng.own.i == i


# --- the controller ------------------------------------------------------------------------


def take(eng: "MatchEngine", pad: dict[str, Any]) -> None:
    """How the controller stands now, and what has been pressed and let go of since."""
    own = eng.own
    if own is None:
        raise ValueError("nobody is being played in this match")
    x, y = float(pad.get("x", 0.0)), float(pad.get("y", 0.0))
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValueError("the stick is nowhere")
    long = max(1.0, math.hypot(x, y))
    own.x, own.y = x / long, y / long
    if own.stick < eng.defs.own_man.moves.dead:
        own.x = own.y = 0.0
    own.sprint, own.l1, own.l2, own.r1 = (bool(pad.get(k)) for k in ("sprint", "l1", "l2", "r1"))
    if own.on:
        for what, how, held, l1, r1 in pad.get("did", ())[:12]:
            own.pressed.append((str(what), str(how), clamp(float(held), 0.0, 1.0),
                                bool(l1), bool(r1)))


def hands(eng: "MatchEngine", on: bool) -> None:
    """Somebody takes him over, or lets him play by himself again."""
    own = eng.own
    if own is None:
        raise ValueError("nobody is being played in this match")
    if on and not eng.active[own.i]:
        raise ValueError("he's off the pitch")
    eng.own = OwnMan(own.i, on=on)
    eng.intent[own.i] = Intent.HOLD
    if eng.owner == own.i:
        eng.decide_at = math.inf if on else eng.t + 0.3


def before(eng: "MatchEngine") -> None:
    """The start of a tick: what has been pressed is done."""
    own = eng.own
    assert own is not None
    if not eng.active[own.i]:
        own.on = False
        return
    pressed, own.pressed = own.pressed, []
    for what, how, held, l1, r1 in pressed:
        if how == "down":
            _down(eng, own, what)
        elif what == "pass":
            own.contains = False
        if how == "up" and what in own.held:
            own.held.discard(what)
            own.want = _means(eng, own, what, held, l1, r1)
    if own.want is not None and eng.t > own.want.until:
        own.want = None
    if own.goes_in is not None and eng.t >= own.goes_in[0] - 1e-6:
        sliding, own.goes_in = own.goes_in[1], None
        _goes_in(eng, own.i, sliding=sliding)
    _calls(eng, own)


def _means(eng: "MatchEngine", own: OwnMan, what: str, held: float, l1: bool, r1: bool) -> Strike:
    rules = eng.defs.own_man
    winds_up = rules.swings.of(what)
    if what == "shoot":
        winds_up += (rules.shots.power if l1 and r1 else rules.shots.finesse if r1
                    else rules.shots.chip).winds_up if l1 or r1 else 0.0
    return Strike(what, held, l1, r1, own.x, own.y, eng.t + winds_up,
                  eng.t + winds_up + rules.keeps)


def _down(eng: "MatchEngine", own: OwnMan, what: str) -> None:
    """A button goes down: what it's for depends on who has the ball."""
    i, team = own.i, int(eng.team_of[own.i])
    if eng.owner == i or _coming_to_him(eng, i):
        if what in STRIKES:
            own.held.add(what)
        elif what == "skill" and eng.owner == i:
            rules = eng.defs.own_man.skill
            if eng.t - own.skill_at >= rules.again:
                own.skill_at, own.skill_until = eng.t, eng.t + rules.lasts
                eng.vel[i] *= rules.slows
                eng.emit("skill", team, i)
        return
    if eng.restart is not None:
        return
    if eng.possession_team() == team and eng.state != "loose":
        if what in STRIKES and eng.t - own.called_at >= eng.defs.own_man.calls.again:
            own.call, own.called_at, own.heard = what, eng.t, -1
            own.call_until = eng.t + eng.defs.own_man.calls.lasts
            eng.emit("call", team, i, want=what)
        return
    if what == "pass":
        own.contains = True
    elif what == "shoot":
        _readies(eng, own, sliding=False)
    elif what == "lob":
        _readies(eng, own, sliding=True)


def _coming_to_him(eng: "MatchEngine", i: int) -> bool:
    """Is the ball on its way to him, or loose and his to get to?"""
    if eng.state == "pass" and eng.pass_info is not None:
        return eng.pass_info.receiver == i
    return eng.state == "loose" and float(norm(eng.ball - eng.pos[i])) < 6.0


def _readies(eng: "MatchEngine", own: OwnMan, sliding: bool) -> None:
    """He sets himself to go in: it takes a moment for his foot to get there."""
    if own.goes_in is not None or eng.t < eng.tackle_ready[own.i]:
        return
    swings = eng.defs.own_man.swings
    own.goes_in = eng.t + (swings.slide if sliding else swings.tackle), sliding


def _goes_in(eng: "MatchEngine", k: int, sliding: bool) -> None:
    """He goes in for the ball: from too far off, or with nobody there, he has only lost time."""
    rules = eng.defs.own_man.tackles
    i = eng.owner
    if eng.restart is not None or i == k:
        return
    if sliding:
        own = eng.own
        assert own is not None
        way = _slides(eng, k, own)
        own.slid = (eng.t, *way)
    if i >= 0 and eng.team_of[i] != eng.team_of[k] and not eng.in_hands:
        gap = float(norm(eng.pos[i] - eng.pos[k]))
        if gap <= (rules.slides if sliding else rules.reach):
            opps = eng.outfield_indices(int(eng.team_of[k]))
            gaps = norms(eng.pos[opps] - eng.pos[i], axis=1)
            duels.duel(eng, k, i, gap, duels.crowd(eng, gaps), take_on=False, sliding=sliding)
            if sliding and eng.owner == i:
                eng.tackle_ready[k] = eng.t + max(rules.grounded, eng.defs.duels.beaten_recovery)
            return
    eng.tackle_ready[k] = eng.t + (rules.grounded if sliding else rules.misses)
    eng.emit("lunge", int(eng.team_of[k]), k, at=(float(eng.pos[k, 0]), float(eng.pos[k, 1])),
             sliding=sliding, away=round(float(norm(eng.ball - eng.pos[k])), 1))


def _slides(eng: "MatchEngine", k: int, own: OwnMan) -> tuple[float, float]:
    """Which way he goes to ground: at the ball, or the way the stick says if it's nowhere near."""
    way = eng.ball - eng.pos[k]
    if float(norm(way)) > 6.0 and own.stick:
        way = np.array([own.x, own.y])
    far = float(norm(way))
    return (float(way[0]) / far, float(way[1]) / far) if far > 0.1 else (0.0, 0.0)


def _down_there(eng: "MatchEngine", own: OwnMan) -> bool:
    """On the grass after a slide: it carries him on a little way, and then he has to get up."""
    if own.slid is None:
        return False
    since, x, y = own.slid
    rules, i = eng.defs.own_man.tackles, own.i
    if eng.t >= since + rules.grounded or eng.owner == i:
        own.slid = None
        return False
    on = eng.t < since + rules.carries
    eng.target[i] = eng.pos[i] + np.array([x, y]) * (eng.defs.own_man.moves.ahead if on else 0.0)
    eng.urgent[i], eng.effort[i] = on, 0.0
    eng.running[i] = eng.settle[i] = False
    return True


# --- calling for it ------------------------------------------------------------------------


def _calls(eng: "MatchEngine", own: OwnMan) -> None:
    """The man on the ball hears him, and looks up."""
    if own.call is None:
        return
    i, by = own.i, eng.owner
    if eng.t > own.call_until or by == i or eng.possession_team() != int(eng.team_of[i]):
        own.call = None
        eng.intent[i] = Intent.HOLD
        return
    if by < 0:
        return
    if own.call == "through":  # as he'd be seen setting off by himself
        if not Intent(eng.intent[i]).forward:
            eng.run_no[i] += 1
        eng.intent[i], eng.until[i] = Intent.IN_BEHIND, own.call_until
        eng.wants_it[i] = own.call_until
        eng.seen[(by, i)] = (eng.run_no[i], True)
    if own.heard != by and not eng.in_hands:
        own.heard = by
        eng.decide_at = min(eng.decide_at,
                            max(eng.act_from, eng.t + eng.defs.own_man.calls.hears))


def asked(eng: "MatchEngine", by: int, options: "list[actions.Option]"
          ) -> "list[actions.Option]":
    """What the man on the ball, ``by``, makes of what he could do, with our man calling: he
    fancies what was called for more, and still weighs it against the rest."""
    own = eng.own
    if own is None or not own.on or own.call is None or eng.team_of[by] != eng.team_of[own.i]:
        return options
    rules = eng.defs.own_man.calls
    better = []
    for pull, kind, what in options:
        if own.call == "shoot":
            pull += rules.shoot if kind == "shot" else 0.0
        elif isinstance(what, actions.PassOption) and what.receiver == own.i and (
                kind in ("pass", "through") if own.call == "pass"
                else kind == "through" or what.seconds is not None if own.call == "through"
                else kind == "cross" or what.lofted):
            pull += rules.pull
        better.append((pull, kind, what))
    return better


# --- short halves ---------------------------------------------------------------------------


def short_halves(eng: "MatchEngine", minutes: float) -> None:
    """The match is to go by in halves of so many real minutes (45: as it is). The play keeps its
    pace; the clock runs faster, tires them as fast, and everybody's livelier."""
    rules = eng.defs.own_man.short
    eng.clock_rate = 45.0 / minutes
    eng.lively = clamp(math.log(45.0 / minutes) / math.log(45.0 / rules.full), 0.0, 1.0)


def livens(eng: "MatchEngine", i: int, options: "list[actions.Option]", bx: float
           ) -> "list[actions.Option]":
    """What ``i`` could do with the ball ``bx`` m up the pitch, in a short match: getting forward
    and having a shot count for more."""
    rules, much = eng.defs.own_man.short, eng.lively
    result = []
    for pull, kind, what in options:
        if kind == "shot":
            pull += much * rules.shoots
        elif what is not None:
            pull += much * rules.forward * clamp((what.target[0] - bx) / 10, -2.0, 2.0)
        result.append((pull, kind, what))
    return result


def eager(eng: "MatchEngine", most: float) -> float:
    """x something that's ``most`` times as much in the shortest match, and as it is in a real
    one."""
    return 1.0 + (most - 1.0) * eng.lively


# --- running -------------------------------------------------------------------------------


def but_him(eng: "MatchEngine", players: list[int], rows: list[int]) -> list[int]:
    """``rows`` of ``players`` without a man somebody's playing: nobody counts on him."""
    own = eng.own
    if own is None or not own.on:
        return rows
    return [k for k in rows if players[k] != own.i]


def helped(eng: "MatchEngine", team: int) -> bool:
    """Has he asked for a team-mate to go to the ball (R1)?"""
    own = eng.own
    return own is not None and own.on and own.r1 and int(eng.team_of[own.i]) == team


def steers(eng: "MatchEngine") -> None:
    """Where he's going, in place of where he'd have gone by himself."""
    own = eng.own
    assert own is not None
    rules = eng.defs.own_man.moves
    i, team = own.i, int(eng.team_of[own.i])
    has_it = eng.owner == i
    restart = eng.restart
    if eng.at_break or eng.shootout is not None:
        return
    if restart is not None and (restart.kind == "kickoff" or restart.taker == i
                                or restart.team != team or own.stick == 0):
        return  # he's put in his place for it
    if restart is None and _down_there(eng, own):
        return
    if own.l1 and not has_it and own.stick == 0:
        return  # he takes up his position by himself
    here = eng.pos[i]
    meets = _meets(eng, i, own)
    if meets is not None:
        eng.target[i], eng.urgent[i], eng.running[i] = meets, True, False
        return
    if own.contains and eng.owner >= 0 and eng.team_of[eng.owner] != team:
        _contains(eng, i, team)
        return
    eng.running[i] = eng.settle[i] = False
    slow = own.l2 and not own.sprint
    if own.stick == 0:
        eng.target[i] = here
        eng.urgent[i], eng.effort[i] = False, 0.0
    else:
        eng.target[i] = here + np.array([own.x, own.y]) / own.stick * rules.ahead
        eng.urgent[i] = own.sprint
        eng.effort[i] = (rules.jockeys if slow else rules.jogs) * own.stick
        _in_behind(eng, i, team, own)
    if has_it:
        eng.carry_target = eng.target[i].copy() if own.stick else None
        eng.carry_urgent, eng.carry_effort = bool(eng.urgent[i]), float(eng.effort[i])
        eng.taking_on = own.stick > 0 and not own.l2


def _in_behind(eng: "MatchEngine", i: int, team: int, own: OwnMan) -> None:
    """Sprinting at their goal with his side on the ball, he's making a run: they may see it."""
    if own.call is not None or eng.owner == i:
        return
    going = own.sprint and own.x * eng.attack_dir[team] > 0.7 * own.stick \
        and eng.possession_team() == team
    if going and eng.intent[i] is not Intent.IN_BEHIND:
        eng.intent[i] = Intent.IN_BEHIND
        eng.run_no[i] += 1
    elif not going and eng.intent[i] is not Intent.HOLD:
        eng.intent[i] = Intent.HOLD
    eng.until[i] = eng.wants_it[i] = eng.t + 1.0


def _meets(eng: "MatchEngine", i: int, own: OwnMan) -> np.ndarray | None:
    """Where he goes for a ball that's his to meet, if the stick isn't taking him away from it."""
    if eng.owner >= 0 or eng.state not in ("pass", "loose") or eng.restart is not None:
        return None
    info = eng.pass_info
    if eng.state == "pass" and info is not None and info.receiver == i:
        spot = np.array(eng.target[i]) if own.stick == 0 else eng.meet_spot[i]
        if eng.t < info.read_at:
            spot = np.array(info.intended or info.target)
    elif eng.state == "loose":
        mates = eng.outfield_indices(int(eng.team_of[i]))
        if eng.meet_at[i] > float(np.min(eng.meet_at[mates])) + 1e-6:
            return None
        spot = eng.meet_spot[i]
    else:
        return None
    if own.stick:
        way = spot - eng.pos[i]
        far = float(norm(way))
        if far > 1.0:
            off = (way[0] * own.x + way[1] * own.y) / (far * own.stick)
            if off < math.cos(math.radians(eng.defs.own_man.moves.helps)):
                return None
    return spot


def _contains(eng: "MatchEngine", i: int, team: int) -> None:
    """X held: he gets goal-side of the man on the ball and stays there."""
    x, y = eng.to_att(team, *eng.pos[eng.owner].tolist())
    goal = max(math.hypot(x, MID_Y - y), 1e-6)
    away = eng.defs.own_man.tackles.contains
    spot = np.array(eng.to_pitch(team, x - x / goal * away, y + (MID_Y - y) / goal * away))
    eng.target[i] = spot
    eng.urgent[i] = float(norm(spot - eng.pos[i])) > 2.0
    eng.effort[i] = max(eng.defs.own_man.moves.jogs,
                        min(1.0, float(eng.pace[eng.owner]) / float(eng.top[i])))
    eng.running[i], eng.settle[i] = False, True


# --- on the ball ---------------------------------------------------------------------------


def on_the_ball(eng: "MatchEngine") -> None:
    """He has it: nothing happens to it until he says so, or somebody takes it off him."""
    own = eng.own
    assert own is not None
    i, team = own.i, int(eng.team_of[own.i])
    opps = eng.outfield_indices(1 - team)
    gaps = norms(eng.pos[opps] - eng.pos[i], axis=1)
    if duels.contest(eng, i, opps, gaps) or duels.smother(eng, i):
        return
    want = own.want
    way = _way(eng, i, team, want) if want is not None else (
        math.atan2(own.y, own.x) if own.stick else None)
    actions.turn(eng, i, team, way)
    if want is None or eng.t < max(want.at, eng.act_from if not eng.first_time else 0.0):
        return
    assert way is not None
    rules = eng.defs.own_man.turns
    off = abs(actions.angle(way - eng.facing))
    if off > math.radians(rules.sees) and eng.t - want.at < rules.waits and not eng.first_time:
        return  # he's still turning
    own.want = None
    first, eng.first_time = eng.first_time, False
    if want.what == "shoot":
        actions.start_shot(eng, i, first=first, placed=_places(eng, i, team, want))
    else:
        _plays(eng, i, team, want, first)


def _way(eng: "MatchEngine", i: int, team: int, want: Strike) -> float:
    """Which way he means to send it (radians, pitch coordinates)."""
    if want.what == "shoot":
        goal = LENGTH if eng.attack_dir[team] > 0 else 0.0
        return math.atan2(MID_Y - float(eng.pos[i, 1]), goal - float(eng.pos[i, 0]))
    if want.x or want.y:
        return math.atan2(want.y, want.x)
    return eng.facing


def _plays(eng: "MatchEngine", i: int, team: int, want: Strike, first: bool) -> None:
    """A pass, a through ball, a lob or a cross, to the man he seems to mean."""
    rules = eng.defs.own_man.passes
    pts = eng.att_points(team, eng.pos)
    bx, by = eng.to_att(team, *eng.ball.tolist())
    ball = np.array([bx, by])
    way = _way(eng, i, team, want)
    ahead = np.array([math.cos(way), math.sin(way)]) * eng.attack_dir[team]
    opp_pts = pts[eng.team_indices(1 - team)]
    pressure = _pressure(eng, i, team)
    mates = [int(j) for j in eng.team_indices(team) if j != i]
    lob = want.what == "lob"
    crossing = eng.defs.passing.cross
    if lob and abs(by - MID_Y) > crossing.wide and bx > crossing.start:
        crosses = [(j, spot) for j in mates if (spot := actions.cross_to(
            eng, j, float(pts[j, 0]), float(pts[j, 1]), None)) is not None]
        if crosses:
            # The longer it's held, the further across it goes.
            near_side, far_side = rules.crosses
            across = near_side + (far_side - near_side) * want.held
            j, spot = min(crosses, key=lambda c: abs(abs(c[1][1] - by) - across))
            actions.start_pass(eng, i, j, spot, True, "cross", pressure, first=first)
            return
    line = offside_line(opp_pts, bx)
    low, high = rules.lob if lob else (rules.short, rules.long)
    asks = low + (high - low) * want.held if lob or want.held >= rules.tap else rules.usual
    best, least = -1, math.inf
    for j in mates:
        rel = pts[j] - ball
        far = float(norm(rel))
        if far < 2.5 or far > rules.furthest:
            continue
        off = math.degrees(math.acos(clamp(float(rel @ ahead) / far, -1.0, 1.0)))
        costs = off / rules.wide + abs(far - asks) / rules.far
        if pts[j, 0] > max(line, bx) + 0.3 and pts[j, 0] > LENGTH / 2:
            costs += rules.offside  # he's off, and only if there's nobody else
        if costs < least:
            best, least = j, costs
    if best < 0:
        return
    if want.what == "through":
        _through(eng, i, team, best, want, pts, ball, ahead, pressure, first)
        return
    mate = pts[best]
    vel = eng.vel[best] * eng.attack_dir[team]
    far = float(norm(mate - ball))
    lead = min(1.0, far / 18) * (0.9 if lob else 0.6)
    spot = (float(clamp(mate[0] + vel[0] * lead, 0.5, LENGTH - 0.5)),
            float(clamp(mate[1] + vel[1] * lead, 0.5, WIDTH - 0.5)))
    actions.start_pass(eng, i, best, spot, lob, "pass", pressure, first=first)
    if want.r1 and eng.state == "pass":
        eng.ball_v *= rules.driven


def _through(eng: "MatchEngine", i: int, team: int, j: int, want: Strike, pts: np.ndarray,
             ball: np.ndarray, ahead: np.ndarray, pressure: float, first: bool) -> None:
    """A ball ahead of his man, for him to run on to: to meet it as he gets there flat out."""
    rules = eng.defs.own_man.passes
    vel = eng.vel[j] * eng.attack_dir[team]
    pace = float(norm(vel))
    goal = np.array([LENGTH + 6.0, MID_Y]) - pts[j]
    way = goal / max(float(norm(goal)), 1e-6)
    if pace > 1.0:
        way = rules.leads * vel / pace + (1 - rules.leads) * way
    way = way + 0.4 * ahead
    way /= max(float(norm(way)), 1e-6)
    near, far = rules.through
    run = near + (far - near) * want.held
    spot = pts[j] + way * run
    spot = (float(clamp(spot[0], 2.0, LENGTH - 1.5)), float(clamp(spot[1], 1.5, WIDTH - 1.5)))
    distance = max(math.dist(spot, ball), 1.0)
    top = 0.85 * float(eng.top[j])
    seconds = run / max(top, 1.0) + 0.5 * max(0.0, 1.0 - pace / max(top, 1.0))
    if want.l1:
        seconds = max(seconds, float(actions.flight_time(eng, distance)))
    else:  # no harder than a ball can be hit along the ground, nor so softly that it stops
        hardest = eng.defs.passing.pace.hardest
        seconds = clamp(seconds, distance / (0.85 * hardest),
                        0.9 * math.sqrt(2 * distance / eng.roll_friction))
    behind = spot[0] > offside_line(pts[eng.team_indices(1 - team)], float(ball[0])) - 1.0
    eng.intent[j], eng.until[j] = Intent.IN_BEHIND, eng.t + seconds + 1.0
    actions.start_pass(eng, i, j, spot, want.l1, "through" if behind else "pass", pressure,
                       seconds=seconds, first=first)


def _pressure(eng: "MatchEngine", i: int, team: int) -> float:
    rules = eng.defs.choosing
    opps = eng.team_indices(1 - team)
    nearest = float(np.min(norms(eng.pos[opps] - eng.ball, axis=1), initial=99.0))
    return clamp((rules.presses - nearest) / rules.presses, 0.0, 1.0)


def _places(eng: "MatchEngine", i: int, team: int, want: Strike) -> Placed:
    """Where he puts a shot, by the stick and the bar, and what it does for his chances."""
    rules = eng.defs.own_man.shots
    bx, by = eng.to_att(team, *eng.ball.tolist())
    distance = math.hypot(LENGTH - bx, MID_Y - by)
    keeper = eng.keeper(1 - team)
    kx, ky = (eng.to_att(team, *eng.pos[keeper].tolist()) if keeper is not None
              else (LENGTH, MID_Y))
    # Where on the line the keeper stands in the way of it.
    covers = by + (ky - by) * (LENGTH - bx) / (kx - bx) if kx > bx + 0.5 else MID_Y
    across = want.y * eng.attack_dir[team]
    if abs(across) < rules.assisted:
        side = -1.0 if covers > MID_Y or (covers == MID_Y and by > MID_Y) else 1.0
        corner = side * rules.corner
    else:
        corner = math.copysign(min(1.0, 0.45 + 0.6 * abs(across)), across)
    y = MID_Y + corner * (GOAL_HALF - 0.25)
    room = clamp(abs(y - clamp(covers, MID_Y - GOAL_HALF, MID_Y + GOAL_HALF)) / GOAL_HALF, 0.0, 1.0)
    scores = rules.open[0] + (rules.open[1] - rules.open[0]) * room
    misses = rules.corners * max(0.0, abs(corner) - rules.corner) / max(1 - rules.corner, 1e-6)
    low, high = rules.between
    ideal = clamp(rules.ideal[0] + rules.ideal[1] * distance, low, high)
    over = max(0.0, want.held - ideal - rules.spare)
    under = max(0.0, ideal - rules.spare - want.held)
    misses += rules.over * over
    scores *= max(0.2, 1 - rules.under * under)
    slow, fast = rules.pace
    pace = slow + (fast - slow) * want.held
    flat, top = rules.heights
    z = flat + (top - flat) * clamp(want.held / max(high, 1e-6), 0.0, 1.0) ** 1.5
    if want.l1 and want.r1 or want.r1:
        kind = rules.power if want.l1 else rules.finesse
        near, far = kind.far
        scores *= kind.scores if near <= distance <= far else 1.0
        misses += kind.misses
        pace *= kind.pace
    elif want.l1:
        chip = rules.chip
        scores *= chip.scores if LENGTH - kx > chip.off_his_line else chip.otherwise
        misses, pace, z = misses + chip.misses, pace * chip.pace, 0.9 * top
    strays = rules.strays * (1.6 - eng.skill(i, "shot") / 100)
    y += float(eng.rng.normal(0, strays))
    z += float(eng.rng.normal(0, 0.5 * strays))
    return Placed(clamp(y, MID_Y - GOAL_HALF + 0.15, MID_Y + GOAL_HALF - 0.15),
                  clamp(z, 0.15, 2.25), scores, clamp(misses, 0.0, 0.9), over > 0.0, pace)


def goes(eng: "MatchEngine", placed: Placed, outcome: str, window: tuple[float, float] | None,
         y: float, z: float) -> tuple[float, float]:
    """Where a shot of his crosses the line (attacking frame) now that it's settled how it ends.
    ``y`` and ``z``: where it would have gone, for a shot he only missed."""
    if outcome in ("goal", "blocked"):
        return placed.y, placed.z
    if outcome == "saved" and window is not None:
        return clamp(placed.y, *window), placed.z
    if placed.over:
        return placed.y, float(eng.rng.uniform(2.7, 4.5))
    if z < GOAL_HEIGHT:  # wide, on the side he was going for
        wide = max(abs(y - MID_Y), GOAL_HALF + 0.3)
        return MID_Y + math.copysign(wide, placed.y - MID_Y), z
    return placed.y, z


def fends(eng: "MatchEngine", i: int, take_on: bool) -> float:
    """What a skill move just made, or shielding it, is worth to him against a challenge (log
    odds)."""
    own = eng.own
    if own is None or not own.on or own.i != i:
        return 0.0
    rules = eng.defs.own_man
    worth = 0.0
    if eng.t <= own.skill_until:
        worth += rules.skill.edge * eng.skill(i, "dribble") / 99 * (1.0 if take_on else 0.5)
    if own.l2 and not take_on:
        worth += rules.shield * eng.a(i, "strength") / 99
    return worth


def gets_it(eng: "MatchEngine", i: int) -> None:
    """He has just got the ball in play: he keeps it until he's told, or plays it first time if a
    button was let go of as it came."""
    own = eng.own
    assert own is not None
    eng.decide_at = math.inf
    own.call = None
    eng.intent[i] = Intent.HOLD
    if own.want is not None and eng.group[i] is not PositionGroup.GK:
        eng.first_time = True
