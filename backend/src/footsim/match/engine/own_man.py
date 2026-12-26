"""The one man somebody plays himself, on a controller (own_man.yaml; docs/plans/player-career.md).

He runs where the stick says, as fast as his ratings let him, and what he does with the ball, or
to get it, is the player's to choose. The picture moves him itself, sixty times a second, by the
legs it's given (``legs``), and says with each message where he has got to: the match follows
(``follows``). Ten steps a second and a message there and back would have him wading.

How well what he does comes off is up to his ratings. A pass goes to the man he's shown it will
(``aims``), and strays by his passing. A shot goes where it's aimed, give or take his finishing,
and is a goal if nobody's in the way and the keeper can't get there. A tackle is won, or a foul, as
often as his tackling has it, by the same rules as everybody else's.

The pad is applied between two ticks (``take``), like any other command of a watched match, so a
match can be played again from its log. Then, each tick, ``before`` does what was pressed, ``on_the_
ball`` takes the place of his own decisions, and ``steers`` that of where he'd have run. His side
doesn't count on him to press, mark or chase (``but_him``), and hears him call (``asked``).

While ``hands`` are off him, and in every match nobody plays in, he's like all the others."""

import math
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

import numpy as np

from footsim.defs.positions import PositionGroup
from footsim.match.engine import actions, duels, movement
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
    from footsim.defs.own_man import StruckDef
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
class Aim:
    """What a button would do, let go of now: whom it's for (-1: a shot) and where it goes
    (attacking frame)."""

    kind: str
    to: int
    spot: tuple[float, float]
    high: bool
    seconds: float | None = None  # for a man to run on to: when it gets there
    z: float = 0.0


@dataclass(frozen=True)
class Placed:
    """A shot of his, struck: where it crosses the line (attacking frame), how hard it's hit, and
    what comes of it (start_shot)."""

    y: float
    z: float
    pace: float
    outcome: str  # goal | saved | blocked | off
    at: float = 0.0  # m along its way that it's blocked


@dataclass(frozen=True)
class Led:
    """Where the picture has him, at match time ``t``, and how he's moving."""

    t: float
    x: float
    y: float
    vx: float
    vy: float


@dataclass(frozen=True)
class Help:
    """How much he's helped with each thing (own_man.yaml ``assists``)."""

    passing: str
    shooting: str
    defending: str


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
    held: dict[str, float] = field(default_factory=dict)  # strikes being wound up, since when
    led: Led | None = None
    goto: tuple[float, float, bool] | None = None  # where he's helped to, and whether flat out
    taken_there: bool = False  # ...wherever the stick is
    contains: bool = False
    want: Strike | None = None
    call: str | None = None
    call_until: float = -1.0
    called_at: float = -99.0
    heard: int = -1  # the man on the ball who has heard it, and when
    heard_at: float = -99.0
    skill_until: float = -1.0
    skill_at: float = -99.0
    goes_in: tuple[float, bool] | None = None  # when, and whether he goes to ground
    slid: tuple[float, float, float] | None = None  # when he went to ground, and which way
    lunges: float = -1.0  # until when a tackle he's still a step short for waits for him
    aimed: int = -1  # whom he has been shown his pass is for
    help: Help = Help("assisted", "assisted", "assisted")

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
        me = [float(v) for v in pad.get("me") or ()]
        if len(me) == 5 and all(math.isfinite(v) for v in me):
            own.led = Led(*me)
        for what, how, held, l1, r1 in pad.get("did", ())[:12]:
            own.pressed.append((str(what), str(how), clamp(float(held), 0.0, 1.0),
                                bool(l1), bool(r1)))


def helps(eng: "MatchEngine", **how: str) -> None:
    """How much he wants helping with some of it."""
    if eng.own is None:
        raise ValueError("nobody is being played in this match")
    rules = eng.defs.own_man.assists
    for what, much in how.items():
        if much not in getattr(rules, what, {}):
            raise ValueError(f"{what} can't be {much}")
    eng.own.help = replace(eng.own.help, **how)


def hands(eng: "MatchEngine", on: bool) -> None:
    """Somebody takes him over, or lets him play by himself again."""
    own = eng.own
    if own is None:
        raise ValueError("nobody is being played in this match")
    if on and not eng.active[own.i]:
        raise ValueError("he's off the pitch")
    eng.own = OwnMan(own.i, on=on, help=own.help)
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
            own.held.pop(what)
            own.want = _means(eng, own, what, held, l1, r1)
    if own.want is not None and eng.t > own.want.until:
        own.want = None
    if own.goes_in is not None and eng.t >= own.goes_in[0] - 1e-6:
        sliding = own.goes_in[1]
        if sliding or not _steps_in(eng, own):
            own.goes_in = None
            _goes_in(eng, own.i, sliding=sliding)
    if eng.owner != own.i and not own.held:
        own.aimed = -1
    _calls(eng, own)


