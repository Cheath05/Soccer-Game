"""The keeper: the shots he can save, the balls he comes for, and what can't be a goal.

A saved shot is one he can reach: it's placed inside his dive, so a catch never snaps the ball
into his hands from out of reach."""

import math

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import actions, chase, defence
from footsim.match.engine.actions import KEEPER_DIVE, _save_window
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.movement import run_distance
from footsim.match.engine.pitch import GOAL_HALF, LENGTH, MID_Y, goal_covered
from footsim.match.engine.state import PassInfo, ShotInfo
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

SHOOTER = 0  # the home side shoots; the away keeper defends


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _keeper_at(world: World, x: float, y: float) -> tuple[MatchEngine, int]:
    """An engine with the defending keeper at (x, y) in the shooting side's attacking frame."""
    home = synthetic_sheet(world.defs, world.picker, 1, 70)
    away = synthetic_sheet(world.defs, world.picker, 2, 70)
    engine = MatchEngine(world.defs, home, away, derive_rng(1, "saves"), record=False)
    keeper = engine.keeper(1 - SHOOTER)
    assert keeper is not None
    engine.pos[keeper] = np.array(engine.to_pitch(SHOOTER, x, y))
    return engine, keeper


def test_a_central_keeper_covers_the_middle_of_his_goal(world: World) -> None:
    engine, keeper = _keeper_at(world, LENGTH - 1.0, MID_Y)
    window = _save_window(engine, SHOOTER, keeper, LENGTH - 16.5, MID_Y)
    assert window is not None
    low, high = window
    assert low == pytest.approx(2 * MID_Y - high)  # centred on him
    assert high - low < 2 * GOAL_HALF  # but he can't reach the corners
    # What passes within a dive of him, 15.5 m from the ball, as it crosses the line at 16.5 m.
    assert high - MID_Y == pytest.approx(math.tan(math.asin(KEEPER_DIVE / 15.5)) * 16.5)


def test_the_window_follows_the_keeper_and_stops_at_the_posts(world: World) -> None:
    engine, keeper = _keeper_at(world, LENGTH - 1.5, MID_Y + 2.0)
    window = _save_window(engine, SHOOTER, keeper, LENGTH - 18.0, MID_Y)
    assert window is not None
    low, high = window
    assert low > MID_Y - GOAL_HALF + 0.3  # the far corner is out of his reach
    assert high == pytest.approx(MID_Y + GOAL_HALF - 0.3)  # the near post is covered


def test_a_keeper_out_of_position_cant_save(world: World) -> None:
    engine, keeper = _keeper_at(world, LENGTH - 20.0, MID_Y)  # rushed out: rounded
    assert _save_window(engine, SHOOTER, keeper, LENGTH - 12.0, MID_Y) is None
    engine, keeper = _keeper_at(world, LENGTH - 2.0, MID_Y + 12.0)  # stranded wide
    assert _save_window(engine, SHOOTER, keeper, LENGTH - 12.0, MID_Y - 5.0) is None


def test_a_keeper_on_his_near_post_covers_a_shot_from_the_byline(world: World) -> None:
    # Measured across the pitch he looked beaten, with the ball coming past his chest.
    engine, keeper = _keeper_at(world, LENGTH - 0.8, MID_Y + 3.0)
    assert _save_window(engine, SHOOTER, keeper, LENGTH - 2.0, MID_Y + 9.0) is not None


def test_a_shot_past_a_keeper_out_of_his_goal_is_the_better_chance(world: World) -> None:
    def chance(x: float, y: float) -> float:
        engine, _ = _keeper_at(world, x, y)
        for i in range(len(engine.players)):
            if i != engine.keeper(1):
                engine.pos[i] = (-50.0, -50.0)
        return actions.shot_chance(engine, 9, SHOOTER, LENGTH - 14.0, MID_Y).xg

    assert goal_covered(LENGTH - 14.0, MID_Y, LENGTH - 2.0, MID_Y, KEEPER_DIVE) > 0.8
    assert chance(LENGTH - 2.0, MID_Y + 12.0) > 1.5 * chance(LENGTH - 2.0, MID_Y)


