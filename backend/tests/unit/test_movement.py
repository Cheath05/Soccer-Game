"""How players run: pace, turning, stopping and wind come from their ratings, and nobody can
change direction on the spot (match/engine/movement.py)."""

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import movement
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.movement import DT
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

RUNNER = 5


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


@pytest.fixture
def engine(world: World) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 70)
    away = synthetic_sheet(world.defs, world.picker, 2, 70)
    engine = MatchEngine(world.defs, home, away, derive_rng(1, "movement"), record=False)
    engine.owner = -1
    return engine


def _rate(engine: MatchEngine, **ratings: float) -> None:
    for name, value in ratings.items():
        engine.attr[RUNNER, ATTR_INDEX[name]] = value
    movement.load(engine, RUNNER)
    engine.stamina[RUNNER] = 1.0
    movement.freshen(engine)


def _place(engine: MatchEngine, x: float, vx: float = 0.0) -> None:
    engine.pos[RUNNER] = (x, 34.0)
    engine.vel[RUNNER] = (vx, 0.0)


def _sprint(engine: MatchEngine, seconds: float, x: float = 1000.0) -> float:
    """Flat out towards ``x`` for ``seconds``: how far along he gets."""
    start = float(engine.pos[RUNNER, 0])
    for _ in range(round(seconds / DT)):
        engine.target[RUNNER] = (x, 34.0)
        engine.urgent[RUNNER] = True
        movement.move(engine)
    return float(engine.pos[RUNNER, 0]) - start


def _seconds_to_come_back(engine: MatchEngine) -> float:
    """At full pace he turns round: how long until he's back where he turned."""
    _place(engine, 50.0, float(engine.top[RUNNER]))
    for tick in range(1, 100):
        _sprint(engine, DT, x=-1000.0)
        if tick > 3 and engine.pos[RUNNER, 0] <= 50.0:
            return tick * DT
    raise AssertionError("he never came back")


def test_quicker_players_get_there_first(engine: MatchEngine) -> None:
    covered = []
    for rating in (40, 60, 80, 95):
        _rate(engine, sprint_speed=rating, acceleration=rating)
        _place(engine, 0.0)
        covered.append(_sprint(engine, 4.0))
    assert covered == sorted(covered)
    assert covered[-1] - covered[0] > 4.0  # over 30 m, a yard or two for every ten points


def test_nobody_turns_on_the_spot(engine: MatchEngine) -> None:
    _rate(engine, agility=99, balance=99)
    _place(engine, 50.0, float(engine.top[RUNNER]))
    _sprint(engine, 0.3, x=-1000.0)
    assert engine.pos[RUNNER, 0] > 51.5  # still going the way he was


def test_an_agile_player_turns_sooner(engine: MatchEngine) -> None:
    _rate(engine, agility=35, balance=35)
    clumsy = _seconds_to_come_back(engine)
    _rate(engine, agility=92, balance=92)
    assert _seconds_to_come_back(engine) < clumsy - 0.2


def test_sprints_use_up_his_wind_and_jogging_gives_it_back(engine: MatchEngine) -> None:
    def tire(stamina: float) -> tuple[float, float]:
        _rate(engine, stamina=stamina)
        for _ in range(3):  # three long sprints in a row
            _place(engine, 0.0, float(engine.pace[RUNNER]))
            for _ in range(20):
                _sprint(engine, 3 * DT)
                movement.upkeep(engine)
        spent = float(engine.wind[RUNNER])
        top = float(engine.top[RUNNER])
        for _ in range(100):  # half a minute's walk
            engine.target[RUNNER] = engine.pos[RUNNER] + (3.0, 0.0)
            engine.urgent[RUNNER] = False
            for _ in range(3):
                movement.move(engine)
            movement.upkeep(engine)
        assert float(engine.wind[RUNNER]) > spent + 0.3
        assert float(engine.top[RUNNER]) > top
        return spent, top

    fit, unfit = tire(95)[0], tire(40)[0]
    assert unfit < fit < 0.5


def test_a_good_dribbler_keeps_more_of_his_pace_with_the_ball(engine: MatchEngine) -> None:
    engine.pos[:] = (5.0, 5.0)  # nobody near him
    covered = []
    for dribbling in (35, 90):
        _rate(engine, dribbling=dribbling)
        engine.owner = RUNNER
        _place(engine, 40.0)
        covered.append(_sprint(engine, 3.0))
    engine.owner = -1
    _place(engine, 40.0)
    without = _sprint(engine, 3.0)
    assert covered[0] < covered[1] < without


def test_players_in_no_hurry_walk_to_near_spots_and_settle_there(engine: MatchEngine) -> None:
    _place(engine, 40.0)
    engine.urgent[RUNNER] = False
    fastest = 0.0
    for _ in range(60):
        engine.target[RUNNER] = (42.0, 34.0)
        movement.move(engine)
        fastest = max(fastest, float(engine.pace[RUNNER]))
    assert fastest < 2.5
    assert abs(float(engine.pos[RUNNER, 0]) - 42.0) < 0.15
    settled = engine.pos[RUNNER].copy()
    for _ in range(20):
        movement.move(engine)
    assert float(np.linalg.norm(engine.pos[RUNNER] - settled)) < 0.15  # no shuffling about


def test_the_distance_he_can_cover_is_what_he_covers(engine: MatchEngine) -> None:
    """run_distance (what passers and defenders reckon with) against the running itself."""
    for pace in (0.0, 5.0):
        for seconds in (1.0, 2.0, 4.0):
            _rate(engine, sprint_speed=80, acceleration=75)
            _place(engine, 20.0, pace)
            reckoned = float(movement.run_distance(engine, RUNNER, seconds, pace))
            assert reckoned == pytest.approx(_sprint(engine, seconds), rel=0.08)
