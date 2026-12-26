"""The one man somebody plays himself (match/engine/own_man.py): each button does what it says, his
ratings still decide how it comes off, and nobody else plays any differently for it."""

import math
from typing import Any

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import own_man
from footsim.match.engine.ahead import foresee
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.own_man import OwnMan
from footsim.match.engine.pitch import LENGTH, MID_Y
from footsim.match.engine.state import Intent
from footsim.match.live.marks import Marks
from footsim.match.live.play import PlaySession
from footsim.match.live.session import replay
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

ME, MATE, THEIRS = 9, 6, 13


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _match(world: World, seed: int = 1, record: bool = False) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 70)
    away = synthetic_sheet(world.defs, world.picker, 2, 70)
    return MatchEngine(world.defs, home, away, derive_rng(seed, "own man"), record=record)


@pytest.fixture
def engine(world: World) -> MatchEngine:
    """Our man in open play in the middle of their half, with everybody else a long way off."""
    e = _match(world)
    e.restart = None
    e.t = 100.0
    e.own = OwnMan(ME, on=True)
    e.pos[:] = [[20.0, 3.0 + 2.5 * k] for k in range(22)]
    e.pos[11] = LENGTH - 1, MID_Y  # their keeper
    e.pos[ME] = 70.0, 34.0
    return e


def _gives(e: MatchEngine, i: int) -> None:
    e.ball[:], e.ball_v[:] = e.pos[i], 0.0
    e.state, e.owner, e.last_touch = "owned", i, i
    e.start_possession(int(e.team_of[i]), "recovery")
    e.act_from, e.decide_at = e.t, math.inf


def _press(e: MatchEngine, *did: tuple[str, str, float], ticks: int = 1, **pad: Any) -> None:
    l1, r1 = bool(pad.get("l1")), bool(pad.get("r1"))
    own_man.take(e, {**pad, "did": [[*one, l1, r1] for one in did]})
    for _ in range(ticks):
        e.step()


def _taps(what: str, held: float = 0.0) -> tuple[tuple[str, str, float], ...]:
    return (what, "down", 0.0), (what, "up", held)


def test_he_runs_where_the_stick_says(engine: MatchEngine) -> None:
    _gives(engine, ME)
    _press(engine, ticks=15, x=0.0, y=-1.0)
    jogged = 34.0 - engine.pos[ME, 1]
    assert jogged > 2 and abs(engine.pos[ME, 0] - 70) < 1 and engine.owner == ME
    pace = float(engine.pace[ME])
    _press(engine, ticks=15, x=0.0, y=-1.0, sprint=True)
    assert engine.pace[ME] > 1.2 * pace  # R2
    _press(engine, ticks=15)
    assert engine.pace[ME] < 0.6 and engine.owner == ME  # let go: he stops, and keeps it


def test_nothing_happens_to_it_until_he_says_so(engine: MatchEngine) -> None:
    _gives(engine, ME)
    _press(engine, ticks=60)
    assert engine.owner == ME


def test_a_pass_goes_to_the_man_the_stick_points_at(engine: MatchEngine) -> None:
    engine.pos[MATE], engine.pos[7] = (70.0, 48.0), (84.0, 34.0)
    _gives(engine, ME)
    _press(engine, *_taps("pass"), ticks=8, x=0.0, y=1.0)
    assert engine.pass_info is not None and engine.pass_info.receiver == MATE
    assert not engine.pass_info.lofted and engine.ball_v[1] > 0


def test_a_lob_goes_in_the_air(engine: MatchEngine) -> None:
    engine.pos[MATE] = 70.0, 60.0
    _gives(engine, ME)
    _press(engine, *_taps("lob", 0.4), ticks=8, x=0.0, y=1.0)
    assert engine.pass_info is not None and engine.pass_info.lofted


def test_a_through_ball_goes_ahead_of_him(engine: MatchEngine) -> None:
    engine.pos[MATE], engine.pos[THEIRS] = (78.0, 40.0), (84.0, 8.0)  # (who plays him on)
    engine.vel[MATE] = 5.0, 0.0
    _gives(engine, ME)
    _press(engine, *_taps("through", 0.5), ticks=8, x=1.0, y=0.6)
    info = engine.pass_info
    assert info is not None and info.receiver == MATE and info.run_on
    assert info.intended is not None and info.intended[0] > engine.pos[MATE, 0] + 2


