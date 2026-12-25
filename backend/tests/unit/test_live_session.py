"""Watching a match: the pace, speed and pauses change how fast you see it, never the match. The
engine runs ahead of the picture, and the viewer is only told what's on screen."""

import json
from collections import deque
from typing import Any

import pytest

from footsim.core.rng import derive_rng
from footsim.match.engine.engine import MatchEngine
from footsim.match.live.session import HIGHLIGHT_TYPES, Hold, LiveSession, replay
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

TICK = 0.05  # the WebSocket loop's cadence, in real seconds


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _engine(world: World, seed: int = 25) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 73)
    away = synthetic_sheet(world.defs, world.picker, 2, 71, formation="4-4-2")
    return MatchEngine(world.defs, home, away, derive_rng(seed, "live"), record=False)


SCORES = 26  # a match with an early goal: the usual one (25) has none


def _session(world: World, seed: int = 25) -> LiveSession:
    return LiveSession(_engine(world, seed), world, world.defs.presentation, user_team=0)


def _play(session: LiveSession, now: float, seconds: float) -> float:
    """Pump the session like the WebSocket loop does for ``seconds`` of real time."""
    end = now + seconds
    while now < end:
        session.pump(now)
        now += TICK
    return now


class Viewer:
    """Watches a session as the web page does: a message every ``TICK``. Whatever a message
    says must belong to the moment on screen."""

    def __init__(self, session: LiveSession, now: float = 0.0) -> None:
        self.session = session
        self.now = now
        self.messages = [session.init_message(("Home", "Away"), now)]
        self.frames: list[list[float]] = list(self.messages[0]["frames"])

    def next(self) -> dict[str, Any]:
        session, now = self.session, self.now
        message = session.update_message(session.pump(now), now)
        t, before = message["t"], self.messages[-1]["t"]
        assert t >= before - 1e-6  # the picture never goes back
        assert all(line["t"] <= t + 1e-6 for line in message.get("feed", []))
        assert sum(message["score"]) == len(self._goals(t))
        assert message["pace"][0][0] <= t + 1e-3 and message["pace"][-1][0] >= t - 1e-3
        for frame in message["frames"]:
            assert message["highlight"] or 0 < frame[0] - self.frames[-1][0] <= 2.05
            self.frames.append(frame)
            message["highlight"] = False
        self.messages.append(message)
        self.now += TICK
        return message

    def watch(self, seconds: float) -> None:
        end = self.now + seconds
        while self.now < end:
            self.next()

    def watch_to_the_whistle(self) -> dict[str, Any]:
        while not (message := self.next())["at_break"] and not message["finished"]:
            assert self.now < 1e5
        return message

    def _goals(self, t: float) -> list[float]:
        return [e.t for e in self.session.engine.log if e.kind == "goal" and e.t <= t + 1e-6]


@pytest.fixture(scope="module")
def seen(world: World) -> Viewer:
    """A whole match watched at 8x, with half-time."""
    session = _session(world)
    viewer = Viewer(session)
    session.apply({"type": "speed", "value": 8}, 0.0)
    session.apply({"type": "resume"}, 0.0)
    assert viewer.watch_to_the_whistle()["at_break"]
    assert session.apply({"type": "start_period"}, viewer.now) is None
    assert viewer.watch_to_the_whistle()["finished"] and session.over(viewer.now)
    return viewer


def test_a_half_takes_about_five_minutes_at_1x(seen: Viewer) -> None:
    session = seen.session
    breaks = [e.t + 0.1 for e in session.engine.log if e.kind == "period"]
    goals = [e.t for e in session.engine.log if e.kind == "goal"]
    for start, end in ((0.0, breaks[0]), (breaks[0], session.engine.t)):
        real = session.planner.pace.seconds(start, end)
        real += session.p.goal_pause * sum(start < t <= end for t in goals)
        assert real == pytest.approx(session.p.real_seconds_per_half, rel=0.15)
    # The same match at 8x takes an eighth of that, but for the goals (and a message at most at
    # each start and whistle).
    held = session.p.goal_pause * len(goals)
    total = session.planner.pace.seconds(0.0, session.engine.t) / 8 + held
    assert seen.now == pytest.approx(total, abs=4 * TICK)