def _means(eng: "MatchEngine", own: OwnMan, what: str, held: float, l1: bool, r1: bool) -> Strike:
    rules = eng.defs.own_man
    winds_up = rules.swings.of(what)
    if what == "shoot" and (l1 or r1):
        winds_up += _struck(eng, l1, r1).winds_up
    return Strike(what, held, l1, r1, own.x, own.y, eng.t + winds_up,
                  eng.t + winds_up + rules.keeps)


def _down(eng: "MatchEngine", own: OwnMan, what: str) -> None:
    """A button goes down: what it's for depends on who has the ball."""
    i, team = own.i, int(eng.team_of[own.i])
    if eng.owner == i or _coming_to_him(eng, i):
        if what in STRIKES:
            own.held[what] = eng.t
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
    own.lunges = eng.t + eng.defs.own_man.assists.defending[own.help.defending].waits


def _steps_in(eng: "MatchEngine", own: OwnMan) -> bool:
    """Is he a step short of the man on the ball? With help he goes that step before he puts his
    foot in."""
    help_, rules = eng.defs.own_man.assists.defending[own.help.defending], eng.defs.own_man.tackles
    i = eng.owner
    if (i < 0 or eng.team_of[i] == eng.team_of[own.i] or eng.in_hands or eng.t >= own.lunges
            or eng.restart is not None):
        return False
    return rules.reach < float(norm(eng.pos[i] - eng.pos[own.i])) <= help_.steps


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
    hears = eng.defs.own_man.calls
    if (own.heard != by or eng.t > own.heard_at + hears.looks) and not eng.in_hands:
        own.heard, own.heard_at = by, eng.t
        eng.decide_at = min(eng.decide_at,
                            max(eng.act_from, eng.t + eng.defs.own_man.calls.hears))


def asked(eng: "MatchEngine", by: int, options: "list[actions.Option]"
          ) -> "list[actions.Option]":
    """What the man on the ball, ``by``, makes of what he could do, with our man calling: he
    gives it to him the way he asked, if there's any way of getting it there. If there isn't
    yet, he looks again in a moment (_calls)."""
    own = eng.own
    if own is None or not own.on or own.call is None or eng.team_of[by] != eng.team_of[own.i]:
        return options
    rules = eng.defs.own_man.calls
    if own.call == "shoot":
        return [(pull + rules.shoot * (kind == "shot"), kind, what)
                for pull, kind, what in options]
    if (ball := _for_him(eng, by, own)) is not None:
        most = max((pull for pull, _, _ in options), default=0.0)
        return [*options, (most + rules.pull, *ball)]
    return options


def _for_him(eng: "MatchEngine", by: int, own: OwnMan
             ) -> "tuple[str, actions.PassOption] | None":
    """The ball he's calling for, if there's a way of giving it to him: not if he's offside, or
    a long way off, or it would be cut out."""
    rules = eng.defs.own_man
    i, team = own.i, int(eng.team_of[own.i])
    pts = eng.att_points(team, eng.pos)
    ball = np.array(eng.to_att(team, *eng.ball.tolist()))
    opp_pts = pts[eng.team_indices(1 - team)]
    line = offside_line(opp_pts, float(ball[0]))
    far = float(norm(pts[i] - ball))
    if far < 2.5 or far > rules.passes.furthest or (
            pts[i, 0] > max(line, float(ball[0])) + 0.3 and pts[i, 0] > LENGTH / 2):
        return None
    if own.call == "through":
        way = (pts[i] - ball) / far
        high = far > 24 or _in_the_way(ball, pts[i], opp_pts) < rules.calls.blocked
        spot, seconds = _run_on(eng, team, i, rules.calls.runs, pts, ball, way, high)
        kind = "through" if spot[0] > line - 1.0 else "pass"
        return kind, actions.PassOption(i, spot, high, 0.5, seconds)
    if own.call == "lob" and abs(float(ball[1]) - MID_Y) > eng.defs.passing.cross.wide \
            and ball[0] > eng.defs.passing.cross.start:
        aim = actions.cross_to(eng, i, float(pts[i, 0]), float(pts[i, 1]), None)
        if aim is not None:
            return "cross", actions.PassOption(i, aim, True, 0.5)
    ways = [True] if own.call == "lob" and far > 12 else [False, True] if far > 12 else [False]
    spots = [_leads(eng, team, i, pts, ball, high) for high in ways]
    success = _likely(eng, by, team, [Aim("pass", i, spot, high) for spot, high in
                                      zip(spots, ways, strict=True)], ball, pts)
    best = int(np.argmax(success))
    if success[best] < rules.calls.hopeless:
        return None
    return "pass", actions.PassOption(i, spots[best], ways[best], float(success[best]))