def _saves(world: World, metres: float, handling: float, shots: int = 300) -> dict[str, int]:
    """What becomes of ``shots`` straight at the keeper from ``metres`` out, all of them saved."""
    engine, keeper = _keeper_at(world, LENGTH - 1.0, MID_Y)
    engine.attr[keeper, ATTR_INDEX["gk_handling"]] = handling
    start = engine.pos[keeper].copy()
    for _ in range(shots):
        engine.owner, engine.state, engine.restart = -1, "shot", None
        engine.pos[keeper] = start
        engine.ball = np.array(engine.to_pitch(SHOOTER, LENGTH - 1.5, MID_Y + 0.5))
        engine.ball_v = np.array([25.0, 0.0]) * engine.attack_dir[SHOOTER]
        engine.shot_info = ShotInfo(9, "saved", 0.1, keeper, metres, travelled=metres)
        actions.shot_tick(engine)
        assert engine.owner == keeper or engine.restart is not None or engine.state == "loose"
    how = [e.data["how"] for e in engine.log if e.kind == "save"]
    assert len(how) == shots
    return {kind: how.count(kind) for kind in ("catch", "tip", "parry")}


def test_the_longer_he_sees_a_shot_the_more_often_he_holds_it(world: World) -> None:
    close, far = _saves(world, 9.0, 81), _saves(world, 26.0, 81)
    assert 0.17 < close["catch"] / 300 < 0.37  # real keepers hold 28% from 8 to 16 m...
    assert 0.52 < far["catch"] / 300 < 0.72  # ...and 59% from 22 to 28 m
    assert close["tip"] > 40 and close["parry"] > 80  # the rest go behind or stay in play
    assert _saves(world, 16.0, 95)["catch"] > _saves(world, 16.0, 45)["catch"] + 40


def test_a_blocked_shot_mostly_stays_in_play(world: World) -> None:
    engine, _ = _keeper_at(world, LENGTH - 1.0, MID_Y)
    engine.log.clear()
    for _ in range(300):
        engine.owner, engine.state, engine.restart = -1, "shot", None
        engine.ball = np.array(engine.to_pitch(SHOOTER, LENGTH - 14.0, MID_Y))
        engine.ball_v = np.array([25.0, 0.0]) * engine.attack_dir[SHOOTER]
        engine.shot_info = ShotInfo(9, "blocked", 0.1, None, 2.0, travelled=2.0)
        actions.shot_tick(engine)
    how = [e.data["how"] for e in engine.log if e.kind == "block"]
    assert 0.55 < how.count("loose") / len(how) < 0.73
    assert engine.stats[SHOOTER].corners == how.count("corner") > 45


@pytest.mark.parametrize("metres", [8.0, 16.0, 25.0, 32.0])
def test_a_goal_goes_in_under_the_bar_and_between_the_posts(world: World, metres: float) -> None:
    # The ball drops as it flies, tick by tick: worked out any other way a goal from far out
    # crossed the line above the bar, or bounced in.
    engine, keeper = _keeper_at(world, LENGTH - 1.0, MID_Y)
    outfield = [i for i in range(len(engine.players)) if i != keeper]
    seen = 0
    for _ in range(200):
        engine.pos[outfield] = (-50.0, -50.0)
        engine.pos[9] = engine.ball = np.array(engine.to_pitch(SHOOTER, LENGTH - metres, 30.0))
        engine.ball_z = 0.0
        engine.owner, engine.state, engine.restart, engine.shot_info = 9, "owned", None, None
        actions.start_shot(engine, 9)
        if engine.shot_info is None or engine.shot_info.outcome != "goal":
            continue
        x = 0.0
        for _ in range(40):
            was, y = x, float(engine.ball[1])
            engine._ball_tick()
            x = engine.to_att(SHOOTER, *engine.ball.tolist())[0]
            if x >= LENGTH:
                break
        crosses = y + (float(engine.ball[1]) - y) * (LENGTH - was) / (x - was)
        assert abs(crosses - MID_Y) < GOAL_HALF
        seen += 1
        assert engine.score[SHOOTER] == seen
    assert seen > 0