def test_shots_and_set_pieces_are_seen_near_real_time(seen: Viewer) -> None:
    session = seen.session
    pace, rules = session.planner.pace, session.p.pace
    log = session.engine.log
    shots = [e.t for e in log if e.kind == "shot"]
    corners = [e.t for e in log if e.kind == "restart_taken" and e.data["variant"] == "corner"]
    assert shots and corners
    assert all(pace.at(t) <= rules.close + 0.5 for t in shots)
    assert all(pace.at(t) <= rules.action_range[1] + 0.5 for t in corners)
    # ...and the rest of it mostly goes by a lot quicker.
    end = session.engine.t
    assert sum(pace.at(t) > rules.quick_range[0] for t in range(int(end))) > 0.6 * end


def test_a_watched_match_is_the_one_that_would_have_been_played(world: World,
                                                                seen: Viewer) -> None:
    """Neither the pace, the engine's lead, the goal pauses nor the speed changes a thing."""
    headless = _engine(world)
    headless.run()
    watched = seen.session.engine
    assert watched.tick_count == headless.tick_count and watched.score == headless.score
    assert watched.pos.tobytes() == headless.pos.tobytes()
    assert watched.rng.bit_generator.state == headless.rng.bit_generator.state
    assert [(e.t, e.kind, e.player) for e in watched.log] == \
        [(e.t, e.kind, e.player) for e in headless.log]


def test_the_pace_doesnt_depend_on_how_its_watched(world: World, seen: Viewer) -> None:
    """The same match at another speed, in fits and starts, with pauses and highlights."""
    session = _session(world)
    session.apply({"type": "resume"}, 0.0)
    now, k = 0.0, 0
    while k <= 150 or session.planner.final <= 500:  # well past the switch to highlights
        assert now < 600
        now += (0.01, 0.3, 0.05)[k % 3]
        session.pump(now)
        if k % 40 == 10:
            session.apply({"type": "pause"}, now)
            session.apply({"type": "resume"}, now + 5)
            now += 5
        if k == 150:
            session.apply({"type": "mode", "value": "highlights"}, now)
        k += 1
    settled = session.planner.final
    mine, other = session.planner.pace, seen.session.planner.pace
    assert all(mine.at(t / 2) == pytest.approx(other.at(t / 2)) for t in range(int(2 * settled)))


def test_the_viewer_is_told_what_it_needs_in_time(seen: Viewer) -> None:
    """There's always play in hand beyond the picture, and a kick is known before it's seen."""
    for before, message in zip(seen.messages[1:], seen.messages[2:], strict=False):
        if message["frames"] and message["frames"][-1][0] < seen.session.engine.t - 5 \
                and not before["at_break"]:
            assert message["frames"][-1][0] > message["t"] + 0.5


class _Recording(deque[list[float]]):
    """The engine's frame buffer, remembering every frame ever put in it."""

    def __init__(self, maxlen: int | None) -> None:
        super().__init__(maxlen=maxlen)
        self.everything: list[list[float]] = []

    def append(self, frame: list[float]) -> None:
        self.everything.append(frame)
        super().append(frame)


def test_frames_are_limited_for_the_viewer_but_every_touch_is_kept(world: World) -> None:
    """At 8x most frames are skipped, but every frame where the ball changes hands is sent,
    so a pass is seen from the foot that plays it to the one that takes it."""
    session = _session(world)
    frames = session.engine.frames = _Recording(session.engine.frames.maxlen)
    session.apply({"type": "speed", "value": 8}, 0.0)
    session.apply({"type": "resume"}, 0.0)
    sent: list[list[float]] = []
    now = 0.0
    while now < 5.0:
        sent += session.pump(now).frames
        now += TICK
    every = [f for f in frames.everything if f[0] <= session.sent_to]
    touches = [f for prev, f in zip(every, every[1:], strict=False) if f[4] != prev[4]]
    assert touches
    sent_ids = {id(f) for f in sent}
    assert all(id(f) in sent_ids for f in touches)
    assert len(sent) <= 5.0 * session.p.max_frames_per_second * 1.5 + 2 * len(touches)


