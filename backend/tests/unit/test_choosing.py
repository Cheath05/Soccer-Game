"""What the man on the ball does with it, and the runs that give him something to do: better
players make better choices, a runner stays onside until the ball's played, and the race for a
ball in behind is decided by the men in it."""

import math

import numpy as np
import pytest
from pydantic import ValidationError

from footsim.core.rng import derive_rng
from footsim.defs.choosing import PassPullDef
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import actions, movement, through
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.pitch import offside_line
from footsim.match.engine.state import Intent
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _engine(world: World, seed: int = 1, empty: bool = True) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 74)
    away = synthetic_sheet(world.defs, world.picker, 2, 74)
    engine = MatchEngine(world.defs, home, away, derive_rng(seed, "choosing"), record=False)
    if empty:
        engine.pos[:] = (-50.0, -50.0)  # everyone far away unless placed
        engine.restart = None  # play has started
    return engine


def _set(engine: MatchEngine, i: int, **values: float) -> None:
    for name, value in values.items():
        engine.attr[i, ATTR_INDEX[name]] = value


# --- choices -------------------------------------------------------------------------------


def test_a_better_judge_finds_the_better_ball_more_often(world: World) -> None:
    # One man is free in front of goal and another square, 30 m out: a poor judge misses the man in
    # front of goal at least twice as often as a good one.
    def finds_him(decisions: float) -> float:
        engine = _engine(world)
        _set(engine, 5, decisions=decisions, short_passing=75, vision=75)
        engine.pos[5], engine.pos[9], engine.pos[8] = (76.0, 34.0), (91.0, 38.0), (74.0, 48.0)
        keeper = engine.keeper(1)
        assert keeper is not None
        engine.pos[keeper], engine.pos[14] = (103.0, 34.0), (94.0, 28.0)
        engine.pos[15] = (84.0, 30.0)
        engine.ball, engine.owner = np.array([76.0, 34.0]), 5
        pts, opps = engine.att_points(0, engine.pos), engine.team_indices(1)
        options = actions._pass_options(
            engine, 5, 0, [8, 9], pts, engine.vel, engine.ball.copy(), opps, pts[opps], 0.0,
            offside_line(pts[opps], 76.0), None, actions._unit(engine, 5, 0), False)
        odds, chance = {8: 0.0, 9: 0.0}, actions._guesswork(engine, 5, 0, 0.0)
        for pull, _, payload in options:
            assert isinstance(payload, actions.PassOption)
            odds[payload.receiver] += math.exp(pull / chance)
        return odds[9] / (odds[8] + odds[9])

    assert 1 - finds_him(35) > 2 * (1 - finds_him(90))


def test_worth_counts_for_more_with_better_decisions_and_less_with_tired_legs(
        world: World) -> None:
    engine = _engine(world)
    _set(engine, 5, decisions=40)
    poor = actions._unit(engine, 5, 0)
    _set(engine, 5, decisions=85)
    sharp = actions._unit(engine, 5, 0)
    engine.stamina[5] = 0.4
    assert sharp < actions._unit(engine, 5, 0) < poor


def test_he_cant_shoot_with_his_back_to_goal(world: World) -> None:
    def shoots(facing: float) -> bool:
        engine = _engine(world)
        engine.pos[9] = (95.0, 34.0)
        engine.ball, engine.debug = np.array([95.0, 34.0]), True
        engine.owner, engine.facing = 9, facing
        engine.pos[8] = (85.0, 34.0)
        actions.decide(engine, 9)
        assert engine.decision_debug is not None
        return any(o["kind"] == "shot" for o in engine.decision_debug["options"])

    assert shoots(0.0)
    assert not shoots(math.pi)


def test_pass_pulls_need_a_value_for_each_zone_up_the_pitch(world: World) -> None:
    rules = world.defs.choosing.passes.model_dump()
    PassPullDef.model_validate(rules)
    with pytest.raises(ValidationError):
        PassPullDef.model_validate(rules | {"zones": list(reversed(rules["zones"]))})
    with pytest.raises(ValidationError):
        PassPullDef.model_validate(rules | {"ahead": rules["ahead"][:-1]})


# --- the race for a ball in behind ---------------------------------------------------------


def _race(world: World, pace: float = 75.0, line: float = 70.0, keeper_out: float = 6.0,
          defenders: float = 72.0) -> float:
    """What the best ball in behind is worth for a runner coming from 5 m short of their last
    line: how likely it is to come off, and what he'd have then."""
    engine = _engine(world)
    passer, runner = 5, 9
    _set(engine, runner, sprint_speed=pace, acceleration=pace)
    movement.load(engine, runner)
    for k in (13, 14, 15):
        _set(engine, k, sprint_speed=defenders, acceleration=defenders, anticipation=70)
        movement.load(engine, k)
        engine.pos[k] = (line, 20.0 + 9.0 * (k - 13))
    movement.freshen(engine)
    keeper = engine.keeper(1)
    assert keeper is not None
    engine.pos[keeper] = (105.0 - keeper_out, 34.0)
    engine.pos[passer], engine.pos[runner] = (line - 18.0, 36.0), (line - 5.0, 33.5)
    engine.vel[runner] = (2.0, 0.0)
    engine.spot[runner] = (line + 20.0, 32.0)
    engine.intent[runner] = Intent.IN_BEHIND
    engine.ball = np.array([line - 18.0, 36.0])
    opps = engine.team_indices(1)
    pts = engine.att_points(0, engine.pos)
    balls = through.best_balls(engine, passer, 0, [runner], [], pts, engine.vel, engine.ball,
                               opps, pts[opps], 0.0)
    return balls[0].success * balls[0].value if balls else 0.0


