"""A watched match: the engine plus playback, with no web framework in sight.

The engine only knows simulation time. LiveSession maps it onto the viewer's real time: at 1x a
45-minute half takes about ``real_seconds_per_half`` (5 minutes), at 2x half that, and so on
(data/config/match/presentation.yaml). It doesn't go by evenly: near real time in attacks,
quickly between (match/live/pace.py). None of that changes the match, only how it's seen: the
engine runs the same ticks in the same order at any speed, and highlights mode just doesn't show
all of them.

One timeline says what the viewer should be showing (``shown``). Pausing, resuming and changing
speed or mode carry on from the moment on screen, so the picture never jumps. At a goal the
timeline holds still for ``goal_pause`` real seconds, at any speed, while the viewer shows who
scored. The viewer gets the pace with each message and follows the same timeline by itself.

The engine runs some match seconds ahead of the picture, so that it can slow down before
something happens. The viewer is only told about the moment on screen (match/live/scenes.py), and
half-time and the final whistle come when the picture gets to them.

Commands that do change the match (formation, instructions, substitutions, positions and
roles, starting the next period) are applied between two ticks and logged with that tick, so a
watched match can be replayed exactly with ``replay``.

Substitutions chosen while the match is paused (or at a break) are only staged: the viewer
can change their mind (``cancel_sub``) or pick the newcomer's role until play goes on, when
they're applied and logged like any other command.
"""

import math
from bisect import bisect_right
from collections import deque
from dataclasses import dataclass
from typing import Any

import numpy as np

from footsim.defs.match import PresentationDef
from footsim.match.engine import own_man
from footsim.match.engine.clock import MatchClock
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.pitch import LENGTH, MID_Y
from footsim.match.engine.state import MAX_SUBS
from footsim.match.live.actions import viewer_actions
from footsim.match.live.kits import match_kits
from footsim.match.live.pace import Pace, PacePlanner
from footsim.match.live.scenes import Scenes
from footsim.world.context import World

HIGHLIGHT_TYPES = frozenset({"goal", "shot", "penalty", "red", "shootout_kick", "shootout"})
# What moves the stats or somebody's rating enough to look at them at once.
STIRRING = frozenset({"shot", "save", "goal", "foul", "sub", "injury", "period", "pen_over"})
MATCH_COMMANDS = frozenset({"formation", "instruction", "sub", "auto_subs", "assistant",
                            "start_period", "swap", "move", "role", "cancel_sub"})
MAX_TICKS_PER_PUMP = 3000  # never hold the event loop for long, even after falling behind
SKIP_TICKS = 600  # highlights mode: most match time skipped in one go (60 s)
STATUS_EVERY = 1.0  # real seconds between player status updates
STATS_EVERY = 0.5  # real seconds between team stats updates
FURTHEST = 2.0  # match seconds between two frames sent, at most: the viewer draws the way between
KEPT = 1.5  # match seconds of play kept behind the picture, for a viewer that starts again
EPS = 1e-6

Command = dict[str, Any]


def apply_command(engine: MatchEngine, team: int, cmd: Command) -> None:
    """Change the match for ``team`` (raises ValueError on an invalid command)."""
    kind = cmd.get("type")
    if kind == "formation":
        engine.set_formation(team, str(cmd["key"]))
    elif kind == "instruction":
        engine.set_instruction(team, str(cmd["key"]), str(cmd["value"]))
    elif kind == "sub":
        role = cmd.get("role")
        engine.substitute(team, int(cmd["out"]), int(cmd["in"]),
                          str(role) if role is not None else None)
    elif kind == "cancel_sub":
        engine.cancel_substitution(team, int(cmd["out"]))
    elif kind == "swap":
        engine.swap_positions(team, int(cmd["a"]), int(cmd["b"]))
    elif kind == "move":
        engine.move_to_slot(team, int(cmd["player"]), str(cmd["slot"]))
    elif kind == "role":
        engine.set_role(team, int(cmd["player"]), str(cmd["role"]))
    elif kind == "auto_subs":
        engine.auto_subs[team] = bool(cmd.get("value"))
    elif kind == "assistant":
        engine.set_ai_manager(team, bool(cmd.get("value")))
    elif kind == "start_period":
        engine.start_next_period()
    elif kind == "tempo":  # so many times life
        own_man.quicken(engine, engine.defs.own_man.tempo.of(str(cmd["name"])))
    elif kind == "halves":  # in short ones, as many real minutes long
        own_man.short_halves(engine, float(cmd["minutes"]))
    elif kind == "own":  # somebody has come to play this man himself (match/live/play.py)...
        engine.own = own_man.OwnMan(int(cmd["player"]))
    elif kind == "assist":  # ...says how much he's to be helped...
        own_man.helps(engine, **{k: str(v) for k, v in cmd.items() if k not in ("type", "cmd_id")})
    elif kind == "hands":  # ...takes him over, or lets him play on by himself...
        own_man.hands(engine, bool(cmd["on"]))
    elif kind == "pad":  # ...and this is what he pressed
        own_man.take(engine, cmd)
    else:
        raise ValueError(f"unknown match command {kind!r}")


