"""Off the ball: the runs a side makes with it (attack.py), and how the other side steps up, closes
down, covers and guards its goal (defence.py). Golden values can't show a run going the wrong way;
these pin where each one goes and what sets it off."""

import copy

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.defs.positions import PositionGroup
from footsim.defs.roles import RunType
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import actions, attack, behaviours, defence, duels
from footsim.match.engine.clock import ClockState
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.layout import RUN_TYPES
from footsim.match.engine.pitch import (
    BOX_DEPTH,
    LENGTH,
    MID_Y,
    WIDTH,
    norm,
    norms,
    offside_line,
)
from footsim.match.engine.state import Intent, PassInfo, Restart, ShotInfo
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

RUNNER, CARRIER = 9, 6


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


@pytest.fixture
def engine(world: World) -> MatchEngine:
    return _engine(world)


def _engine(world: World, instructions: dict[str, str] | None = None) -> MatchEngine:
    """Both sides in a 4-3-3; ``instructions`` are the away side's."""
    home = synthetic_sheet(world.defs, world.picker, 1, 70, formation="4-3-3")
    away = synthetic_sheet(world.defs, world.picker, 2, 70, formation="4-3-3")
    away.instructions.update(instructions or {})
    match = MatchEngine(world.defs, home, away, derive_rng(1, "off the ball"), record=False)
    match.restart = None  # play has started
    match.t = 100.0
    return match


def _rate(engine: MatchEngine, i: int, **values: float) -> None:
    for name, value in values.items():
        engine.attr[i, ATTR_INDEX[name]] = value


def _has_it(engine: MatchEngine, i: int, x: float, y: float = MID_Y) -> None:
    """Player ``i`` has the ball, ``x`` m from his own goal."""
    team = int(engine.team_of[i])
    engine.ball[:] = engine.to_pitch(team, x, y)
    engine.ball_v[:] = 0.0
    engine.pos[i] = engine.ball
    engine.vel[i] = 0.0
    engine.state, engine.owner, engine.last_touch = "owned", i, i
    if engine.possession_start is None or engine.possession_start[0] != team:
        engine.start_possession(team, "recovery")


def _in_place(engine: MatchEngine, i: int, x: float, y: float = MID_Y) -> None:
    """Player ``i`` has it there, and everyone has got to where he wants to be, with nobody making
    a run."""
    for _ in range(25):
        engine.ready[:] = [engine.t + 99.0] * len(engine.players)
        _has_it(engine, i, x, y)
        engine.t += behaviours.UPDATE  # (a side that has just won it takes its time)
        behaviours.update_targets(engine)
        engine.pos[:] = engine.target
    _has_it(engine, i, x, y)


def _carrier(engine: MatchEngine, team: int = 0) -> int:
    """One of ``team``'s central midfielders."""
    layout, idx = engine.layout(team), engine.team_indices(team)
    return int(idx[next(k for k in layout.outfield
                        if k not in layout.back_line and k not in layout.front_wide)])


def _at(engine: MatchEngine, team: int, points: np.ndarray) -> np.ndarray:
    return engine.att_points(team, points)


# --- where each run goes ---------------------------------------------------------------------


def _sets_off(engine: MatchEngine, run: RunType, at: tuple[float, float],
              ball: tuple[float, float], line: float = 80.0) -> tuple[float, float]:
    """Where a man at ``at`` runs to, with the ball at ``ball``."""
    side = 1.0 if ball[1] >= MID_Y else -1.0
    attack._set_off(engine, RUNNER, RUN_TYPES.index(run), *at, line, *ball, side, CARRIER)
    assert Intent(engine.intent[RUNNER]) is attack.INTENT[run]
    assert engine.until[RUNNER] > engine.t
    x, y = engine.spot[RUNNER].tolist()
    return x, y