@pytest.mark.parametrize(("side", "wanted"), [(-1.0, -1), (1.0, 1)])
def test_a_shot_goes_where_it_is_aimed(world: World, side: float, wanted: int) -> None:
    went = []
    for seed in range(30):
        e = _match(world, seed)
        e.restart, e.t, e.own = None, 100.0, OwnMan(ME, on=True)
        e.pos[:] = [[20.0, 3.0 + 2.5 * k] for k in range(22)]
        e.pos[11], e.pos[ME] = (LENGTH - 1, MID_Y), (90.0, MID_Y)
        _gives(e, ME)
        _press(e, *_taps("shoot", 0.4), ticks=8, x=0.5, y=side)
        shot = next(x for x in e.log if x.kind == "shot")
        if shot.data["outcome"] == "goal":
            went.append((shot.data["aim"][0] - MID_Y) * wanted)
    assert len(went) > 3 and float(np.mean(went)) > 1.5


def _odds(world: World, held: float, x: float, finishing: float = 70, **pad: Any) -> float:
    """How often he scores from ``x`` m up the pitch, with the bar that full."""
    odds = []
    for seed in range(200):
        e = _match(world, 0)
        e.rng = derive_rng(seed, "shots")
        e.restart, e.t, e.own = None, 100.0, OwnMan(ME, on=True)
        e.pos[:] = [[20.0, 3.0 + 2.5 * k] for k in range(22)]
        e.pos[11], e.pos[ME] = (LENGTH - 1, MID_Y), (x, MID_Y)
        e.attr[ME, ATTR_INDEX["finishing"]] = finishing
        own_man.helps(e, shooting="semi")
        _gives(e, ME)
        e.facing = 0.0
        _press(e, *_taps("shoot", held), ticks=8, **pad)
        odds.append(next(x for x in e.log if x.kind == "shot").data["outcome"] == "goal")
        if len(odds) == 60 and not pad:
            break
    return float(np.mean(odds))


def test_the_bar_and_his_finishing_matter(world: World) -> None:
    good = _odds(world, 0.45, 90.0)
    assert good > _odds(world, 1.0, 90.0) + 0.1  # over the top
    assert _odds(world, 0.45, 90.0, finishing=95) > _odds(world, 0.45, 90.0, finishing=30)


def test_he_wins_it_with_a_tackle_only_when_he_is_there(engine: MatchEngine) -> None:
    engine.pos[THEIRS] = 60.0, 34.0
    _gives(engine, THEIRS)
    engine.decide_at = engine.t + 99
    _press(engine, ("shoot", "down", 0.0), ticks=3)
    assert engine.owner == THEIRS and engine.tackle_ready[ME] > engine.t  # ten metres off: a miss
    missed = [e for e in engine.log if e.kind == "lunge"]
    assert [(e.player, e.data["sliding"]) for e in missed] == [(ME, False)]  # and it's seen
    engine.tackle_ready[ME] = 0.0
    engine.pos[ME] = engine.pos[THEIRS] + [1.2, 0.0]
    _press(engine, ("shoot", "down", 0.0), ticks=3)
    duels = [e for e in engine.log if e.kind == "duel"]
    assert len(duels) == 1 and duels[0].player == ME and not duels[0].data["sliding"]


def test_square_goes_to_ground(engine: MatchEngine) -> None:
    engine.pos[THEIRS] = 67.5, 34.0
    _gives(engine, THEIRS)
    engine.decide_at = engine.t + 99
    _press(engine, ("lob", "down", 0.0), ticks=4)
    assert next(e for e in engine.log if e.kind == "duel").data["sliding"]


def test_a_slide_at_nothing_takes_him_on_and_leaves_him_there(engine: MatchEngine) -> None:
    engine.pos[THEIRS] = 62.0, 34.0
    _gives(engine, THEIRS)
    engine.decide_at = engine.t + 99
    rules = engine.defs.own_man
    _press(engine, ("lob", "down", 0.0), ticks=round((rules.swings.slide + 1) * 10))
    x = float(engine.pos[ME, 0])
    assert [e.data["sliding"] for e in engine.log if e.kind == "lunge"] == [True]
    assert x < 69.0  # at the man with the ball
    own_man.take(engine, {"x": 1.0, "did": []})
    engine.step()
    assert engine.pos[ME, 0] - x < 0.3  # he isn't up yet


