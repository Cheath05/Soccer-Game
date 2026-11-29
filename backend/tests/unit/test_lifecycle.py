"""Careers ending (W1): who retires at a season's end."""

import pytest

from footsim.world.context import World, get_world
from footsim.world.lifecycle import retirement_chance


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def test_players_retire_from_their_thirties_keepers_later(world: World) -> None:
    def chance(age: float, keeper: bool = False, overall: float = 70.0, ageless: bool = False,
               free: bool = False) -> float:
        return retirement_chance(world, age, keeper, overall, ageless, free)

    assert chance(29) == 0.0
    assert 0 < chance(33) < chance(35) < chance(37) < chance(40) <= 1.0
    assert chance(35, keeper=True) < chance(35)  # keepers play on
    assert chance(36, ageless=True) < chance(36)  # so do the rare ageless
    assert chance(36, overall=82) < chance(36) < chance(36, overall=50)
    assert chance(24, free=True) == world.defs.lifecycle.retirement.free_agent_leave


def test_unsigned_free_agents_give_up_month_by_month_the_old_sooner(world: World) -> None:
    from footsim.world.lifecycle import monthly_leave_chance

    def chance(age: float, keeper: bool = False, overall: float = 65.0) -> float:
        return monthly_leave_chance(world, age, keeper, overall)

    assert 0 < chance(21) < chance(29) < chance(33) < chance(35) < chance(37) <= 1.0
    assert chance(33, keeper=True) < chance(33)  # keepers play on
    assert chance(33, overall=80) < chance(33)  # one still good keeps looking
    # Over a season a young one mostly keeps looking; a 34-year-old mostly gives up.
    assert (1 - chance(22)) ** 12 > 0.7 and (1 - chance(34)) ** 12 < 0.2