def test_an_overlap_goes_outside_the_man_on_the_ball_and_an_underlap_inside(
        engine: MatchEngine) -> None:
    ball = (62.0, 12.0)
    x, y = _sets_off(engine, RunType.OVERLAP, (55.0, 6.0), ball)
    assert x > ball[0] + 10.0 and y < ball[1]
    x, y = _sets_off(engine, RunType.UNDERLAP, (55.0, 20.0), ball)
    assert x > ball[0] + 10.0 and ball[1] < y < MID_Y


def test_an_overlapping_full_back_keeps_to_his_wing_when_play_is_switched(
        engine: MatchEngine) -> None:
    carrier = _carrier(engine)
    _in_place(engine, carrier, 62.0, 12.0)
    layout, team = engine.layout(0), engine.team_indices(0)
    full_back = next(int(team[k]) for k in layout.full_backs
                     if _at(engine, 0, engine.pos[[int(team[k])]])[0, 1] < MID_Y)
    x, y = _at(engine, 0, engine.pos[[full_back]])[0].tolist()
    attack._set_off(engine, full_back, attack.OVERLAP, x, y, 80.0, 62.0, 12.0, -1.0, carrier)
    _has_it(engine, carrier, 62.0, WIDTH - 12.0)  # it's over on the other side now
    behaviours.update_targets(engine)
    assert Intent(engine.intent[full_back]) is Intent.OVERLAP
    assert _at(engine, 0, engine.target[[full_back]])[0, 1] < 10.0


def test_a_late_run_goes_into_the_box_and_a_drop_comes_towards_the_ball(
        engine: MatchEngine) -> None:
    x, _ = _sets_off(engine, RunType.ARRIVE_LATE, (74.0, 30.0), (82.0, 14.0), line=94.0)
    assert LENGTH - BOX_DEPTH < x < LENGTH - 5.0
    ball = (45.0, 30.0)
    x, y = _sets_off(engine, RunType.DROP_DEEP, (72.0, 40.0), ball)
    assert ball[0] < x < 72.0 - 5.0
    assert ball[1] < y < 40.0


def test_a_man_drifts_out_to_the_balls_wing_and_a_winger_comes_inside_off_his(
        engine: MatchEngine) -> None:
    _, y = _sets_off(engine, RunType.DRIFT_WIDE, (62.0, 30.0), (55.0, 18.0))
    assert y < 12.0
    x, y = _sets_off(engine, RunType.INVERT, (68.0, 5.0), (58.0, 30.0))
    assert 15.0 < y < MID_Y and x < 80.0


def test_a_run_in_behind_goes_through_the_widest_gap_he_can_reach(engine: MatchEngine) -> None:
    rules = engine.defs.attack.behind
    line = [(80.0, 12.0), (79.0, 22.0), (80.0, 42.0), (79.5, 54.0)]
    theirs = np.array([*line, (60.0, 30.0)])  # and a midfielder well in front of them
    assert attack._channel(rules, theirs, 80.0, 76.0, 30.0, 0.0) == pytest.approx(32.0)
    # From out wide the way round the last man is nearer than the hole in the middle.
    assert attack._channel(rules, theirs, 80.0, 76.0, 63.0, 0.0) > 54.0


def test_runs_in_behind_are_better_timed_by_a_better_mover(engine: MatchEngine) -> None:
    def varies(off_ball: float) -> float:
        _rate(engine, RUNNER, off_ball=off_ball)
        wanted = []
        for _ in range(150):
            _sets_off(engine, RunType.IN_BEHIND, (74.0, 30.0), (52.0, 30.0))
            wanted.append(engine.wants_it[RUNNER] - engine.t)
        return float(np.std(wanted))

    assert varies(30.0) > 1.5 * varies(90.0)
    assert varies(30.0) > 0.1  # s


def test_a_run_is_over_when_he_gets_the_ball(engine: MatchEngine) -> None:
    _in_place(engine, _carrier(engine), 60.0)
    engine.intent[RUNNER], engine.until[RUNNER] = Intent.DROP_DEEP, engine.t + 3.0
    _has_it(engine, RUNNER, 66.0)
    behaviours.update_targets(engine)
    assert Intent(engine.intent[RUNNER]) is Intent.HOLD


