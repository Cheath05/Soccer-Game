"""The pace a watched match goes by at: near real time where there's something to see, quickly
between, and still about five minutes a half."""

import itertools

import pytest

from footsim.defs.match import PresentationDef
from footsim.match.live.pace import STEP, TICKS, Pace, PacePlanner
from footsim.world.context import get_world

# The viewer adds up the same lines by itself (frontend/src/match-viewer/pace.test.ts has the
# same numbers): (from, real seconds at 1x, where that gets to).
LINES = [(0.0, 2.5), (10.0, 2.5), (18.0, 18.0), (60.0, 18.0), (64.0, 28.0), (80.0, 28.0),
         (94.0, 1.5), (100.0, 1.5)]
STEPS = [(0.0, 1.0, 2.5), (0.0, 4.5, 12.109225), (12.0, 0.5, 17.378523), (30.0, 2.0, 68.384807),
         (70.0, 1.0, 90.411438), (80.0, 2.0, 94.680697), (99.0, 2.0, 102.0)]


@pytest.fixture(scope="module")
def rules() -> PresentationDef:
    return get_world().defs.presentation


def test_the_picture_moves_on_by_the_lines() -> None:
    pace = Pace(LINES)
    for start, seconds, end in STEPS:
        assert pace.after(start, seconds) == pytest.approx(end, abs=1e-5)
        assert pace.seconds(start, end) == pytest.approx(seconds, abs=1e-5)
    # However it's cut up, it gets to the same place.
    t = 0.0
    for _ in range(700):
        t = pace.after(t, 0.02)
    assert t == pytest.approx(pace.after(0.0, 14.0), abs=1e-6)


def test_a_part_of_the_lines_goes_by_the_same() -> None:
    pace = Pace(LINES)
    part = Pace([(t, r) for t, r in pace.between(12.0, 90.0)])
    assert part.seconds(12.0, 90.0) == pytest.approx(pace.seconds(12.0, 90.0), abs=1e-3)
    slower = pace.capped(12.0, 90.0, 3.0)
    assert max(slower.rates) == 3.0 and slower.at(12.0) == 3.0
    for t in (89.0, 89.5, 90.0):
        assert slower.at(t) == pytest.approx(min(3.0, pace.at(t)))


def _half(rules: PresentationDef, attacks: list[float], shots: list[float],
          regulation: float = 2700.0) -> PacePlanner:
    """A made-up half: settled play, with 10 s in front of goal from each of ``attacks``, a shot
    at each of ``shots``, and the ball dead for the last 20 s of every minute."""
    plan = PacePlanner(rules.pace, rules.real_seconds_per_half)
    plan.start(0.0, regulation)
    coming = sorted(shots)
    ticks = round((regulation + 200) * 10)
    for n in range(1, ticks + 1):
        t = n / 10
        while coming and coming[0] < t:
            plan.happened("shot", coming.pop(0), {})
        if plan.due():
            attack = any(a <= t < a + 10 for a in attacks)
            plan.look(94.0 if attack else 45.0, 5.0, 4 if attack else 9,
                      dead=not attack and t % 60 > 40)
    plan.finish(ticks / 10)
    return plan


def test_it_has_slowed_down_before_an_attack_and_a_shot(rules: PresentationDef) -> None:
    plan = _half(rules, attacks=[601.0, 1500.0], shots=[607.0, 2010.0])
    settled = plan.pace.at(560.0)
    assert settled >= rules.pace.quick_range[0]
    assert plan.pace.at(601.0) <= rules.pace.action_range[1]
    assert plan.pace.at(607.0) == pytest.approx(rules.pace.close)
    assert plan.pace.at(2010.0) == pytest.approx(rules.pace.close)  # out of nowhere
    # It eases: the change takes about as long as it's meant to, in real seconds.
    begins = next(t for t in itertools.count(560.0, 0.1) if plan.pace.at(t) < settled - 0.1)
    arrives = next(t for t in itertools.count(begins, 0.1)
                   if plan.pace.at(t) <= rules.pace.action_range[1])
    assert plan.pace.seconds(begins, arrives) == pytest.approx(rules.pace.ease_in, rel=0.35)
    assert plan.pace.at(630.0) > rules.pace.quick_range[0] * 0.8  # and goes on afterwards