def served(eng: "MatchEngine", j: int, target: tuple[float, float], high: bool
           ) -> dict[str, float]:
    """How a team-mate hits one meant for him: well, and firmly (start_pass)."""
    if not playing(eng, j):
        return {}
    rules = eng.defs.own_man.passes
    far = math.dist(target, eng.to_att(int(eng.team_of[j]), *eng.ball.tolist()))
    return {"strays": rules.served,
            **({} if high else {"arrives": rules.arrives[0] + rules.arrives[1] * far})}


def _in_the_way(ball: np.ndarray, spot: np.ndarray, opp_pts: np.ndarray) -> float:
    """How near (m) the nearest of ``opp_pts`` is to the way from the ball to ``spot``."""
    way = spot - ball
    far = max(float(norm(way)), 1e-6)
    along = np.clip((opp_pts - ball) @ way / far, 0.0, far)
    return float(np.min(norms(opp_pts - ball - along[:, None] * way / far, axis=1), initial=99.0))


# --- short halves ---------------------------------------------------------------------------


def quicken(eng: "MatchEngine", tempo: float) -> None:
    """Somebody has come to play in it: the play goes by at ``tempo`` x life, and everybody has the
    legs for it."""
    eng.tempo = tempo
    quick = eng.defs.own_man.agile
    eng.agile = quick.accelerates, quick.turns, quick.brakes
    for i in range(len(eng.players)):
        movement.runs(eng, i)
    movement.freshen(eng)


def short_halves(eng: "MatchEngine", minutes: float) -> None:
    """The match is to go by in halves of so many real minutes (45: as it is). The clock runs
    faster than the play, tires them as fast, and everybody's livelier."""
    rules = eng.defs.own_man.short
    played = min(45.0, minutes * eng.tempo)  # minutes of play in a half
    eng.clock_rate = 45.0 / played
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


def legs(eng: "MatchEngine") -> dict[str, float]:
    """His legs as they are now, for the picture to move him with (m/s and m/s^2)."""
    own = eng.own
    assert own is not None
    i, rules, moves = own.i, eng.defs.own_man.legs, eng.defs.own_man.moves

    def at(pair: tuple[float, float], rating: float) -> float:
        return round(pair[0] + (pair[1] - pair[0]) * rating / 100, 3)

    nimble = 0.6 * eng.a(i, "agility") + 0.4 * eng.a(i, "balance")
    return {"top": round(float(eng.top[i]), 2), "jogs": moves.jogs, "jockeys": moves.jockeys,
            "helps": _helps(eng, i), "grip": at(rules.grip, nimble),
            "brakes": at(rules.brakes, eng.a(i, "agility")),
            "launch": at(rules.launch, eng.a(i, "acceleration")), "fast": rules.fast,
            "fades": rules.fades, "ball": rules.ball,
            "carries": at(rules.carries, eng.a(i, "dribbling"))}


def free(eng: "MatchEngine") -> bool:
    """May he go where he likes just now? Not while he's down, or being lined up for a restart."""
    own = eng.own
    if own is None or not own.on or not eng.active[own.i] or eng.at_break or eng.finished:
        return False
    restart = eng.restart
    if restart is not None and (
            restart.kind in ("kickoff", "penalty") or restart.taker == own.i or (
                restart.kind == "free_kick"
                and eng.t < restart.ready_at - eng.defs.own_man.moments.cut.run_in - 0.3)):
        return False
    return own.slid is None and eng.shootout is None


def follows(eng: "MatchEngine", was: np.ndarray) -> None:
    """The match has moved everybody on from where they were (``was``: him): he goes where the
    picture has him, or will by the end of this tick if he keeps on."""
    own = eng.own
    assert own is not None
    led, rules = own.led, eng.defs.own_man.legs
    if led is None:
        return
    then = eng.t + movement.DT
    if not free(eng) or then - led.t > rules.trusts or led.t - then > rules.trusts:
        own.led = None
        return
    i, on = own.i, then - led.t
    step = np.array([led.x + led.vx * on, led.y + led.vy * on]) - was
    far = float(norm(step))
    if far > rules.most:
        step *= rules.most / far
    eng.pos[i] = clamp(float(was[0] + step[0]), -2.0, LENGTH + 2.0), clamp(
        float(was[1] + step[1]), -2.0, WIDTH + 2.0)
    pace = math.hypot(led.vx, led.vy)
    keeps = min(1.0, float(eng.top[i]) / max(pace, 1e-6))
    eng.vel[i] = led.vx * keeps, led.vy * keeps
    eng.pace[i] = pace * keeps