def test_the_picture_carries_on_through_speed_changes_and_pauses(world: World) -> None:
    """Play-test, 30 Sep: slowing from 8x to 1x made the picture jump 13-18 match seconds ahead.
    The timeline restarted from where the engine had got to, which runs ahead of the screen,
    instead of from the moment on screen."""
    session = _session(world)  # no goal, which would hold the picture, in the first minutes
    session.apply({"type": "resume"}, 0.0)
    now = _play(session, 0.0, 3.0)
    for cmd in ({"type": "speed", "value": 8}, {"type": "speed", "value": 1},
                {"type": "pause"}, {"type": "resume"}, {"type": "speed", "value": 4},
                {"type": "speed", "value": 0.5}, {"type": "speed", "value": 2}):
        before = session.shown(now)
        assert session.apply(cmd, now) is None
        assert session.shown(now) == pytest.approx(before)  # no jump
        start, began = session.shown(now), now
        now = _play(session, now, 2.0)
        moved = 0.0 if session.paused else (now - began) * session.speed  # real seconds at 1x
        assert session.planner.pace.seconds(start, session.shown(now)) == pytest.approx(
            moved, abs=0.01)


def test_the_picture_waits_for_an_engine_that_falls_behind(world: World) -> None:
    """The computer was asleep for a minute: the match carries on from where it was."""
    session = _session(world)
    session.apply({"type": "resume"}, 0.0)
    now = _play(session, 0.0, 2.0)
    session.pump(now + 60)
    assert session.shown(now + 60) - session.shown(now) < 60
    before = session.shown(now + 60)
    _play(session, now + 60, 1.0)
    assert 0 < session.shown(now + 61) - before < 40


def test_pause_stops_the_match_and_resume_does_not_jump(world: World) -> None:
    session = _session(world)
    session.apply({"type": "resume"}, 0.0)
    now = _play(session, 0.0, 2.0)
    session.apply({"type": "pause"}, now)
    frozen, shown = session.engine.t, session.shown(now)
    assert session.pump(now + 60).frames == [] and session.engine.t == frozen
    session.apply({"type": "resume"}, now + 60)  # a minute later in real time
    later = _play(session, now + 60, 1.0)
    assert session.planner.pace.seconds(shown, session.shown(later)) == pytest.approx(
        later - now - 60, abs=0.01)


def test_unknown_speed_is_refused(world: World) -> None:
    session = _session(world)
    assert session.apply({"type": "speed", "value": 64}, 0.0) is not None
    assert session.speed == 1


def test_speed_changes_and_half_time_changes_replay_exactly(world: World) -> None:
    watched = _session(world)
    watched.apply({"type": "resume"}, 0.0)
    now = _play(watched, 0.0, 10.0)
    watched.apply({"type": "speed", "value": 8}, now)
    watched.apply({"type": "instruction", "key": "pressing", "value": "high"}, now)
    while not watched.state(now)["at_break"]:
        # The engine gets to the break first: until the picture does, the match can be paused.
        if watched.engine.at_break and len(watched.log) == 1:
            assert watched.apply({"type": "start_period"}, now) is not None
            assert watched.apply({"type": "pause"}, now) is None
            assert watched.apply({"type": "instruction", "key": "pressing", "value": "low"},
                                 now) is None
            assert watched.apply({"type": "resume"}, now) is None
        watched.pump(now)
        now += TICK
    watched.pump(now)
    assert watched.paused  # half-time stops playback
    assert watched.apply({"type": "resume"}, now) is not None
    assert watched.apply({"type": "formation", "key": "4-2-3-1"}, now) is None
    assert watched.apply({"type": "start_period"}, now) is None
    assert watched.engine.period == 2 and not watched.paused
    now = _play(watched, now, 2.0)
    watched.apply({"type": "speed", "value": 0.5}, now)
    now = _play(watched, now, 2.0)
    watched.finish()

    replayed = _engine(world)
    replay(replayed, 0, watched.log)
    assert replayed.finished and watched.engine.finished
    assert replayed.tick_count == watched.engine.tick_count
    assert replayed.score == watched.engine.score
    assert replayed.pos.tobytes() == watched.engine.pos.tobytes()
    assert [(s.shots, s.passes, s.fouls) for s in replayed.stats] == \
        [(s.shots, s.passes, s.fouls) for s in watched.engine.stats]


