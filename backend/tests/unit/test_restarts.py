"""Restarts: the right one is given, players set up without teleporting, the Laws' distances
are kept, and substitutions wait for a stoppage."""

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.match.engine import actions, behaviours, restarts, set_pieces
from footsim.match.engine.engine import DT, MatchEngine
from footsim.match.engine.pitch import (
    BOX_DEPTH,
    BOX_HALF,
    LENGTH,
    MID_X,
    MID_Y,
    WIDTH,
    offside_line,
)
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _engine(world: World, seed: int = 4) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 74)
    away = synthetic_sheet(world.defs, world.picker, 2, 72)
    return MatchEngine(world.defs, home, away, derive_rng(seed, "restarts"), record=False)


def _live(engine: MatchEngine) -> MatchEngine:
    """Play on until the ball is in play (the opening kick-off has been taken)."""
    while engine.restart is not None:
        engine.step()
    return engine


def _outfield(engine: MatchEngine, team: int) -> list[int]:
    keeper = engine.keeper(team)
    return [int(i) for i in engine.team_indices(team) if i != keeper]


# --- which restart --------------------------------------------------------------------------


def test_ball_barely_over_the_touchline_is_a_throw_in_to_the_other_side(world: World) -> None:
    engine = _live(_engine(world))
    engine.last_touch = _outfield(engine, 0)[3]
    engine._out_of_play(40.0, -0.05)
    assert engine.restart is not None
    assert (engine.restart.kind, engine.restart.team) == ("throw_in", 1)
    assert engine.restart.spot == (40.0, 0.0)


def test_goal_line_gives_goal_kick_or_corner_by_last_touch(world: World) -> None:
    engine = _live(_engine(world))
    assert engine.attack_dir[0] == 1  # home attacks towards x = 105 in the first half
    engine.last_touch = _outfield(engine, 0)[5]  # an attacker put it over
    engine._out_of_play(LENGTH + 0.1, 20.0)
    assert engine.restart is not None and engine.restart.kind == "goal_kick"
    assert engine.restart.team == 1 and engine.restart.spot[0] == pytest.approx(LENGTH - 5.5)

    engine = _live(_engine(world))
    engine.last_touch = _outfield(engine, 1)[2]  # a defender put it over his own line
    engine._out_of_play(LENGTH + 0.1, 60.0)
    assert engine.restart is not None and engine.restart.kind == "corner"
    inside = engine.defs.restarts.corner_in  # it's put down in the quarter circle, not on the line
    assert engine.restart.team == 0 and engine.restart.spot == (LENGTH - inside, WIDTH - inside)
    assert engine.stats[0].corners == 1


# --- setting up -----------------------------------------------------------------------------


def _targets_after(engine: MatchEngine, kind: str, team: int, spot: tuple[float, float],
                   variant: str | None = None) -> np.ndarray:
    engine.award_restart(kind, team, spot, variant)
    behaviours.update_targets(engine)
    return engine.target.copy()


def test_opponents_keep_their_distance(world: World) -> None:
    corner = (LENGTH, 0.0)
    engine = _live(_engine(world))
    targets = _targets_after(engine, "corner", 0, corner)
    for i in _outfield(engine, 1):
        assert np.linalg.norm(targets[i] - np.array(corner)) >= 9.15 - 1e-6

    engine = _live(_engine(world))
    free_kick = (70.0, 30.0)
    targets = _targets_after(engine, "free_kick", 0, free_kick, "free_kick")
    for i in _outfield(engine, 1):
        assert np.linalg.norm(targets[i] - np.array(free_kick)) >= 9.15 - 1e-6

    engine = _live(_engine(world))
    throw = (50.0, WIDTH)
    targets = _targets_after(engine, "throw_in", 0, throw, "throw_in")
    for i in _outfield(engine, 1):
        assert np.linalg.norm(targets[i] - np.array(throw)) >= 2.0 - 1e-6


def test_goal_kick_opponents_stay_outside_the_box(world: World) -> None:
    engine = _live(_engine(world))
    targets = _targets_after(engine, "goal_kick", 1, (LENGTH - 5.5, MID_Y))
    for i in _outfield(engine, 0):  # home attacks this end: outside the box it defends
        x, y = targets[i]
        assert not (x > LENGTH - BOX_DEPTH and abs(y - MID_Y) < BOX_HALF)


