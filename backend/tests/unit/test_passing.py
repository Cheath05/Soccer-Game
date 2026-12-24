"""Passes: who can play one on its way, how the man it's for reads it, what a poor touch leads
to, what the passer makes of each one, and what going wrong costs."""

from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.match.engine import actions, aerial, behaviours
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.pitch import loss_cost, norms, offside_line, threat
from footsim.match.engine.state import PassInfo
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


class _Rolls:
    """The engine's generator, except that every plain roll comes up ``value``."""

    def __init__(self, rng: np.random.Generator, value: float) -> None:
        self.rng, self.value = rng, value

    def random(self) -> float:
        return self.value

    def __getattr__(self, name: str) -> Any:
        return getattr(self.rng, name)


def _opponent_takes_it(world: World, scale: float) -> bool:
    """One opponent, not the one who has gone for it, right in a pass's way once he has read it,
    on a roll of 0.12."""
    engine = _empty_engine(world, 1)
    engine.defs = replace(engine.defs, passing=engine.defs.passing.model_copy(
        update={"intercept_scale": scale}))
    passer, receiver, opponent = 5, 8, 16
    engine.pos[passer], engine.pos[receiver] = (30.0, 34.0), (60.0, 34.0)
    engine.pos[opponent] = (41.0, 34.2)
    engine.prev_ball, engine.ball = np.array([40.0, 34.0]), np.array([41.0, 34.0])
    engine.ball_v, engine.ball_z = np.array([15.0, 0.0]), 0.0
    engine.owner, engine.state = -1, "pass"
    engine.pass_info = PassInfo(passer, receiver, (60.0, 34.0), False, "pass", tried={passer},
                                at=engine.t - 1.0)
    engine.shapes[1].presser = -1
    engine.rng = _Rolls(engine.rng, 0.12)  # type: ignore[assignment]
    actions.resolve_loose_or_pass(engine)
    return engine.last_touch == opponent


def test_intercept_scale_is_how_readily_an_opponent_takes_a_pass_going_by(world: World) -> None:
    assert _opponent_takes_it(world, 1.0)
    assert not _opponent_takes_it(world, 0.1)


def _empty_engine(world: World, seed: int) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 70)
    away = synthetic_sheet(world.defs, world.picker, 2, 70)
    engine = MatchEngine(world.defs, home, away, derive_rng(seed, "reception"), record=False)
    engine.pos[:] = (-50.0, -50.0)  # everyone far away unless placed
    engine.restart = None  # play has started
    return engine


def test_the_receiver_reads_a_pass_after_his_read_delay(world: World) -> None:
    # He sets off for where the pass was meant to go, and follows the ball's real path only
    # once he has read it, sooner with better anticipation.
    engine = _empty_engine(world, 3)
    passer, receiver = 5, 8
    engine.pos[passer], engine.pos[receiver] = (30.0, 34.0), (50.0, 34.0)
    engine.ball, engine.owner = np.array([30.5, 34.0]), passer
    actions.start_pass(engine, passer, receiver, engine.to_att(0, 50.0, 34.0), False, "pass")
    info = engine.pass_info
    assert info is not None and info.intended is not None
    assert np.allclose(info.intended, (50.0, 34.0))
    assert np.allclose(engine.target[receiver], (50.0, 34.0))
    best, worst = world.defs.passing.control.read_delay
    assert best <= info.read_at - engine.t <= worst
    engine.ball_v = np.array([10.0, 6.0])  # the pass has gone astray
    assert np.allclose(behaviours._meet_ball(engine, receiver), (50.0, 34.0))
    engine.t = info.read_at + 0.01
    assert not np.allclose(behaviours._meet_ball(engine, receiver), (50.0, 34.0))


