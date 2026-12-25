"""Who fouls: a man's temper against his level's, and how well he times a tackle (duels.py). And
which saves a keeper can hold (actions.shot_tick)."""

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.defs.positions import PositionGroup
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import actions, duels
from footsim.match.engine.engine import MatchEngine
from footsim.match.synthetic import synthetic_sheet, usual_rating
from footsim.world.context import World, get_world


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _engine(world: World, quality: float) -> MatchEngine:
    home, away = (synthetic_sheet(world.defs, world.picker, seed, quality) for seed in (1, 2))
    return MatchEngine(world.defs, home, away, derive_rng(3, "fouls"), record=False)


def _pair(engine: MatchEngine) -> tuple[int, int]:
    """A centre-back of the second side and an opponent in front of him, in midfield."""
    k = next(int(j) for j in engine.team_indices(1) if engine.group[j] is PositionGroup.CB)
    i = int(engine.outfield_indices(0)[-1])
    engine.pos[i] = np.array(engine.to_pitch(1, 45.0, 34.0))
    engine.pos[k] = np.array(engine.to_pitch(1, 44.0, 34.0))
    return k, i


def _rate(engine: MatchEngine, k: int, **values: float) -> None:
    for name, value in values.items():
        engine.attr[k, ATTR_INDEX[name]] = value


def test_a_lower_league_is_no_calmer(world: World) -> None:
    """Aggression ratings fall with ability, so a man counts against what's usual for his side."""
    tempers = []
    for quality in (62.0, 80.0):
        engine = _engine(world, quality)
        k, _ = _pair(engine)
        side = engine.sheets[1].overall
        _rate(engine, k, aggression=usual_rating(PositionGroup.CB, "aggression", side))
        tempers.append(duels.temper(engine, k))
    assert tempers[0] == pytest.approx(tempers[1], abs=0.1)


def test_a_fiercer_man_fouls_more(world: World) -> None:
    engine = _engine(world, 70.0)
    k, i = _pair(engine)
    chances = []
    for aggression in (45.0, 60.0, 75.0):
        _rate(engine, k, aggression=aggression)
        chances.append(duels._foul_chance(engine, k, i, False, False))
    assert chances[0] < chances[1] < chances[2]


def test_a_poor_tackler_fouls_more(world: World) -> None:
    engine = _engine(world, 70.0)
    k, i = _pair(engine)
    chances = []
    for tackling in (45.0, 65.0, 85.0):
        _rate(engine, k, standing_tackle=tackling, def_positioning=tackling, strength=tackling)
        chances.append(duels._foul_chance(engine, k, i, False, False))
    assert chances[0] > 1.2 * chances[1] > 1.2 * chances[2]


def test_the_worst_tackler_fouls_only_so_much_more(world: World) -> None:
    engine = _engine(world, 70.0)
    k, i = _pair(engine)
    chances = []
    for tackling in (72.0, 30.0, 5.0):
        _rate(engine, k, standing_tackle=tackling, def_positioning=tackling, strength=tackling)
        chances.append(duels._foul_chance(engine, k, i, False, False))
    most = engine.defs.duels.foul_timing.most
    assert chances[1] == pytest.approx(chances[2]) == pytest.approx(most * chances[0])


def test_where_a_man_plays_does_not_change_his_temper(world: World) -> None:
    engine = _engine(world, 50.0)
    k, _ = _pair(engine)
    before = duels.temper(engine, k)
    engine.group[k] = PositionGroup.ST
    engine.players[k].group, engine.players[k].position = PositionGroup.ST, "ST"
    assert duels.temper(engine, k) == before


def test_a_marker_never_makes_a_first_touch_worthless(world: World) -> None:
    engine = _engine(world, 70.0)
    k, _ = _pair(engine)
    factors = []
    for marking in (50.0, 60.0, 80.0, 99.0):
        _rate(engine, k, marking=marking)
        factors.append(float(actions._marker_factor(engine, k)))
    assert factors[0] < factors[1] == 1.0 < factors[2] == factors[3]
    assert factors[3] * engine.defs.passing.box.marked < 1.0


def test_a_keeper_cannot_hold_a_shot_out_of_reach(world: World) -> None:
    """He gets fingers to one that passes him too far off, and neither he nor the ball jumps."""
    engine = _engine(world, 70.0)
    keeper = engine.keeper(1)
    shooter = int(engine.outfield_indices(0)[-1])
    assert keeper is not None
    for gap, held in ((2.0, True), (4.5, False)):
        engine.pos[keeper] = np.array(engine.to_pitch(0, 100.0, 34.0))
        engine.ball = np.array(engine.to_pitch(0, 100.0, 34.0 + gap))
        engine.ball_v = np.array([0.1 * engine.attack_dir[0], 0.0])  # he had all the time he needs
        engine.shot_info = actions.ShotInfo(shooter, "saved", 0.1, keeper, 5.0)
        engine.shot_info.travelled = 5.0
        before = engine.pos[keeper].copy()
        engine.log.clear()
        actions.shot_tick(engine)
        how = next(ev.data["how"] for ev in engine.log if ev.kind == "save")
        assert (how == "catch") is held
        if not held:
            assert np.allclose(engine.pos[keeper], before)
