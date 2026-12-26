"""Where a side stands: without the ball, three lines placed from it and somebody left up; with
it, a shape that follows it up the pitch, stays wide, and keeps enough men behind it."""

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.defs.positions import PositionGroup
from footsim.match.engine import attack, behaviours, defence
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.pitch import MID_Y, WIDTH
from footsim.match.engine.state import Intent
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


@pytest.fixture
def engine(world: World) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 70, formation="4-3-3")
    away = synthetic_sheet(world.defs, world.picker, 2, 70)
    match = MatchEngine(world.defs, home, away, derive_rng(1, "shape"), record=False)
    match.restart = None  # play has started
    return match


@pytest.mark.parametrize("ball", [12.0, 25.0, 35.0, 50.0])
def test_in_our_half_the_back_line_and_midfield_are_goal_side_of_the_ball(
        engine: MatchEngine, ball: float) -> None:
    back, mid, front = defence.lines(engine, ball, engine.effect(0, "line"))
    assert back < mid <= ball + 1.0  # (in our own box the midfield is level with it)
    assert front > mid
    assert front - back <= 32.0


def test_the_line_instruction_sets_how_high_the_back_line_goes(world: World) -> None:
    def back(line: str, ball: float) -> float:
        home = synthetic_sheet(world.defs, world.picker, 1, 70)
        away = synthetic_sheet(world.defs, world.picker, 2, 70)
        home.instructions["line"] = line
        match = MatchEngine(world.defs, home, away, derive_rng(1, "shape"), record=False)
        return defence.lines(match, ball, match.effect(0, "line"))[0]

    for ball in (75.0, 90.0):
        assert back("deep", ball) + 3.0 < back("normal", ball) < back("high", ball) - 3.0
    # Near its goal a deep line stands where any other would: it doesn't fall back onto it.
    assert back("deep", 35.0) == back("normal", 35.0) < back("high", 35.0)


def test_formation_x_maps_onto_the_lines() -> None:
    form = np.array([attack.X_BACK, 0.30, defence.X_MID, attack.X_FRONT])
    back, holding, mid, front = defence.line_x(form, 20.0, 30.0, 42.0)
    assert (back, mid, front) == (pytest.approx(20.0), pytest.approx(30.0), pytest.approx(42.0))
    assert 20.0 < holding < 30.0  # a holding midfielder screens between the lines


def _they_have_it(engine: MatchEngine, x: float, y: float = MID_Y) -> None:
    """The away side has the ball ``x`` m from the home side's goal, and everyone's in place."""
    carrier = int(engine.outfield_indices(1)[5])
    engine.ball[:] = engine.to_pitch(0, x, y)
    engine.pos[carrier] = engine.ball
    engine.owner = engine.last_touch = carrier
    for _ in range(40):
        behaviours.update_targets(engine)
        engine.pos[engine.team_indices(0)] = engine.target[engine.team_indices(0)]


def _we_have_it(engine: MatchEngine, i: int, x: float, y: float = MID_Y) -> None:
    engine.ball[:] = engine.to_pitch(0, x, y)
    engine.pos[i] = engine.ball
    engine.owner = engine.last_touch = i


def _places(engine: MatchEngine, team: int = 0) -> dict[int, tuple[float, float]]:
    idx = engine.team_indices(team)
    return {int(i): (float(x), float(y)) for i, (x, y) in zip(
        idx, engine.att_points(team, engine.place[idx]), strict=True)}


def test_wingers_drop_into_the_midfield_line_with_the_ball_in_our_half(
        engine: MatchEngine) -> None:
    _they_have_it(engine, 30.0)
    layout, places = engine.layout(0), list(_places(engine).values())
    outlet = layout.outlets[0]
    wingers = [k for k in layout.forwards if k != outlet]
    midfield = [k for k in layout.outfield if k not in layout.back_line and k not in wingers
                and k != outlet]
    middle = float(np.mean([places[k][0] for k in midfield]))
    assert wingers and midfield
    for k in wingers:
        assert places[k][0] < 33.0 and abs(places[k][0] - middle) < 7.0


def test_somebody_stays_up_when_a_side_is_pinned_back(engine: MatchEngine) -> None:
    # The quick one of its forwards, for a long ball out: real sides leave one 25 m from goal
    # with the ball on their own goal line, and further up the further away it is.
    _they_have_it(engine, 15.0)
    outlet = engine.layout(0).outlets[0]
    deep = sorted(x for x, _ in _places(engine).values())
    assert list(_places(engine).values())[outlet][0] == pytest.approx(deep[-1])
    assert deep[-1] > 30.0 > deep[-2]