def steers(eng: "MatchEngine") -> None:
    """Where he's going, in place of where he'd have gone by himself."""
    own = eng.own
    assert own is not None
    own.goto, own.taken_there = None, False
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
    if own.l1 and not has_it and own.stick == 0:  # he takes up his position by himself
        own.goto = float(eng.target[i, 0]), float(eng.target[i, 1]), bool(eng.urgent[i])
        return
    here = eng.pos[i]
    meets = _meets(eng, i, own)
    if meets is not None:
        eng.target[i], eng.urgent[i], eng.running[i] = meets, True, False
        own.goto = float(meets[0]), float(meets[1]), True
        return
    steps = own.goes_in is not None and not own.goes_in[1] and _steps_in(eng, own)
    if eng.owner >= 0 and eng.team_of[eng.owner] != team and restart is None and (
            steps or own.contains or _jockeys(eng, own)):
        if steps:  # straight at him
            eng.target[i] = eng.pos[eng.owner] + (
                eng.vel[eng.owner] * eng.defs.own_man.tackles.expects)
            eng.urgent[i], eng.running[i], eng.settle[i] = True, False, False
        else:
            _contains(eng, i, team)
        own.taken_there = True
        own.goto = float(eng.target[i, 0]), float(eng.target[i, 1]), bool(eng.urgent[i])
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


def _jockeys(eng: "MatchEngine", own: OwnMan) -> bool:
    """L2, with the stick let go of: helped, he stays goal-side of the man on the ball."""
    near = eng.defs.own_man.assists.defending[own.help.defending].jockeys
    return own.l2 and own.stick == 0 and float(
        norm(eng.pos[eng.owner] - eng.pos[own.i])) < near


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
            if off < math.cos(math.radians(_helps(eng, i))):
                return None
    return spot


def _helps(eng: "MatchEngine", i: int) -> float:
    """How far (degrees) the stick may point away from the ball with him still going to meet it:
    further for one that has been played to him."""
    moves, info = eng.defs.own_man.moves, eng.pass_info
    return moves.receives if info is not None and info.receiver == i else moves.helps


def _contains(eng: "MatchEngine", i: int, team: int) -> None:
    """X held: he gets goal-side of the man on the ball and stays there."""
    rules = eng.defs.own_man.tackles
    soon = eng.pos[eng.owner] + eng.vel[eng.owner] * rules.expects  # not where he was
    x, y = eng.to_att(team, *soon.tolist())
    goal = max(math.hypot(x, MID_Y - y), 1e-6)
    away = rules.contains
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
    aim = aims(eng)
    own.aimed = aim.to if aim is not None else -1
    way = _way(eng, i, team, want) if want is not None else (
        math.atan2(own.y, own.x) if own.stick else None)
    for _ in range(round(eng.defs.own_man.turns.quick)):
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
        actions.start_shot(eng, i, first=first, placed=_strikes(eng, i, team, want, first))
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
    """A pass, a through ball, a lob or a cross, to the man he has been shown it's for."""
    aim = _aims_at(eng, i, team, want)
    if aim is None:
        return
    rules = eng.defs.own_man.passes
    if aim.seconds is not None:
        eng.intent[aim.to], eng.until[aim.to] = Intent.IN_BEHIND, eng.t + aim.seconds + 1.0
    far = math.dist(aim.spot, eng.to_att(team, *eng.ball.tolist()))
    pace = rules.arrives[0] + rules.arrives[1] * far + (rules.driven if want.r1 else 0.0)
    assert eng.own is not None
    helps = eng.defs.own_man.assists.passing[eng.own.help.passing]
    if helps.firms and not aim.high:  # one of them near its way: it's hit harder
        pts = eng.att_points(team, eng.pos)
        ball = np.array(eng.to_att(team, *eng.ball.tolist()))
        gap = _in_the_way(ball, np.array(aim.spot), pts[eng.team_indices(1 - team)])
        pace += helps.firms * clamp(1.0 - gap / helps.near, 0.0, 1.0)
    actions.start_pass(eng, i, aim.to, aim.spot, aim.high, aim.kind, _pressure(eng, i, team),
                       seconds=aim.seconds, first=first, strays=helps.strays, arrives=pace)


def aims(eng: "MatchEngine") -> Aim | None:
    """What the button he's holding would do, let go of now, or a tap of X if he's holding none:
    for the picture to show. Nothing if the ball isn't his."""
    own = eng.own
    if own is None or not own.on or eng.restart is not None or not (
            eng.owner == own.i or (own.held and _coming_to_him(eng, own.i))):
        return None
    i, team = own.i, int(eng.team_of[own.i])
    what, since = max(own.held.items(), key=lambda one: one[1], default=("pass", eng.t))
    held = min(1.0, (eng.t - since) / eng.tempo / eng.defs.own_man.shots.full)
    want = own.want or Strike(what, held, own.l1, own.r1, own.x, own.y, eng.t, eng.t)
    if want.what == "shoot":
        y, z = _meant(eng, i, team, want)
        return Aim("shot", -1, (LENGTH, y), False, z=z)
    return _aims_at(eng, i, team, want)


