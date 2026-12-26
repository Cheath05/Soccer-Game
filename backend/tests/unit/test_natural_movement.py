"""Men who move as real ones do: they don't stand on each other, turn back on themselves over
nothing, or go to ground for every ball (docs/calibration/20261225-natural-movement.md)."""

from typing import Any

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.match.engine import behaviours
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.pitch import norms
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _engine(world: World, seed: int = 1) -> MatchEngine:
    return MatchEngine(world.defs, synthetic_sheet(world.defs, world.picker, 1, 72),
                       synthetic_sheet(world.defs, world.picker, 2, 72),
                       derive_rng(seed, "natural"), record=False)


def test_two_men_dont_stand_on_the_same_spot(world: World) -> None:
    engine = _engine(world)
    idx, room = engine.team_indices(0), engine.defs.shape.room.most
    apart = np.array([[10.0 + 9 * k, 34.0] for k in range(len(idx))])
    targets = apart.copy()
    behaviours._spread(engine, idx, targets, -1, attacking=False, to_goal=60.0)
    assert np.array_equal(targets, apart)  # nobody's near anybody
    targets[4] = targets[3]  # on the very same spot
    targets[7] = targets[6] + (1.0, 0.0)
    behaviours._spread(engine, idx, targets, -1, attacking=False, to_goal=60.0)
    for a, b in ((3, 4), (6, 7)):
        assert float(norms(targets[[a]] - targets[[b]], axis=1)[0]) == pytest.approx(room)
    # A man going for the ball goes where he was going: the other makes the room.
    targets = apart.copy()
    targets[4] = targets[3] + (1.0, 0.0)
    engine.urgent[idx[3]] = True
    behaviours._spread(engine, idx, targets, -1, attacking=False, to_goal=60.0)
    assert np.array_equal(targets[3], apart[3])
    assert targets[4, 0] - targets[3, 0] == pytest.approx(room)
    # With the ball nobody is pushed on up the pitch: he might be waiting on their last line.
    targets = apart.copy()
    targets[4] = targets[3] + (1.0, 0.0)
    before = targets.copy()
    behaviours._spread(engine, idx, targets, -1, attacking=True, to_goal=60.0)
    assert np.all(targets[:, 0] <= before[:, 0])


def test_a_man_in_no_hurry_doesnt_turn_on_his_heel(world: World) -> None:
    engine = _engine(world)
    idx = engine.team_indices(0)
    engine.minded[:] = False
    engine.urgent[:] = engine.running[:] = False
    engine.vel[:] = 0.0
    here = engine.att_points(0, engine.pos[idx])
    there = here + (10.0, 0.0)

    def goes(attacking: bool, bx: float) -> np.ndarray:
        engine.minded[idx] = False
        engine.shapes[0].turned_at = engine.t - 60.0
        targets = there.copy()
        behaviours._make_up_his_mind(engine, 0, idx, targets, attacking, bx, -1)
        moved: np.ndarray = targets[:, 0] - here[:, 0]
        return moved

    hurries = int(idx[5])
    engine.urgent[hurries] = True
    calm = np.array([k for k in range(len(idx)) if k not in (5, engine.layout(0).keeper)])
    first = goes(attacking=True, bx=60.0)
    assert np.all((first[calm] > 0.0) & (first[calm] < 5.0))  # he starts that way
    assert first[5] == pytest.approx(10.0)  # going for something: at once
    # Defending near his own goal he's quicker about it than up the pitch.
    assert np.all(goes(attacking=False, bx=15.0)[calm] > goes(attacking=False, bx=75.0)[calm])


def _runs(engine: MatchEngine, minutes: float) -> dict[str, Any]:
    """Play for a while: how often men turn right round at a run (a man a minute), and how many
    tackles are sliding ones."""
    tracks, live = [], []
    while engine.t < minutes * 60:
        engine.step()
        if engine.tick_count % 5 == 0:
            tracks.append(engine.pos[1:11].copy())
            live.append(engine.restart is None)
    path = np.array(tracks)
    step = path[4:] - path[:-4]  # over 2 s
    far = np.sqrt((step ** 2).sum(axis=2))
    a, b = step[:-4], step[4:]
    back = ((a * b).sum(axis=2) < -0.7 * far[:-4] * far[4:]) & (far[:-4] > 4.0) & (far[4:] > 4.0)
    on = np.array(live)[4:-4]
    duels = [e.data for e in engine.log if e.kind == "duel"]
    return {"turns": float(back[on].sum()) / 5 / (10 * minutes),
            "slides": sum(bool(d.get("sliding")) for d in duels) / len(duels)}


def test_a_match_looks_like_one(world: World) -> None:
    played = [_runs(_engine(world, seed), 15.0) for seed in (3, 4)]
    assert np.mean([p["slides"] for p in played]) < 0.25
    assert np.mean([p["turns"] for p in played]) < 0.25  # it was .37 before


def test_a_man_beside_a_team_mate_doesnt_stroll_away_from_him(world: World) -> None:
    engine = _engine(world)
    idx = engine.team_indices(0)
    engine.pos[idx] = [engine.to_pitch(0, 10.0 + 9 * k, 34.0) for k in range(len(idx))]
    engine.pos[idx[4]] = engine.to_pitch(0, 37.0, 34.5)  # right beside number 3
    engine.effort[:] = 0.0
    targets = engine.att_pos(0, idx)
    targets[4] += (0.0, 3.0)
    behaviours._steps_away(engine, 0, idx, targets)
    assert engine.effort[idx[4]] == pytest.approx(float(engine.rates.jog))
    assert not np.delete(engine.effort[idx], 4).any()  # the others stay where they are
