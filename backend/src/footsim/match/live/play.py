"""A match somebody plays in, as one man, on a controller (match/engine/own_man.py).

It's a watched match (LiveSession) that goes by at one steady pace while he's being played
(``tempo``), with the engine only a tick or so ahead of the picture, so that what's pressed shows at
once. He himself is moved by the picture (match-viewer/legs.ts), which says where he has got to. In
``moments`` the match is played on unseen to where his side has something on near him, or he has
something to stop. The last few seconds of that are shown, and then he's handed over; once it has
come to something or nothing he plays on by himself, to the next one. ``full``: he's played from
the first whistle to the last, in short halves: the play keeps its pace, and the clock runs faster.
Nobody waits for a dead ball: it's seen going out, and then the picture cuts to just before it's
taken.

What was pressed is logged with the tick it was taken in at, like any other command, so the match
can be played again exactly (session.replay). It's a trial: nothing here goes into the career."""

import math
from typing import Any

from footsim.defs.match import PresentationDef
from footsim.match.engine import own_man
from footsim.match.engine.ahead import foresee, next_taken
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.movement import DT
from footsim.match.engine.pitch import norm
from footsim.match.live.actions import viewer_actions
from footsim.match.live.marks import Marks
from footsim.match.live.pace import Pace
from footsim.match.live.session import (
    EPS,
    MAX_TICKS_PER_PUMP,
    SKIP_TICKS,
    Command,
    LiveSession,
    Pump,
    apply_command,
)
from footsim.world.context import World

MODES = ("full", "moments")


