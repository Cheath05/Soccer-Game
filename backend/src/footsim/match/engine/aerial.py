"""Balls in the air: who gets up to one as it drops, and what he does with it.

A cross or a long ball comes down among whoever is there. A keeper may come for a cross and take
it. Otherwise the best man in the air on each side goes up for it, and the defender has the
better of it because he's facing the ball. Whoever wins it heads it: at goal if he's near enough,
to a team-mate with some room, or away. A defender under one on his own takes it down when
nobody's near him, and a cross that comes in below head height falls to whoever is closest.
Parameters: data/config/match/duels.yaml ``aerial``.
"""

import math
from typing import TYPE_CHECKING

import numpy as np

from footsim.match.engine import actions, duels
from footsim.match.engine.pitch import LENGTH, WIDTH, clamp, norm, norms, offside_line

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine
    from footsim.match.engine.state import PassInfo

G = 9.81


def strength(eng: "MatchEngine", k: int) -> float:
    """How good player ``k`` is in the air: his heading, his leap, his strength, his bravery and
    his height (0.6 of a point for each centimetre)."""
    height = eng.players[k].player.height_cm
    return (0.4 * eng.a(k, "heading_accuracy") + 0.3 * eng.a(k, "jumping")
            + 0.15 * eng.a(k, "strength") + 0.15 * eng.a(k, "bravery") + 0.6 * (height - 180))


def claim_chance(eng: "MatchEngine", keeper: int, crowd: int) -> float:
    """A keeper's chance of taking a cross he can get to, with ``crowd`` men under it."""
    rules = eng.defs.duels.aerial.claims
    least, most = rules.chance
    clean = least + (most - least) * eng.a(keeper, "gk_command_of_area") / 100
    return float(clean * rules.crowded**crowd)


def cross(eng: "MatchEngine", info: "PassInfo") -> bool:
    """A cross comes down: the keeper takes it, or somebody gets up to it, or it falls to
    somebody's feet. True if that settled whose it is."""
    if not _dropping(eng, info):
        return False
    rules = eng.defs.duels.aerial
    team = int(eng.team_of[info.passer])
    ours, theirs = _up_for_it(eng, team, info.passer), _up_for_it(eng, 1 - team)
    keeper = eng.keeper(1 - team)
    if keeper is not None:
        out, _ = eng.to_att(1 - team, float(eng.ball[0]), float(eng.ball[1]))
        near = float(norm(eng.pos[keeper] - eng.ball)) < rules.claims.reach
        if out < rules.claims.out and near and eng.rng.random() < claim_chance(
                eng, keeper, len(ours) + len(theirs)):
            eng.emit("aerial", 1 - team, keeper, won="keeper")
            eng._announce("claim", 1 - team, f"{eng.players[keeper].player.name} claims the cross")
            actions.gain_possession(eng, keeper, how="claim")
            return True
    if not ours and not theirs:
        # Nobody there: it runs loose, and still counts as completed if a teammate gathers it
        # in time, as a ground pass that stops short does.
        eng.stopped_pass = (info, eng.t)
        eng.pass_info = None
        eng.state = "loose"
        return True
    if eng.rng.random() < rules.high:
        return _goes_up(eng, info, _best(eng, ours), _best(eng, theirs))
    # It has come in low: whoever is closest, the defender goal-side of it having a start.
    us, them = _closest(eng, ours), _closest(eng, theirs)
    lead = (them[1] - rules.goal_side) - us[1]
    if them[0] < 0 or (us[0] >= 0 and eng.rng.random() < float(actions._sigmoid(
            lead / rules.start))):
        actions.first_touch(eng, us[0], info)
    else:
        actions._take(eng, them[0], info)
    return True