def test_corner_brings_attackers_into_the_box(world: World) -> None:
    engine = _live(_engine(world))
    targets = _targets_after(engine, "corner", 0, (LENGTH, 0.0))
    in_box = sum(1 for i in _outfield(engine, 0)
                 if targets[i, 0] > LENGTH - BOX_DEPTH and abs(targets[i, 1] - MID_Y) < BOX_HALF)
    assert in_box >= world.defs.restarts.corner_attackers


def test_kickoff_opponents_stay_out_of_the_centre_circle(world: World) -> None:
    engine = _live(_engine(world))
    engine._kickoff(1, teleport=False, after_goal=True)
    targets = engine.target
    for i in _outfield(engine, 0):
        assert np.linalg.norm(targets[i] - np.array([MID_X, MID_Y])) >= 9.15 - 1e-6


def test_restarts_take_time_and_nobody_teleports(world: World) -> None:
    engine = _engine(world, seed=9)
    previous_pos = engine.pos.copy()
    previous_ids = [sp.player_id for sp in engine.players]
    previous_clock = engine.clock.elapsed
    for _ in range(12000):
        engine.step()
        ids = [sp.player_id for sp in engine.players]
        moved = np.linalg.norm(engine.pos - previous_pos, axis=1)
        caught = {e.player for e in engine.log if e.kind == "save" and e.t >= engine.t - DT - 1e-6}
        for i in range(22):
            if ids[i] != previous_ids[i] or not engine.active[i]:
                continue  # a substitute coming on, or a player sent off
            limit = engine.max_speed[i] * DT * 1.2 + 0.05 + (2.5 if i in caught else 0.0)
            assert moved[i] <= limit, f"player {i} jumped {moved[i]:.2f} m at t={engine.t:.1f}"
        assert engine.clock.elapsed - previous_clock == pytest.approx(DT)
        previous_pos, previous_ids = engine.pos.copy(), ids
        previous_clock = engine.clock.elapsed
    taken = [e for e in engine.log if e.kind == "restart_taken" and e.data["kind"] != "kickoff"]
    assert taken and all(not e.data["teleported"] for e in taken)
    waits = {e.data["variant"]: e.data["wait"] for e in taken}
    for variant, wait in waits.items():
        low = world.defs.restarts.timing[variant].setup[0]
        assert wait >= low * world.defs.restarts.hurry - 1e-6, variant
    corners = [e for e in taken if e.data["variant"] == "corner"]
    for e in corners:
        assert (e.data["box_attackers"] >= world.defs.restarts.min_corner_attackers
                or e.data["wait"] >= world.defs.restarts.timing["corner"].max_setup)


def test_a_taker_waits_on_the_ball_instead_of_running_past_it(world: World) -> None:
    """Play-test, 30 Sep: a taker sprinting at the spot ran past it and back until the restart
    was due, 6 to 19 turns a restart. Once he has reached the ball and slowed down he stays on
    it. (A fouled player running through the spot when the free kick is given needs a moment to
    brake first: that's physics, not the bug.)"""
    engine = _engine(world, seed=9)
    current: tuple[object, int] | None = None
    arrived: float | None = None
    checked = 0
    for _ in range(12000):
        engine.step()
        restart = engine.restart
        if restart is None or not restart.placed or restart.taker is None:
            current, arrived = None, None
            continue
        i = restart.taker
        if current != (restart, i):  # a new restart, or a new taker for it
            current, arrived = (restart, i), None
        gap = float(np.linalg.norm(engine.pos[i] - np.array(restart.spot)))
        if arrived is None:
            if gap <= restarts.TAKER_REACH and float(np.linalg.norm(engine.vel[i])) < 1.5:
                arrived = engine.t
            continue
        if engine.t - arrived >= 1.0:
            checked += 1
            speed = float(np.linalg.norm(engine.vel[i]))
            assert gap <= restarts.TAKER_REACH, f"taker {i} {gap:.1f} m off at t={engine.t:.1f}"
            assert speed < 1.0, f"taker {i} moving at {speed:.1f} m/s at t={engine.t:.1f}"
    assert checked > 200