class PlaySession(LiveSession):
    def __init__(self, engine: MatchEngine, world: World, presentation: PresentationDef,
                 user_team: int, me: int, plays: str = "full",
                 venue: dict[str, Any] | None = None, minutes: float | None = None,
                 tempo: str | None = None, assist: dict[str, str] | None = None) -> None:
        if plays not in MODES:
            raise ValueError(f"plays must be one of {MODES}")
        super().__init__(engine, world, presentation, user_team, venue)
        self.rules = engine.defs.own_man.moments
        self.plays = plays
        self.me = me
        self.stage = "seek"  # seek | run_up | on | after
        self.moment = 0  # how many there have been
        self.began = 0.0  # match time he was handed over at...
        self.over_at = 0.0  # ...when what's on is over...
        self.last_over = -math.inf  # ...and when the last one was
        self.lost_at: float | None = None  # since when the other side has had it
        self.dead = -1.0  # when the restart that's being waited for was awarded...
        self.cut_at: float | None = None  # ...and when the picture has seen enough of it
        tempo = tempo or engine.defs.own_man.tempo.usual
        self.tempo = engine.defs.own_man.tempo.of(tempo)
        self.even = Pace([(engine.t, self.tempo)])
        self.foreseen = -1  # the tick it was last looked ahead from (-1: to be done again)
        self._tell({"type": "own", "player": me})
        self._tell({"type": "tempo", "name": tempo})
        if assist:
            self._tell({"type": "assist", **assist})
        own = engine.defs.own_man
        minutes = minutes or own.short.usual
        self.marks = Marks(engine, me, minutes if plays == "full" else own.marks.moments)
        if plays == "full":
            self._tell({"type": "halves", "minutes": minutes})

    # --- time ----------------------------------------------------------------------------

    @property
    def compression(self) -> float:
        return 1.0

    @property
    def pace(self) -> Pace:
        return self.even

    @property
    def ready(self) -> float:
        return self.engine.t

    # --- commands --------------------------------------------------------------------------

    def apply(self, cmd: Command, now: float) -> str | None:
        kind = cmd.get("type")
        if kind == "pad":
            if self.stage != "on" or self.paused or self.engine.finished:
                return None  # he isn't being played: nobody's hands are on him
            try:
                self._tell({k: v for k, v in cmd.items() if k != "cmd_id"})
            except (ValueError, KeyError, TypeError) as exc:
                return str(exc)
            return None
        if kind == "assist":
            try:
                self._tell({k: v for k, v in cmd.items() if k != "cmd_id"})
            except (ValueError, TypeError) as exc:
                return str(exc)
            return None
        if kind in ("speed", "gentle", "mode"):
            return None  # it goes by at the pace it was set up with
        return super().apply(cmd, now)

    def _tell(self, cmd: Command) -> None:
        """Change the match between two ticks, and log it."""
        apply_command(self.engine, self.user_team, cmd)
        self.log.append((self.engine.tick_count, cmd))
        if cmd.get("did") or cmd.get("type") != "pad":
            self.foreseen = -1  # it'll go another way now

    def _hands(self, on: bool) -> None:
        own = self.engine.own
        if own is not None and own.on != on:
            self._tell({"type": "hands", "on": on})

    def _kick_off(self, now: float) -> None:
        super()._kick_off(now)
        self.even = Pace([(self.engine.t, self.tempo)])
        self.dead, self.cut_at = -1.0, None
        self.stage, self.lost_at = "seek", None

    def finish(self) -> None:
        if not self.engine.finished:
            self._hands(False)
        super().finish()

    # --- playback --------------------------------------------------------------------------

    def pump(self, now: float) -> Pump:
        if self.paused:
            return Pump([])
        if self.whistled(now):
            self.pause(now)
            return Pump([])
        self._reanchor(now)
        if self.stage == "seek":
            self._seek(now)
            if self.stage == "seek" and not self._stopped:
                return Pump([])  # not there yet: on with it at the next update
        if self.stage == "on" and self.cut_at is not None and self.anchor_sim >= self.cut_at - EPS:
            self._cut(now)
        t = self.anchor_sim
        if self.stage == "run_up" and t >= self.engine.t - self.rules.lead - EPS:
            self._starts()
        ticks = 0
        while (not self._stopped and self.stage != "run_up" and ticks < MAX_TICKS_PER_PUMP
               and self.engine.t < t + self._lead() - EPS):
            self._step()
            ticks += 1
            if self.stage == "on":
                self._watch()
        if self.stage == "after" and t >= self.over_at:
            self._hands(False)
            self.stage, self.last_over = "seek", self.engine.t
        frames = self._frames(self.engine.t)
        while self.past and self.past[0][0] < t - 1.5:
            self.past.popleft()
        jumped, self.jumped = self.jumped, False
        return Pump(frames, highlight=jumped)

    def _lead(self) -> float:
        """How far ahead of the picture the engine goes, in match seconds."""
        return self.rules.lead * self.tempo

    def _cut(self, now: float) -> None:
        """The ball's dead and that has been seen: on to the moment before it's taken. He takes up
        his place by himself meanwhile."""
        e, rules = self.engine, self.rules.cut
        self.cut_at = None
        if e.restart is None or self._stopped:
            return
        start = next_taken(e) - rules.run_in
        if start - e.t < rules.worth:
            return
        self._hands(False)
        while not self._stopped and e.t < start - EPS:
            self._step()
        self._jump(max(self.anchor_sim, e.t - self._lead()), now)
        if not self._stopped:
            self._starts()

    def _starts(self) -> None:
        """Hands on."""
        if not self.engine.active[self.me]:
            self.stage = "seek"
            return
        self.stage, self.began, self.lost_at = "on", self.engine.t, None
        self._hands(True)

    def _seek(self, now: float) -> None:
        """Play on, unseen, to the next moment for him, and show what led up to it."""
        e = self.engine
        if self.plays == "full" and e.active[self.me]:
            self.moment = 1
            self._starts()
            return
        for _ in range(SKIP_TICKS):
            if self._stopped or self._worth():
                break
            self._step()
        run_up = self.rules.run_up
        if self._stopped:
            self.stage = "after"  # the whistle's seen, with nobody's hands on him
            self.over_at = math.inf
            start = e.t - self.p.highlight_whistle
        elif self._worth():
            self.stage = "run_up"
            self.moment += 1
            start = e.t - run_up
        else:  # nothing yet: only the last of it is kept
            while self.tape and self.tape[0][0] < e.t - run_up - 2:
                self.tape.popleft()
            self.scenes.fold(e.t - run_up - 2)
            return
        if start > self.anchor_sim + EPS:
            self._jump(start, now)
        else:
            self.anchor_wall = now
        self.even = Pace([(self.anchor_sim, self.tempo)])

    def _worth(self) -> bool:
        """Is there something on for him now?"""
        e, rules, i = self.engine, self.rules, self.me
        if (e.restart is not None or e.state not in ("owned", "pass") or not e.active[i]
                or e.in_hands or e.shootout is not None
                or e.t < self.last_over + rules.between):
            return False
        team = self.user_team
        x, _ = e.to_att(team, *e.ball.tolist())
        away = float(norm(e.pos[i] - e.ball))
        if e.possession_team() != team:
            return x < rules.defend.from_ and away < rules.defend.reach
        if e.owner == i:
            return x > rules.his
        his, _ = e.to_att(team, *e.pos[i].tolist())
        return x > rules.attack.from_ and away < rules.attack.reach and his > x - 14

    def _watch(self) -> None:
        """He's being played: is there more to come of it?"""
        e, rules = self.engine, self.rules
        restart = e.restart
        if self.plays == "full":
            if not e.active[self.me]:
                self._ends()
            elif restart is not None and self.dead != restart.awarded_at:
                self.dead = restart.awarded_at
                self.cut_at = e.t + (
                    rules.cut.goal if restart.kind == "kickoff" else rules.cut.foul
                    if restart.kind in ("free_kick", "penalty") else rules.cut.out)
            return
        lasted = e.t - self.began
        if not e.active[self.me] or restart is not None:
            self._ends()  # it has come to something: a goal, a foul, or the ball's out
            return
        if e.state == "shot":
            return
        if e.possession_team() == self.user_team:
            self.lost_at = None
        elif self.lost_at is None:
            self.lost_at = e.t
        if lasted < rules.shortest:
            return
        lost = self.lost_at is not None and e.t - self.lost_at > rules.lost
        x, _ = e.to_att(self.user_team, *e.ball.tolist())
        still = x < rules.defend.from_ and float(
            norm(e.pos[self.me] - e.ball)) < rules.defend.reach
        settled = e.possession_team() == self.user_team and x < rules.his
        if lasted > rules.longest or (lost and not still) or settled:
            self._ends()

    def _ends(self) -> None:
        self.stage = "after"
        self.over_at = self.engine.t + self.rules.lingers
        self.cut_at = None

    # --- what the player sees --------------------------------------------------------------

    def update_message(self, pump: Pump, now: float) -> dict[str, Any]:
        """What's new, and with it what's coming if he does no more than he's doing: a leg has to
        be swung before the ball's kicked, and the match itself is hardly ahead of the picture."""
        message = super().update_message(pump, now)
        e = self.engine
        if self.foreseen != e.tick_count or pump.frames:
            self.foreseen = e.tick_count
            message["coming"] = self._coming()
        return message

    def _coming(self) -> dict[str, Any]:
        e = self.engine
        if self.stage == "run_up" or e.t - self.anchor_sim > self.rules.foresees[1]:
            return {"frames": [], "actions": []}  # the match is well ahead of the picture
        play, dead = self.rules.foresees
        frames, log = foresee(e, round((play if e.restart is None else dead) / DT))
        return {"frames": frames, "actions": viewer_actions(log)}

    def state(self, now: float) -> dict[str, Any]:
        own = self.engine.own
        t = self.shown(now)
        self.marks.note(t)
        return {**super().state(now), "mode": "full", "own": {
            "player": self.me, "stage": self.stage, "moment": self.moment, "plays": self.plays,
            # real seconds until he's handed over
            "starts_in": round(max(0.0, self.engine.t - t) / self.tempo, 1)
            if self.stage == "run_up" else 0,
            "has_it": self.engine.owner == self.me,
            "ours": self.engine.possession_team() == self.user_team,
            "off": not bool(self.engine.active[self.me]),
            "rating": self.marks.rating,
            "said": self.marks.said,
            "called": own.call if own is not None else None,
            "fills": self.engine.defs.own_man.shots.full,
            **self._feels(),
        }}

    def _feels(self) -> dict[str, Any]:
        """What the picture needs to move him by itself, and to show where the ball would go."""
        e = self.engine
        own = e.own
        if own is None or self.stage != "on" or not own.on:
            return {"free": False, "legs": None, "goto": None, "aim": None}
        aim = own_man.aims(e)
        return {
            "free": own_man.free(e), "legs": own_man.legs(e),
            "goto": None if own.goto is None else {
                "x": round(own.goto[0], 2), "y": round(own.goto[1], 2), "fast": own.goto[2],
                "held": own.taken_there},
            "aim": None if aim is None else {
                "kind": aim.kind, "to": aim.to, "high": aim.high, "z": round(aim.z, 2),
                "at": [round(v, 2) for v in e.to_pitch(self.user_team, *aim.spot)]}}
