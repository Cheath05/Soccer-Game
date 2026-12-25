"""Ratings count: every one of them is read somewhere, and more of it does a player good."""

import re
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

import footsim.match.engine as engine_package
from footsim.core.rng import derive_rng
from footsim.defs.skills import SKILLS, SkillsDef
from footsim.domain.attributes import ATTR_INDEX, ATTRIBUTES
from footsim.match.engine import actions
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.pitch import LENGTH, MID_Y
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

SHOOTER = 9  # a home forward
# How well a player gets over a match, not how he plays it (world/results.py).
BETWEEN_MATCHES = {"natural_fitness"}


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


@pytest.fixture
def engine(world: World) -> MatchEngine:
    home, away = (synthetic_sheet(world.defs, world.picker, club, 75) for club in (1, 2))
    return MatchEngine(world.defs, home, away, derive_rng(3, "skills"), record=False)


def test_every_rating_counts_in_a_match(world: World) -> None:
    source = "".join(p.read_text() for p in Path(engine_package.__path__[0]).glob("*.py"))
    read = {name for pair in re.findall(r'\.(?:a|judges)\([^()]*(?:\([^()]*\))?[^()]*"(\w+)"\)|'
                                        r'ATTR_INDEX\["(\w+)"\]', source) for name in pair}
    blended = {name for skill in SKILLS for name in getattr(world.defs.skills, skill)}
    assert set(ATTRIBUTES) - read - blended == BETWEEN_MATCHES


def test_a_skill_is_its_ratings_in_their_shares(engine: MatchEngine, world: World) -> None:
    engine.attr[SHOOTER, ATTR_INDEX["crossing"]] = 80.0
    engine.attr[SHOOTER, ATTR_INDEX["curve"]] = 40.0
    share = world.defs.skills.cross["curve"]
    assert engine.skill(SHOOTER, "cross") == pytest.approx(80 - 40 * share)


@pytest.mark.parametrize("blend", [{"finishing": 0.9}, {"finishing": 1.5, "curve": -0.5},
                                   {"finnishing": 1.0}])
def test_a_skill_must_add_up_and_name_real_ratings(world: World, blend: dict[str, float]) -> None:
    raw = {**world.defs.skills.model_dump(), "shot": blend}
    with pytest.raises(ValidationError):
        SkillsDef.model_validate(raw)


def _goals(engine: MatchEngine, metres: float, *, first: bool = False, shots: int = 4000) -> float:
    """The share of clear shots from ``metres`` out, straight in front, that go in."""
    keeper = engine.keeper(1)
    assert keeper is not None
    engine.pos[:] = (-50.0, -50.0)
    engine.pos[keeper] = engine.to_pitch(0, LENGTH - 1.0, MID_Y)
    scored = 0
    for _ in range(shots):
        engine.ball = np.array(engine.to_pitch(0, LENGTH - metres, MID_Y))
        engine.pos[SHOOTER] = engine.ball
        actions.start_shot(engine, SHOOTER, first=first)
        assert engine.shot_info is not None
        scored += engine.shot_info.outcome == "goal"
    return scored / shots


@pytest.mark.parametrize(("rating", "metres", "first"), [
    ("finishing", 12.0, False), ("volleys", 12.0, True), ("long_shots", 21.0, False)])
def test_a_better_shot_scores_more(engine: MatchEngine, rating: str, metres: float,
                                   first: bool) -> None:
    scored = []
    for value in (45.0, 95.0):
        engine.attr[SHOOTER, ATTR_INDEX[rating]] = value
        scored.append(_goals(engine, metres, first=first))
    assert scored[1] > 1.15 * scored[0]


@pytest.mark.parametrize(("rating", "metres"), [
    ("gk_reflexes", 9.0), ("gk_diving", 24.0), ("gk_one_on_ones", 12.0)])
def test_a_better_keeper_lets_in_fewer(engine: MatchEngine, rating: str, metres: float) -> None:
    keeper = engine.keeper(1)
    assert keeper is not None
    skill = []
    for value in (45.0, 95.0):
        engine.attr[keeper, ATTR_INDEX[rating]] = value
        skill.append(actions.save_skill(engine, keeper, metres, rating == "gk_one_on_ones"))
    assert skill[1] > skill[0] + 15


def test_a_poor_decision_maker_leaves_more_to_chance(engine: MatchEngine) -> None:
    def chance(decisions: float) -> float:
        engine.attr[SHOOTER, ATTR_INDEX["decisions"]] = decisions
        return actions._guesswork(engine, SHOOTER, 0, 0.0)

    engine.neutral = True
    engine.stamina[SHOOTER] = 1.0
    assert chance(77.0) == pytest.approx(1.0, abs=0.02)  # an average one: real players' choices
    assert chance(90.0) < 0.9 < 1.15 < chance(58.0)