def test_his_leg_has_to_get_to_the_ball(engine: MatchEngine) -> None:
    for what, kind in (("pass", "pass"), ("shoot", "shot")):
        engine.log.clear()
        _gives(engine, ME)
        engine.restart = None
        let_go = engine.t
        _press(engine, (what, "down", 0.0), (what, "up", 0.3), ticks=6)
        struck = next(e for e in engine.log if e.kind == kind and e.player == ME)
        swing = engine.defs.own_man.swings.of(what)
        assert swing - 0.051 <= struck.t - let_go <= swing + 0.151


def test_a_skill_move_is_written_down(engine: MatchEngine) -> None:
    _gives(engine, ME)
    _press(engine, ("skill", "down", 0.0))
    assert [e.player for e in engine.log if e.kind == "skill"] == [ME]


def test_what_is_coming_comes_and_looking_changes_nothing(world: World) -> None:
    looked, left = (_match(world, 3, record=True) for _ in range(2))
    told: list[list[float]] = []
    came: list[list[float]] = []
    for k in range(900):
        if k % 60 == 0:
            told, log = foresee(looked, 15)
            came, first = [], len(looked.log)
        looked.step()
        came.append(looked.frames[-1])
        left.step()
        if k % 60 == 14:
            assert came == told
            assert [(e.t, e.kind, e.player) for e in looked.log[first:]] == [
                (e.t, e.kind, e.player) for e in log]
    assert list(looked.frames) == list(left.frames)


def test_his_rating_goes_by_each_thing_he_does(engine: MatchEngine) -> None:
    marks = Marks(engine, ME, 3)
    engine.emit("pass_result", 0, ME, result="complete", kind="pass", by=MATE)
    marks.note(engine.t - 0.1)
    assert marks.rating == 6.0  # it hasn't been seen yet
    marks.note()
    passed = marks.rating
    assert passed > 6.0 and marks.said is not None and marks.said[1] == "Good pass"
    engine.emit("shot", 0, MATE, xg=0.1)
    marks.note()
    assert marks.rating > passed and marks.said[1] == "Chance made"
    before = marks.rating
    engine.emit("duel", 1, THEIRS, outcome="won", kind="tackle", carrier=ME, sliding=False)
    marks.note()
    assert marks.rating < before
    engine.emit("goal", 0, ME, own_goal=False, penalty=False, assist=None)
    marks.note()
    assert marks.said[1:] == ("Goal", 1.2)
    # A button pressed miles from the ball costs him nothing; a tackle that misses the man does.
    before = marks.sum
    engine.emit("lunge", 0, ME, sliding=False, away=30.0, at=(0.0, 0.0))
    marks.note()
    assert marks.sum == before
    engine.emit("lunge", 0, ME, sliding=False, away=2.4, at=(0.0, 0.0))
    marks.note()
    assert marks.sum < before
    # In long halves there's more to do, and each thing counts for less.
    longer = Marks(engine, ME, 45)
    engine.log[:] = [e for e in engine.log if e.kind == "pass_result"]
    longer.note()
    assert 6.0 <= longer.rating < passed


def test_nobody_tackles_for_him(engine: MatchEngine) -> None:
    engine.pos[THEIRS] = 71.0, 34.0
    _gives(engine, THEIRS)
    engine.decide_at = engine.t + 99
    engine.carry_target = None
    _press(engine, ticks=40)
    assert not [e for e in engine.log if e.kind == "duel" and e.player == ME]


def test_holding_x_gets_him_goal_side(engine: MatchEngine) -> None:
    engine.pos[THEIRS] = 60.0, 40.0
    _gives(engine, THEIRS)
    engine.decide_at = engine.t + 99
    engine.tackle_ready[:] = math.inf  # nobody goes in
    own_man.take(engine, {"did": [["pass", "down", 0.0, False, False]]})
    for _ in range(45):
        engine.vel[THEIRS] = 0.0
        engine.step()
    assert engine.pos[ME, 0] < engine.pos[THEIRS, 0]
    assert math.dist(engine.pos[ME], engine.pos[THEIRS]) < 3