def test_a_receiver_gets_across_to_a_pass_struck_off_line(world: World) -> None:
    # A pass struck 3 m off line: once he has read it he gets across to its path and takes it
    # there under control, rather than running through the line at full speed (30 Sep: safe short
    # passes failed twice as often as they should, receivers overrunning the ball).
    engine = _empty_engine(world, 7)
    passer, receiver = 5, 8
    engine.pos[passer], engine.pos[receiver] = (30.0, 34.0), (50.0, 34.0)
    engine.ball, engine.owner = np.array([30.5, 34.0]), passer
    actions.start_pass(engine, passer, receiver, engine.to_att(0, 50.0, 34.0), False, "pass")
    info = engine.pass_info
    assert info is not None
    off_line = np.array([50.0, 37.0]) - engine.ball
    engine.ball_v = off_line / np.linalg.norm(off_line) * float(np.linalg.norm(engine.ball_v))
    info.target = (50.0, 37.0)
    engine.rng = _Rolls(engine.rng, 0.0)  # type: ignore[assignment]  # every roll succeeds
    for _ in range(40):
        engine.step()
        if engine.owner == receiver:
            break
    assert engine.owner == receiver
    assert float(np.linalg.norm(engine.vel[receiver])) < 0.75 * float(engine.top[receiver])


def test_a_heavy_touch_gets_away_from_the_player(world: World) -> None:
    # After a heavy touch he can't touch the ball again until his lockout ends, however close
    # it is: it's a contest, not a free second go.
    engine = _empty_engine(world, 4)
    c = 8
    engine.pos[c] = (40.0, 34.0)
    actions._heavy_touch(engine, c, PassInfo(5, c, (40.0, 34.0), False, "pass", tried={5}))
    engine.owner, engine.state = -1, "loose"
    engine.prev_ball = engine.ball = np.array([40.5, 34.0])  # still at his feet
    engine.ball_v, engine.ball_z = np.array([0.5, 0.0]), 0.0
    engine.rng = _Rolls(engine.rng, 0.0)  # type: ignore[assignment]  # every roll succeeds
    actions.resolve_loose_or_pass(engine)
    assert engine.owner != c
    engine.t = float(engine.touch_ready[c]) + 0.01
    actions.resolve_loose_or_pass(engine)
    assert engine.owner == c


def test_a_cross_that_lands_clear_can_still_be_completed(world: World) -> None:
    # Nobody attacks the ball where it lands: it runs loose, and a teammate gathering it in time
    # completes the cross, as with a ground pass that stops short.
    engine = _empty_engine(world, 5)
    info = PassInfo(5, 8, (95.0, 34.0), True, "cross", tried={5})
    engine.pass_info, engine.state = info, "pass"
    engine.ball, engine.ball_z = np.array([95.0, 34.0]), 1.0
    assert aerial.cross(engine, info)
    assert engine.stopped_pass is not None and engine.stopped_pass[0] is info
    before = engine.stats[0].passes_completed
    actions._take(engine, 9, None)
    assert engine.stats[0].passes_completed == before + 1


def test_a_passer_gathering_his_own_ball_completes_nothing(world: World) -> None:
    # He keeps the ball for his side, but a pass to himself isn't a completed pass, and it
    # can't make him the provider of his own goal.
    engine = _empty_engine(world, 6)
    info = PassInfo(5, 8, (40.0, 34.0), False, "pass", tried={5})
    engine.stopped_pass, engine.last_completed_pass = (info, engine.t), None
    before = engine.stats[0].passes_completed
    actions._take(engine, 5, None)
    assert engine.owner == 5
    assert engine.stats[0].passes_completed == before and engine.last_completed_pass is None


def _estimate(engine: MatchEngine, passer: int, receiver: int, target: tuple[float, float],
              kind: str = "pass", lofted: bool = False, first: bool = False) -> float:
    pts = engine.att_points(0, engine.pos)
    opps = engine.team_indices(1)
    ball = pts[passer]
    aim = np.array([target])
    length = norms(aim - ball, axis=1)
    return float(actions.estimate(engine, passer, 0, [receiver], [kind], aim, length,
                                  np.array([lofted]), ball, opps, pts[opps], pts, 0.0,
                                  first=first)[0])