def test_drops_and_drifts_dont_use_up_a_sides_runs_forward(engine: MatchEngine) -> None:
    assert [run for run in RunType if attack.INTENT[run].forward] == [
        RunType.IN_BEHIND, RunType.OVERLAP, RunType.UNDERLAP, RunType.ARRIVE_LATE]
    carrier = _carrier(engine)

    def forward_runs(others: Intent) -> int:
        """How many set off forward in a while, with three men already on ``others``."""
        _in_place(engine, carrier, 60.0)
        spare = [i for i in engine.outfield_indices(0).tolist() if i != carrier]
        began = 0
        for look in range(150):
            engine.t = 100.0 + look
            engine.ready[:] = [0.0] * len(engine.players)
            engine.intent[:] = [Intent.HOLD] * len(engine.players)
            for i in spare[:3]:
                engine.intent[i], engine.until[i] = others, engine.t + 9.0
            engine.shapes[0].thought_at = engine.t - 1.0
            behaviours.update_targets(engine)
            began += sum(Intent(engine.intent[i]).forward for i in spare[3:])
        return began

    assert forward_runs(Intent.DROP_DEEP) > 0
    assert forward_runs(Intent.OVERLAP) == 0  # as many as a balanced side sends already


def test_men_on_the_ball_before_a_restart_are_free_to_mark_after_it(engine: MatchEngine) -> None:
    _in_place(engine, _carrier(engine), 60.0)
    assert engine.shapes[1].busy
    engine.restart = Restart("throw_in", 0, engine.to_pitch(0, 60.0, 0.0), 130.0)
    behaviours.update_targets(engine)
    assert engine.shapes[1].busy == ()


def test_a_man_going_to_the_ball_has_nobody_to_mark_as_well(engine: MatchEngine) -> None:
    _in_place(engine, _carrier(engine), 60.0)
    marking = [i for i in engine.outfield_indices(1).tolist() if engine.mark[i] >= 0]
    engine.shapes[1].busy = (marking[0],)
    engine.shapes[1].looks = 0  # they look again at who has whom
    behaviours.update_targets(engine)
    assert engine.mark[marking[0]] == -1


def test_the_man_who_loses_a_duel_cant_win_it_straight_back(engine: MatchEngine) -> None:
    carrier, tackler = _carrier(engine), int(engine.outfield_indices(1)[4])
    _has_it(engine, carrier, 60.0)
    engine.pos[tackler] = engine.ball + 0.5
    engine.tackle_ready[:] = 0.0
    won = []
    for seed in range(30):
        match = copy.deepcopy(engine)
        match.rng = derive_rng(seed, "duel")
        duels._duel(match, tackler, carrier, 0.7, 0, False)
        duel = next(e for e in match.log if e.kind == "duel")
        if duel.data["outcome"] == "won":
            won.append(match)
    assert won and all(match.tackle_ready[carrier] > match.t for match in won)


def test_everyone_has_his_wind_back_for_the_second_half(engine: MatchEngine) -> None:
    engine.wind[:] = 0.2
    engine.clock.state, engine.next_period = ClockState.BREAK, 2
    engine.start_next_period()
    assert float(engine.wind.min()) == 1.0


def test_only_the_keeper_whose_side_took_a_corner_stays_out(engine: MatchEngine) -> None:
    for took, comes_out in ((0, True), (1, False)):  # the home side has it now, either way
        _has_it(engine, _carrier(engine), 80.0 if took == 0 else 20.0)
        engine.box_team, engine.box_until = took, engine.t + 2.0
        idx = engine.team_indices(0)
        targets = behaviours._stay_in_the_box(engine, 0, idx, True)
        away = float(targets[engine.layout(0).keeper, 0])
        assert (away > 12.0) is comes_out