def test_the_man_on_the_ball_hears_him_call(world: World) -> None:
    def gets_it(call: str | None) -> int:
        got = 0
        for seed in range(40):
            e = _match(world, seed)
            e.restart, e.t, e.own = None, 100.0, OwnMan(ME, on=True)
            e.pos[MATE], e.pos[ME], e.pos[8] = (55.0, 34.0), (66.0, 44.0), (66.0, 22.0)
            _gives(e, MATE)
            e.facing, e.decide_at = 0.0, e.t + 0.5
            _press(e, *([(call, "down", 0.0)] if call else []), ticks=9)
            got += e.pass_info is not None and e.pass_info.receiver == ME
        return got

    assert gets_it("pass") >= 30 > gets_it(None) + 5


def test_a_call_in_behind_sets_him_off(engine: MatchEngine) -> None:
    _gives(engine, MATE)
    engine.decide_at = engine.t + 9
    _press(engine, ("through", "down", 0.0), ticks=1)
    assert engine.intent[ME] is Intent.IN_BEHIND and engine.seen[(MATE, ME)][1]


def test_a_stick_that_is_nowhere_is_refused(engine: MatchEngine) -> None:
    with pytest.raises(ValueError, match="stick"):
        own_man.take(engine, {"x": math.nan, "y": 0.0})


def test_with_nobodys_hands_on_him_he_plays_as_he_would(world: World) -> None:
    plain, his = _match(world), _match(world)
    his.own = OwnMan(ME)
    for e in (plain, his):
        e.run(max_ticks=6000)
    assert np.array_equal(plain.pos, his.pos) and plain.log == his.log


def _played(world: World, plays: str, seconds: float) -> tuple[PlaySession, float]:
    e = _match(world, 3, record=True)
    s = PlaySession(e, world, world.defs.presentation, 0, ME, plays)
    s.init_message(("A", "B"), 0.0)
    s.apply({"type": "resume"}, 0.0)
    now, shown = 0.0, 0.0
    while now < seconds and not e.finished:
        if s.stage == "on":
            assert s.apply({"type": "pad", "x": math.cos(now), "y": math.sin(now),
                            "sprint": True, "did": []}, now) is None
        message = s.update_message(s.pump(now), now)
        assert message["highlight"] or message["t"] >= shown - 1e-6  # it never goes back
        # What's pressed shows at once: the engine is hardly ahead of the picture (with the ball
        # dead it goes by fast, and it's back in step by the time it's taken).
        if s.stage == "on" and not message["holding"] and e.restart is None:
            assert e.t - message["t"] < 0.35 * max(1.0, s.even.rates[-1])
        # A leg has to be swung for what's coming, so the picture is told of it.
        if s.stage == "on" and "coming" in message and not (e.at_break or e.finished):
            coming = message["coming"]["frames"]
            assert coming and abs(coming[0][0] - e.t - 0.1) < 0.051
        shown = message["t"]
        now += 0.05
    return s, now


def test_a_dead_ball_is_cut_short_and_never_hurried(world: World) -> None:
    e = _match(world, 3, record=True)
    s = PlaySession(e, world, world.defs.presentation, 0, ME, "full")
    s.init_message(("A", "B"), 0.0)
    s.apply({"type": "resume"}, 0.0)
    now, dead, waits, cuts = 0.0, 0.0, [], 0
    while now < 150 and not e.at_break:
        s.apply({"type": "pad", "x": 1.0, "y": 0.0, "did": []}, now)
        message = s.update_message(s.pump(now), now)
        assert message["play_rate"] == s.tempo  # it goes by at one pace, whatever happens
        cuts += message["highlight"]
        if e.restart is not None:
            dead += 0.05
        elif dead:
            waits.append(dead)
            dead = 0.0
        now += 0.05
    assert len(waits) > 5 and cuts > 3
    assert float(np.median(waits)) < 3.5 and max(waits) < 7  # (a goal's celebrated)
    assert e.own is not None and e.own.on


def test_he_goes_where_the_picture_has_him(engine: MatchEngine) -> None:
    for k in range(10):  # across the pitch at 7 m/s, with the picture a little behind the match
        t = engine.t - 0.12
        own_man.take(engine, {"x": 0.0, "y": 1.0, "me": [t, 70.0, 34 + 7 * (t - 99.9), 0.0, 7.0]})
        engine.step()
        assert k == 0 or engine.pos[ME, 1] == pytest.approx(34 + 7 * (engine.t - 99.9), abs=0.05)
    # a word nobody has heard from for a while isn't gone by, and neither is one that's nonsense
    own_man.take(engine, {"x": 0.0, "y": 0.0, "me": [engine.t - 5, 10.0, 10.0, 0.0, 0.0]})
    before = engine.pos[ME].copy()
    engine.step()
    assert math.dist(engine.pos[ME], before) < 1
    own_man.take(engine, {"x": 0.0, "y": 0.0, "me": [engine.t, 10.0, 10.0, 0.0, 0.0]})
    before = engine.pos[ME].copy()
    engine.step()
    assert math.dist(engine.pos[ME], before) <= engine.defs.own_man.legs.most + 1e-6