def test_substitution_waits_for_a_stoppage(world: World) -> None:
    engine = _live(_engine(world))
    assert engine.restart is None and not engine.ball_dead
    out = engine.players[_outfield(engine, 0)[4]].player_id
    on = engine.bench[0][0].player_id
    engine.substitute(0, out, on)
    assert engine.pending_for(0) == [(out, on)] and engine.subs_used[0] == 1
    assert out in [sp.player_id for sp in engine.players]
    with pytest.raises(ValueError):
        engine.substitute(0, out, engine.bench[0][1].player_id)  # already waiting
    engine.award_restart("throw_in", 1, (30.0, 0.0))
    ids = [sp.player_id for sp in engine.players]
    assert on in ids and out not in ids and engine.pending_for(0) == []
    assert engine.subs_used[0] == 1


def test_a_substitute_starts_unbooked(world: World) -> None:
    # A booking belongs to the player, not his slot: the man coming on starts with no yellow
    # and can tackle at once, while the outgoing player keeps his card on his own line.
    engine = _live(_engine(world))
    slot = _outfield(engine, 0)[4]
    out = engine.players[slot].player_id
    engine.yellows[slot] = 1
    engine.lines[out].yellow = 1
    engine.tackle_ready[slot] = engine.t + 5.0
    on = engine.bench[0][0].player_id
    engine.substitute(0, out, on)
    engine.award_restart("throw_in", 1, (30.0, 0.0))
    assert engine.players[slot].player_id == on
    assert engine.yellows[slot] == 0 and engine.tackle_ready[slot] == 0.0
    assert engine.lines[out].yellow == 1


def test_a_substitute_sizes_up_duels_afresh(world: World) -> None:
    # Duel state is kept by player index, so the newcomer must not inherit the outgoing
    # player's engagements or take-on cooldowns (he'd skip sizing up a duel). Others keep theirs.
    engine = _live(_engine(world))
    slot, rival = _outfield(engine, 0)[4], _outfield(engine, 1)[4]
    other, carrier = _outfield(engine, 1)[5], _outfield(engine, 0)[5]
    engine.engaged[slot] = (rival, engine.t, engine.t)
    engine.engaged[rival] = (slot, engine.t, engine.t)
    engine.engaged[other] = (carrier, engine.t, engine.t)
    engine.take_on_ready[(slot, rival)] = engine.take_on_ready[(rival, slot)] = engine.t + 5.0
    engine.substitute(0, engine.players[slot].player_id, engine.bench[0][0].player_id)
    engine.award_restart("throw_in", 1, (30.0, 0.0))
    assert slot not in engine.engaged
    assert all(c != slot for c, _, _ in engine.engaged.values())
    assert not any(slot in pair for pair in engine.take_on_ready)
    assert engine.engaged[other][0] == carrier