def test_the_assistant_can_take_over_the_users_tactics(world: World) -> None:
    home = synthetic_sheet(world.defs, world.picker, 1, 73)
    away = synthetic_sheet(world.defs, world.picker, 2, 71, formation="4-4-2")
    engine = MatchEngine(world.defs, home, away, derive_rng(25, "live"), record=False,
                         ai_manager=(False, True))  # as in a career: the user manages his side
    session = LiveSession(engine, world, world.defs.presentation, user_team=0)
    assert session.init_message(("Home", "Away"), 0.0)["ai_manager"] == [False, True]
    assert session.apply({"type": "assistant", "value": True}, 0.0) is None
    session.apply({"type": "resume"}, 0.0)
    pump = session.pump(0.5)
    assert session.update_message(pump, 0.5)["ai_manager"] == [True, True]
    assert session.apply({"type": "assistant", "value": False}, 1.0) is None
    assert engine.ai_manager == [False, True]
    assert [cmd["type"] for _, cmd in session.log] == ["assistant", "assistant"]


def test_the_debug_overlay_shows_intentions_without_changing_the_match(world: World) -> None:
    watched, plain = _session(world), _session(world)
    assert watched.apply({"type": "debug", "value": True}, 0.0) is None
    snapshots = []
    for session in (watched, plain):
        session.apply({"type": "resume"}, 0.0)
        now = 0.0
        while now < 5.0:  # an update per pump, as the WebSocket loop sends them
            message = session.update_message(session.pump(now), now)
            json.dumps(message, allow_nan=False)  # what the socket sends must be valid JSON
            if "debug" in message:
                snapshots.append(message["debug"])
            now += TICK
    assert snapshots and len(snapshots[-1]["targets"]) == 44
    assert snapshots[-1]["decision"] is not None
    assert all({"phase", "back", "front", "pressers"} <= set(team)
               for team in snapshots[-1]["teams"])
    assert [s["t"] for s in snapshots] == sorted(s["t"] for s in snapshots)
    assert watched.engine.tick_count == plain.engine.tick_count
    assert watched.engine.pos.tobytes() == plain.engine.pos.tobytes()  # nothing read back
    assert (watched.engine.rng.bit_generator.state == plain.engine.rng.bit_generator.state)


def _first_goal(session: LiveSession, now: float) -> tuple[float, Hold]:
    """Pump at 8x until the engine has scored; returns the real time and the goal's hold."""
    session.apply({"type": "speed", "value": 8}, now)
    session.apply({"type": "resume"}, now)
    while not session.holds:
        session.pump(now)
        now += TICK
        if session.state(now)["at_break"]:
            session.apply({"type": "start_period"}, now)
        assert not session.engine.finished, "no goal in this match"
    return now, session.holds[0]