@pytest.mark.parametrize("closed", [False, True])
def test_a_man_who_takes_his_time_on_the_ball_walks_on_with_it(
        engine: MatchEngine, monkeypatch: pytest.MonkeyPatch, closed: bool) -> None:
    """25 Dec: he took it a few metres, got there, and stood over it for the rest of the time he
    took to make up his mind: 3 s or more, 18 times a match."""
    i = _carrier(engine)
    _in_place(engine, i, 45.0)
    if closed:  # an opponent holding him up, who doesn't go in for it
        rival = _carrier(engine, 1)
        engine.pos[rival] = engine.to_pitch(0, 48.5, MID_Y)
    engine.tackle_ready[:] = engine.t + 99.0
    engine.act_from, engine.decide_at = engine.t + 0.5, engine.t + 9.0
    monkeypatch.setattr(actions, "decide", lambda *args, **kwargs: None)  # nor for a run
    standing = 0
    for _ in range(80):
        engine.step()
        if engine.owner != i:
            break
        standing = 0 if engine.pace[i] > 0.5 else standing + 1
        assert standing < 15 and engine.pace[i] < 0.5 * engine.top[i]
    assert engine.t > 104.0


def test_a_keeper_with_the_ball_at_his_feet_doesnt_wander_off_with_it(engine: MatchEngine) -> None:
    keeper = engine.keeper(0)
    assert keeper is not None
    _in_place(engine, keeper, 8.0)
    engine.decide_at, engine.act_from = engine.t + 4.0, engine.t
    actions.owner_tick(engine)
    assert engine.carry_target is None


# --- the box, and what comes out of it -------------------------------------------------------


def _wide_near_goal(engine: MatchEngine) -> tuple[int, list[int]]:
    """The home side has it out wide by their box for a few seconds: the man on the ball, and the
    men it has sent in."""
    team = engine.team_indices(0)
    winger = int(team[engine.layout(0).front_wide[0]])
    _in_place(engine, winger, 88.0, 6.0)
    engine.decide_at = engine.t + 9.0  # he hasn't made his mind up yet
    for _ in range(10):
        engine.t += behaviours.UPDATE
        behaviours.update_targets(engine)
    return winger, [int(i) for i in team if engine.intent[i] is Intent.BOX]


def test_men_get_into_the_box_with_the_ball_wide_near_goal(engine: MatchEngine) -> None:
    winger, there = _wide_near_goal(engine)
    assert 3 <= len(there) <= engine.effect(0, "mentality").box
    assert winger not in there
    spots = np.array([engine.spot[i] for i in there])
    assert len({tuple(s) for s in spots.tolist()}) == len(there)  # each to a place of his own
    assert float(spots[:, 0].min()) > LENGTH - 20.0


def test_they_go_as_the_cross_comes_in(engine: MatchEngine) -> None:
    winger, there = _wide_near_goal(engine)
    for i in engine.outfield_indices(1)[:2]:  # nobody's offside
        engine.pos[i] = engine.to_pitch(0, LENGTH - 3.0, 60.0)
    behaviours.update_targets(engine)
    behind = min(there, key=lambda i: engine.spot[i, 0])  # (the others may be up against the line)
    waits = _at(engine, 0, engine.target[[behind]])[0, 0]
    assert waits < engine.spot[behind, 0] - 1.0
    engine.owner, engine.state = -1, "pass"
    engine.pass_info = PassInfo(winger, there[0], engine.to_pitch(0, 97.0, 36.0), True, "cross",
                                tried={winger}, at=engine.t)
    engine.reads_pass[:] = 9.0  # (nobody has read where it's coming down yet)
    behaviours.update_targets(engine)
    assert _at(engine, 0, engine.target[[behind]])[0, 0] > waits + 1.0
    assert engine.urgent[behind]