def test_a_restart_taker_who_goes_off_is_replaced(world: World,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    # The taker is chosen when the restart is awarded. If his slot is substituted before he
    # takes it, the choice is made again among the players now on the pitch.
    from footsim.match.engine import restarts
    engine = _live(_engine(world))
    engine.award_restart("throw_in", 0, (30.0, 0.0))
    assert engine.restart is not None and engine.ball_dead
    slot, keep, other = (_outfield(engine, 0)[k] for k in (4, 6, 7))
    engine.restart.taker = slot
    monkeypatch.setattr(restarts, "pick_taker", lambda eng, restart: keep)
    engine.substitute(0, engine.players[slot].player_id, engine.bench[0][0].player_id)
    assert engine.restart.taker == keep
    # Substituting anyone else leaves the taker alone.
    monkeypatch.setattr(restarts, "pick_taker", lambda eng, restart: -1)
    engine.substitute(0, engine.players[other].player_id, engine.bench[0][0].player_id)
    assert engine.restart.taker == keep


def test_everyone_stays_in_the_box_for_a_moment_after_a_corner(world: World) -> None:
    # The ball comes loose in there: nobody runs back upfield until it's cleared, or a few seconds
    # have gone.
    engine = _live(_engine(world))
    engine.award_restart("corner", 0, (LENGTH if engine.attack_dir[0] > 0 else 0.0, 0.0))
    for _ in range(900):
        engine.step()
        if engine.restart is None:
            break
    assert engine.restart is None and engine.t < engine.box_until
    there = [i for i in _outfield(engine, 0)
             if engine.to_att(0, *engine.pos[i].tolist())[0] > LENGTH - BOX_DEPTH - 2.0]
    assert len(there) >= 4
    engine.owner, engine.state, engine.pass_info = -1, "loose", None
    engine.ball[:] = engine.to_pitch(0, LENGTH - 14.0, MID_Y)
    engine.ball_v[:] = 0.0
    behaviours.update_targets(engine)
    going = [engine.to_att(0, *engine.target[i].tolist())[0] for i in there]
    assert min(going) > LENGTH - BOX_DEPTH - 2.0
    engine.ball[:] = engine.to_pitch(0, 40.0, MID_Y)  # cleared
    behaviours.update_targets(engine)
    back = [engine.to_att(0, *engine.target[i].tolist())[0]
            < engine.to_att(0, *engine.pos[i].tolist())[0] for i in there]
    assert sum(back) >= len(there) - 1


@pytest.mark.parametrize("kind", ["corner", "long_throw"])
def test_nobody_is_rooted_to_the_spot_as_a_ball_comes_into_the_box(world: World, kind: str
                                                                   ) -> None:
    """25 Dec: 16 of the 22 stood stock still for the 3.5 s after a corner, however it went, and
    it looked as if the match had frozen."""
    paces, still = [], []
    for seed in range(6):
        engine = _live(_engine(world, seed))
        x, y = (LENGTH, 0.0) if kind == "corner" else (LENGTH - 15.0, 0.0)
        engine.award_restart("corner" if kind == "corner" else "throw_in", 0,
                             engine.to_pitch(0, x, y), kind)
        while engine.restart is not None:
            engine.step()
        for _ in range(int(engine.defs.restarts.second_phase / DT)):
            if engine.restart is not None:
                break
            engine.step()
            paces.append(float(engine.pace.mean()))
            still.append(int((engine.pace < 0.5).sum()))
    assert np.mean(paces) > 1.3
    assert np.mean(still) < 7


def test_men_run_in_to_meet_a_corner_and_their_markers_go_with_them(world: World) -> None:
    engine = _live(_engine(world))
    engine.award_restart("corner", 0, engine.to_pitch(0, LENGTH, 0.0))
    restart = engine.restart
    assert restart is not None
    while engine.t < restart.ready_at - DT:
        engine.step()
    waiting = engine.att_points(0, engine.pos)
    ours = [i for i in restart.runs if engine.team_of[i] == 0]
    theirs = [i for i in restart.runs if engine.team_of[i] == 1]
    assert len(ours) == engine.defs.restarts.corner_attackers - 1  # one stays on the keeper
    assert len(theirs) >= 2
    for i, run in restart.runs.items():
        x, y = engine.to_att(0, *run)
        assert waiting[i, 0] > LENGTH - BOX_DEPTH
        assert 1.5 < float(np.hypot(x - waiting[i, 0], y - waiting[i, 1])) < 8.0


# --- a free kick near their goal ------------------------------------------------------------


def _until_taken(engine: MatchEngine, spot: tuple[float, float], team: int = 0) -> None:
    engine.award_restart("free_kick", team, engine.to_pitch(team, *spot))
    restart = engine.restart
    assert restart is not None and restart.variant == "dangerous_free_kick"
    for _ in range(900):
        if engine.t >= restart.ready_at - DT:
            break
        engine.step()
    assert engine.restart is restart


@pytest.mark.parametrize("spot", [(78.0, 8.0), (89.0, 62.0), (74.0, 40.0)])
@pytest.mark.parametrize("team", [0, 1])
def test_free_kick_runners_wait_onside_on_the_defences_line(
        world: World, spot: tuple[float, float], team: int) -> None:
    """25 Dec: they stood where a corner's attackers do, 3 to 4 m from the goal line and offside,
    so nobody could pass to them."""
    engine = _live(_engine(world))
    _until_taken(engine, spot, team)
    taker = engine.restart.taker if engine.restart is not None else None
    att = engine.att_points(team, engine.pos)
    line = offside_line(att[engine.team_indices(1 - team)], spot[0])
    # Real ones: 13.7 m out for a ball 27 m from the goal line, and nearer for a nearer one.
    assert LENGTH - line == pytest.approx(set_pieces.free_kick_line(engine, LENGTH - spot[0]),
                                          abs=1.5)
    ours = [i for i in _outfield(engine, team) if i != taker]
    assert not any(att[i, 0] > line + 0.3 for i in ours)
    assert sum(att[i, 0] > line - 3.0 for i in ours) >= 4


def test_a_free_kick_into_the_box_is_met_by_men_running_in(world: World) -> None:
    crossed = 0
    for seed in range(8):
        engine = _live(_engine(world, seed))
        _until_taken(engine, (78.0, 8.0))
        waiting = engine.att_points(0, engine.pos)
        while engine.restart is not None:
            engine.step()
        info = engine.pass_info
        if info is None or info.kind != "cross":
            continue
        crossed += 1
        landing = engine.to_att(0, *info.intended)
        assert 4.0 < LENGTH - landing[0] < 12.0 and abs(landing[1] - MID_Y) < 10.0
        runner = info.receiver
        assert waiting[runner, 0] < landing[0] - 2.0  # he runs on to it
        for _ in range(12):
            engine.step()
        assert engine.att_points(0, engine.pos)[runner, 0] > waiting[runner, 0] + 2.0
    assert crossed >= 4


@pytest.mark.parametrize("spot", [(40.0, 20.0), (58.0, 50.0), (66.0, 10.0)])
def test_nobody_is_left_offside_at_an_ordinary_free_kick(
        world: World, spot: tuple[float, float]) -> None:
    """25 Dec: the defence came up while the ball was dead, and three attackers a free kick were
    still beyond it as it was taken (one in ten, in real matches)."""
    beyond = []
    for seed in range(6):
        engine = _live(_engine(world, seed))
        for _ in range(300):  # everybody somewhere he might be in a match
            engine.step()
        engine.award_restart("free_kick", 0, engine.to_pitch(0, *spot), "free_kick")
        restart = engine.restart
        assert restart is not None
        while engine.t < restart.ready_at - DT:
            engine.step()
        att = engine.att_points(0, engine.pos)
        line = offside_line(att[engine.team_indices(1)], spot[0])
        beyond.append(sum(att[i, 0] > line + 0.5 for i in _outfield(engine, 0)
                          if i != restart.taker))
    assert np.mean(beyond) <= 0.5


def test_after_a_short_free_kick_nobody_charges_into_the_box(world: World) -> None:
    engine = _live(_engine(world))
    _until_taken(engine, (78.0, 8.0))
    restart = engine.restart
    assert restart is not None and restart.taker is not None
    taker = restart.taker
    engine.runs_in, engine.box_until = dict(restart.runs), engine.t + 3.0
    mate = next(i for i in _outfield(engine, 0) if i != taker)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(restarts, "_play", lambda eng, r, i: actions.start_pass(
            eng, i, mate, (75.0, 15.0), False, "pass"))
        for _ in range(200):
            engine.step()
            if engine.restart is None:
                break
    assert engine.restart is None
    assert not engine.runs_in and engine.box_until <= engine.t


def test_the_last_set_pieces_runs_end_with_the_next_stoppage(world: World) -> None:
    engine = _live(_engine(world))
    engine.runs_in, engine.box_until = {5: (99.0, 30.0)}, engine.t + 3.0
    engine.award_restart("free_kick", 1, (20.0, 30.0), "quick_free_kick")
    assert not engine.runs_in and engine.box_until == 0.0


@pytest.mark.parametrize("sent_off", [0, 1, 2, 3])
def test_a_side_with_men_sent_off_still_guards_every_runner(world: World, sent_off: int) -> None:
    engine = _live(_engine(world))
    for i in _outfield(engine, 1)[:sent_off]:
        engine.send_off(i, "test")
    engine.award_restart("free_kick", 0, engine.to_pitch(0, 84.0, 36.0))
    behaviours.update_targets(engine)
    restart = engine.restart
    assert restart is not None
    runners = [run for i, run in restart.runs.items() if engine.team_of[i] == 0]
    guards = [run for i, run in restart.runs.items() if engine.team_of[i] == 1]
    assert len(runners) == len(world.defs.restarts.free_kick.runs)
    for run in runners:
        assert min(np.hypot(run[0] - g[0], run[1] - g[1]) for g in guards) < 2.0