def test_a_goal_holds_the_picture_while_the_scorer_is_shown(world: World) -> None:
    """Play-test, 30 Sep: the user wants a pause and a banner at each goal, so it can't be
    missed at any speed."""
    session = _session(world, SCORES)
    now, hold = _first_goal(session, 0.0)
    goal_t = hold.t
    pause = session.p.goal_pause
    # The engine runs ahead, so the hold is known before the picture gets there, but the viewer
    # isn't told the score.
    assert session.shown(now) < goal_t
    assert session.state(now)["score"] == [0, 0]
    while session.shown(now) < goal_t:
        session.pump(now)
        now += TICK
    reached = now
    info = session.state(now)["holding"]
    assert info is not None and info["scorer"] and info["team"] in (0, 1)
    assert info["score"][info["team"]] >= 1 and session.state(now)["score"] == info["score"]
    while now < reached + pause - 2 * TICK:  # the picture stays on the goal...
        session.pump(now)
        assert session.shown(now) == pytest.approx(goal_t)
        now += TICK
    _play(session, now, 1.0)  # ...and then carries on
    assert session.shown(now + 1.0) > goal_t + 10
    assert session.state(now + 1.0)["holding"] is None


def test_a_goal_with_the_last_kick_is_seen_before_the_match_is_over(world: World) -> None:
    session = _session(world)
    viewer = Viewer(session)
    session.apply({"type": "resume"}, 0.0)
    viewer.watch(1.0)
    # As if it went in just before the whistle, with the engine already done.
    session.engine.finished = True
    session.planner.finish(session.engine.t)
    session.holds.append(Hold(session.engine.t - 0.1, session.p.goal_pause, {"scorer": "Him"}))
    held = 0.0
    while not session.over(viewer.now):
        message = session.update_message(session.pump(viewer.now), viewer.now)
        assert not message["finished"]
        held += TICK if message["holding"] else 0
        viewer.now += TICK
        assert viewer.now < 60
    assert held == pytest.approx(session.p.goal_pause, abs=2 * TICK)


def test_what_the_user_does_shows_at_once(world: World) -> None:
    """The engine is ahead of the picture, and the match may be paused: the user's own choices
    can't wait for the picture to get there. Who's on the pitch does."""
    session = _session(world)
    viewer = Viewer(session)
    session.apply({"type": "resume"}, 0.0)
    viewer.watch(4.0)
    engine = session.engine
    team = [engine.players[int(i)] for i in engine.team_indices(0)]
    first, second = team[2].player_id, team[7].player_id
    before = {p["player_id"]: p["slot"] for p in session.scenes.now["status"]["players"]}
    assert engine.t > session.shown(viewer.now) + 5
    for cmd in ({"type": "instruction", "key": "mentality", "value": "attacking"},
                {"type": "swap", "a": first, "b": second}):
        assert session.apply(cmd, viewer.now) is None
    message = viewer.next()
    assert message["instructions"][0]["mentality"] == "attacking"
    slots = {p["player_id"]: p["slot"] for p in message["status"]["players"]}
    assert (slots[first], slots[second]) == (before[second], before[first])
    # A substitution made with the ball dead: the engine makes it now, the viewer sees it later.
    while not engine.ball_dead or engine.t < session.shown(viewer.now) + 5:
        viewer.next()
    off, on = team[9].player_id, engine.bench[0][0].player_id
    assert session.apply({"type": "sub", "out": off, "in": on}, viewer.now) is None
    assert engine._on_pitch(0, on) is not None
    made_at = engine.t
    message = viewer.next()
    assert [(w["out"], w["in"]) for w in message["pending_subs"][0]] == [(off, on)]
    assert message["pending_subs"][0][0]["roles"] and message["subs_left"][0] == 4
    while message["pending_subs"][0]:
        assert message["t"] < made_at
        message = viewer.next()
    assert on in {p["player_id"] for p in message["lineup"]} and message["t"] >= made_at - 0.1