def replay(engine: MatchEngine, team: int, log: list[tuple[int, Command]]) -> None:
    """Play a match headless, applying a watched match's logged commands at the same ticks.
    Given the same inputs and seed, the result is the one the viewer saw."""
    engine.hold_at_breaks = True
    for tick, cmd in log:
        while engine.tick_count < tick and not engine.finished:
            if engine.at_break:
                raise RuntimeError(f"replay reached a break before tick {tick}")
            engine.step()
        apply_command(engine, team, cmd)
    engine.hold_at_breaks = False
    engine.run()


@dataclass
class Pump:
    frames: list[list[float]]
    highlight: bool = False  # the picture has jumped to another part of the match


@dataclass
class Hold:
    """The picture stops on a moment of the match for a while (a goal), whatever the speed."""

    t: float  # the match time it stops on
    seconds: float  # real seconds it stays there (what's left, once it has started)
    info: dict[str, Any]  # what the viewer shows meanwhile


@dataclass
class Clip:
    """Highlights mode: the part of the match being shown."""

    end: float
    pace: Pace


class LiveSession:
    def __init__(self, engine: MatchEngine, world: World, presentation: PresentationDef,
                 user_team: int, venue: dict[str, Any] | None = None) -> None:
        engine.hold_at_breaks = True
        engine.record = True
        self.engine = engine
        self.world = world
        self.p = presentation
        self.user_team = user_team
        # The ground, for the viewer to draw: its name (or None) and size, 0 a park, 1 the
        # biggest in the world.
        self.venue = venue or {"name": None, "size": 0.4}
        self.speed = float(presentation.default_speed)
        self.paused = True
        self.mode = "full"  # full | highlights
        self.gentle = False  # without the quick stretches between attacks (pace.gentle)
        self.debug = False  # send the engine's debug snapshot with each update
        self.anchor_sim = engine.t  # the match time on screen at real time anchor_wall
        self.anchor_wall = 0.0
        self.planner = PacePlanner(presentation.pace, presentation.real_seconds_per_half)
        self.planner.start(engine.t, engine.clock.regulation)
        self.holds: list[Hold] = []
        self.clip: Clip | None = None
        self.highlights: list[float] = []  # when each thing worth showing in highlights happened
        self.jumped = False  # the picture has just jumped, and the viewer hasn't been told
        self.heard = len(engine.log)  # engine events and commentary already looked at
        self.lines = len(engine.feed)
        self.names = {sp.player_id: sp.player.name for sheet in engine.sheets
                      for sp in [*sheet.starters, *sheet.bench]}
        self.log: list[tuple[int, Command]] = []
        self.scenes = Scenes(engine, world, user_team)
        # The play: what's still to be sent, and what has been (kept while it's near the picture).
        self.tape: deque[list[float]] = deque()
        self.past: deque[list[float]] = deque([self._frame_now()])
        self.last_sent = engine.t  # the last frame picked to be sent, and the ball's owner in it
        self.last_owner = -2.0
        self.sent_to = engine.t  # everything up to here has been sent
        self.feed_sent = 0
        self.actions_sent = 0  # engine events already sent as actions
        self.last_status = -99.0
        self.last_stats = -99.0
        self.staged: list[Command] = []  # substitutions chosen while paused, not yet made

    # --- time ----------------------------------------------------------------------------

    @property
    def compression(self) -> float:
        """Match seconds per real second at 1x, on average (9 when a half takes 5 minutes)."""
        return 45 * 60 / self.p.real_seconds_per_half

    @property
    def rate(self) -> float:
        return self.compression * self.speed

    def play_rate(self, now: float) -> float:
        """Match seconds per real second on screen at real time ``now``."""
        return self.pace.at(self.shown(now)) * self.speed

    @property
    def pace(self) -> Pace:
        if self.clip is not None:
            return self.clip.pace
        return self.planner.gentle if self.gentle else self.planner.pace

    @property
    def ready(self) -> float:
        """How far the picture can go: the pace is settled up to here."""
        final = self.planner.final
        return min(final, self.clip.end) if self.clip is not None else final

    def _timeline(self, now: float) -> tuple[float, Hold | None, float]:
        """Where the picture is at real time ``now``: the match time on screen (before
        clamping to what's ready), the hold it's stopped on if any, and that hold's real
        seconds left. It stands still while paused."""
        t, pace = self.anchor_sim, self.pace
        ahead = [h for h in self.holds if t <= h.t <= self.ready + EPS]
        if self.paused:
            hold = next((h for h in ahead if h.t == t), None)
            return t, hold, hold.seconds if hold is not None else 0.0
        budget = max(0.0, now - self.anchor_wall)  # real seconds since the anchor
        for hold in ahead:
            reach = pace.seconds(t, hold.t) / self.speed
            if budget < reach:
                break
            budget -= reach
            t = hold.t
            if budget < hold.seconds:
                return t, hold, hold.seconds - budget
            budget -= hold.seconds
        return pace.after(t, budget * self.speed), None, 0.0

    def shown(self, now: float) -> float:
        """The match time the viewer should be showing at real time ``now``."""
        return min(self._timeline(now)[0], max(self.anchor_sim, self.ready))

    def _reanchor(self, now: float) -> None:
        """Carry on from the moment on screen. A hold under way keeps only the time it has
        left."""
        t, hold, left = self._timeline(now)
        if hold is not None:
            hold.seconds = left
        self.holds = [h for h in self.holds if h.t > t or h is hold]
        self.anchor_sim = min(t, max(self.anchor_sim, self.ready))
        self.anchor_wall = now

    def pause(self, now: float) -> None:
        """Stop the picture on the moment it's showing."""
        if not self.paused:
            self._reanchor(now)
        self.paused = True

    def whistled(self, now: float) -> bool:
        """The picture has got to the end of the period (or of the match)."""
        if not self._stopped:
            return False
        t, hold, _ = self._timeline(now)
        return hold is None and t >= self.engine.t - EPS

    def over(self, now: float) -> bool:
        """The viewer has seen the final whistle."""
        return self.engine.finished and self.whistled(now)

    @property
    def _stopped(self) -> bool:
        return self.engine.at_break or self.engine.finished

    # --- commands --------------------------------------------------------------------------

    def apply(self, cmd: Command, now: float) -> str | None:
        """Apply a viewer command. Returns an error message, or None."""
        kind = cmd.get("type")
        engine = self.engine
        try:
            if kind == "pause":
                self.pause(now)
            elif kind == "resume":
                if self.whistled(now):
                    return "start the next period first"
                self._make_staged()
                self._reanchor(now)
                self.paused = False
            elif kind == "speed":
                value = float(cmd.get("value", self.p.default_speed))
                if value not in self.p.speeds:
                    return f"speed must be one of {self.p.speeds}"
                self._reanchor(now)
                self.speed = value
            elif kind == "gentle":
                self._reanchor(now)
                self.gentle = bool(cmd.get("value"))
            elif kind == "debug":  # the viewer's overlay: doesn't change the match
                self.debug = engine.debug = bool(cmd.get("value"))
                engine.shape_debug = [{}, {}]
                engine.decision_debug = None
            elif kind == "mode":
                self._set_mode("highlights" if cmd.get("value") == "highlights" else "full", now)
            elif kind in MATCH_COMMANDS:
                if engine.finished:
                    return "the match is over"
                if self._stage(cmd):
                    return None
                if kind == "start_period":
                    if not self.whistled(now):
                        return "this period isn't over yet"
                    self._make_staged()
                apply_command(engine, self.user_team, cmd)
                self.log.append((engine.tick_count,
                                 {k: v for k, v in cmd.items() if k != "cmd_id"}))
                if kind == "start_period":
                    self._kick_off(now)
                else:
                    self.scenes.told()
            else:
                return f"unknown command {kind!r}"
        except (ValueError, KeyError, TypeError) as exc:
            return str(exc)
        return None

    def _kick_off(self, now: float) -> None:
        engine = self.engine
        self.planner.start(engine.t, engine.clock.regulation, engine.shootout is not None)
        self.clip = None
        self.anchor_sim, self.anchor_wall = engine.t, now
        self.paused = False
        self.scenes.note(engine.t)
        self.scenes.reach(engine.t)

    def _set_mode(self, mode: str, now: float) -> None:
        self._reanchor(now)
        self.mode, self.clip = mode, None
        # Looking for the next highlight, the engine may have left the picture far behind: then
        # the match carries on from the oldest play still to hand.
        if mode == "full" and self.tape and self.tape[0][0] > self.sent_to + FURTHEST:
            self._jump(self.tape[0][0], now)

    def _stage(self, cmd: Command) -> bool:
        """Keep a substitution chosen while paused (or at a break) aside, or change or call off
        one kept aside. True if ``cmd`` was dealt with here. Raises ValueError like the
        engine would."""
        kind, e, team = cmd.get("type"), self.engine, self.user_team
        holding = self.paused or e.at_break
        if kind == "sub" and holding:
            if e.played_to is not None:
                raise ValueError("nobody can come on for the shootout")
            off, on = int(cmd["out"]), int(cmd["in"])
            out_index = e._on_pitch(team, off)
            if out_index is None or not any(sp.player_id == on for sp in e.bench[team]):
                raise ValueError("invalid substitution")
            waiting = [(int(c["out"]), int(c["in"])) for c in self.staged] + e.pending_for(team)
            if any(off == w_off or on == w_on for w_off, w_on in waiting):
                raise ValueError("that change is already waiting to be made")
            if e.subs_used[team] + len(self.staged) >= MAX_SUBS:
                raise ValueError("no substitutions left")
            role = cmd.get("role")
            if role is not None:
                self._check_role(out_index, str(role))
            self.staged.append({"type": "sub", "out": off, "in": on, "role": role})
            return True
        if kind == "cancel_sub":
            found = next((c for c in self.staged if int(c["out"]) == int(cmd["out"])), None)
            if found is not None:
                self.staged.remove(found)
                return True
        if kind == "role":
            found = next((c for c in self.staged if int(c["in"]) == int(cmd["player"])), None)
            if found is not None:
                out_index = e._on_pitch(team, int(found["out"]))
                assert out_index is not None
                self._check_role(out_index, str(cmd["role"]))
                found["role"] = str(cmd["role"])
                return True
        return False

    def _check_role(self, index: int, role: str) -> None:
        known = self.world.defs.roles.get(role)
        if known is None or known.group != self.engine.group[index]:
            raise ValueError(f"{role} isn't a role for {self.engine.position[index]}")

    def _make_staged(self) -> None:
        """Play goes on: the substitutions kept aside are made (and logged) now."""
        staged, self.staged = self.staged, []
        for cmd in staged:
            if cmd.get("role") is None:
                cmd = {k: v for k, v in cmd.items() if k != "role"}
            try:
                apply_command(self.engine, self.user_team, cmd)
            except ValueError:
                continue  # e.g. the player went off injured meanwhile
            self.log.append((self.engine.tick_count, cmd))

    def finish(self) -> None:
        """Play the rest of the match straight away (Instant)."""
        engine = self.engine
        self._make_staged()
        engine.hold_at_breaks = False
        engine.record = False
        self.debug = engine.debug = False
        engine.run()
        self.scenes.note(engine.t, closely=True)
        self.scenes.reach(engine.t)

    # --- playback --------------------------------------------------------------------------

    def pump(self, now: float) -> Pump:
        """Keep the engine far enough ahead of the picture, and return the frames to show."""
        if self.paused:
            return Pump([])
        if self.whistled(now):  # nothing more to see until the next period is started
            self.pause(now)
            return Pump([])
        self._reanchor(now)  # (if the engine fell behind, the picture waited for it)
        t = self.anchor_sim
        if self.mode == "highlights" and (self.clip is None or t >= self.clip.end - EPS):
            self._next_clip(t, now)
            t = self.anchor_sim
            if self.clip is None or t >= self.clip.end - EPS:
                return Pump([])
        lead = self.p.lookahead_seconds * self.speed
        ticks = 0
        while not self._stopped and ticks < MAX_TICKS_PER_PUMP:
            if self.planner.final >= self.planner.pace.after(t, lead):
                break
            for _ in range(5):  # as many as the plan moves on by
                self._step()
                ticks += 1
        if self.clip is not None:
            self.clip = self._clip(t, self._joined(self.clip.end))
        limit = max(self.ready, min(t + self.p.send_ahead, self.engine.t))
        frames = self._frames(min(limit, self.clip.end) if self.clip is not None else limit)
        while self.past and self.past[0][0] < t - KEPT:
            self.past.popleft()
        jumped, self.jumped = self.jumped, False
        return Pump(frames, highlight=jumped)

    def _step(self) -> None:
        """The engine's next tick, with what the pace and the viewer need to know of it."""
        e, plan = self.engine, self.planner
        if self._stopped:
            return
        t = round(e.t, 1)
        e.step()
        self.tape.extend(e.frames)
        e.frames.clear()
        news, self.heard = e.log[self.heard:], len(e.log)
        lines, self.lines = e.feed[self.lines:], len(e.feed)
        for event in news:
            plan.happened(event.kind, event.t, event.data)
            if event.kind == "goal":  # a hold, in place before the picture gets there
                plan.paused(self.p.goal_pause)
                self.holds.append(Hold(event.t, self.p.goal_pause,
                                       self._goal_info(event.t, event.team, event.data)))
        self.highlights += [line["t"] for line in lines if line["type"] in HIGHLIGHT_TYPES]
        due = plan.due()
        if due:
            plan.look(*self._standing())
        if self._stopped:
            plan.finish(e.t)
        if due or news or lines or self._stopped:
            self.scenes.note(t, any(event.kind in STIRRING for event in news))

    def _standing(self) -> tuple[float, float, int | None, bool]:
        """How the play stands, for the pace (PacePlanner.look)."""
        e = self.engine
        team = e.possession_team()
        if team is None:
            return 0.0, 0.0, None, True
        x, y = float(e.ball[0]), float(e.ball[1])
        upwards = e.attack_dir[team] > 0
        left = None
        if e.owner >= 0:
            theirs = e.pos[e.team_indices(1 - team), 0]
            left = int(np.count_nonzero(theirs > x if upwards else theirs < x))
            left -= e.keeper(1 - team) is not None  # he's behind the rest
        return x if upwards else LENGTH - x, abs(y - MID_Y), left, e.ball_dead

    def _goal_info(self, t: float, team: int | None, data: dict[str, Any]) -> dict[str, Any]:
        announced = next((f for f in reversed(self.engine.feed)
                          if f["type"] == "goal" and f["t"] == t), None)
        return {"t": t, "team": team,
                "scorer": self.names.get(data.get("scorer_id", -1)),
                "assist": self.names.get(data.get("assist_id", -1)),
                "own_goal": bool(data.get("own_goal")), "penalty": bool(data.get("penalty")),
                "clock": announced["clock"] if announced else None,
                "score": announced["score"] if announced else list(self.engine.score)}

    def _frame_now(self) -> list[float]:
        """Where everyone is before a ball is kicked. After that the engine records it."""
        e = self.engine
        return [round(e.t, 1), *(round(float(v), 2) for v in e.ball), round(e.ball_z, 2),
                float(e.owner), *np.round(e.pos.ravel(), 2).tolist()]

    def _frames(self, limit: float) -> list[list[float]]:
        """The frames to send, up to match time ``limit``: as many a real second as the viewer
        needs at the pace each is shown at."""
        picked = []
        last = self.engine.t if self._stopped else math.inf  # the picture will stop there
        last = min(last, self.clip.end) if self.clip is not None else last
        goals = [h.t for h in self.holds]
        while self.tape and self.tape[0][0] <= limit + EPS:
            f = self.tape.popleft()
            self.past.append(f)
            t = f[0]
            gap = min(FURTHEST, self.pace.at(t) * self.speed / self.p.max_frames_per_second)
            # Every frame where the ball changes hands is kept, so a pass is seen from the
            # foot that plays it to the one that takes it even when most frames are skipped.
            # So are the frames around a goal (the last ones before the ball crosses the line
            # and the one after), so the viewer can carry the ball into the net from where it
            # really was, at any speed. Frames only: the match itself is untouched.
            if (t - self.last_sent >= gap - EPS or f[4] != self.last_owner or t >= last - EPS
                    or any(-0.35 <= t - g <= 0.25 for g in goals)):
                picked.append(f)
                self.last_sent = t
            self.last_owner = f[4]
        self.sent_to = max(self.sent_to, limit)
        return picked

    # --- highlights ------------------------------------------------------------------------

    def _next_clip(self, t: float, now: float) -> None:
        """Play on, unseen, to the next thing worth showing after ``t``, and show it with what
        led up to it. A break is shown too, so the picture is there for the whistle."""
        before, after = self.p.highlight_before, self.p.highlight_after
        for _ in range(SKIP_TICKS):
            if self._stopped or self.highlights and self.highlights[-1] + after > t:
                break
            self._step()
        oldest = self.engine.t - before - 2
        found = next((h for h in self.highlights if h + after > t), None)
        if found is not None:
            start, end = max(t, found - before), self._joined(found + after)
        elif self._stopped:
            start, end = max(t, self.engine.t - self.p.highlight_whistle), self.engine.t
        else:
            while self.tape and self.tape[0][0] < oldest:
                self.tape.popleft()
            self.scenes.fold(oldest)
            return
        self.clip = self._clip(start, end)
        if start > t + FURTHEST:
            self._jump(start, now)
        else:
            self.anchor_wall = now

    def _joined(self, end: float) -> float:
        """Where a clip that would end at ``end`` does: one that begins before then is part of
        it."""
        for h in self.highlights:
            if end - self.p.highlight_after < h <= end + self.p.highlight_before:
                end = h + self.p.highlight_after
        return min(end, self.engine.t) if self._stopped else end

    def _clip(self, start: float, end: float) -> Clip:
        return Clip(end, self.planner.pace.capped(start, max(start, self.planner.final),
                                                  self.p.highlight_rate))

    def _jump(self, t: float, now: float) -> None:
        """Go straight to match time ``t``, leaving out what's before it."""
        while len(self.tape) > 1 and self.tape[1][0] <= t + EPS:
            self.tape.popleft()
        self.past.clear()
        self.last_owner = -2.0  # so the first frame is sent
        self.anchor_sim, self.anchor_wall = t, now
        self.sent_to = t
        first = bisect_right(self.engine.log, t - self.p.actions_before, key=lambda e: e.t)
        self.actions_sent = max(self.actions_sent, first)
        self.jumped = True

    # --- what the viewer sees --------------------------------------------------------------

    def status(self) -> dict[str, Any]:
        """Everyone's condition and performance where the engine is."""
        return self.scenes.status()

    def state(self, now: float) -> dict[str, Any]:
        """How things stand on screen."""
        e = self.engine
        _, hold, _ = self._timeline(now)
        t = self.shown(now)
        whistled = self.whistled(now)
        self.scenes.reach(t)
        clock = self.scenes.clock_at(t, whistled)
        hold_at = min((h.t for h in self.holds if h.t > t), default=None)
        return {"score": self.scenes.now["score"], "minute": clock.minute,
                "period": clock.period, "t": round(t, 3), "server_time": round(now, 3),
                "holding": hold.info if hold is not None else None, "hold_at": hold_at,
                "clock": {**_clock(clock), "rate": (
                    1.0 if e.restart is not None else e.clock_rate)},
                "paused": self.paused, "speed": self.speed,
                "rate": self.rate, "play_rate": round(self.play_rate(now), 3),
                "pace": self.pace.between(t, max(t, self.ready)), "mode": self.mode,
                "gentle": self.gentle,
                "finished": e.finished and whistled,
                "at_break": e.at_break and whistled,
                "restart": self.scenes.now["restart"],
                "shootout": self.scenes.now["shootout"],
                # what the whistle has led to: extra time, or straight to penalties
                "next_period": e.next_period if e.at_break and whistled else None,
                "pending_subs": [self.scenes.waiting(team, self.staged
                                                     if team == self.user_team else [])
                                 for team in (0, 1)],
                "subs_left": [MAX_SUBS - e.subs_used[team]
                              - (len(self.staged) if team == self.user_team else 0)
                              for team in (0, 1)]}

    def _lines(self, t: float) -> list[dict[str, Any]]:
        """The commentary up to match time ``t`` that hasn't been sent."""
        feed = self.engine.feed
        first = self.feed_sent
        while self.feed_sent < len(feed) and feed[self.feed_sent]["t"] <= t + EPS:
            self.feed_sent += 1
        return feed[first:self.feed_sent]

    def _actions(self, since: float) -> list[dict[str, Any]]:
        """What players did in the play that has been sent, and hasn't been sent itself."""
        log = self.engine.log
        first = self.actions_sent
        while self.actions_sent < len(log) and log[self.actions_sent].t <= self.sent_to + EPS:
            self.actions_sent += 1
        return viewer_actions(log[first:self.actions_sent], since)

    def _waiting(self, first: int) -> list[dict[str, Any]]:
        """The restart play was waiting for before the ``first`` action a viewer gets, if any: one
        who joins then has to know why everybody's standing about."""
        for event in reversed(self.engine.log[:first]):
            if event.kind == "restart_taken":
                break
            if event.kind == "restart":
                return viewer_actions([event])
        return []

    def init_message(self, names: tuple[str, str], now: float) -> dict[str, Any]:
        e = self.engine
        state = self.state(now)
        t, seen = state["t"], self.scenes.now
        self.feed_sent = 0
        lines = self._lines(t)
        frames = list(self.past)
        since = (frames[0][0] if frames else t) - self.p.actions_before
        self.actions_sent = bisect_right(e.log, since - EPS, key=lambda event: event.t)
        waiting = self._waiting(self.actions_sent)
        self.scenes.fresh.clear()
        return {
            "type": "init", "protocol": 3, **state,
            "teams": [{"name": names[0], "club_id": e.sheets[0].club_id},
                      {"name": names[1], "club_id": e.sheets[1].club_id}],
            "user_team": self.user_team,
            "speeds": self.p.speeds, "compression": self.compression,
            **{key: seen[key] for key in ("lineup", "bench", "status", "formation",
                                          "instructions", "auto_subs", "ai_manager", "stats")},
            "formations": [{"key": f.key, "name": f.name,
                            "slots": [{"id": s.id, "position": s.position, "x": s.base.x,
                                       "y": s.base.y} for s in f.slots]}
                           for f in e.defs.formations.values()],
            "instruction_options": [{"key": d.key, "label": d.label, "options": d.options}
                                    for d in e.defs.instructions.values()],
            "styles": [{"key": s.key, "name": s.name, "instructions": dict(s.instructions)}
                       for s in e.defs.styles.values()],
            "feed": lines[-30:],
            "frames": frames,
            "kits": match_kits(self.world.defs.kits, *names),
            "venue": self.venue,
            "actions": waiting + self._actions(since),
        }

    def update_message(self, pump: Pump, now: float) -> dict[str, Any]:
        message: dict[str, Any] = {"type": "frames", **self.state(now), "frames": pump.frames,
                                   "highlight": pump.highlight}
        actions = self._actions(pump.frames[0][0] - self.p.actions_before
                                if pump.highlight and pump.frames else -1.0)
        if actions:
            message["actions"] = actions
        lines = self._lines(message["t"])
        if lines:
            message["feed"] = lines
        seen, fresh = self.scenes.now, self.scenes.fresh
        changed = bool(lines) or "lineup" in fresh
        if now - self.last_stats < STATS_EVERY and not changed:
            fresh = fresh - {"stats", "lineup_stamina"}
        if now - self.last_status < STATUS_EVERY and not changed:
            fresh = fresh - {"status"}
        self.last_stats = now if "stats" in fresh else self.last_stats
        self.last_status = now if "status" in fresh else self.last_status
        for key in fresh & {"lineup", "bench", "formation", "stats", "lineup_stamina", "status",
                            "instructions", "auto_subs", "ai_manager", "debug"}:
            if key != "debug" or self.debug:
                message[key] = seen[key]
        self.scenes.fresh -= fresh
        return message

    def end_message(self) -> dict[str, Any]:
        """How it ended, once it has been played out."""
        e = self.engine
        return {"type": "end", "score": list(e.score), "stats": e.live_stats(),
                "clock": _clock(e.clock), "status": self.status(),
                "feed": self._lines(e.t), "pens": list(e.pens) if e.pens is not None else None}


def _clock(c: MatchClock) -> dict[str, Any]:
    return {"period": c.period, "display": c.display(), "label": c.label(),
            "state": c.state.value, "added": c.announced, "elapsed": round(c.elapsed, 2)}