def _aims_at(eng: "MatchEngine", i: int, team: int, want: Strike) -> Aim | None:
    """The man he seems to mean, by where the stick points and how long the button's held, and
    where the ball's to go. With help, the likelier a ball is to get there the more it counts, and
    it's played whichever way is likeliest: to his feet, to the side of him his marker isn't, or
    over the one in the way."""
    own, rules = eng.own, eng.defs.own_man.passes
    assert own is not None
    helps = eng.defs.own_man.assists.passing[own.help.passing]
    pts = eng.att_points(team, eng.pos)
    bx, by = eng.to_att(team, *eng.ball.tolist())
    ball = np.array([bx, by])
    way = _way(eng, i, team, want)
    ahead = np.array([math.cos(way), math.sin(way)]) * eng.attack_dir[team]
    opp_pts = pts[eng.team_indices(1 - team)]
    mates = [int(j) for j in eng.team_indices(team) if j != i]
    lob, through = want.what == "lob", want.what == "through"
    low, high = rules.lob if lob else (rules.short, rules.long)
    asks = low + (high - low) * want.held if lob or want.held >= rules.tap else rules.usual
    if helps.manual:  # where he points, as far as he held it: whoever's nearest can have it
        spot = ball + ahead * asks
        x = float(clamp(spot[0], 0.5, LENGTH - 0.5))
        y = float(clamp(spot[1], 0.5, WIDTH - 0.5))
        near = min(mates, key=lambda j: math.dist(pts[j], (x, y)), default=-1)
        return None if near < 0 else Aim(
            "through" if through else "pass", near, (x, y), lob or (through and want.l1))
    balls: list[tuple[float, Aim]] = []  # what counts against each, but for how likely it is
    crossing = eng.defs.passing.cross
    if lob and abs(by - MID_Y) > crossing.wide and bx > crossing.start:
        # The longer it's held, the further across it goes.
        across = rules.crosses[0] + (rules.crosses[1] - rules.crosses[0]) * want.held
        for j in mates:
            at = actions.cross_to(eng, j, float(pts[j, 0]), float(pts[j, 1]), None)
            if at is not None:
                balls.append((abs(abs(at[1] - by) - across) / rules.far,
                              Aim("cross", j, (float(at[0]), float(at[1])), True)))
    if not balls:
        line = offside_line(opp_pts, bx)
        for j in mates:
            rel = pts[j] - ball
            far = float(norm(rel))
            if far < 2.5 or far > rules.furthest:
                continue
            off = math.degrees(math.acos(clamp(float(rel @ ahead) / far, -1.0, 1.0)))
            costs = off / rules.wide + abs(far - asks) / rules.far
            if pts[j, 0] > max(line, bx) + 0.3 and pts[j, 0] > LENGTH / 2:
                costs += rules.offside  # he's off, and only if there's nobody else
            lifts = helps.adapts and far > helps.lifts_from
            if through:
                run = rules.through[0] + (rules.through[1] - rules.through[0]) * want.held
                for share in helps.runs if helps.adapts else (1.0,):
                    for up in ((True,) if want.l1 else (False, True) if lifts else (False,)):
                        spot_, seconds = _run_on(eng, team, j, run * share, pts, ball, ahead, up)
                        balls.append((costs + helps.lifted * (up and not want.l1), Aim(
                            "through" if spot_[0] > line - 1.0 else "pass", j, spot_, up,
                            seconds)))
                continue
            for up in (True,) if lob else (False, True) if lifts else (False,):
                feet = _leads(eng, team, j, pts, ball, up)
                cost = costs + helps.lifted * (up and not lob)
                balls.append((cost, Aim("pass", j, feet, up)))
                if helps.adapts:
                    balls.append((cost, Aim("pass", j, _away(feet, opp_pts, helps.away), up)))
    if not balls:
        return None
    against = np.array([cost for cost, _ in balls])
    if helps.likely:
        against -= helps.likely * _likely(eng, i, team, [aim for _, aim in balls], ball, pts)
    if own.aimed >= 0:  # the one he has been shown, unless another's clearly better
        against -= helps.sticks * np.array([aim.to == own.aimed for _, aim in balls])
    return balls[int(np.argmin(against))][1]


def _likely(eng: "MatchEngine", i: int, team: int, balls: list[Aim], ball: np.ndarray,
            pts: np.ndarray) -> np.ndarray:
    """How likely each of these is to get to its man, as ``i`` would judge it (actions.estimate)."""
    spots = np.array([aim.spot for aim in balls])
    opps = eng.team_indices(1 - team)
    return actions.estimate(
        eng, i, team, [aim.to for aim in balls], [aim.kind for aim in balls], spots,
        np.maximum(norms(spots - ball, axis=1), 1e-6), np.array([aim.high for aim in balls]),
        ball, opps, pts[opps], pts, _pressure(eng, i, team), None, False)