def test_a_reloaded_page_finds_the_match_where_it_was(world: World) -> None:
    """Review, 22 Dec: a reload showed an invented line-up, since the frames had been sent."""
    session = _session(world)
    start = session.init_message(("Home", "Away"), 0.0)
    assert start["frames"] and start["frames"][0][0] == 0.0  # everyone in place for kick-off
    viewer = Viewer(session)
    session.apply({"type": "resume"}, 0.0)
    viewer.watch(6.0)
    session.pause(viewer.now)
    init = session.init_message(("Home", "Away"), viewer.now)
    t = init["t"]
    assert t == pytest.approx(session.shown(viewer.now), abs=0.001)
    times = [f[0] for f in init["frames"]]
    assert times[0] <= t <= times[-1] and max(
        b - a for a, b in zip(times, times[1:], strict=False)) < 0.11
    assert init["clock"]["elapsed"] == pytest.approx(t, abs=0.01)
    assert all(line["t"] <= t for line in init["feed"])
    early = [a["k"] for a in init["actions"] if a["t"] < times[0] - 1.01]
    assert init["actions"] and early in ([], ["restart"])  # the one play's waiting for
    # The page then gets what follows, once.
    again = Viewer(session, viewer.now)
    session.apply({"type": "resume"}, viewer.now)
    again.watch(2.0)
    assert len(again.frames) == len({f[0] for f in again.frames})


def test_highlights_show_what_led_up_to_them_and_nothing_else(world: World) -> None:
    session = _session(world)
    viewer = Viewer(session)
    session.apply({"type": "mode", "value": "highlights"}, 0.0)
    session.apply({"type": "resume"}, 0.0)
    message = viewer.watch_to_the_whistle()
    assert message["at_break"]
    times = [f[0] for f in viewer.frames[1:]]
    wanted = [line["t"] for line in session.engine.feed if line["type"] in HIGHLIGHT_TYPES]
    assert wanted
    p = session.p
    for t in wanted:
        around = [x for x in times if t - p.highlight_before <= x <= t + 1]
        assert around[0] <= t - p.highlight_before + 0.5 or around[0] < 1
        assert max(b - a for a, b in zip(around, around[1:], strict=False)) < 0.6
    near = [*wanted, session.engine.t]
    assert all(any(t - p.highlight_before - 0.2 <= x <= t + p.highlight_after + 0.2 for t in near)
               for x in times)
    # Nothing is quicker than a highlight should be, and all of it is over quickly.
    assert all(m["play_rate"] <= p.highlight_rate + 1e-6 for m in viewer.messages[2:-1])
    assert viewer.now < 0.7 * p.real_seconds_per_half
    assert len([line for m in viewer.messages for line in m.get("feed", [])]) == len(
        session.engine.feed)  # the commentary tells the rest


def test_back_to_the_full_match_while_looking_for_a_highlight(world: World) -> None:
    """Review, 22 Dec: the picture froze, as the engine had gone on without it."""
    session = _session(world)
    viewer = Viewer(session)
    session.apply({"type": "mode", "value": "highlights"}, 0.0)
    session.apply({"type": "resume"}, 0.0)
    while session.engine.t < viewer.messages[-1]["t"] + 100:  # it has begun looking
        viewer.next()
    reached = session.engine.t
    assert session.apply({"type": "mode", "value": "full"}, viewer.now) is None
    first = viewer.next()
    assert first["frames"] and reached - first["t"] < 20
    start, began = first["t"], viewer.now
    viewer.watch(2.0)
    assert session.planner.pace.seconds(start, viewer.messages[-1]["t"]) == pytest.approx(
        viewer.now - began, abs=0.1)