def test_what_he_is_shown_is_what_is_played(engine: MatchEngine) -> None:
    engine.pos[MATE], engine.pos[7] = (70.0, 48.0), (84.0, 34.0)
    _gives(engine, ME)
    own_man.take(engine, {"x": 0.0, "y": 1.0, "did": []})
    engine.step()
    aim = own_man.aims(engine)
    assert aim is not None and aim.kind == "pass" and aim.to == MATE
    _press(engine, *_taps("pass"), ticks=6, x=0.0, y=1.0)
    info = engine.pass_info
    assert info is not None and info.receiver == aim.to and info.intended is not None
    assert math.dist(info.intended, engine.to_pitch(0, *aim.spot)) < 2.5  # (he has run on since)
    # and a shot, while its button's down
    _gives(engine, ME)
    _press(engine, ("shoot", "down", 0.0), ticks=2, x=1.0, y=0.6)
    aim = own_man.aims(engine)
    assert aim is not None and aim.kind == "shot" and aim.spot[1] > MID_Y


def _shots(world: World, held: float, x: float = 88.0, helped: str = "assisted"
           ) -> list[dict[str, Any]]:
    shots = []
    for seed in range(60):
        e = _match(world, seed)
        e.restart, e.t, e.own = None, 100.0, OwnMan(ME, on=True)
        e.pos[:] = [[20.0, 3.0 + 2.5 * k] for k in range(22)]
        e.pos[11], e.pos[ME] = (LENGTH - 1, MID_Y), (x, MID_Y)
        own_man.helps(e, shooting=helped)
        _gives(e, ME)
        e.facing = 0.0
        _press(e, *_taps("shoot", held), ticks=8, x=1.0, y=0.4)
        shots.append(next(entry for entry in e.log if entry.kind == "shot").data)
    return shots


def test_a_tap_keeps_it_down_and_a_full_bar_puts_it_over(world: World) -> None:
    assert max(shot["aim"][1] for shot in _shots(world, 0.06)) < 1.2
    assert max(shot["aim"][1] for shot in _shots(world, 0.5)) < 2.44
    over = [shot["aim"][1] > 2.44 for shot in _shots(world, 1.0, helped="semi")]
    assert sum(over) > 45
    over = [shot["aim"][1] > 2.44 for shot in _shots(world, 1.0)]
    assert sum(over) < 15  # helped, it's only when he gets it wrong


def test_a_man_in_the_way_blocks_it_and_a_keeper_out_of_reach_does_not_save_it(
        world: World) -> None:
    def outcomes(**at: tuple[float, float]) -> list[str]:
        result = []
        for seed in range(40):
            e = _match(world, seed)
            e.restart, e.t, e.own = None, 100.0, OwnMan(ME, on=True)
            e.pos[:] = [[20.0, 3.0 + 2.5 * k] for k in range(22)]
            e.pos[ME], e.pos[11] = (90.0, MID_Y), at.get("keeper", (LENGTH - 1, MID_Y))
            e.pos[THEIRS] = at.get("man", (20.0, 60.0))
            _gives(e, ME)
            want = own_man.Strike("shoot", 0.3, False, False, 1.0, 0.7, e.t, e.t)
            result.append(own_man._strikes(e, ME, 0, want, False).outcome)
        return result

    assert outcomes(keeper=(LENGTH - 1, MID_Y - 8)).count("goal") > 28  # the other side's open
    assert outcomes(keeper=(LENGTH - 1, MID_Y + 3)).count("goal") < 15  # he's standing there
    assert outcomes(man=(93.0, MID_Y + 0.7)).count("blocked") > 20