def _away(spot: tuple[float, float], opp_pts: np.ndarray, by: float) -> tuple[float, float]:
    """``spot``, moved ``by`` m away from the nearest of them: the side of him his marker isn't."""
    if not len(opp_pts):
        return spot
    rel = np.array(spot) - opp_pts
    gaps = norms(rel, axis=1)
    k = int(np.argmin(gaps))
    x, y = np.array(spot) + rel[k] / max(float(gaps[k]), 1e-6) * by
    return float(clamp(x, 0.5, LENGTH - 0.5)), float(clamp(y, 0.5, WIDTH - 0.5))


def _leads(eng: "MatchEngine", team: int, j: int, pts: np.ndarray, ball: np.ndarray, high: bool
           ) -> tuple[float, float]:
    """Where a ball to ``j`` is played: ahead of him, so that they get there together."""
    rules = eng.defs.own_man.passes
    vel = eng.vel[j] * eng.attack_dir[team]
    lead = 0.0
    for _ in range(3):
        far = float(norm(pts[j] + vel * lead - ball))
        if high:
            lead = float(actions.flight_time(eng, far))
        else:  # as it slows down
            ends = rules.arrives[0] + rules.arrives[1] * far
            lead = (math.sqrt(ends**2 + 2 * eng.roll_friction * far) - ends) / eng.roll_friction
        lead *= rules.ahead
    return (float(clamp(pts[j, 0] + vel[0] * lead, 0.5, LENGTH - 0.5)),
            float(clamp(pts[j, 1] + vel[1] * lead, 0.5, WIDTH - 0.5)))


def _run_on(eng: "MatchEngine", team: int, j: int, run: float, pts: np.ndarray,
            ball: np.ndarray, ahead: np.ndarray, high: bool
            ) -> tuple[tuple[float, float], float]:
    """A ball ``run`` m ahead of ``j``, for him to run on to: where, and how long it's to take, to
    meet it as he gets there flat out."""
    rules = eng.defs.own_man.passes
    vel = eng.vel[j] * eng.attack_dir[team]
    pace = float(norm(vel))
    goal = np.array([LENGTH + 6.0, MID_Y]) - pts[j]
    way = goal / max(float(norm(goal)), 1e-6)
    if pace > 1.0:
        way = rules.leads * vel / pace + (1 - rules.leads) * way
    way = way + 0.4 * ahead
    way /= max(float(norm(way)), 1e-6)
    x, y = (pts[j] + way * run).tolist()
    spot = float(clamp(x, 2.0, LENGTH - 1.5)), float(clamp(y, 1.5, WIDTH - 1.5))
    distance = max(math.dist(spot, ball), 1.0)
    top = 0.85 * float(eng.top[j])
    seconds = run / max(top, 1.0) + 0.5 * max(0.0, 1.0 - pace / max(top, 1.0))
    if high:
        return spot, max(seconds, float(actions.flight_time(eng, distance)))
    # no harder than a ball can be hit along the ground, nor so softly that it stops
    hardest = eng.defs.passing.pace.hardest
    return spot, clamp(seconds, distance / (0.85 * hardest),
                       0.9 * math.sqrt(2 * distance / eng.roll_friction))


def _pressure(eng: "MatchEngine", i: int, team: int) -> float:
    rules = eng.defs.choosing
    opps = eng.team_indices(1 - team)
    nearest = float(np.min(norms(eng.pos[opps] - eng.ball, axis=1), initial=99.0))
    return clamp((rules.presses - nearest) / rules.presses, 0.0, 1.0)


def _struck(eng: "MatchEngine", l1: bool, r1: bool) -> "StruckDef":
    shots = eng.defs.own_man.shots
    return shots.power if l1 and r1 else shots.finesse if r1 else shots.chip


