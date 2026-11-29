"""The club reputation scale (defs/world_build.py ``club_reputation_value``): linear from the
soft floor up, bending smoothly towards 1 below it, so the weakest leagues keep their order."""

from footsim.defs.world_build import club_reputation_value
from footsim.world.context import get_world


def test_the_scale_bends_towards_one_below_the_floor_and_is_unchanged_above() -> None:
    rules = get_world().defs.world_build.reputation

    def linear(mean: float) -> float:
        return rules.club_base + rules.club_per_point * (mean - rules.club_reference_overall)

    for mean in (55.0, 60.0, 70.0, 80.0):  # above the floor: the linear scale
        assert club_reputation_value(mean, rules) == min(99.0, linear(mean))
    assert club_reputation_value(95.0, rules) == 99.0
    means = [40.0 + 0.5 * i for i in range(40)]  # 40 to 59.5
    values = [club_reputation_value(m, rules) for m in means]
    assert all(v >= 1.0 for v in values) and values == sorted(values)  # in order, never below 1
    assert all(b > a for a, b in zip(values, values[1:], strict=False))  # strictly: no flat floor
    # It meets the line where the bend starts, at the same slope.
    knee = rules.club_reference_overall + (rules.club_soft_floor_from - rules.club_base) / (
        rules.club_per_point)
    for step in (1e-3, -1e-3):
        assert abs(club_reputation_value(knee + step, rules) - linear(knee + step)) < 1e-4
    # A Welsh or Georgian side (best 18 about 50-52) rates 2-4; San Marino's (about 44-46) 1.
    assert 2 <= round(club_reputation_value(50.0, rules)) <= round(
        club_reputation_value(52.0, rules)) <= 4
    assert round(club_reputation_value(45.0, rules)) == 1