def test_a_shot_out_of_nowhere_is_seen_coming(rules: PresentationDef) -> None:
    """However fast the match was going by, there's time to see where the shot came from: the
    pass before it, but not the wait for a throw-in."""
    slow = rules.pace.action_range[1] + 0.1
    for dead_until in (0.0, 500.0):
        plan = PacePlanner(rules.pace, rules.real_seconds_per_half)
        plan.start(0.0, 2700.0)
        for n in range(1, 6001):
            t = n / 10
            if dead_until and t == dead_until + 0.1:
                plan.happened("restart_taken", dead_until, {"kind": "throw_in"})
            if t == 503.1:
                plan.happened("shot", 503.0, {})
            if plan.due():
                plan.look(45.0, 5.0, 9, dead=dead_until - 30 < t <= dead_until)
        pace = plan.pace
        assert max(pace.rates) >= rules.pace.quick_range[0]
        assert pace.at(503.0) == pytest.approx(rules.pace.close)
        if dead_until:
            assert pace.at(500.5) <= slow < pace.at(498.0)
        else:
            assert pace.at(498.5) <= slow
            assert pace.seconds(498.0, 503.0) > 2.0


def test_after_a_goal_it_gets_on_to_the_kick_off(rules: PresentationDef) -> None:
    """The picture stands still on a goal for a while, so nobody waits for it again."""
    paces = {}
    for scored in (False, True):
        plan = PacePlanner(rules.pace, rules.real_seconds_per_half)
        plan.start(0.0, 2700.0)
        for n in range(1, 6001):
            t = n / 10
            if t == 500.0:
                plan.happened("shot", t - 0.1, {})
            if t == 500.5 and scored:
                plan.happened("goal", t - 0.1, {})
                plan.happened("restart", t - 0.1, {"kind": "kickoff", "variant": "kickoff"})
            if plan.due():
                plan.look(90.0 if 490 < t < 501 else 45.0, 5.0, 5, dead=t > 500.5)
        paces[scored] = plan.pace
    assert paces[True].at(500.4) == pytest.approx(rules.pace.close)
    assert paces[False].at(502.0) == pytest.approx(rules.pace.close)
    assert paces[True].seconds(500.4, 520.0) < paces[False].seconds(500.4, 520.0) - 0.5
    assert paces[True].seconds(500.4, 510.0) < 2.5


@pytest.mark.parametrize(("attacks", "shots"), [(2, 1), (15, 8), (45, 15), (70, 32)])
def test_a_half_takes_five_minutes_quiet_or_busy(rules: PresentationDef, attacks: int,
                                                 shots: int) -> None:
    at = [100 + 2600 * k / attacks for k in range(attacks)]
    plan = _half(rules, at, [130 + 2500 * k / shots for k in range(shots)])
    real = plan.pace.seconds(0.0, 2900.0)
    assert real == pytest.approx(rules.real_seconds_per_half, rel=0.15)


def test_extra_time_gets_its_share(rules: PresentationDef) -> None:
    plan = _half(rules, [200.0, 700.0], [205.0], regulation=900.0)
    assert plan.pace.seconds(0.0, 1100.0) == pytest.approx(rules.real_seconds_per_half / 3,
                                                           rel=0.25)


def test_the_plan_only_ever_grows(rules: PresentationDef) -> None:
    """What's been settled never changes: the picture may be there already."""
    plan = PacePlanner(rules.pace, rules.real_seconds_per_half)
    plan.start(0.0, 2700.0)
    seen: dict[float, float] = {}
    for n in range(1, 6001):
        if n % 700 == 0:
            plan.happened("shot", n / 10 - 0.1, {})
        if plan.due():
            plan.look(90.0 if n % 900 > 800 else 40.0, 3.0, None, dead=n % 500 < 100)
        if n % TICKS == 0:
            for t, rate in seen.items():
                assert plan.pace.at(t) == pytest.approx(rate, abs=1e-6)
            seen[plan.final] = plan.pace.at(plan.final)
            assert plan.final >= n / 10 - rules.pace.ahead - STEP - 1e-6