def _meant(eng: "MatchEngine", i: int, team: int, want: Strike) -> tuple[float, float]:
    """Where he means a shot to cross the line (attacking frame), by the stick and the bar. With
    help it's the best opening on the side he points to (either, if he doesn't say), and holding
    it too long doesn't put it over."""
    own, rules = eng.own, eng.defs.own_man.shots
    assert own is not None
    helps = eng.defs.own_man.assists.shooting[own.help.shooting]
    bx, by = eng.to_att(team, *eng.ball.tolist())
    low, high = rules.heights
    z = low + (high - low) * min(1.0, want.held / rules.over.from_) ** rules.curve
    if helps.goes_over:
        z += rules.over.by * max(0.0, want.held - rules.over.from_)
    if want.l1 and not want.r1 and rules.chip.height is not None:
        z = rules.chip.height
    side = eng.attack_dir[team]
    across = want.y * side
    if helps.manual and (want.x or want.y):  # just where he points
        out = want.x * side
        y = by + across / max(out, 0.05) * (LENGTH - bx) if out > 0 else MID_Y + across * 99
        return float(clamp(y, MID_Y - rules.widest, MID_Y + rules.widest)), z
    said = abs(across) >= rules.assisted
    if helps.finds:
        sides = (math.copysign(1.0, across),) if said else (-1.0, 1.0)
        spots = [side * share for side in sides for share in helps.finds]
        best = max(spots, key=lambda share: _scores(
            eng, i, team, want, MID_Y + share * GOAL_HALF, z)
            - helps.points * abs(share - across) * said)
        return MID_Y + best * GOAL_HALF, z
    if said:
        corner = math.copysign(min(rules.furthest, 0.4 + 0.6 * abs(across)), across)
    else:  # the side the keeper leaves
        keeper = eng.keeper(1 - team)
        kx, ky = (eng.to_att(team, *eng.pos[keeper].tolist()) if keeper is not None
                  else (LENGTH, MID_Y))
        covers = by + (ky - by) * (LENGTH - bx) / (kx - bx) if kx > bx + 0.5 else MID_Y
        corner = (-1.0 if covers > MID_Y or (covers == MID_Y and by > MID_Y) else 1.0
                  ) * rules.corner
    return MID_Y + corner * GOAL_HALF, z


def _how(eng: "MatchEngine", want: Strike) -> "StruckDef | None":
    return _struck(eng, want.l1, want.r1) if want.l1 or want.r1 else None


def _off_by(eng: "MatchEngine", i: int, team: int, want: Strike, first: bool) -> float:
    """How far (m, one standard deviation) his shot strays: his finishing, how far out he is, a
    man on him and his balance."""
    own, rules = eng.own, eng.defs.own_man.shots
    assert own is not None
    how = _how(eng, want)
    bx, by = eng.to_att(team, *eng.ball.tolist())
    distance = math.hypot(LENGTH - bx, MID_Y - by)
    kind = "long_shot" if distance > eng.defs.shooting.long else "first_time" if first else "shot"
    turned = abs(actions.angle(_way(eng, i, team, want) - eng.facing)) / math.pi
    return (rules.strays * (rules.skilled - eng.skill(i, kind) / 100)
            * (1 + rules.farther * max(0.0, distance - 10.0))
            * (1 + rules.pressed * _pressure(eng, i, team)) * (1 + rules.turned * turned)
            * (1 + rules.first * first) * (how.strays if how else 1.0)
            * eng.defs.own_man.assists.shooting[own.help.shooting].strays)


def _hit_at(eng: "MatchEngine", i: int, want: Strike) -> float:
    """How hard he hits it (m/s)."""
    rules, how = eng.defs.own_man.shots, _how(eng, want)
    low, high = rules.harder
    return float((rules.pace[0] + rules.pace[1] * eng.a(i, "shot_power") / 100)
                 * (low + (high - low) * want.held) * (how.pace if how else 1.0))


def _in_its_way(eng: "MatchEngine", team: int, want: Strike, y: float, z: float) -> list[float]:
    """How far along a shot to there (m) each man it could hit is."""
    blocks = eng.defs.own_man.shots.blocks
    ball = np.array(eng.to_att(team, *eng.ball.tolist()))
    opps = eng.outfield_indices(1 - team)
    if not len(opps):
        return []
    way = np.array([LENGTH, y]) - ball
    travel = max(float(norm(way)), 0.5)
    way /= travel
    rel = eng.att_pos(team, opps) - ball
    along = rel @ way
    aside = np.abs(rel[:, 0] * way[1] - rel[:, 1] * way[0])
    chipped = want.l1 and not want.r1
    return sorted(
        at for at, off in zip(along.tolist(), aside.tolist(), strict=True)
        if blocks.near < at < min(blocks.far, travel - 1.0) and off < blocks.within
        and max(z * at / travel, 2.5 * chipped) < blocks.high)