# --- balls he comes for --------------------------------------------------------------------


def _other_side(y: float) -> float:
    """The same place across the pitch, seen from the other end."""
    return 2 * MID_Y - y


def _free_ball(world: World, at: tuple[float, float], way: tuple[float, float], *, up: float = 0.0,
               height: float = 0.0, passer: int = 5, keeper_at: tuple[float, float] = (3.0, MID_Y),
               ) -> tuple[MatchEngine, int]:
    """The home side has played a ball towards the away goal, which is everyone's to go for:
    ``at`` and ``way`` (m/s) are in the keeper's frame, from his own goal. Nobody else is near."""
    engine, keeper = _keeper_at(world, LENGTH - keeper_at[0], _other_side(keeper_at[1]))
    engine.pos[[i for i in range(len(engine.players)) if i != keeper]] = (-50.0, -50.0)
    engine.restart = None
    engine.vel[:] = 0.0
    engine.ball = np.array(engine.to_pitch(1, *at))
    engine.prev_ball = engine.ball.copy()
    engine.ball_v = np.array(way) * engine.attack_dir[1]
    engine.ball_z, engine.ball_vz = height, up
    engine.owner, engine.state, engine.last_touch = -1, "pass", passer
    engine.pass_info = PassInfo(passer, -1, (0.0, 0.0), height > 0, "pass", tried={passer},
                                at=engine.t - 1.0)
    engine.free_since = engine.t - 1.0
    chase.reckon(engine)
    return engine, keeper


def test_a_keeper_lets_a_high_ball_come_down_to_him(world: World) -> None:
    # It'll drop about 12 m out. He could be under it 20 m out, with it 6 m over his head.
    engine, keeper = _free_ball(world, (42.0, MID_Y), (-15.0, 0.0), height=1.0, up=9.0)
    spot = defence.goes_for_it(engine, 1, keeper)
    assert spot is not None
    assert spot[0] < 16.5  # in his box, where he can use his hands
    along, high = chase.path(engine, np.arange(0.1, 6.0, 0.1))
    assert high[along >= 41.9 - spot[0]][0] <= world.defs.defending.keeper.hands


def test_a_keeper_comes_only_for_a_ball_hes_sure_of(world: World) -> None:
    engine, keeper = _free_ball(world, (40.0, MID_Y), (-14.0, 0.0))
    assert defence.goes_for_it(engine, 1, keeper) is not None
    engine.pos[9] = engine.to_pitch(1, 30.0, MID_Y)  # their forward is on it
    engine.vel[9] = np.array([-7.0, 0.0]) * engine.attack_dir[1]
    chase.reckon(engine)
    assert defence.goes_for_it(engine, 1, keeper) is None


def test_a_keeper_never_leaves_his_box_for_a_ball_theirs_gets_to_first(world: World) -> None:
    # Their forward's time to it was once rounded up, as much as 0.9 s: the keeper set off for balls
    # he then lost, and the goal behind him was empty.
    fine = np.arange(0.0, 6.0, 0.02)
    came = 0
    for d in np.arange(30.0, 62.0, 1.0):
        engine, keeper = _free_ball(world, (44.0, MID_Y), (-13.0, 0.0), keeper_at=(12.0, MID_Y))
        engine.pos[9] = engine.to_pitch(1, float(d), MID_Y + 6.0)
        engine.vel[9] = np.array([-6.0, 0.0]) * engine.attack_dir[1]
        chase.reckon(engine)
        spot = defence.goes_for_it(engine, 1, keeper)
        if spot is None or spot[0] < 16.5:
            continue
        came += 1
        away = np.array(engine.to_pitch(1, *spot))

        def there(i: int, to: np.ndarray, at: MatchEngine) -> float:
            way = to - at.pos[i]
            need = float(np.hypot(*way))
            ran = run_distance(at, i, fine, float(way @ at.vel[i]) / max(need, 1e-6))
            return float(fine[int((chase.REACH + ran >= need).argmax())])

        assert there(keeper, away, engine) + 0.3 < there(9, away, engine), d
    assert came > 3  # and he does still come for the ones that are his


