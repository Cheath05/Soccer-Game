"""Balls in the air: who wins one, what he does with it, and when a keeper can come for it."""

from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from footsim.core.rng import derive_rng
from footsim.defs.match import HeadedPassDef
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import aerial
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.state import PassInfo
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

PASSER, FORWARD, DEFENDER = 5, 9, 14


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _engine(world: World, seed: int = 1) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 70)
    away = synthetic_sheet(world.defs, world.picker, 2, 70)
    engine = MatchEngine(world.defs, home, away, derive_rng(seed, "aerial"), record=False)
    engine.pos[:] = (-50.0, -50.0)  # everyone far away unless placed
    engine.restart = None  # play has started
    for i in (FORWARD, DEFENDER):  # as good as each other in the air
        for name in ("heading_accuracy", "jumping", "strength", "bravery"):
            engine.attr[i, ATTR_INDEX[name]] = 70.0
    return engine


def _drops(engine: MatchEngine, x: float, y: float, kind: str) -> PassInfo:
    """A ball played by the home side comes down at (x, y), 2.4 m up."""
    info = PassInfo(PASSER, FORWARD, (x, y), True, kind, tried={PASSER}, at=engine.t - 2.0)
    engine.pass_info, engine.state, engine.owner = info, "pass", -1
    engine.prev_ball = engine.ball = np.array([x, y])
    engine.ball_v, engine.ball_z, engine.ball_vz = np.array([14.0, 0.0]), 2.4, -5.0
    engine.last_touch = PASSER
    return info


def _last(engine: MatchEngine, kind: str) -> dict[str, Any]:
    return next(e.data for e in reversed(engine.log) if e.kind == kind)


def test_the_defender_wins_most_of_them_man_for_man(world: World) -> None:
    # He's facing the ball: attackers win about a third of the ones they go up for with one.
    engine = _engine(world)
    engine.players[FORWARD].player.height_cm = engine.players[DEFENDER].player.height_cm
    won = fought = 0
    for _ in range(400):
        engine.pos[FORWARD], engine.pos[DEFENDER] = (60.0, 34.5), (60.0, 33.5)
        before = len(engine.log)
        assert aerial.high_ball(engine, _drops(engine, 60.0, 34.0, "pass"))
        for event in engine.log[before:]:
            if event.kind == "aerial":
                fought += 1
                won += event.data["won"] == "attack"
        engine.restart = None
        for i in (FORWARD, DEFENDER):  # nobody's sent off for the odd foul in 400 of them
            engine.yellows[i] = 0
    assert fought > 300  # (now and then it's a foul)
    assert 0.27 < won / fought < 0.45


def test_a_better_header_of_the_ball_wins_more(world: World) -> None:
    engine = _engine(world)
    level = aerial.strength(engine, FORWARD)
    engine.attr[FORWARD, ATTR_INDEX["heading_accuracy"]] = 90.0
    assert aerial.strength(engine, FORWARD) > level + 5
    engine.players[FORWARD].player.height_cm += 10
    assert aerial.strength(engine, FORWARD) > level + 10


def test_a_headed_pass_goes_to_a_team_mate_with_room(world: World) -> None:
    engine = _engine(world)
    engine.pos[FORWARD] = (60.0, 34.0)
    engine.pos[8], engine.pos[7] = (70.0, 34.0), (60.0, 46.0)
    engine.pos[DEFENDER] = (60.0, 45.5)  # one of the two is marked
    engine.pos[engine.team_indices(1)[:3]] = [(103.0, 34.0), (85.0, 20.0), (85.0, 48.0)]  # onside
    _drops(engine, 60.0, 34.0, "pass")
    assert aerial._finds_somebody(engine, FORWARD, False)
    header = _last(engine, "pass")
    assert header["headed"] and header["receiver"] == 8 and not header["lofted"]
    assert engine.state == "pass" and engine.ball_z == world.defs.duels.aerial.passes.height
    # It drops to him: it's at about his knee by the time it gets there.
    assert engine.pass_info is not None
    away = float(np.linalg.norm(np.array(engine.pass_info.target) - engine.ball))
    seconds = away / float(np.linalg.norm(engine.ball_v))
    height = engine.ball_z + engine.ball_vz * seconds - 9.81 * seconds**2 / 2
    assert height == pytest.approx(world.defs.duels.aerial.passes.lands)