def test_a_rebound_doesnt_turn_everybody_round(engine: MatchEngine) -> None:
    # The ball comes back off a defender: until somebody has it the nearest men follow it in, and
    # the defenders stay with the men they have.
    carrier = _carrier(engine)
    _in_place(engine, carrier, 88.0)
    team = engine.team_indices(0).tolist()
    near = sorted((i for i in team if i != carrier),
                  key=lambda i: float(norm(engine.pos[i] - engine.to_pitch(0, LENGTH, MID_Y))))[:2]
    marks = [engine.mark[int(i)] for i in engine.team_indices(1)]
    assert sum(m >= 0 for m in marks) >= 4
    engine.shot_info = ShotInfo(carrier, "blocked", 0.1, None, 3.0)
    engine.owner, engine.state = -1, "shot"
    behaviours.update_targets(engine)
    going = [float(norm(engine.target[i] - engine.to_pitch(0, LENGTH, MID_Y))) for i in near]
    assert max(going) < 12.0 and all(engine.urgent[i] for i in near)
    engine.shot_info = None
    actions.runs_loose(engine, int(engine.outfield_indices(1)[0]),
                       np.array([-3.0, 1.0]) * engine.attack_dir[0])
    engine.rebound = True
    behaviours.update_targets(engine)
    assert engine.shapes[0].attacking and not engine.shapes[1].attacking
    still = [engine.mark[int(i)] for i in engine.team_indices(1)]
    assert sum(m >= 0 for m in still) >= 4
    going = [float(norm(engine.target[i] - engine.to_pitch(0, LENGTH, MID_Y))) for i in near]
    after_it = min(near, key=lambda i: engine.meet_at[i])
    for i, away in zip(near, going, strict=True):  # still going in, or to the ball itself
        assert engine.urgent[i] and (away < 12.0 or i == after_it)


def test_a_man_with_an_opponent_on_him_finds_a_yard(engine: MatchEngine) -> None:
    carrier = _carrier(engine)
    _in_place(engine, carrier, 50.0)
    team = engine.team_indices(0).tolist()
    layout = engine.layout(0)
    mate = next(team[k] for k in layout.outfield if team[k] != carrier
                and k not in layout.back_line and k not in layout.front_wide)
    _rate(engine, mate, off_ball=99.0)
    marker = int(engine.outfield_indices(1)[0])
    engine.pos[marker] = engine.place[mate]  # right where he stands
    engine.offset[mate], engine.offset_until[mate] = 0.0, 0.0
    engine.shapes[0].looks = 0
    behaviours.update_targets(engine)
    assert float(norm(engine.target[mate] - engine.pos[marker])) > 2.0


# --- roles -----------------------------------------------------------------------------------


def _with_roles(world: World, **roles: str) -> MatchEngine:
    """The home side with some of its men given other roles (by the slot they play in)."""
    engine = _engine(world)
    for i in engine.team_indices(0).tolist():
        if engine.slot[i] in roles:
            engine.role[i] = world.defs.roles[roles[engine.slot[i]]]
    engine._reshaped()
    return engine


def _out(engine: MatchEngine, slot: str) -> float:
    """How far from the middle the home side's man in ``slot`` wants to be."""
    i = next(i for i in engine.team_indices(0).tolist() if engine.slot[i] == slot)
    return abs(float(_at(engine, 0, engine.target[[i]])[0, 1]) - MID_Y)


def test_an_inside_forward_comes_in_and_his_full_back_keeps_the_width(world: World) -> None:
    winger = _with_roles(world, LW="winger")
    inside = _with_roles(world, LW="inside_forward")
    for engine in (winger, inside):
        _in_place(engine, _carrier(engine), 84.0, 30.0)
    assert _out(winger, "LW") > 25.0
    assert _out(inside, "LW") < 22.0
    assert _out(inside, "LB") > _out(winger, "LB") + 5.0