def test_he_takes_any_ball_he_can_reach(engine: MatchEngine) -> None:
    got = 0
    for k in range(20):
        engine.pass_info, engine.state, engine.owner = None, "loose", -1
        engine.loose_at, engine.t = engine.t, engine.t + 0.1  # it has only just come loose
        engine.pos[ME] = 70.0, 34.0
        engine.ball[:], engine.ball_v[:] = (66.0, 34.9), (12.0, 0.0)
        engine.ball_z = engine.ball_vz = 0.0
        for _ in range(8):
            engine.step()
            if engine.owner == ME:
                break
        got += engine.owner == ME
        assert k < 20
    assert got >= 18


def test_moments_are_handed_over_after_a_run_up(world: World) -> None:
    s, _ = _played(world, "moments", 90)
    assert s.moment >= 3
    hands = [cmd["on"] for _, cmd in s.log if cmd["type"] == "hands"]
    assert hands[:4] == [True, False, True, False]
    assert s.engine.t > 300  # five minutes gone by: what's between them isn't shown


def test_a_match_he_has_played_can_be_played_again(world: World) -> None:
    s, _ = _played(world, "moments", 60)
    s.finish()
    again = _match(world, 3)
    replay(again, 0, s.log)
    assert again.score == s.engine.score and again.log == s.engine.log


def test_the_whole_match_goes_by_in_real_time(world: World) -> None:
    s, now = _played(world, "full", 30)
    assert s.stage == "on" and 28 < s.engine.t < now + 150
    assert s.state(now)["own"]["plays"] == "full"


def test_short_halves_show_the_whole_match(world: World) -> None:
    e = _match(world)
    assert e.clock_rate == 1.0 and e.lively == 0.0  # nobody else's match is any different
    own_man.short_halves(e, 3)
    assert e.clock_rate == 15.0
    e.run()
    assert e.finished and e.clock.period == 2 and e.minute >= 90
    assert 6 * 60 < e.t < 25 * 60  # six minutes of play, and the ball's time out of it
    assert e.now_played >= 90 * 60  # but he has played the ninety


def test_the_shorter_the_halves_the_livelier(world: World) -> None:
    lively = []
    for minutes in world.defs.own_man.short.halves:
        e = _match(world)
        own_man.short_halves(e, minutes)
        assert e.clock_rate == 45 / minutes
        lively.append(e.lively)
    assert lively == sorted(lively, reverse=True) and lively[0] == 1.0 and lively[-1] < 0.3


def test_his_own_man_has_the_legs_for_a_short_match(world: World) -> None:
    left = []
    for on in (True, False):
        e = _match(world)
        own_man.short_halves(e, 3)
        e.own = OwnMan(ME)
        e.restart = None
        for k in range(300):
            e.own.on = on  # the same running, with and without somebody's hands on him
            e.vel[ME] = 7.0, 0.0
            e.pos[ME] = 40.0 + 0.7 * (k % 20), 10.0
            e.step()
        left.append(float(e.stamina[ME]))
    assert left[0] > left[1]


def test_help_finds_the_man_who_can_be_found(engine: MatchEngine) -> None:
    """Pointing between two: the free one, not the one with a man in the way."""
    engine.pos[MATE], engine.pos[7] = (82.0, 42.0), (82.0, 26.0)
    engine.pos[THEIRS], engine.pos[14] = (76.0, 38.0), (81.0, 41.0)
    _gives(engine, ME)
    own_man.take(engine, {"x": 1.0, "y": 0.1})
    shown = {}
    for much in ("assisted", "semi"):
        own_man.helps(engine, passing=much)
        aim = own_man.aims(engine)
        assert aim is not None
        shown[much] = aim.to
    assert shown == {"assisted": 7, "semi": MATE}


def test_help_goes_over_the_man_in_the_way_and_away_from_his_marker(engine: MatchEngine) -> None:
    engine.pos[MATE] = 70.0, 56.0
    _gives(engine, ME)
    own_man.take(engine, {"x": 0.0, "y": 1.0})
    engine.pos[THEIRS] = 71.5, 56.0
    aim = own_man.aims(engine)
    assert aim is not None and not aim.high and aim.spot[0] <= 70.0
    engine.pos[THEIRS] = 70.0, 45.0
    aim = own_man.aims(engine)
    assert aim is not None and aim.to == MATE and aim.high
    own_man.helps(engine, passing="semi")
    aim = own_man.aims(engine)
    assert aim is not None and not aim.high