def test_a_quicker_runner_makes_more_of_a_ball_in_behind(world: World) -> None:
    assert _race(world, pace=92.0) > 1.3 * _race(world, pace=60.0)


def test_quicker_defenders_make_less_of_one(world: World) -> None:
    assert _race(world, defenders=90.0) < 0.85 * _race(world, defenders=50.0)


def test_a_keeper_off_his_line_covers_a_ball_in_behind(world: World) -> None:
    assert _race(world, line=80.0, keeper_out=3.0) > _race(world, line=80.0, keeper_out=16.0)


def test_a_long_ball_over_the_top_finds_a_man_on_the_shoulder(world: World) -> None:
    # He isn't on a run yet: he goes as he sees it hit.
    engine = _engine(world)
    engine.pos[3], engine.pos[9] = (30.0, 34.0), (64.0, 34.0)
    for k in (13, 14, 15):
        engine.pos[k] = (65.0, 20.0 + 9.0 * (k - 13))
    keeper = engine.keeper(1)
    assert keeper is not None
    engine.pos[keeper] = (98.0, 34.0)
    engine.ball, engine.owner = np.array([30.0, 34.0]), 3
    _set(engine, 3, long_passing=75)  # a poor passer doesn't think of it
    pts = engine.att_points(0, engine.pos)
    opps = engine.team_indices(1)
    options = actions._pass_options(
        engine, 3, 0, [9], pts, engine.vel, engine.ball.copy(), opps, pts[opps], 0.0,
        offside_line(pts[opps], 30.0), None, 0.03, False)
    over = [o for o in options if isinstance(o[2], actions.PassOption)
            and o[2].seconds is not None]
    assert over and all(o[2].lofted and o[2].target[0] > 66.0 for o in over
                        if isinstance(o[2], actions.PassOption))


# --- runs ----------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def runs(world: World) -> dict[str, list[float]]:
    """Every run in behind in a quarter of an hour of four matches: how far short of the offside
    line he was as he set off, and as he wanted the ball played."""
    found: dict[str, list[float]] = {"start": [], "wants": []}
    for seed in (1, 2, 3, 4):  # over 48 matches 74% are onside, but in one of twelve under 65%
        _follow_runs(_engine(world, seed=seed, empty=False), found)
    return found


def _follow_runs(engine: MatchEngine, found: dict[str, list[float]]) -> None:
    waits = engine.defs.attack.behind.waits
    seen: dict[int, int] = {}
    waiting: dict[int, tuple[int, float]] = {}
    for _ in range(9000):
        engine.step()
        for i in range(len(engine.players)):
            if engine.intent[i] is not Intent.IN_BEHIND or not engine.active[i]:
                waiting.pop(i, None)
                continue
            team = int(engine.team_of[i])
            opps = engine.att_points(team, engine.pos[engine.team_indices(1 - team)])
            ball = engine.to_att(team, float(engine.ball[0]), float(engine.ball[1]))[0]
            short = offside_line(opps, ball) - engine.to_att(
                team, float(engine.pos[i, 0]), float(engine.pos[i, 1]))[0]
            if seen.get(i) != int(engine.run_no[i]):
                seen[i] = int(engine.run_no[i])
                found["start"].append(short)
                waiting[i] = (seen[i], float(engine.wants_it[i]) - waits)
            elif i in waiting and engine.t >= waiting[i][1]:
                found["wants"].append(short)
                waiting.pop(i)


def test_a_runner_sets_off_onside_and_wants_it_about_level_with_the_line(
        runs: dict[str, list[float]]) -> None:
    assert len(runs["start"]) > 10
    assert min(runs["start"]) > -0.7  # he may be a stride off when he turns to go
    onside = [short > -0.5 for short in runs["wants"]]
    assert sum(onside) / len(onside) > 0.65  # his timing isn't always right
    assert -0.5 < float(np.median(runs["wants"])) < 3.0


def test_an_opponent_reads_a_pass_sooner_with_better_anticipation(world: World) -> None:
    engine = _engine(world)
    slow, quick = world.defs.defending.reading.passes
    assert slow > quick
    assert float(np.max(engine.reads_pass)) <= slow and float(np.min(engine.reads_pass)) >= quick