def high_ball(eng: "MatchEngine", info: "PassInfo") -> bool:
    """A long ball comes down with an opponent under it. True if that settled whose it is: with
    nobody there but the man it's for, he takes it as it comes."""
    if info.receiver < 0 or not _dropping(eng, info):
        return False
    team = int(eng.team_of[info.passer])
    ours, theirs = _up_for_it(eng, team, info.passer), _up_for_it(eng, 1 - team)
    if not theirs:
        return False
    if ours:
        us = info.receiver if info.receiver in ours else _best(eng, ours)
        return _goes_up(eng, info, us, _best(eng, theirs))
    # One of theirs has it to himself: with nobody near he brings it down.
    rules = eng.defs.duels.aerial
    man, _ = _closest(eng, theirs)
    others = eng.outfield_indices(team)
    near = float(np.min(norms(eng.pos[others] - eng.pos[man], axis=1), initial=99.0))
    alone = clamp((near - rules.reach) / (rules.alone - rules.reach), 0.0, 1.0)
    if eng.rng.random() < rules.heads[0] + (rules.heads[1] - rules.heads[0]) * alone:
        eng.emit("aerial", 1 - team, man, won="defence", contested=False, rival=None)
        _heads_it_away(eng, man, fought=False)
    else:
        actions._take(eng, man, info)
    return True


def _dropping(eng: "MatchEngine", info: "PassInfo") -> bool:
    """Is the ball about to come down where it was going, low enough to reach?"""
    rules = eng.defs.duels.aerial
    return eng.ball_z <= rules.jump and float(
        norm(eng.ball - np.array(info.target))) <= rules.lands


def _up_for_it(eng: "MatchEngine", team: int, but: int = -1) -> list[int]:
    """The outfield players of ``team`` near enough to the ball to get up for it."""
    men = eng.outfield_indices(team)
    near = norms(eng.pos[men] - eng.ball, axis=1) < eng.defs.duels.aerial.reach
    return [int(k) for k in men[near] if k != but]


def _best(eng: "MatchEngine", men: list[int]) -> int:
    return max(men, key=lambda k: strength(eng, k)) if men else -1


def _closest(eng: "MatchEngine", men: list[int]) -> tuple[int, float]:
    if not men:
        return -1, 99.0
    away = norms(eng.pos[men] - eng.ball, axis=1)
    k = int(np.argmin(away))
    return men[k], float(away[k])


def _goes_up(eng: "MatchEngine", info: "PassInfo", us: int, them: int) -> bool:
    """``us`` of the side that played it and ``them`` of the other (-1 for nobody) go up for it,
    and one of them heads it."""
    rules = eng.defs.duels.aerial
    team = int(eng.team_of[info.passer])
    fought = us >= 0 and them >= 0
    if fought and eng.rng.random() < rules.foul and duels.aerial_foul(eng, us, them):
        return True
    won = us >= 0 and (them < 0 or eng.rng.random() < float(actions._sigmoid(
        (strength(eng, us) - strength(eng, them)) / rules.scale - rules.facing)))
    man, rival = (us, them) if won else (them, us)
    eng.emit("aerial", team if won else 1 - team, man, won="attack" if won else "defence",
             contested=fought, rival=rival if fought else None)
    if not won:
        _heads_it_away(eng, man, fought)
        return True
    actions.completes(eng, info, man)
    x, y = eng.to_att(team, float(eng.ball[0]), float(eng.ball[1]))
    # As a shot from the ground is weighed up: the header as start_shot will play it.
    if x > LENGTH - rules.shoots and actions.shot_chance(
            eng, man, team, x, y, header=True).xg >= eng.defs.shooting.header_xg:
        eng.ball_z = 0.0
        eng.owner = man
        actions.start_shot(eng, man, header=True)
    elif info.kind != "cross" and eng.rng.random() < rules.holds * eng.a(man, "strength") / 70:
        actions.gain_possession(eng, man, how="pass")  # brings it down off his chest
    elif not _finds_somebody(eng, man, fought):
        _drops_loose(eng, man)
    return True