def test_by_hand_it_goes_just_where_he_points(engine: MatchEngine) -> None:
    engine.pos[MATE] = 70.0, 56.0
    _gives(engine, ME)
    own_man.helps(engine, passing="manual", shooting="manual")
    own_man.take(engine, {"x": 1.0, "y": 0.0})
    aim = own_man.aims(engine)
    assert aim is not None and aim.spot[1] == pytest.approx(34.0) and aim.spot[0] > 75
    want = own_man.Strike("shoot", 0.3, False, False, 0.7, 0.7, engine.t, engine.t)
    assert own_man._meant(engine, ME, 0, want)[0] > MID_Y + 6  # well wide, as he asked


def test_help_with_a_shot_finds_the_opening(engine: MatchEngine) -> None:
    engine.pos[ME] = 92.0, MID_Y
    _gives(engine, ME)
    want = own_man.Strike("shoot", 0.3, False, False, 1.0, 0.0, engine.t, engine.t)
    for stands, side in ((MID_Y - 2.0, 1), (MID_Y + 2.0, -1)):
        engine.pos[11] = LENGTH - 1, stands
        assert (own_man._meant(engine, ME, 0, want)[0] - MID_Y) * side > 1.0


def test_looking_changes_nothing(engine: MatchEngine) -> None:
    _gives(engine, ME)
    own_man.take(engine, {"x": 1.0, "y": 0.4, "did": [["shoot", "down", 0.0, False, False]]})
    engine.step()
    before = engine.rng.bit_generator.state
    own_man.aims(engine)
    assert engine.rng.bit_generator.state == before


def test_a_tackle_pressed_a_step_too_soon_waits_for_him_to_take_it(engine: MatchEngine) -> None:
    def goes_in(much: str) -> list[str]:
        engine.log.clear()
        engine.tackle_ready[:] = 0.0
        engine.pos[ME], engine.pos[THEIRS] = (70.0, 34.0), (72.8, 34.0)
        engine.vel[:] = 0.0
        _gives(engine, THEIRS)
        assert engine.own is not None
        own_man.helps(engine, defending=much)
        own_man.take(engine, {"did": [["shoot", "down", 0.0, False, False]]})
        for _ in range(8):
            if engine.owner == THEIRS:
                engine.vel[THEIRS] = 0.0
            engine.step()
        return [entry.kind for entry in engine.log if entry.player == ME]

    assert "lunge" in goes_in("manual")
    assert "lunge" not in goes_in("assisted")


def test_nobody_is_helped_in_a_way_there_isnt(engine: MatchEngine) -> None:
    with pytest.raises(ValueError):
        own_man.helps(engine, passing="magic")
    with pytest.raises(ValueError):
        own_man.helps(engine, cooking="semi")
    own_man.helps(engine, passing="manual")
    own_man.hands(engine, True)
    assert engine.own is not None and engine.own.help.passing == "manual"  # he keeps it


def test_where_the_picture_had_him_is_played_again_too(world: World) -> None:
    e = _match(world, 3, record=True)
    s = PlaySession(e, world, world.defs.presentation, 0, ME, "full", tempo="fast",
                    assist={"passing": "semi"})
    s.init_message(("A", "B"), 0.0)
    s.apply({"type": "resume"}, 0.0)
    now = 0.0
    while now < 40:
        t, here = s.shown(now), e.pos[ME]
        pad: dict[str, Any] = {"type": "pad", "x": 0.6, "y": 0.8, "sprint": True, "did": []}
        if own_man.free(e):
            pad["me"] = [t, float(here[0]) + 0.3, float(here[1]) + 0.4, 5.0, 6.0]
        if round(now, 2) % 2 == 0:
            pad["did"] = [["pass", "down", 0.0, False, False], ["pass", "up", 0.2, False, False]]
        s.apply(pad, now)
        s.update_message(s.pump(now), now)
        now = round(now + 0.05, 2)
    s.finish()
    again = _match(world, 3)
    replay(again, 0, s.log)
    assert again.log == s.engine.log and np.array_equal(again.pos, s.engine.pos)


def test_he_is_not_left_to_stand_on_the_ball(engine: MatchEngine) -> None:
    engine.pace[ME] = 0.0
    standing = own_man.dawdles(engine, ME)
    engine.pace[ME] = 6.0
    assert standing > 2 and own_man.dawdles(engine, ME) == 1.0