def test_the_passer_sees_who_is_in_the_way(world: World) -> None:
    # He weighs a pass up by the models that then decide it: somebody in the passing line makes
    # it less likely to come off, and so does somebody closing its man down.
    engine = _empty_engine(world, 7)
    passer, receiver, opponent = 5, 8, 16
    engine.pos[passer], engine.pos[receiver] = (30.0, 34.0), (50.0, 34.0)
    clear = _estimate(engine, passer, receiver, (50.0, 34.0))
    assert 0.8 < clear <= 0.98
    engine.pos[opponent] = (40.0, 34.0)  # right in the line
    assert _estimate(engine, passer, receiver, (50.0, 34.0)) < clear - 0.2
    engine.pos[opponent] = (51.0, 36.0)  # beside the man it's for
    assert _estimate(engine, passer, receiver, (50.0, 34.0)) < clear - 0.05


def test_a_ball_played_first_time_is_a_harder_one(world: World) -> None:
    engine = _empty_engine(world, 7)
    passer, receiver = 5, 8
    engine.pos[passer], engine.pos[receiver] = (30.0, 34.0), (55.0, 34.0)
    engine.pos[16] = (58.0, 34.0)  # with room round him the man it's for gets to a poor one too
    taken = _estimate(engine, passer, receiver, (55.0, 34.0))
    assert _estimate(engine, passer, receiver, (55.0, 34.0), first=True) < taken


def test_a_long_ball_is_a_header_with_somebody_under_it(world: World) -> None:
    engine = _empty_engine(world, 11)
    passer, receiver = 5, 8
    engine.pos[passer], engine.pos[receiver] = (30.0, 34.0), (72.0, 34.0)
    free = _estimate(engine, passer, receiver, (72.0, 34.0), lofted=True)
    engine.pos[16] = (74.0, 35.0)
    assert 0.02 < _estimate(engine, passer, receiver, (72.0, 34.0), lofted=True) < 0.7 * free


def test_a_worse_passer_gets_more_of_them_wrong(world: World) -> None:
    engine = _empty_engine(world, 12)
    good = actions.mishits(engine, 85.0, 0.0, 70.0, False)
    poor = actions.mishits(engine, 45.0, 0.0, 70.0, False)
    pressed = actions.mishits(engine, 45.0, 1.0, 70.0, False)
    assert good < poor < pressed


def _on_its_way(world: World, seed: int, target: tuple[float, float] = (60.0, 34.0)
                ) -> tuple[MatchEngine, PassInfo]:
    """A pass struck 1 s ago from (30, 34), 11 m into its way along the ground."""
    engine = _empty_engine(world, seed)
    engine.pos[5] = (30.0, 34.0)
    engine.prev_ball, engine.ball = np.array([39.5, 34.0]), np.array([41.0, 34.0])
    engine.ball_v, engine.ball_z = np.array([14.0, 0.0]), 0.0
    engine.owner, engine.state = -1, "pass"
    info = PassInfo(5, 8, target, False, "pass", tried={5}, at=engine.t - 1.0)
    engine.pass_info = info
    engine.rng = _Rolls(engine.rng, 0.0)  # type: ignore[assignment]  # every roll succeeds
    return engine, info


def test_team_mates_leave_a_pass_for_the_man_its_for(world: World) -> None:
    # Whoever stood next to the passer used to end up with one in twenty of his long balls.
    engine, _ = _on_its_way(world, 20)
    engine.pos[9] = (41.0, 34.1)
    actions.resolve_loose_or_pass(engine)
    assert engine.owner == -1 and engine.state == "pass"
    engine, info = _on_its_way(world, 20)
    engine.pos[9] = (41.0, 34.1)
    info.target = (41.5, 34.0)  # it has got to where it was going: anybody's
    actions.resolve_loose_or_pass(engine)
    assert engine.owner == 9