def test_a_sweeper_keeper_stands_further_out(world: World) -> None:
    def out(role: str) -> float:
        engine = _with_roles(world, GK=role)
        _in_place(engine, _carrier(engine, 1), 45.0)
        keeper = engine.keeper(0)
        assert keeper is not None
        return float(_at(engine, 0, engine.target[[keeper]])[0, 0])

    assert out("sweeper_keeper") > out("goalkeeper") + 1.0


def test_a_winger_puts_more_crosses_in_than_an_inside_forward(world: World) -> None:
    def keen(role: str) -> float:
        engine = _with_roles(world, LW=role)
        winger, _ = _wide_near_goal(engine)
        assert engine.slot[winger] == "LW"
        mates = [int(i) for i in engine.team_indices(0) if i != winger]
        opps, pts = engine.team_indices(1), _at(engine, 0, engine.pos)
        options = actions._pass_options(
            engine, winger, 0, mates, pts, engine.vel, pts[winger], opps, pts[opps], 0.0,
            offside_line(pts[opps], float(pts[winger, 0])), None,
            actions._unit(engine, winger, 0), False)
        crosses = [pull for pull, kind, _ in options if kind == "cross"]
        assert crosses
        return float(np.log(np.sum(np.exp(crosses))))

    assert keen("winger") > keen("inside_forward") + 0.4


# --- without the ball --------------------------------------------------------------------------


def _defends(engine: MatchEngine, x: float, y: float = MID_Y) -> int:
    """The away side has it ``x`` m up the pitch and the home side is in place; the carrier."""
    carrier = _carrier(engine, 1)
    _in_place(engine, carrier, x, y)
    return carrier


def test_the_line_drops_off_a_man_with_time_and_steps_up_on_one_without(
        engine: MatchEngine) -> None:
    carrier = _defends(engine, 50.0)
    outfield = engine.outfield_indices(0)

    def step(gap: float) -> float:
        engine.shapes[0].step = 0.0
        away = engine.pos[outfield] - engine.pos[carrier]
        away /= np.maximum(norms(away, axis=1), 1e-6)[:, None]
        engine.pos[outfield] = engine.pos[carrier] + away * gap
        for _ in range(10):
            defence._step(engine, 0, engine.layout(0),
                          _at(engine, 0, engine.pos[engine.team_indices(0)]),
                          *engine.to_att(0, *engine.ball.tolist()))
        return engine.shapes[0].step

    line = engine.effect(0, "line")
    assert step(9.0) == pytest.approx(-line.drop)
    assert step(1.5) == pytest.approx(line.step)


def _going(engine: MatchEngine) -> list[int]:
    engine.debug = True
    behaviours.update_targets(engine)
    engine.debug = False
    men: list[int] = engine.shape_debug[0]["pressers"]
    return men


def test_the_nearest_man_goes_to_the_ball_and_another_covers_near_goal(
        engine: MatchEngine) -> None:
    carrier = _defends(engine, 45.0)  # 60 m from the home goal
    engine.turnover_at = -99.0
    gaps = {int(i): float(norm(engine.pos[i] - engine.ball)) for i in engine.outfield_indices(0)}
    going = _going(engine)
    assert len(going) == 1
    assert gaps[going[0]] < min(gaps.values()) + engine.defs.defending.press.stick
    carrier = _defends(engine, 80.0)  # 25 m from it
    going = _going(engine)
    assert len(going) == 2
    presser, cover = going
    ours = _at(engine, 0, engine.target[going])
    ball = engine.to_att(0, *engine.pos[carrier].tolist())
    assert ours[1, 0] < ours[0, 0] < ball[0]  # both goal-side, the second man behind the first


def test_a_side_that_has_just_lost_it_hunts_it(world: World) -> None:
    def going(pressing: str, since: float) -> int:
        engine = _engine(world)
        engine.instructions[0]["pressing"] = pressing
        _defends(engine, 25.0)  # 80 m from the home goal: too far up to press normally
        engine.pos[engine.outfield_indices(0)[:6]] = engine.ball + np.array(
            [[3.0, 2.0 * n] for n in range(6)])  # with men round it
        engine.turnover_at = engine.t - since
        return len(_going(engine))

    assert going("normal", 1.0) == 2
    assert going("high", 1.0) == 3
    assert going("normal", 9.0) == 0