def _pinned_back(world: World, formation: str, passing: str, off: bool = False) -> tuple[
        MatchEngine, list[int]]:
    """A side under siege, and the players it leaves more than 30 m from its goal; ``off``: with its
    first striker sent off."""
    home = synthetic_sheet(world.defs, world.picker, 1, 70, formation=formation)
    away = synthetic_sheet(world.defs, world.picker, 2, 70)
    home.instructions["passing"] = passing
    match = MatchEngine(world.defs, home, away, derive_rng(1, "shape"), record=False)
    match.restart = None
    if off:
        match.send_off(next(int(i) for i in match.team_indices(0)
                            if match.group[i] is PositionGroup.ST), "straight")
        match.restart = None
    _they_have_it(match, 15.0)
    return match, [i for i, (x, _) in _places(match).items() if x > 30.0]


@pytest.mark.parametrize("formation", ["4-3-3", "4-4-2"])
def test_a_direct_side_keeps_two_up_and_pays_for_it(world: World, formation: str) -> None:
    _, mixed = _pinned_back(world, formation, "mixed")
    match, direct = _pinned_back(world, formation, "direct")
    assert len(mixed) == 1 and len(direct) == 2 and mixed[0] in direct
    assert all(match.mark[i] < 0 for i in direct)  # neither has a man to mark


def test_nobody_is_spared_for_a_second_one_with_a_man_sent_off(world: World) -> None:
    _, up = _pinned_back(world, "4-4-2", "direct", off=True)
    assert len(up) == 1


def _settle(engine: MatchEngine, i: int, x: float, y: float = MID_Y) -> dict[int, float]:
    """Player ``i`` has it at (x, y) for a few seconds with nobody on a run: how far across the
    pitch each of his side is asked to stand."""
    team = engine.team_indices(0)
    for j in team:
        engine.ready[j] = engine.t + 99.0  # nobody sets off
    for _ in range(40):
        _we_have_it(engine, i, x, y)
        engine.t += behaviours.UPDATE  # (a side that has just won it takes its time)
        behaviours.update_targets(engine)
        engine.pos[team] = engine.target[team]
    points = engine.att_points(0, engine.target[team])
    return {int(j): float(point[1]) for j, point in zip(team, points, strict=True)}


def test_the_side_with_the_ball_keeps_both_wings(engine: MatchEngine) -> None:
    team = engine.team_indices(0)
    for k in engine.layout(0).front_wide:  # (test_off_the_ball.py has the ones who come inside)
        engine.role[int(team[k])] = engine.defs.roles["winger"]
    engine._reshaped()
    layout = engine.layout(0)
    middle = int(team[next(k for k in layout.outfield if k not in layout.back_line
                           and k not in layout.front_wide)])
    y = _settle(engine, middle, 65.0)
    left, right = (int(team[k]) for k in layout.front_wide)
    assert y[left] < 5.0 and y[right] > WIDTH - 5.0  # the wingers are on the touchlines...
    behind = [int(team[k]) for k in layout.back_wide]
    assert y[behind[0]] > 10.0 and y[behind[1]] < WIDTH - 10.0  # ...and the full-backs inside


def test_the_full_backs_keep_the_width_while_it_builds_from_the_back(engine: MatchEngine) -> None:
    layout = engine.layout(0)
    team = engine.team_indices(0)
    y = _settle(engine, int(team[layout.centre_backs[0]]), 20.0)
    left, right = (int(team[k]) for k in layout.back_wide)
    assert y[left] < 6.0 and y[right] > WIDTH - 6.0
    ahead = [int(team[k]) for k in layout.front_wide]
    assert y[ahead[0]] > 10.0 and y[ahead[1]] < WIDTH - 10.0


def test_a_side_never_sends_everyone_forward(engine: MatchEngine) -> None:
    # However keen they are, enough stay behind the ball.
    layout = engine.layout(0)
    team = engine.team_indices(0)
    carrier = int(team[next(k for k in layout.outfield if k not in layout.back_line)])
    least = 99
    for look in range(60):
        _we_have_it(engine, carrier, 62.0)
        engine.t += 0.3
        for j in team:
            engine.ready[j] = 0.0  # always ready to go again
        engine.carry_target = None
        behaviours.update_targets(engine)
        engine.pos[team] += (engine.target[team] - engine.pos[team]) * 0.1
        if look > 10:
            staying = sum(1 for i in team if engine.group[i] is not PositionGroup.GK
                          and i != carrier and not Intent(engine.intent[i]).forward)
            least = min(least, staying)
    assert least >= 4


def test_nobody_waits_offside(engine: MatchEngine) -> None:
    layout = engine.layout(0)
    team = engine.team_indices(0)
    theirs = engine.team_indices(1)
    # Their last line is 80 m up, with only the keeper behind it.
    for n, k in enumerate(theirs):
        keeper = engine.group[k] is PositionGroup.GK
        engine.pos[k] = engine.to_pitch(0, 100.0 if keeper else 80.0, 10.0 + 4 * n)
    carrier = int(team[next(k for k in layout.outfield if k not in layout.back_line)])
    _settle(engine, carrier, 70.0)
    x = engine.att_points(0, engine.target[team])[:, 0]
    assert float(np.max(np.delete(x, list(team).index(carrier)))) < 80.0