def test_two_players_can_swap_positions_and_the_match_replays_exactly(world: World) -> None:
    """The user's position swap is an input like a substitution: no one jumps, a goalkeeper
    stays in goal, and the same inputs give the same match."""
    watched = _session(world)
    watched.apply({"type": "resume"}, 0.0)
    now = _play(watched, 0.0, 5.0)
    engine = watched.engine
    outfield = [engine.players[int(i)] for i in engine.team_indices(0)
                if engine.position[int(i)] != "GK"]
    first, second = outfield[0], outfield[-1]
    where = {sp.player_id: (engine.slot[i], engine.position[i])
             for i, sp in enumerate(engine.players) if sp.player_id in (first.player_id,
                                                                         second.player_id)}
    keeper = next(sp for i, sp in enumerate(engine.players)
                  if engine.team_of[i] == 0 and engine.position[i] == "GK")
    before = engine.pos.copy()
    assert watched.apply({"type": "swap", "a": keeper.player_id, "b": first.player_id},
                         now) is not None
    assert watched.apply({"type": "swap", "a": first.player_id, "b": first.player_id},
                         now) is not None
    assert watched.apply({"type": "swap", "a": first.player_id, "b": second.player_id},
                         now) is None
    assert engine.pos.tobytes() == before.tobytes()  # nobody was moved
    now_where = {sp.player_id: (engine.slot[i], engine.position[i])
                 for i, sp in enumerate(engine.players) if sp.player_id in where}
    assert now_where[first.player_id] == where[second.player_id]
    assert now_where[second.player_id] == where[first.player_id]
    status = {p["player_id"]: p for p in watched.status()["players"]}
    assert status[first.player_id]["slot"] == where[second.player_id][0]
    now = _play(watched, now, 5.0)
    watched.finish()

    replayed = _engine(world)
    replay(replayed, 0, watched.log)
    assert replayed.tick_count == watched.engine.tick_count
    assert replayed.score == watched.engine.score
    assert replayed.pos.tobytes() == watched.engine.pos.tobytes()
    assert [cmd["type"] for _, cmd in watched.log] == ["swap"]  # the refused ones aren't logged


def test_the_init_message_carries_each_formations_slots(world: World) -> None:
    init = _session(world).init_message(("Home", "Away"), 0.0)
    shape = next(f for f in init["formations"] if f["key"] == "4-3-3")
    assert len(shape["slots"]) == 11 and {"id", "position", "x", "y"} <= set(shape["slots"][0])


def _replays(watched: LiveSession, world: World) -> None:
    replayed = _engine(world)
    replay(replayed, 0, watched.log)
    assert replayed.tick_count == watched.engine.tick_count
    assert replayed.score == watched.engine.score
    assert replayed.pos.tobytes() == watched.engine.pos.tobytes()


def test_a_substitution_chosen_while_paused_can_be_taken_back(world: World) -> None:
    """Play-test, 9 Oct: a change made with the match paused couldn't be undone. Now it's kept
    aside until play goes on: it can be called off or given a role, then it's made and logged."""
    watched = _session(world)
    watched.apply({"type": "resume"}, 0.0)
    now = _play(watched, 0.0, 5.0)
    watched.apply({"type": "pause"}, now)
    engine = watched.engine
    off = next(engine.players[int(i)] for i in engine.team_indices(0)
               if engine.position[int(i)] != "GK")
    first, second = engine.bench[0][0], engine.bench[0][1]
    assert watched.apply({"type": "sub", "out": off.player_id, "in": first.player_id},
                         now) is None
    assert engine.subs_used[0] == 0 and engine.players[engine._on_pitch(0, off.player_id)] is off
    waiting = watched.state(now)["pending_subs"][0]
    assert [(w["out"], w["in"], w["staged"]) for w in waiting] == \
        [(off.player_id, first.player_id, True)]
    assert waiting[0]["roles"] and watched.state(now)["subs_left"][0] == 4
    # Changed their mind: call it off, and bring the other one on in another role.
    assert watched.apply({"type": "cancel_sub", "out": off.player_id}, now) is None
    assert watched.state(now)["pending_subs"][0] == [] and watched.state(now)["subs_left"][0] == 5
    assert watched.apply({"type": "sub", "out": off.player_id, "in": second.player_id},
                         now) is None
    role = watched.state(now)["pending_subs"][0][0]["roles"][-1]["key"]
    assert watched.apply({"type": "role", "player": second.player_id, "role": role}, now) is None
    assert watched.apply({"type": "role", "player": second.player_id, "role": "goalkeeper"},
                         now) is not None
    assert watched.log == []  # nothing has happened to the match yet
    watched.apply({"type": "resume"}, now)
    assert [cmd["type"] for _, cmd in watched.log] == ["sub"]
    now = _play(watched, now, 20.0)  # long enough for a stoppage
    index = engine._on_pitch(0, second.player_id)
    assert index is not None and engine.role[index].key == role
    watched.finish()
    _replays(watched, world)