def test_only_a_high_press_marks_everyone_in_their_half(world: World) -> None:
    def forwards_with_a_man(pressing: str) -> int:
        engine = _engine(world)
        engine.instructions[0]["pressing"] = pressing
        carrier = _defends(engine, 25.0)
        layout, team = engine.layout(0), engine.team_indices(0)
        # Two of theirs stand just inside our forwards, the rest where they were.
        theirs = [i for i in engine.outfield_indices(1).tolist() if i != carrier]
        for k in layout.forwards:
            i = min(theirs, key=lambda i: float(norm(engine.pos[i] - engine.place[team[k]])))
            engine.pos[i] = engine.place[team[k]] - np.array([5.0, 0.0]) * engine.attack_dir[0]
            theirs.remove(i)
        for _ in range(2):  # (who has whom is looked at every other time)
            behaviours.update_targets(engine)
        return sum(engine.mark[int(team[k])] >= 0 for k in layout.forwards)

    assert forwards_with_a_man("normal") == 0
    assert forwards_with_a_man("high") >= 1


def test_the_men_who_were_furthest_from_the_ball_carry_on_when_its_lost(
        engine: MatchEngine) -> None:
    _in_place(engine, _carrier(engine), 60.0)
    engine.vel[:] = np.array([5.0, 0.0]) * engine.attack_dir[0]
    actions.gain_possession(engine, _carrier(engine, 1), how="tackle")
    behaviours.update_targets(engine)
    ours = engine.outfield_indices(0)
    nearest = ours[np.argsort(norms(engine.pos[ours] - engine.ball, axis=1), kind="stable")]
    on = (engine.target - engine.pos)[:, 0] * engine.attack_dir[0]
    assert all(on[i] > 3.0 for i in nearest[2:])  # still going the way they were
    assert any(on[i] < 3.0 for i in nearest[:2])
    engine.t += engine.defs.tactics.transition.reaction[1]
    behaviours.update_targets(engine)
    on = (engine.target - engine.pos)[:, 0] * engine.attack_dir[0]
    assert sum(on[i] < 0.0 for i in nearest) >= 6  # now they get back


# --- the keeper --------------------------------------------------------------------------------


def _clean_through(engine: MatchEngine, *, defender: tuple[float, float] | None) -> tuple[int, int]:
    """An away forward 18 m from the home goal with nobody else near, but for a home defender at
    ``defender`` (the home side's frame); the forward and the home keeper."""
    engine.pos[:] = engine.to_pitch(0, 60.0, 2.0)
    forward, keeper = _carrier(engine, 1), engine.keeper(0)
    assert keeper is not None
    engine.pos[keeper] = engine.to_pitch(0, 3.0, MID_Y)
    _has_it(engine, forward, LENGTH - 18.0)
    if defender is not None:
        engine.pos[int(engine.outfield_indices(0)[0])] = engine.to_pitch(0, *defender)
    behaviours.update_targets(engine)
    return forward, keeper


def test_a_keeper_comes_out_to_a_man_clean_through(world: World) -> None:
    engine = _engine(world)
    _, keeper = _clean_through(engine, defender=None)
    assert engine.urgent[keeper]
    out = float(_at(engine, 0, engine.target[[keeper]])[0, 0])
    assert out > 4.0
    # With somebody in the way he stays at home; but not for one off to the side.
    engine = _engine(world)
    _, keeper = _clean_through(engine, defender=(12.0, MID_Y + 1.0))
    assert not engine.urgent[keeper]
    assert float(_at(engine, 0, engine.target[[keeper]])[0, 0]) < out
    engine = _engine(world)
    _, keeper = _clean_through(engine, defender=(12.0, MID_Y + 12.0))
    assert engine.urgent[keeper]