def _heads_it_away(eng: "MatchEngine", k: int, fought: bool) -> None:
    """Defender ``k`` heads it, with somebody up there with him if it's ``fought`` for: clear,
    nearly always close to his own goal, or to a team-mate if he can find one."""
    rules = eng.defs.duels.aerial.passes
    x, _ = eng.to_att(int(eng.team_of[k]), float(eng.ball[0]), float(eng.ball[1]))
    clears = float(np.interp(x, rules.zones, rules.clears))
    if eng.rng.random() < clears or not _finds_somebody(eng, k, fought):
        actions._clear(eng, k, headed=True)


def _finds_somebody(eng: "MatchEngine", k: int, fought: bool) -> bool:
    """``k`` heads it to a team-mate with some room round him, the further up the pitch the
    better. False if there isn't one."""
    rules = eng.defs.duels.aerial.passes
    team = int(eng.team_of[k])
    ball = np.array(eng.to_att(team, float(eng.ball[0]), float(eng.ball[1])))
    mates = eng.outfield_indices(team)
    pts = eng.att_points(team, eng.pos[mates])
    away = norms(pts - ball, axis=1)
    opps = eng.att_points(team, eng.pos[eng.outfield_indices(1 - team)])
    room = norms(pts[:, None, :] - opps[None, :, :], axis=2).min(axis=1, initial=99.0)
    line = offside_line(eng.att_points(team, eng.pos[eng.team_indices(1 - team)]), float(ball[0]))
    choice = np.flatnonzero((mates != k) & (away > rules.nearest) & (away < rules.furthest)
                            & (room > rules.room)
                            & ~actions.sees_offside(eng, k, pts[:, 0], float(ball[0]), line))
    if not len(choice):
        return False
    appeal = (rules.free * np.minimum(room[choice], rules.enough)
              + rules.forward * (pts[choice, 0] - ball[0]) / 10
              - rules.far * np.abs(away[choice] - rules.usual) / 10)
    careless = rules.careless * (1.3 - eng.a(k, "decisions") / 100)
    best = int(choice[int(np.argmax(appeal + careless * eng.rng.gumbel(size=len(choice))))])
    j = int(mates[best])
    seconds = float(away[best]) / rules.pace
    lead = eng.vel[j] * eng.attack_dir[team] * min(seconds, 1.0) * rules.leads
    tx = clamp(float(pts[best, 0] + lead[0]), 1.0, LENGTH - 1.0)
    ty = clamp(float(pts[best, 1] + lead[1]), 1.0, WIDTH - 1.0)
    distance = max(math.hypot(tx - ball[0], ty - ball[1]), 1.0)
    astray = rules.strays * (1.5 - eng.a(k, "heading_accuracy") / 100)
    astray *= 1.0 + rules.fought * fought
    angle = math.atan2(ty - ball[1], tx - ball[0]) + float(eng.rng.normal(0, astray))
    reach = distance * clamp(float(eng.rng.normal(1.0, astray)), 0.5, 1.5)
    seconds = reach / rules.pace
    aim = eng.to_pitch(team, ball[0] + math.cos(angle) * reach, ball[1] + math.sin(angle) * reach)
    way = (np.array(aim) - eng.ball) / seconds
    # From his head to about his team-mate's knee.
    up = (rules.lands - rules.height) / seconds + G * seconds / 2
    actions.on_its_way(eng, k, j, (float(aim[0]), float(aim[1])), way, up, rules.height,
                       kind="pass", lofted=False, intended=eng.to_pitch(team, tx, ty),
                       length=distance, headed=True)
    actions.check_offside(eng, k, j, team, float(ball[0]))
    return True


def _drops_loose(eng: "MatchEngine", k: int) -> None:
    """He gets his head to it, but it goes to nobody."""
    rules = eng.defs.duels.aerial.drops
    team = int(eng.team_of[k])
    way = (math.atan2(float(eng.ball_v[1]), float(eng.ball_v[0]))
           + float(eng.rng.normal(0, rules.turns)))
    pace = float(eng.rng.uniform(*rules.pace))
    actions.runs_loose(eng, k, np.array([math.cos(way), math.sin(way)]) * pace,
                       up=float(eng.rng.uniform(*rules.lift)), height=rules.height)
    eng.emit("knock_down", team, k)