def test_a_player_fills_the_slot_a_red_card_left_and_roles_change(world: World) -> None:
    """Play-test, 9 Oct: after a red card the user couldn't move a player into the empty
    centre-back slot."""
    watched = _session(world)
    watched.apply({"type": "resume"}, 0.0)
    now = _play(watched, 0.0, 3.0)
    engine = watched.engine
    team = [int(i) for i in engine.team_indices(0)]
    back = next(i for i in team if engine.position[i] == "CB")
    gone_slot = engine.slot[back]
    engine.send_off(back, "test")
    vacant = watched.status()["vacant_slots"]
    assert [v["id"] for v in vacant] == [gone_slot]
    mover = next(i for i in team if engine.group[i].value in ("CM", "DM"))
    mover_id, old_slot = engine.players[mover].player_id, engine.slot[mover]
    keeper = next(i for i in team if engine.position[i] == "GK")
    assert watched.apply({"type": "move", "player": engine.players[keeper].player_id,
                          "slot": gone_slot}, now) is not None
    assert watched.apply({"type": "move", "player": mover_id, "slot": gone_slot}, now) is None
    assert engine.slot[mover] == gone_slot and engine.position[mover] == "CB"
    assert [v["id"] for v in watched.status()["vacant_slots"]] == [old_slot]
    options = next(p for p in watched.status()["players"] if p["player_id"] == mover_id)["roles"]
    assert all(o["key"] in world.defs.roles for o in options)
    assert watched.apply({"type": "role", "player": mover_id, "role": options[-1]["key"]},
                         now) is None
    assert engine.role[mover].key == options[-1]["key"]
    now = _play(watched, now, 5.0)
    watched.finish()
    assert [cmd["type"] for _, cmd in watched.log] == ["move", "role"]


def test_quiet_play_need_not_be_hurried_through(world: World, seen: Viewer) -> None:
    """The same match, plan and slow stretches, without the quick ones."""
    gentle, usual = seen.session.planner.gentle, seen.session.planner.pace
    most, end = seen.session.p.pace.gentle, seen.session.engine.t
    assert gentle.times[-1] == pytest.approx(usual.times[-1])
    for t in range(int(end)):
        assert gentle.at(t) <= min(usual.at(t), most) + 0.01
    half = seen.session.engine.clock.regulation
    assert 7 * 60 < gentle.seconds(0.0, half) < 11 * 60

    session = _session(world)
    session.apply({"type": "resume"}, 0.0)
    now = _play(session, 0.0, 20.0)
    before = session.shown(now)
    assert session.apply({"type": "gentle", "value": True}, now) is None
    assert session.state(now)["gentle"] and session.shown(now) == pytest.approx(before, abs=0.01)
    after = _play(session, now, 60.0)
    assert session.shown(after) - before <= 60.2 * most
    assert max(rate for _, rate in session.state(after)["pace"]) <= most


def test_a_viewer_who_joins_while_a_set_piece_waits_is_told_about_it(world: World) -> None:
    """25 Dec: opened or come back to in the middle of a corner, everyone stood stock still."""
    session = _session(world)
    session.apply({"type": "resume"}, 0.0)
    now, seen = 0.0, {True: 0, False: 0}
    while min(seen.values()) < 3 and now < 120:
        now = _play(session, now, 0.5)
        actions = session.init_message(("Home", "Away"), now)["actions"]
        first = session.past[0][0] - session.p.actions_before if session.past else 0.0
        before = [e for e in session.engine.log if e.t < first - 0.01
                  and e.kind in ("restart", "restart_taken")]
        waits = bool(before) and before[-1].kind == "restart"
        assert [a["t"] for a in actions if a["t"] < first - 0.01] == (
            [before[-1].t] if waits else [])
        seen[waits] += 1
    assert min(seen.values()) >= 3