def test_a_keeper_goes_after_one_rolling_into_his_goal_whoever_is_near(world: World) -> None:
    engine, keeper = _free_ball(world, (9.0, MID_Y + 2.0), (-10.0, 0.0), keeper_at=(6.0, MID_Y))
    engine.pos[9] = engine.to_pitch(1, 6.0, MID_Y + 4.0)
    chase.reckon(engine)
    spot = defence.goes_for_it(engine, 1, keeper)
    assert spot is not None and spot[0] < 6.0
    # And his own side's back-pass, if it's going in.
    engine, keeper = _free_ball(world, (9.0, MID_Y + 2.0), (-10.0, 0.0), passer=14)
    assert defence.goes_for_it(engine, 1, keeper) is not None
    engine, keeper = _free_ball(world, (9.0, MID_Y + 9.0), (-10.0, 0.0), passer=14)
    assert defence.goes_for_it(engine, 1, keeper) is None  # wide: he leaves it


def test_a_ball_he_cant_hold_drops_in_front_of_him(world: World) -> None:
    engine, keeper = _free_ball(world, (6.0, MID_Y), (-12.0, 0.0), keeper_at=(5.0, MID_Y))
    engine.attr[keeper, ATTR_INDEX["gk_handling"]] = 1.0
    spilt = 0
    for _ in range(300):
        engine.owner, engine.state = -1, "pass"
        engine.ball = np.array(engine.to_pitch(1, 5.5, MID_Y))
        engine.ball_v = np.array([-12.0, 0.0]) * engine.attack_dir[1]
        engine.pass_info = PassInfo(5, -1, (0.0, 0.0), False, "pass", tried={5}, at=engine.t - 1.0)
        engine.last_touch, engine.touch_ready[keeper] = 5, 0.0
        actions.resolve_loose_or_pass(engine)
        assert engine.last_touch == keeper  # it never goes through him
        if engine.owner < 0:
            spilt += 1
            assert engine.state == "loose"
            assert float(engine.ball_v[0]) * engine.attack_dir[1] > -3.0  # not on into the goal
    assert 5 < spilt < 60


# --- what can't be a goal ------------------------------------------------------------------


def _crosses_the_line(world: World, restart: str | None, passer: int, height: float = 0.0,
                      y: float = MID_Y) -> MatchEngine:
    """The ball goes over the away side's goal line, last touched by ``passer``."""
    engine, _ = _free_ball(world, (0.5, y), (-20.0, 0.0), passer=passer, height=height,
                           keeper_at=(1.0, MID_Y + 15.0))
    assert engine.pass_info is not None
    engine.pass_info.restart = restart
    engine.ball = np.array(engine.to_pitch(1, -1.5, y))
    assert engine._check_out_of_play()
    return engine


def test_no_goal_straight_from_a_throw_in(world: World) -> None:
    # Law 15: a goal kick if it goes into theirs, a corner if into your own.
    engine = _crosses_the_line(world, "throw_in", passer=5)
    assert engine.score == [0, 0]
    assert engine.restart is not None and engine.restart.kind == "goal_kick"
    engine = _crosses_the_line(world, "throw_in", passer=14)
    assert engine.score == [0, 0]
    assert engine.restart is not None and engine.restart.kind == "corner"
    assert _crosses_the_line(world, None, passer=5).score == [1, 0]


def test_a_goal_is_judged_where_the_ball_crosses_the_line(world: World) -> None:
    # Between the posts on the line, but beyond them 3 m on, where the tick leaves it.
    engine, _ = _free_ball(world, (1.0, MID_Y + 3.0), (-30.0, 10.0), keeper_at=(1.0, MID_Y - 15.0))
    engine.ball = np.array(engine.to_pitch(1, -2.0, MID_Y + 4.0))
    assert engine._check_out_of_play()
    assert engine.score == [1, 0]
    assert _crosses_the_line(world, None, passer=5, height=2.9).score == [0, 0]  # over the bar
    assert _crosses_the_line(world, None, passer=5, y=MID_Y + 4.5).score == [0, 0]