def test_a_keeper_hurries_across_when_play_is_switched(engine: MatchEngine) -> None:
    keeper = engine.keeper(0)
    assert keeper is not None
    _defends(engine, 88.0, 12.0)
    behaviours.update_targets(engine)
    assert engine.effort[keeper] == 0.0 and not engine.urgent[keeper]  # he's where he should be
    _has_it(engine, _carrier(engine, 1), 88.0, WIDTH - 12.0)
    behaviours.update_targets(engine)
    assert engine.effort[keeper] > engine.defs.movement.gaits.jog
    assert engine.group[keeper] is PositionGroup.GK


# --- nobody's left on his own, and nobody stands off ------------------------------------------


def test_somebody_stays_goal_side_of_their_furthest_forward(world: World) -> None:
    """With the ball deep in their half our back line comes up, but not past a lone striker who
    stays on halfway: a ball over the top mustn't be a free run."""
    for mentality, stay in (("defensive", 3), ("balanced", 2), ("attacking", 2)):
        engine = _engine(world, {"mentality": mentality})
        away = _carrier(engine, 1)
        for _ in range(25):
            engine.ready[:] = [engine.t + 99.0] * len(engine.players)
            _has_it(engine, away, 84.0)
            behaviours.update_targets(engine)
            engine.pos[:] = engine.target
            striker = int(engine.outfield_indices(0)[-1])
            engine.pos[striker] = engine.to_pitch(1, 50.0, MID_Y + 6.0)
        ours = np.sort(_at(engine, 1, engine.target[engine.outfield_indices(1)])[:, 0])
        assert ours[0] <= 50.0 - 7.0, mentality
        assert int((ours < 50.0).sum()) >= stay, mentality


def _at_the_keeper(engine: MatchEngine, away: float) -> tuple[int, int]:
    """The home keeper 5 m off his line, and an away man with the ball ``away`` m from him."""
    forward, keeper = _clean_through(engine, defender=None)
    engine.pos[keeper] = engine.to_pitch(0, 5.0, MID_Y)
    engine.pos[forward] = engine.ball[:] = engine.to_pitch(0, 5.0 + away, MID_Y)
    return forward, keeper


def test_a_keeper_goes_down_at_the_feet_of_a_man_who_walks_it_up_to_him(world: World) -> None:
    got = past = 0
    for seed in range(60):
        engine = _engine(world)
        engine.rng = derive_rng(seed, "smother")
        forward, keeper = _at_the_keeper(engine, 1.5)
        for _ in range(20):
            if duels.smother(engine, forward):
                break
        got += engine.owner == keeper and engine.in_hands
        past += engine.owner == forward
    assert got > past > 0
    engine = _engine(world)
    forward, _ = _at_the_keeper(engine, 6.0)
    assert not any(duels.smother(engine, forward) for _ in range(50))


def test_a_man_thinks_twice_about_taking_it_right_up_to_the_keeper(engine: MatchEngine) -> None:
    forward, _ = _at_the_keeper(engine, 6.0)
    ball = engine.att_points(1, engine.ball[None])
    keeps = actions._past_the_keeper(engine, forward, 1, ball + [[0.0, 0.0], [4.0, 0.0]])
    assert keeps[0] > 0.95 > 0.6 > keeps[1]


def test_a_defender_near_his_goal_doesnt_stand_off_for_ever(engine: MatchEngine) -> None:
    k, i = int(engine.outfield_indices(0)[0]), _carrier(engine, 1)
    _has_it(engine, i, LENGTH - 12.0)
    at_once, later = (duels._tackle_rate(engine, k, i, seconds) for seconds in (0.0, 3.0))
    assert later > 4 * at_once
    _has_it(engine, i, LENGTH - 60.0)  # upfield he can take his time
    assert duels._tackle_rate(engine, k, i, 3.0) == duels._tackle_rate(engine, k, i, 0.0)