def test_nobody_to_find_and_he_heads_it_away_or_down(world: World) -> None:
    engine = _engine(world)
    engine.pos[DEFENDER] = (95.0, 34.0)  # alone in his own box
    _drops(engine, 95.0, 34.0, "pass")
    aerial._heads_it_away(engine, DEFENDER, False)
    assert _last(engine, "clearance")["headed"]
    assert engine.owner == -1 and engine.last_touch == DEFENDER
    assert float(engine.ball_v[0]) < 0  # away from his goal


def test_a_forward_near_goal_heads_for_it(world: World) -> None:
    engine = _engine(world)
    shots = 0
    for _ in range(40):
        engine.pos[FORWARD] = (99.0, 34.0)
        before = len(engine.log)
        aerial._goes_up(engine, _drops(engine, 99.0, 34.0, "cross"), FORWARD, -1)
        shots += any(e.kind == "shot" and e.data["header"] for e in engine.log[before:])
        engine.restart = engine.shot_info = None
    assert shots == 40


def test_a_keeper_claims_fewer_crosses_in_a_crowd(world: World) -> None:
    engine = _engine(world)
    keeper = engine.keeper(1)
    assert keeper is not None
    alone = aerial.claim_chance(engine, keeper, 0)
    assert alone > aerial.claim_chance(engine, keeper, 2) > aerial.claim_chance(engine, keeper, 5)
    engine.attr[keeper, ATTR_INDEX["gk_command_of_area"]] = 95.0
    commanding = aerial.claim_chance(engine, keeper, 2)
    engine.attr[keeper, ATTR_INDEX["gk_command_of_area"]] = 30.0
    assert aerial.claim_chance(engine, keeper, 2) < commanding


def test_headed_pass_zones_go_up_the_pitch(world: World) -> None:
    rules = world.defs.duels.aerial.passes.model_dump()
    HeadedPassDef.model_validate(rules)
    with pytest.raises(ValidationError):
        HeadedPassDef.model_validate(rules | {"zones": [45.0, 10.0]})
    with pytest.raises(ValidationError):
        HeadedPassDef.model_validate(rules | {"clears": [0.8]})


def test_nobody_is_headed_a_ball_he_can_see_is_offside(world: World) -> None:
    engine = _engine(world)
    keeper = engine.keeper(1)
    assert keeper is not None
    engine.attr[FORWARD, ATTR_INDEX["decisions"]] = 99.0  # he sees them all
    mate, beyond = 6, 8
    engine.pos[keeper], engine.pos[DEFENDER] = (102.0, 34.0), (80.0, 20.0)
    engine.pos[FORWARD], engine.pos[mate], engine.pos[beyond] = (72.0, 34.0), (66.0, 26.0), (
        84.0, 34.0)
    to = set()
    for _ in range(40):
        _drops(engine, 72.0, 34.0, "pass")
        engine.last_touch = FORWARD
        assert aerial._finds_somebody(engine, FORWARD, False)
        assert engine.pass_info is not None
        to.add(engine.pass_info.receiver)
    assert to == {mate}


def test_a_headed_ball_to_a_man_offside_is_given(world: World) -> None:
    # A poor reader of the game doesn't see that he's just off, and the flag goes up.
    engine = _engine(world)
    keeper = engine.keeper(1)
    assert keeper is not None
    engine.attr[FORWARD, ATTR_INDEX["decisions"]] = 0.0
    engine.pos[keeper], engine.pos[DEFENDER] = (102.0, 34.0), (80.0, 20.0)
    engine.pos[FORWARD], engine.pos[8] = (72.0, 34.0), (81.5, 34.0)
    _drops(engine, 72.0, 34.0, "pass")
    assert aerial._finds_somebody(engine, FORWARD, False)
    assert engine.stats[0].offsides == 1
    assert engine.restart is not None and engine.restart.team == 1