def test_before_he_has_read_it_only_a_ball_struck_at_him_hits_an_opponent(world: World) -> None:
    for off_line, hit in ((0.1, True), (0.75, False)):
        engine, info = _on_its_way(world, 21)
        info.at = engine.t - 0.05  # it has only just been struck
        engine.pos[16] = (41.0, 34.0 + off_line)
        actions.resolve_loose_or_pass(engine)
        assert (engine.last_touch == 16) is hit, off_line


def test_defenders_throw_themselves_at_a_ball_into_their_box(world: World) -> None:
    for into_box in (True, False):
        engine, info = _on_its_way(world, 22)
        info.at, info.into_box = engine.t - 0.05, into_box
        engine.pos[16] = (41.0, 34.6)  # out of reach of an ordinary pass
        actions.resolve_loose_or_pass(engine)
        assert (engine.last_touch == 16) is into_box


def test_nobody_plays_a_ball_that_has_only_just_come_off_somebody(world: World) -> None:
    # It takes a moment to see where it has gone, for the man right beside it as well.
    engine = _empty_engine(world, 23)
    engine.pos[8] = (41.2, 34.0)
    engine.ball = np.array([41.0, 34.0])
    actions.runs_loose(engine, 16, np.array([1.0, 0.0]))
    engine.prev_ball = engine.ball.copy()
    engine.rng = _Rolls(engine.rng, 0.0)  # type: ignore[assignment]  # every roll succeeds
    actions.resolve_loose_or_pass(engine)
    assert engine.owner == -1
    engine.t += world.defs.defending.reading.loose[0] + 0.01
    actions.resolve_loose_or_pass(engine)
    assert engine.owner == 8


def test_a_ball_off_somebody_near_a_touchline_often_runs_out(world: World) -> None:
    def outs(y: float) -> int:
        engine = _empty_engine(world, 24)
        count = 0
        for _ in range(300):
            engine.ball = np.array([40.0, y])
            engine.ball_v = np.array([8.0, 0.0])
            count += actions.goes_out(engine, 8)
        return count

    assert outs(66.5) > 110 > outs(58.0) > 30 > outs(34.0)
    assert abs(outs(1.5) - outs(66.5)) < 50  # the same on either side


def test_a_ball_in_the_air_goes_astray_more_than_one_on_the_ground(world: World) -> None:
    # Round 5's long-ball errors (e2) are a lofted ball's; a calm ground pass keeps the
    # original, smaller ones (P7, 1 Oct: e2 on every pass mis-hit half of all 20 m passes).
    engine = _empty_engine(world, 8)
    ex = world.defs.passing.execution
    ground = actions.pass_error(engine, 0, 75.0, 0.0, 0.0, 30.0, False, 60.0, crowd=False)
    lofted = actions.pass_error(engine, 0, 75.0, 0.0, 0.0, 30.0, True, 60.0, crowd=False)
    assert lofted[0] - ground[0] == pytest.approx(ex.lofted + ex.lofted_per_metre * 15)
    assert lofted[1] - ground[1] == pytest.approx(ex.lofted_length_per_metre * 30)


def test_composure_decides_what_pressure_costs(world: World) -> None:
    engine = _empty_engine(world, 9)

    def spread(pressure: float, composure: float) -> float:
        return float(actions.pass_error(engine, 0, 75.0, pressure, 0.0, 20.0, False, composure,
                                        crowd=False)[0])

    assert spread(1.0, 35.0) > spread(1.0, 85.0)  # a nervous passer suffers more under it
    assert spread(0.0, 35.0) == pytest.approx(spread(0.0, 85.0))  # nobody near: no difference