def _saved(eng: "MatchEngine", i: int, team: int, want: Strike, y: float, z: float) -> float:
    """How likely their keeper is to get across to one that's going in there by the time it goes
    by him."""
    keeper = eng.keeper(1 - team)
    if keeper is None:
        return 0.0
    him, how = eng.defs.own_man.shots.keeper, _how(eng, want)
    ball = np.array(eng.to_att(team, *eng.ball.tolist()))
    way = np.array([LENGTH, y]) - ball
    travel = max(float(norm(way)), 0.5)
    way /= travel
    rel = np.array(eng.to_att(team, *eng.pos[keeper].tolist())) - ball
    along = min(float(rel @ way), travel)
    if along <= 0:  # it's past him already
        return 0.0
    aside = abs(float(rel[0] * way[1] - rel[1] * way[0]))
    up = z * along / travel
    if want.l1 and not want.r1:  # dropping in behind him
        up = max(up, 2.6 * math.sin(math.pi * min(1.0, along / travel)))
    reacts = him.reacts[0] + (him.reacts[1] - him.reacts[0]) * eng.a(keeper, "gk_reflexes") / 100
    dives = him.dives[0] + (him.dives[1] - him.dives[0]) * eng.a(keeper, "gk_diving") / 100
    pace = _hit_at(eng, i, want)
    reach = min(him.most, him.stands + dives * max(0.0, along / pace - reacts))
    away = math.hypot(aside, him.height * max(0.0, up - 1.0)) + (how.bends if how else 0.0) \
        * (aside > 0.8) + (9.0 if up > 2.5 else 0.0)
    return float(him.sure / (1 + math.exp(-(reach - away) / him.blurs)))


def _scores(eng: "MatchEngine", i: int, team: int, want: Strike, y: float, z: float) -> float:
    """How likely one aimed there is to go in."""
    off = max(_off_by(eng, i, team, want, eng.first_time), 1e-3) * math.sqrt(2)
    inside = 0.5 * (math.erf((MID_Y + GOAL_HALF - y) / off)
                    - math.erf((MID_Y - GOAL_HALF - y) / off))
    clear = (1 - eng.defs.own_man.shots.blocks.chance) ** len(_in_its_way(eng, team, want, y, z))
    return inside * clear * (1 - _saved(eng, i, team, want, y, z))


def _strikes(eng: "MatchEngine", i: int, team: int, want: Strike, first: bool) -> Placed:
    """He hits it: where it really goes, and whether anybody stops it. It goes where he aimed, out
    by as much as he strays; and it's in if it's inside the posts and neither a defender nor the
    keeper can get to it."""
    rules, rng = eng.defs.own_man.shots, eng.rng
    aim_y, aim_z = _meant(eng, i, team, want)
    off = _off_by(eng, i, team, want, first)
    y = aim_y + float(rng.normal(0, off))
    z = max(0.12, aim_z + float(rng.normal(0, 0.45 * off)))
    pace = _hit_at(eng, i, want)
    for at in _in_its_way(eng, team, want, y, z):
        if rng.random() < rules.blocks.chance:
            return Placed(y, z, pace, "blocked", at)
    if abs(y - MID_Y) > GOAL_HALF - 0.06 or z > GOAL_HEIGHT - 0.06:
        side = math.copysign(1.0, y - MID_Y)
        if z <= GOAL_HEIGHT:  # clear of the post, and not through it
            y = MID_Y + side * max(abs(y - MID_Y), GOAL_HALF + 0.25)
        return Placed(y, max(z, GOAL_HEIGHT + 0.25) if abs(y - MID_Y) < GOAL_HALF else z,
                      pace, "off")
    saved = rng.random() < _saved(eng, i, team, want, y, z)
    return Placed(y, z, pace, "saved" if saved else "goal")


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


def dawdles(eng: "MatchEngine", i: int) -> float:
    """x how readily they go in on him: he isn't left to stand on the ball."""
    rules = eng.defs.own_man.tackles.dawdles
    return 1 + rules.more * max(0.0, 1 - float(eng.pace[i]) / rules.under)


def reaches(eng: "MatchEngine", i: int, away: float) -> float:
    """How often ``i`` gets to a ball going by ``away`` m from him, at least, with somebody playing:
    nobody stands and watches one he could have put a foot to."""
    own = eng.own
    if own is None or not own.on:
        return 0.0
    rules = eng.defs.own_man.touches
    if i == own.i:
        info = eng.pass_info
        if info is None or eng.team_of[info.passer] == eng.team_of[i] or info.kind == "clearance":
            return rules.gets if away < rules.his else 0.0
        # one of theirs: not as it's struck in front of him, and only if it's close enough
        near, far = rules.cuts
        return 0.0 if eng.t - info.at < rules.sees else rules.gets * clamp(
            (far - away) / (far - near), 0.0, 1.0)
    near, far = rules.theirs
    return rules.often * clamp((far - away) / (far - near), 0.0, 1.0)


def gets_it(eng: "MatchEngine", i: int) -> None:
    """He has just got the ball in play: he keeps it until he's told, or plays it first time if a
    button was let go of as it came."""
    own = eng.own
    assert own is not None
    eng.decide_at = math.inf
    eng.act_from = min(eng.act_from, eng.t + eng.defs.own_man.turns.settles)
    own.call = None
    eng.intent[i] = Intent.HOLD
    if own.want is not None and eng.group[i] is not PositionGroup.GK:
        eng.first_time = True