def _options(engine: MatchEngine, passer: int, mates: list[int], line: float,
             mode: str | None = None) -> list[actions.Option]:
    pts = engine.att_points(0, engine.pos)
    opps = engine.team_indices(1)
    return actions._pass_options(
        engine, passer, 0, mates, pts, engine.vel * engine.attack_dir[0], engine.ball.copy(),
        opps, pts[opps], 0.0, line, mode, actions._unit(engine, passer, 0, 0.0), False)


def test_a_long_ball_risks_the_ball_where_it_lands_not_at_the_passers_feet(world: World) -> None:
    # 1 Oct: every pass was costed as if lost where it was played, so a long ball out of trouble
    # was never worth it (League Two sides played 3% long balls). Its failure is costed where it
    # comes down, far from our goal: make losing it near our goal ten times as bad, and it's
    # still as good an idea as it was, but a square ball along the ground isn't.
    def pull(near_goal: float, high: bool) -> float:
        engine = _empty_engine(world, 10)
        worth = engine.defs.worth
        ball = worth.ball.model_copy(update={"near_goal": worth.ball.near_goal * near_goal})
        engine.defs = replace(engine.defs, worth=worth.model_copy(update={"ball": ball}))
        passer, striker, other = 3, 9, 4
        engine.pos[passer], engine.pos[striker] = (12.0, 34.0), (57.0, 34.0)
        engine.pos[other] = (12.0, 50.0)
        engine.pos[engine.outfield_indices(1)[3]] = (75.0, 20.0)  # he's onside
        engine.ball, engine.owner = np.array([12.5, 34.0]), passer
        wanted = striker if high else other
        return next(o[0] for o in _options(engine, passer, [striker, other], 75.0)
                    if isinstance(o[2], actions.PassOption) and o[2].receiver == wanted
                    and o[2].lofted is high)

    assert pull(10.0, True) > pull(1.0, True) - 0.05
    assert pull(10.0, False) < pull(1.0, False) - 0.1


def test_a_passer_sees_a_clear_offside_but_may_miss_a_marginal_one(world: World) -> None:
    # 1 Oct: the passer re-rolled whether he noticed an offside at every decision, so sooner
    # or later he played it (14 offsides a match once long balls came in). Now a receiver
    # offside by more than the passer's blind spot is never played to; one level-ish may be.
    engine = _empty_engine(world, 11)
    passer, clear, marginal = 5, 9, 10
    engine.pos[passer] = (60.0, 34.0)
    keeper, defender = engine.keeper(1), [int(i) for i in engine.team_indices(1)][3]
    assert keeper is not None
    engine.pos[keeper], engine.pos[defender] = (100.0, 34.0), (80.0, 30.0)
    blind = world.defs.passing.offside_blind_spot * (1 - engine.a(passer, "decisions") / 100)
    engine.pos[clear] = (80.3 + blind + 1.0, 28.0)  # within a throw's reach too
    engine.pos[marginal] = (80.3 + blind / 2, 48.0)
    engine.ball, engine.owner = np.array([60.5, 34.0]), passer
    line = offside_line(engine.att_points(0, engine.pos)[engine.team_indices(1)], 60.5)
    assert line == pytest.approx(80.0)

    def receivers(mode: str | None) -> set[int]:
        return {o[2].receiver for o in _options(engine, passer, [clear, marginal], line, mode)
                if isinstance(o[2], actions.PassOption) and o[1] == "pass"}

    assert receivers(None) == {marginal}
    assert receivers("throw") == {clear, marginal}  # no offside from a throw-in


def test_the_ball_is_worth_more_near_goal_and_costs_more_to_lose_near_ours(world: World) -> None:
    worth = world.defs.worth
    up = [float(threat(worth, x, 34.0)) for x in (20.0, 50.0, 75.0, 90.0, 98.0)]
    assert up == sorted(up)
    assert float(threat(worth, 95.0, 34.0)) > float(threat(worth, 95.0, 10.0))
    assert float(loss_cost(worth, 10.0, 34.0)) > float(loss_cost(worth, 80.0, 34.0))
