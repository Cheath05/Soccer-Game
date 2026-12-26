"""Agent-based match engine (Tier 0 in the design): the match you watch.

Twenty-two players move continuously on a 105 x 68 m pitch at 10 ticks per second. Each
player's target comes from his formation slot, role, the tactical phase, the ball and the
space around him (behaviours.py); the player on the ball weighs shooting, passing and
dribbling options (actions.py). Passes travel physically and can be intercepted, tackles
can become fouls, shots can be blocked, saved or scored, and the ball can go out for
throw-ins, corners and goal kicks.

Everything the viewer shows comes from this simulation: it records a frame of all
positions every tick plus an event feed. Live tactical commands (formation, instructions,
substitutions) change the engine's state between ticks, so their effect is real.
"""

import math
from collections import deque
from collections.abc import Callable
from typing import Any

import numpy as np
import numpy.typing as npt

from footsim.core.assignment import linear_sum_assignment
from footsim.defs.formations import FormationDef
from footsim.defs.loader import GameDefinitions
from footsim.defs.positions import PositionGroup
from footsim.defs.roles import RoleDef
from footsim.defs.skills import SKILLS
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.engine import (
    actions,
    aerial,
    attack,
    behaviours,
    movement,
    own_man,
    restarts,
    shootout,
)
from footsim.match.engine.clock import SHOOTOUT, ClockState, MatchClock
from footsim.match.engine.layout import Layout
from footsim.match.engine.layout import build as build_layout
from footsim.match.engine.log import EngineEvent, Possession
from footsim.match.engine.manager import ManagerAI
from footsim.match.engine.movement import DT
from footsim.match.engine.pitch import (
    GOAL_HALF,
    GOAL_HEIGHT,
    LENGTH,
    MID_X,
    MID_Y,
    WIDTH,
    in_box,
    norm,
    turned,
)
from footsim.match.engine.state import (
    MAX_SUBS,
    TARGET_EVERY,
    Intent,
    PassInfo,
    Restart,
    ShotInfo,
    TeamShape,
)
from footsim.match.report import Decider, Injury, MatchEvent, MatchReport, PlayerLine, TeamStats
from footsim.match.styles import sure
from footsim.match.teams import SheetPlayer, TeamSheet
from footsim.ratings.overall import familiarity_factor

GRAVITY = 9.81
FRAME_BUFFER = 600  # frames kept for a consumer that hasn't drained them (60 s)

Array = npt.NDArray[np.float64]


class MatchEngine:
    def __init__(self, defs: GameDefinitions, home: TeamSheet, away: TeamSheet,
                 rng: np.random.Generator, *, neutral: bool = False,
                 decider: Decider | None = None, record: bool = True,
                 auto_subs: tuple[bool, bool] = (True, True),
                 ai_manager: tuple[bool, bool] = (True, True), crowd: float = 1.0) -> None:
        self.defs = defs
        self.rng = rng
        self.neutral = neutral
        # The home crowd's size as a share of the calibrated crowd effect (1.0: professional
        # matches; a college program builder's smaller crowds less, world/college/program.py).
        self.crowd = crowd
        self.decider = decider
        self.record = record
        self.sheets = [home, away]
        self.formation: list[FormationDef] = [home.formation, away.formation]
        self.roles: list[dict[str, str]] = [dict(home.roles), dict(away.roles)]
        self.instructions: list[dict[str, str]] = [dict(home.instructions),
                                                   dict(away.instructions)]
        self.bench: list[list[SheetPlayer]] = [list(home.bench), list(away.bench)]
        self.subs_used = [0, 0]
        self.auto_subs = list(auto_subs)

        n = 22
        self.team_of = np.array([0] * 11 + [1] * 11)
        self.pos = np.zeros((n, 2))
        self.vel = np.zeros((n, 2))
        self.target = np.zeros((n, 2))
        self.urgent = np.zeros(n, dtype=bool)  # flat out
        self.effort = np.zeros(n)  # or at this share of top speed (0: walking or jogging)
        self.running = np.zeros(n, dtype=bool)  # on a run that stops where he's going
        # Off the ball (attack.py, defence.py). His place in the side's shape (pitch coordinates,
        # easing after the ball) and how far from it he has found some space (attacking frame).
        self.place = np.zeros((n, 2))
        # Where he's making for, which shifts gradually, and whether he has one (behaviours.py).
        self.aim = np.zeros((n, 2))
        self.minded = np.zeros(n, dtype=bool)
        self.offset = np.zeros((n, 2))
        self.offset_until = np.zeros(n)
        # What he's doing with his side on the ball, until when and where (attacking frame), when
        # he may next set off, and how far short of the offside line he checks a run.
        self.intent: list[Intent] = [Intent.HOLD] * n
        self.until = [0.0] * n
        self.spot = np.zeros((n, 2))
        self.ready = [0.0] * n
        self.margin = np.zeros(n)
        self.wants_it = [0.0] * n  # when a man running in behind wants the ball
        self.run_no = [0] * n
        self.seen: dict[tuple[int, int], tuple[int, bool]] = {}  # (passer, runner) -> (run, seen?)
        # With the other side on it: who he's marking (-1: nobody), the run by his man he has
        # last noticed (or is about to), and when he'll have noticed it.
        self.mark = [-1] * n
        self.tracked: list[tuple[int, int]] = [(-1, 0)] * n
        self.track_at = [0.0] * n
        self.shapes = [TeamShape(), TeamShape()]
        self._layouts: dict[int, Layout] = {}
        # A ball nobody has (chase.py): since when, how long each player takes to set off for it,
        # and when and where each could first get to it.
        self.free_since = 0.0
        self.loose_at = -math.inf  # when it last came off somebody, and was anybody's
        self.rebound = False  # it's off a shot
        self._free: tuple[str, int] | None = None
        self.reads_pass = np.zeros(n)
        self.reads_loose = np.zeros(n)
        self.presses = np.ones(n)  # x how far he goes to press
        self.works = np.ones(n)  # x how hard he works to get back to his place
        self.in_the_air = np.zeros(n)  # how good he is there (aerial.strength)
        self.meet_at = np.zeros(n)
        self.meet_spot = np.zeros((n, 2))
        # After a set piece into the box: whose it was, and until when everyone stays in there.
        self.box_team = 0
        self.box_until = 0.0
        self.runs_in: dict[int, tuple[float, float]] = {}  # ...and where they all go
        self.settle = np.zeros(n, dtype=bool)  # going flat out to a spot, to stop on it
        self.active = np.ones(n, dtype=bool)
        # Each side's players on the pitch (team_indices), asked for thousands of times a match
        # and changed only when a player comes on or goes off: _squad_changed forgets them.
        self._team_idx: dict[int, npt.NDArray[np.int64]] = {}
        self._outfield: dict[int, npt.NDArray[np.int64]] = {}  # those not in goal...
        self._keepers: dict[int, int | None] = {}  # ...and the one who is
        # What each side's instructions do (effect), until an instruction changes.
        self._effects: dict[tuple[int, str], Any] = {}
        self._pressing_costs: Array | None = None
        self.attr = np.zeros((n, len(ATTR_INDEX)))
        self.sure = np.zeros(n)  # points on what he judges the game with (tactics.yaml sure)
        self._surer = {ATTR_INDEX[name] for name in defs.tactics.sure.ratings}
        # The ratings behind each skill (skill), by their column in ``attr``.
        self._blends = {name: tuple((ATTR_INDEX[a], share)
                                    for a, share in getattr(defs.skills, name).items())
                        for name in SKILLS}
        self.rates = movement.Rates.of(defs.movement)
        # Each player's running limits, from his ratings (movement.load), and what running has
        # taken out of him: wind comes and goes within a minute, stamina goes over the match.
        self.agile = (1.0, 1.0, 1.0)  # x how sharply everybody sets off, turns and stops
        self.max_speed = np.zeros(n)
        self.accel = np.zeros(n)
        self.stops = np.zeros(n)  # the most his pace can drop in a tick (below 0: it's a drop)
        self.eases = np.zeros(n)  # as he slows to stop on a spot: pace squared, per m to go
        self.turn = np.zeros(n)
        self.top = np.zeros(n)  # his top speed as he is now (movement.freshen)...
        self.push = np.zeros(n)  # ...and his acceleration
        self.pace = np.zeros(n)  # how fast he's going (m/s)
        self.wind = np.ones(n)
        self.wind_out = np.zeros(n)
        self.wind_back = np.zeros(n)
        self.stamina = np.ones(n)
        self.drain = np.ones(n)
        self.tackle_ready = np.zeros(n)  # time a player may next attempt a tackle
        self.roll_friction = defs.passing.pace.roll_friction  # m/s^2, a rolling ball slowing
        self.touch_ready = np.zeros(n)  # time a player may touch the ball again after a heavy touch
        # defender -> (carrier, engaged since, last seen engaged)
        self.engaged: dict[int, tuple[int, float, float]] = {}
        self.take_on_ready: dict[tuple[int, int], float] = {}  # (carrier, defender) -> time
        self.players: list[SheetPlayer] = []
        self.slot: list[str] = []
        self.position: list[str] = []
        self.group: list[PositionGroup] = []
        self.role: list[RoleDef] = []
        self.yellows = np.zeros(n, dtype=int)
        for sheet in self.sheets:
            starters = sorted(sheet.starters, key=lambda sp: [s.id for s in sheet.formation.slots]
                              .index(sp.slot or ""))
            if len(starters) != 11:
                raise ValueError(f"{sheet.name} needs 11 starters, has {len(starters)}")
            for sp in starters:
                self._load(len(self.players), sp, new=True)

        self.ball = np.array([MID_X, MID_Y])
        self.ball_v = np.zeros(2)
        self.prev_ball = self.ball.copy()
        self.ball_z = 0.0
        self.ball_vz = 0.0
        self.owner = -1
        self.state = "dead"  # dead | owned | pass | loose | shot
        self.pass_info: PassInfo | None = None
        self.stopped_pass: tuple[PassInfo, float] | None = None
        self.shot_info: ShotInfo | None = None
        self.last_touch = -1
        self.decide_at = 0.0
        self.got_at = 0.0  # when the man on the ball got it
        self.in_hands = False  # a keeper has it in his hands: nobody can challenge him
        self.act_from = 0.0  # the soonest he can act, when an opponent's coming
        self.facing = 0.0  # which way he's turned (radians, pitch coordinates)
        self.look_at = math.inf  # when the man on the ball looks for a run he has seen
        self.taking_on = False  # he has chosen to run at a man
        self.first_time = False  # he's about to play it first time
        self.turnover_at = -99.0  # when the ball last changed teams (counter-press window)
        # Who has the ball, since when, how far up (his attacking frame) and how it was won. The
        # counter-attack rules read this; self.possessions records the same for measurement.
        self.possession_start: tuple[int, float, float, str] | None = None
        self.carry_target: Array | None = None
        self.carry_urgent = False
        self.carry_effort = 0.0  # or at this share of top speed (0: at a jog)
        self.restart: Restart | None = None
        self.taking_restart: str | None = None  # set while a restart's first pass is played
        # Substitutions wait for the ball to go dead: (team, player off, player on).
        # (team, player off, player on, his role or None for the outgoing player's)
        self.pending_subs: list[tuple[int, int, int, str | None]] = []
        self.sub_stoppage = -1  # the tick of the last substitution made in play
        self.last_completed_pass: tuple[int, int, float] | None = None  # passer, receiver, time

        self.t = 0.0
        self.tick_count = 0
        self.clock = MatchClock(defs.clock)
        self.next_period = 2  # the period that follows the current break
        # A watched match waits at half-time (and before or during extra time) until the
        # viewer starts the next period; a headless match carries straight on.
        self.hold_at_breaks = False
        self.attack_dir = [1, -1]
        self.finished = False
        self.score = [0, 0]
        self.pens: tuple[int, int] | None = None
        self.shootout: shootout.Shootout | None = None  # once it has come to that
        self.extra_time = False
        self.played_to: float | None = None  # when play ended, with a shootout still to come
        self.stats = [TeamStats(), TeamStats()]
        self.possession_ticks = [0, 0]
        self.lines: dict[int, PlayerLine] = {}
        for i, sp in enumerate(self.players):
            self.lines[sp.player_id] = PlayerLine(sp.player_id, self._club(i), started=True)
        self.entered: dict[int, float] = {sp.player_id: 0.0 for sp in self.players}
        self.left: dict[int, float] = {}
        self.minutes_played_end = 90
        self.events: list[MatchEvent] = []
        self.injuries: list[Injury] = []
        self.feed: list[dict[str, Any]] = []
        self.frames: deque[list[float]] = deque(maxlen=FRAME_BUFFER)
        self.lineup_version = 0
        self.last_sub_check = 0.0
        self.last_comment = -99.0
        self.last_possession_note = 0.0
        # Measurement only: nothing in the simulation reads these back (see log.py).
        self.log: list[EngineEvent] = []
        self.possessions: list[Possession] = []
        self.live_ticks = 0  # ticks with the ball in play
        self.distance = np.zeros(n)  # metres covered per player index
        self.restart_awarded_at = 0.0
        # Per-player figures the match report doesn't keep, shown while watching.
        self.player_fouls: dict[int, int] = {}
        self.player_xg: dict[int, float] = {}
        # Touchline decisions for computer-controlled sides (off for the user's side unless
        # he hands it to the assistant).
        self.ai_manager = list(ai_manager)
        # Debug overlay (a watched match's viewer can ask for it): the teams' shapes and the
        # ball carrier's options, recorded only while ``debug`` is on and never read back.
        self.debug = False
        self.shape_debug: list[dict[str, Any]] = [{}, {}]
        self.decision_debug: dict[str, Any] | None = None
        self.managers = [ManagerAI(self, 0), ManagerAI(self, 1)]
        self.own: own_man.OwnMan | None = None  # somebody plays this one himself
        # Played in short halves (own_man.short_halves): how much faster than the play the clock
        # goes with the ball in play, how much livelier everybody is for it (0 to 1), and the
        # football seconds gone by.
        self.tempo = 1.0  # x life it's seen at (own_man.quicken)
        self.clock_rate = 1.0
        self.lively = 0.0
        self.gone = 0.0

        self._kickoff(team=0, teleport=True)

    # --- setup --------------------------------------------------------------------------

    def _load(self, i: int, sp: SheetPlayer, new: bool = False) -> None:
        """Put ``sp`` in player index ``i`` (initial load or a substitution)."""
        if new:
            self.players.append(sp)
            self.slot.append(sp.slot or "")
            self.position.append(sp.position)
            self.group.append(sp.group)
            self.role.append(self.defs.roles[sp.role])
        else:
            self.players[i] = sp
        self._rate(i)
        movement.load(self, i)
        self.stamina[i] = max(0.35, sp.player.condition / 100)
        movement.freshen(self)
        self.active[i] = True
        self._squad_changed()
        # Match state belongs to the player, not the slot: a substitute comes on unbooked, free
        # to tackle, and sizing up any duel afresh. The outgoing player's booking stays on his
        # own line.
        self.yellows[i] = 0
        self._judge(i)
        self.intent[i] = Intent.HOLD
        self.offset[i] = 0.0
        self.offset_until[i] = self.ready[i] = self.until[i] = 0.0
        self.mark[i] = -1
        self.run_no[i] += 1  # whoever was tracking the last man there isn't tracking him
        self.tackle_ready[i] = 0.0
        self.touch_ready[i] = 0.0
        self.engaged = {k: v for k, v in self.engaged.items() if k != i and v[0] != i}
        self.take_on_ready = {pair: t for pair, t in self.take_on_ready.items() if i not in pair}

    def _rate(self, i: int) -> None:
        """Player ``i``'s ratings, and how sure he is of his job in the way his side plays
        (tactics.yaml sure): that counts only where he judges the game (``judges``)."""
        sp, team = self.players[i], int(self.team_of[i])
        self.attr[i] = sp.player.attrs
        self.sure[i] = sure(self.defs, self.sheets[team], self.instructions[team], sp)

    def _judge(self, i: int) -> None:
        """What player ``i``'s ratings make of him that is asked for all the time."""
        reading = self.defs.defending.reading
        self.reads_pass[i] = reading.passes[0] + (
            reading.passes[1] - reading.passes[0]) * self.judges(i, "anticipation") / 100
        self.reads_loose[i] = reading.loose[0] + (
            reading.loose[1] - reading.loose[0]) * self.a(i, "reactions") / 100
        self.margin[i] = attack.margin(self, i)
        lazy, willing = self.defs.tactics.demands.presses
        self.presses[i] = max(self.defs.tactics.demands.least,
                              lazy + (willing - lazy) * self.judging(i, "presses") / 100)
        lazy, willing = self.defs.defending.catch_up.works
        self.works[i] = lazy + (willing - lazy) * self.judging(i, "works") / 100
        self.in_the_air[i] = aerial.strength(self, i)

    def _club(self, i: int) -> int:
        return self.sheets[int(self.team_of[i])].club_id

    def a(self, i: int, name: str) -> float:
        return float(self.attr[i, ATTR_INDEX[name]])

    def skill(self, i: int, name: str) -> float:
        """How good player ``i`` is at one of the things a player does, 1-99, from the ratings
        behind it (skills.yaml)."""
        attr = self.attr[i]
        return float(sum(share * attr[k] for k, share in self._blends[name]))

    def judges(self, i: int, name: str) -> float:
        """His rating as he reads the game, chooses and gets going with it: what he sees, when he
        moves, how hard he works. Never how well he does what he chose (``a``, ``skill``)."""
        return self._judged(i, ATTR_INDEX[name])

    def judging(self, i: int, name: str) -> float:
        """``skill``, for what's a matter of reading the game."""
        return float(sum(share * self._judged(i, k) for k, share in self._blends[name]))

    def _judged(self, i: int, k: int) -> float:
        rating = float(self.attr[i, k])
        if k in self._surer and self.sure[i]:
            return min(99.0, max(1.0, rating + float(self.sure[i])))
        return rating

    # --- frames of reference ------------------------------------------------------------

    def to_att(self, team: int, x: float, y: float) -> tuple[float, float]:
        if self.attack_dir[team] > 0:
            return x, y
        return LENGTH - x, WIDTH - y

    def to_pitch(self, team: int, x: float, y: float) -> tuple[float, float]:
        return self.to_att(team, x, y)  # the transform is its own inverse

    def att_points(self, team: int, pts: Array) -> Array:
        if self.attack_dir[team] > 0:
            return pts.copy()
        return turned(pts)

    def att_pos(self, team: int, players: npt.NDArray[np.int64] | list[int]) -> Array:
        """Where ``players`` are, in ``team``'s attacking frame."""
        pts: Array = self.pos.take(players, axis=0)  # (a good deal quicker than self.pos[players])
        return pts if self.attack_dir[team] > 0 else turned(pts)

    def effect(self, team: int, key: str) -> Any:
        """What ``team``'s current level of instruction ``key`` does (tactics.yaml)."""
        found = self._effects.get((team, key))
        if found is None:
            levels = getattr(self.defs.tactics, key)
            level = self.instructions[team].get(key, self.defs.instructions[key].default)
            found = levels.get(level) or levels[self.defs.instructions[key].default]
            self._effects[(team, key)] = found
        return found

    def pressing_costs(self) -> Array:
        """x how fast running takes it out of each player, by how his side presses."""
        if self._pressing_costs is None:
            home, away = (self.effect(team, "pressing").fatigue for team in (0, 1))
            self._pressing_costs = np.where(self.team_of == 0, home, away)
        return self._pressing_costs

    def venue_bias(self, team: int, gap: float) -> float:
        """Home advantage as a multiplier on one of ``team``'s rates that hurt it (fouls given,
        pass error): the away side's rises by half of ``gap`` and the home side's falls by half,
        so totals stay put. 1 at a neutral venue (home_advantage.yaml)."""
        if self.neutral:
            return 1.0
        return 1 + gap / 2 if team == 1 else 1 - gap / 2

    def team_indices(self, team: int) -> npt.NDArray[np.int64]:
        idx = self._team_idx.get(team)
        if idx is None:
            idx = np.flatnonzero(self.active & (self.team_of == team))
            idx.flags.writeable = False  # shared by every caller until the side changes
            self._team_idx[team] = idx
        return idx

    def _squad_changed(self) -> None:
        self._team_idx.clear()
        self._reshaped()

    def _reshaped(self) -> None:
        """Somebody has a new place or role: what was worked out from them is out of date."""
        self._outfield.clear()
        self._keepers.clear()
        self._layouts.clear()

    def layout(self, team: int) -> Layout:
        """Where ``team``'s formation and roles put its players (layout.py), until one of them
        changes."""
        found = self._layouts.get(team)
        if found is None:
            found = self._layouts[team] = build_layout(self, team)
        return found

    def outfield_indices(self, team: int) -> npt.NDArray[np.int64]:
        """``team``'s players on the pitch other than its keeper."""
        found = self._outfield.get(team)
        if found is None:
            idx = self.team_indices(team)
            found = idx[[self.group[i] is not PositionGroup.GK for i in idx]]
            found.flags.writeable = False  # as in team_indices
            self._outfield[team] = found
        return found

    def tiredness(self, team: int) -> float:
        """1 minus the side's outfield players' mean stamina: 0 fresh, about 0.2-0.3 late on
        (shape.yaml fatigue)."""
        if not (self.defs.shape.fatigue.press or self.defs.shape.fatigue.gap):
            return 0.0  # nothing reads it (and the arithmetic stays as before)
        idx = self.outfield_indices(team)
        return float(1 - np.mean(self.stamina[idx])) if len(idx) else 0.0

    def keeper(self, team: int) -> int | None:
        if team not in self._keepers:
            self._keepers[team] = next((int(i) for i in self.team_indices(team)
                                        if self.group[i] is PositionGroup.GK), None)
        return self._keepers[team]

    @property
    def minute(self) -> int:
        return self.clock.minute

    @property
    def period(self) -> int:
        return self.clock.period

    @property
    def now_played(self) -> float:
        """Match seconds of play so far: a shootout isn't play."""
        if self.played_to is not None:
            return self.played_to
        return self.t if self.clock_rate == 1.0 else self.gone

    @property
    def at_break(self) -> bool:
        return self.clock.state is ClockState.BREAK

    def possession_team(self) -> int | None:
        if self.owner >= 0:
            return int(self.team_of[self.owner])
        if self.state == "pass" and self.pass_info is not None:
            return int(self.team_of[self.pass_info.passer])
        if self.restart is not None:
            return self.restart.team
        if self.last_touch >= 0:
            return int(self.team_of[self.last_touch])
        return None

    # --- main loop ----------------------------------------------------------------------

    def step(self) -> None:
        if self.finished:
            return
        if self.at_break:
            if self.hold_at_breaks:
                return
            self.start_next_period()
        if self.shootout is not None:
            shootout.tick(self)
            self.t += DT
            self.clock.elapsed += DT
            if self.record:
                self._frame()
            self.tick_count += 1
            return
        own = self.own
        if own is not None and own.on:
            own_man.before(self)
        live = self.restart is None and self.state != "dead"
        if self.restart is not None:
            self._restart_tick()
        elif self.owner >= 0:
            actions.owner_tick(self)
        self._ball_tick()
        free = (self.state, self.last_touch) if self.owner < 0 else None
        if free != self._free:
            self._free = free
            self.free_since = self.t
        if self.tick_count % TARGET_EVERY == 0:
            behaviours.update_targets(self)
        if own is not None and own.on:
            own_man.steers(self)
        self._move_players()
        if self.tick_count % movement.UPKEEP_EVERY == 0:
            movement.upkeep(self)
        self.distance += self.pace * movement.TICK
        if live:
            self.live_ticks += 1
            if not self.ball_dead:  # (put down for a goal kick, it's in their box)
                self._track_possession()
        team = self.possession_team()
        if team is not None and self.restart is None:
            self.possession_ticks[team] += 1
        self._clock()
        if self.record:
            self._frame()
        self.tick_count += 1

    def run(self, max_ticks: int | None = None,
            observe: Callable[["MatchEngine"], None] | None = None) -> None:
        """Play on to the end (or ``max_ticks``). ``observe`` is called after every tick, to
        watch the match without changing it (probe.ShapeSampler)."""
        ticks = 0
        while not self.finished and (max_ticks is None or ticks < max_ticks):
            if self.at_break and self.hold_at_breaks:
                return
            self.step()
            if observe is not None:
                observe(self)
            ticks += 1

    # --- clock and periods --------------------------------------------------------------

    def _clock(self) -> None:
        self.t += DT
        clock = self.clock
        by = DT if self.restart is not None else DT * self.clock_rate
        clock.elapsed += by
        self.gone += by
        if clock.announced is None and clock.in_added_time:
            minutes = clock.announce()
            self.emit("added_time", None, period=clock.period, minutes=minutes)
            self._announce("added_time", None,
                           f"{minutes} minute{'' if minutes == 1 else 's'} of added time")
        if clock.due_to_end() and (self._can_stop() or clock.overrun(self.clock_rate)):
            self._end_period()
        if not self.finished and not self.at_break:
            for team in (0, 1):
                if self.ai_manager[team]:
                    self.managers[team].tick(self)
        if self.t - self.last_possession_note >= 300 and not self.finished:
            self.last_possession_note = self.t
            total = sum(self.possession_ticks) or 1
            share = [round(100 * p / total) for p in self.possession_ticks]
            leader = 0 if share[0] >= share[1] else 1
            name = self.sheets[leader].name
            self._announce("play", leader, f"{name} have had {share[leader]}% of the ball so far")
        if self.minute >= 58 and self.t - self.last_sub_check >= 60 / self.clock_rate:
            self.last_sub_check = self.t
            for team in (0, 1):
                if self.auto_subs[team]:
                    actions.ai_substitutions(self, team)

    def _can_stop(self) -> bool:
        """Don't blow the whistle while a shot is in the air, and a penalty that has been
        given must be taken (Law 7)."""
        return self.state != "shot" and not (self.restart is not None
                                             and self.restart.kind == "penalty")

    def _end_period(self) -> None:
        self.emit("period", None, period=self.period, ended=True)
        score = f"{self.score[0]}-{self.score[1]}"
        if self.period == 1:
            self._announce("half_time", None, f"Half-time: {score}")
            self._break_before(2)
            return
        needs_winner = self.decider is not None and self.decider.level(*self.score)
        if self.period == 2 and needs_winner and self.decider and self.decider.extra_time:
            self._announce("full_time", None, f"Full-time: {score}, extra time to be played")
            self._break_before(3)
            return
        if self.period == 3:
            self._announce("half_time", None, f"Half-time in extra time: {score}")
            self._break_before(4)
            return
        self.minutes_played_end = 120 if self.extra_time else 90
        if needs_winner and self.decider and self.decider.penalties:
            self._announce("full_time", None, f"Full-time: {score}. It goes to penalties")
            self.played_to = self.now_played
            self._break_before(SHOOTOUT)
            return
        self._finish(score)

    def end_shootout(self) -> None:
        """The winners have had their moment: it's over."""
        assert self.pens is not None
        self.restart = None
        (home, away), (h, a) = self.score, self.pens
        self._finish(f"{home}-{away} ({h}-{a} on penalties)")

    def _finish(self, score: str) -> None:
        self.finished = True
        self.clock.state = ClockState.FINISHED
        self._announce("full_time", None, f"Full-time: {score}")

    def _break_before(self, period: int) -> None:
        """Stop play for half-time (or the break before or during extra time)."""
        self.clock.state = ClockState.BREAK
        self.next_period = period
        self.owner = -1
        self.state = "dead"
        self.pass_info = None
        self.shot_info = None
        self.restart = None
        self.ball_v[:] = 0
        self.ball_z = 0.0
        self.ball_vz = 0.0
        self.vel[:] = 0
        if period != SHOOTOUT:
            self.apply_pending_subs()
            return
        # Only those on the pitch at the last whistle take part (Law 10).
        for team, *_ in self.pending_subs:
            self.subs_used[team] -= 1
        self.pending_subs = []

    def start_next_period(self) -> None:
        """Kick off the period after a break (a watched match calls this when the viewer
        is ready; a headless one straight away). Ends change and players get a breather."""
        if not self.at_break:
            raise ValueError("the match isn't at a break")
        period = self.next_period
        self.clock.start_period(period)
        if period == SHOOTOUT:
            shootout.start(self)
            return
        self.extra_time = self.extra_time or period == 3
        self.attack_dir = [-d for d in self.attack_dir]
        self.stamina = np.minimum(1.0, self.stamina + 0.04)
        self.wind[:] = 1.0  # and their wind back
        movement.freshen(self)
        self._kickoff(1 if period in (2, 4) else 0, teleport=True)
        names = {2: "Second half", 3: "Extra time", 4: "Second half of extra time"}
        self._announce("period_start", None, f"{names[period]} under way")

    # --- movement -----------------------------------------------------------------------

    def _move_players(self) -> None:
        own = self.own
        was = self.pos[own.i].copy() if own is not None and own.on else None
        movement.move(self)
        if was is not None:
            own_man.follows(self, was)

    # --- ball ---------------------------------------------------------------------------

    def _ball_tick(self) -> None:
        if self.state == "owned":
            i = self.owner
            (x, y), (vx, vy) = self.pos[i].tolist(), self.vel[i].tolist()
            speed = math.sqrt(vx * vx + vy * vy)
            if speed > 0.3:
                x, y = x + vx / speed * 0.7, y + vy / speed * 0.7
            else:
                x += 0.5 if self.attack_dir[int(self.team_of[i])] > 0 else -0.5
            if self.in_hands:  # he doesn't carry it over his own line
                x, y = min(max(x, 0.3), LENGTH - 0.3), min(max(y, 0.3), WIDTH - 0.3)
            self.ball = np.array([x, y])
            self.ball_v = self.vel[i].copy()
            self.ball_z = 0.0
            if not (0 <= x <= LENGTH and 0 <= y <= WIDTH):
                self.owner = -1
                self.state = "loose"
                self.last_touch = i
                self._out_of_play(x, y)
            return
        if self.state == "dead":
            return
        # Flight and roll.
        if self.ball_z > 0 or self.ball_vz > 0:
            self.ball_z += self.ball_vz * DT
            self.ball_vz -= GRAVITY * DT
            if self.state != "shot":
                self.ball_v *= 0.995
            if self.ball_z <= 0:
                self.ball_z = 0.0
                self.ball_vz = -self.ball_vz * 0.3 if self.ball_vz < -3 else 0.0
                self.ball_v *= 0.75
        else:
            speed = float(norm(self.ball_v))
            if speed > 0:
                self.ball_v *= max(0.0, speed - self.roll_friction * DT) / speed
        step = self.ball_v * DT
        self.prev_ball = self.ball.copy()
        self.ball = self.ball + step
        if self.state == "shot" and self.shot_info is not None:
            self.shot_info.travelled += float(norm(step))
            actions.shot_tick(self)
            if self.state != "shot":
                return
        if self._check_out_of_play():
            return
        if self.state in ("pass", "loose"):
            actions.resolve_loose_or_pass(self)

    def _check_out_of_play(self) -> bool:
        x, y = self.ball.tolist()
        if 0 <= x <= LENGTH and 0 <= y <= WIDTH:
            return False
        if x < 0 or x > LENGTH:
            # Where it crossed the line, not where it has got to since: a shot goes 3 m in a tick.
            gone = x - float(self.prev_ball[0])
            since = min(1.0, (x - (0.0 if x < 0 else LENGTH)) / gone) if abs(gone) > 1e-6 else 0.0
            across = y - since * (y - float(self.prev_ball[1]))
            high = self.ball_z - since * (self.ball_vz + GRAVITY * DT) * DT  # as it rose
            scoring = 0 if (x > LENGTH) == (self.attack_dir[0] > 0) else 1
            if (abs(across - MID_Y) <= GOAL_HALF and high <= GOAL_HEIGHT
                    and self._can_score(scoring)):
                self._goal(scoring)
                return True
        self._out_of_play(x, y)
        return True

    def _can_score(self, team: int) -> bool:
        """Can this ball count as a goal for ``team``? Not straight from a throw-in (Law 15), nor
        from their opponents' own restart."""
        info = self.pass_info
        if info is None or info.restart is None or self.last_touch != info.passer:
            return True
        return info.restart != "throw_in" and int(self.team_of[info.passer]) == team

    def _out_of_play(self, x: float, y: float) -> None:
        last = self.last_touch if self.last_touch >= 0 else 0
        last_team = int(self.team_of[last])
        other = 1 - last_team
        self.shot_info = None
        self.pass_info = None
        if 0 <= x <= LENGTH:  # over a touchline
            spot = (min(max(x, 1.0), LENGTH - 1.0), 0.0 if y < 0 else WIDTH)
            self.award_restart("throw_in", other, spot)
            return
        # Over a goal line: whose goal line is it?
        defending = 0 if (x < 0) == (self.attack_dir[0] > 0) else 1
        if last_team == defending:
            corner_x = 0.0 if x < 0 else LENGTH
            corner_y = 0.0 if y < MID_Y else WIDTH
            self.stats[1 - defending].corners += 1
            self._announce("corner", 1 - defending, f"Corner to {self.sheets[1 - defending].name}")
            self.award_restart("corner", 1 - defending, (corner_x, corner_y))
        else:
            gx, gy = self.to_pitch(defending, 5.5, MID_Y + float(self.rng.uniform(-6, 6)))
            self.award_restart("goal_kick", defending, (gx, gy))

    def _goal(self, team: int) -> None:
        info = self.shot_info
        scorer = info.shooter if info is not None else self.last_touch
        own_goal = scorer < 0 or int(self.team_of[scorer]) != team
        self.score[team] += 1
        self.stats[team].goals = self.score[team]
        self.clock.ledger.add("goal")
        if self.possessions and self.possessions[-1].team == team:
            self.possessions[-1].goals += 1
        if own_goal:
            name = self.players[scorer].player.name if scorer >= 0 else "?"
            self.record_event("own_goal", team,
                              self.players[scorer].player_id if scorer >= 0 else None)
            self.emit("goal", team, scorer if scorer >= 0 else None, own_goal=True,
                      penalty=False, assist=None,
                      scorer_id=self.players[scorer].player_id if scorer >= 0 else None,
                      assist_id=None)
            self._announce("goal", team, f"GOAL! Own goal by {name}")
        else:
            penalty = info is not None and info.penalty
            line = self.lines[self.players[scorer].player_id]
            line.goals += 1
            assist = None
            if (not penalty and self.last_completed_pass is not None
                    and self.last_completed_pass[1] == scorer
                    and self.t - self.last_completed_pass[2] < 12):
                assist = self.last_completed_pass[0]
                self.lines[self.players[assist].player_id].assists += 1
            kind = "penalty_goal" if penalty else "goal"
            self.record_event(kind, team, self.players[scorer].player_id,
                              self.players[assist].player_id if assist is not None else None)
            self.emit("goal", team, scorer, own_goal=False, penalty=penalty, assist=assist,
                      scorer_id=self.players[scorer].player_id,
                      assist_id=self.players[assist].player_id if assist is not None else None)
            text = f"GOAL! {self.players[scorer].player.name}"
            if assist is not None:
                text += f", assisted by {self.players[assist].player.name}"
            if penalty:
                text += " (penalty)"
            self._announce("goal", team, text)
        self.shot_info = None
        self.state = "dead"
        self.ball_v[:] = 0
        self.ball_vz = 0.0
        self._kickoff(1 - team, teleport=False, after_goal=True)

    # --- restarts -----------------------------------------------------------------------

    def award_restart(self, kind: str, team: int, spot: tuple[float, float],
                      variant: str | None = None) -> None:
        """Stop play for a restart (see restarts.py). ``variant`` overrides the timing and
        layout the restart would otherwise get (e.g. ``offside`` for an offside free kick)."""
        restarts.award(self, kind, team, spot, variant)

    def _kickoff(self, team: int, teleport: bool, after_goal: bool = False) -> None:
        self.award_restart("kickoff", team, (MID_X, MID_Y),
                           "kickoff_after_goal" if after_goal else "kickoff")
        behaviours.update_targets(self)
        if teleport:  # the start of a half: everyone lines up (a deliberate reset)
            self.pos = self.target.copy()
            self.vel[:] = 0

    def _restart_tick(self) -> None:
        restarts.tick(self)

    @property
    def ball_dead(self) -> bool:
        return self.restart is not None or self.at_break or self.state == "dead"

    # --- recording ----------------------------------------------------------------------

    def record_event(self, kind: str, team: int, player: int | None = None,
                     other: int | None = None, detail: str | None = None) -> None:
        """A report event (goal, card, substitution, injury), stamped to the second."""
        self.events.append(MatchEvent(self.minute, kind, self.sheets[team].club_id, player, other,
                                      detail, self.period, int(self.clock.elapsed)))

    def emit(self, event: str, team: int | None, player: int | None = None, /, *,
             at: tuple[float, float] | None = None, **data: Any) -> None:
        """Append a structured event (see log.py). Never read back by the simulation."""
        x, y = at if at is not None else (float(self.ball[0]), float(self.ball[1]))
        self.log.append(EngineEvent(round(self.t, 1), event, team, player, x, y, data))

    def start_possession(self, team: int, source: str) -> None:
        if self.possessions and self.possessions[-1].end_t is None:
            self.possessions[-1].end_t = self.t
        bx, _ = self.to_att(team, float(self.ball[0]), float(self.ball[1]))
        self.possession_start = (team, self.t, bx, source)
        self.possessions.append(Possession(team, self.t, bx, source, max_x=bx))

    def _track_possession(self) -> None:
        if not self.possessions:
            return
        poss = self.possessions[-1]
        bx, by = self.to_att(poss.team, float(self.ball[0]), float(self.ball[1]))
        poss.max_x = max(poss.max_x, bx)
        if bx > 70:
            poss.final_third = True
        if in_box(bx, by):
            poss.box = True

    def commentate(self, team: int | None, text: str, gap: float = 6.0) -> None:
        """Open-play commentary, rate-limited so fast playback doesn't flood the feed."""
        if self.t - self.last_comment < gap:
            return
        self.last_comment = self.t
        self._announce("play", team, text)

    def _announce(self, kind: str, team: int | None, text: str) -> None:
        self.feed.append({"t": round(self.t, 1), "minute": self.minute,
                          "clock": self.clock.label(), "period": self.period,
                          "second": int(self.clock.elapsed), "type": kind, "team": team,
                          "text": text, "score": [self.score[0], self.score[1]]})

    def _frame(self) -> None:
        frame = [round(self.t, 1), round(float(self.ball[0]), 2), round(float(self.ball[1]), 2),
                 round(self.ball_z, 2), float(self.owner)]
        frame.extend(np.round(self.pos.ravel(), 2).tolist())
        self.frames.append(frame)

    def lineup(self) -> list[dict[str, Any]]:
        return [{"index": i, "team": int(self.team_of[i]), "name": sp.player.short_name,
                 "number": sp.number, "position": self.position[i],
                 "player_id": sp.player_id, "active": bool(self.active[i]),
                 "foot": sp.player.preferred_foot,
                 "stamina": round(float(self.stamina[i]) * 100)}
                for i, sp in enumerate(self.players)]

    def bench_info(self, team: int) -> list[dict[str, Any]]:
        return [{"player_id": sp.player_id, "name": sp.player.name, "number": sp.number,
                 "position": sp.position} for sp in self.bench[team]]

    def live_stats(self) -> dict[str, list[float]]:
        total = sum(self.possession_ticks) or 1
        return {
            "possession": [round(100 * self.possession_ticks[t] / total) for t in (0, 1)],
            "shots": [self.stats[t].shots for t in (0, 1)],
            "on_target": [self.stats[t].shots_on_target for t in (0, 1)],
            "xg": [round(float(self.stats[t].xg), 2) for t in (0, 1)],
            "passes": [self.stats[t].passes for t in (0, 1)],
            "pass_pct": [round(100 * self.stats[t].passes_completed / self.stats[t].passes)
                         if self.stats[t].passes else 0 for t in (0, 1)],
            "corners": [self.stats[t].corners for t in (0, 1)],
            "fouls": [self.stats[t].fouls for t in (0, 1)],
        }

    # --- commands -----------------------------------------------------------------------

    def set_instruction(self, team: int, key: str, value: str, *,
                        by_manager: bool = False) -> None:
        """Change one team instruction: the user's command, or the AI manager's decision
        (which announces itself). A user's change also becomes the AI manager's plan."""
        options = self.defs.instructions.get(key)
        if options is None or value not in options.options:
            raise ValueError(f"invalid instruction {key}={value}")
        self.instructions[team][key] = value
        self._effects.clear()
        self._pressing_costs = None
        for i in np.flatnonzero(self.team_of == team).tolist():  # it may suit them better, or worse
            self._rate(i)
            self._judge(i)
        self.emit("instruction", team, key=key, value=value,
                  by="manager" if by_manager else "user")
        if not by_manager:
            self.managers[team].planned(key, value)
            self._announce("tactics", team, f"{key.title()} set to {value}")

    def set_ai_manager(self, team: int, on: bool) -> None:
        """Hand ``team``'s touchline decisions to the AI manager, or take them back."""
        if on and not self.ai_manager[team]:
            self.managers[team].adopt(self)
        self.ai_manager[team] = on

    def debug_snapshot(self) -> dict[str, Any]:
        """What the debug overlay draws: the engine's intentions at this tick, in pitch
        coordinates."""
        restart = self.restart
        return {
            "t": round(self.t, 1), "tick": self.tick_count, "clock": self.clock.display(),
            "state": self.state, "owner": self.owner,
            "restart": None if restart is None else {
                "kind": restart.kind, "variant": restart.variant, "team": restart.team,
                "taker": restart.taker, "wait": round(max(0.0, restart.ready_at - self.t), 1)},
            "teams": [dict(shape) for shape in self.shape_debug],
            "targets": np.round(self.target, 1).ravel().tolist(),
            "urgent": [int(i) for i in np.flatnonzero(self.urgent)],
            "running": [i for i in range(len(self.players)) if self.intent[i].forward],
            "stamina": [round(float(s), 2) for s in self.stamina],
            "decision": self.decision_debug,
            "instructions": [dict(self.instructions[0]), dict(self.instructions[1])],
        }

    def announce_tactics(self, team: int, text: str) -> None:
        self._announce("tactics", team, text)

    def set_formation(self, team: int, key: str) -> None:
        """Re-deploy the players on the pitch into a new shape, keeping everyone on."""
        formation = self.defs.formations[key]
        idx = [int(i) for i in self.team_indices(team)]
        slots = formation.slots
        score = np.zeros((len(idx), len(slots)))
        for r, i in enumerate(idx):
            fam = self.players[i].player.positions
            for c, slot in enumerate(slots):
                score[r, c] = familiarity_factor(fam.get(slot.position, 0)) * 100 + (
                    self.players[i].rating / 100)
        rows, cols = linear_sum_assignment(-score)
        for r, c in zip(rows.tolist(), cols.tolist(), strict=True):
            i, slot = idx[r], slots[c]
            self.slot[i] = slot.id
            self.position[i] = slot.position
            self.group[i] = self.defs.positions[slot.position].group
            self.role[i] = self.defs.roles[slot.default_role]
        self.formation[team] = formation
        self.roles[team] = {}
        self._reshaped()
        self.lineup_version += 1
        self._announce("tactics", team, f"Formation changed to {formation.name}")

    def swap_positions(self, team: int, first_id: int, second_id: int) -> None:
        """Two players on the pitch change places: each takes the other's slot, position and
        role, and walks there. Like a formation change it is made at once, and it moves no
        one but through their targets. A goalkeeper stays in goal."""
        idx = {pid: next((int(i) for i in self.team_indices(team)
                          if self.players[i].player_id == pid), None)
               for pid in (first_id, second_id)}
        a, b = idx[first_id], idx[second_id]
        if a is None or b is None or a == b:
            raise ValueError("invalid position swap")
        if "GK" in (self.position[a], self.position[b]):
            raise ValueError("the goalkeeper can't swap places")
        self.slot[a], self.slot[b] = self.slot[b], self.slot[a]
        self.position[a], self.position[b] = self.position[b], self.position[a]
        self.group[a], self.group[b] = self.group[b], self.group[a]
        self.role[a], self.role[b] = self.role[b], self.role[a]
        self._reshaped()
        self.lineup_version += 1
        self.emit("swap", team, a, other=self.players[b].player_id)
        self._announce("tactics", team, f"{self.players[a].player.name} and "
                                        f"{self.players[b].player.name} swap positions")

    def _on_pitch(self, team: int, player_id: int) -> int | None:
        return next((int(i) for i in self.team_indices(team)
                     if self.players[i].player_id == player_id), None)

    def move_to_slot(self, team: int, player_id: int, slot_id: str) -> None:
        """A player on the pitch takes another slot of the formation: he swaps with whoever
        holds it, or, if it's empty (its player sent off), moves into it and leaves his own
        empty. Made at once, through targets, like a swap. The goalkeeper stays in goal while
        he's on the pitch; once he's gone, an outfielder can take the gloves."""
        i = self._on_pitch(team, player_id)
        slot = next((sl for sl in self.formation[team].slots if sl.id == slot_id), None)
        if i is None or slot is None:
            raise ValueError("invalid move")
        holder = next((int(j) for j in self.team_indices(team) if self.slot[j] == slot_id),
                      None)
        if holder == i:
            return
        if holder is not None:
            self.swap_positions(team, player_id, self.players[holder].player_id)
            return
        if self.position[i] == "GK":
            raise ValueError("the goalkeeper stays in goal")
        self.slot[i] = slot.id
        self.position[i] = slot.position
        self.group[i] = self.defs.positions[slot.position].group
        self.role[i] = self.defs.roles[slot.default_role]
        self._reshaped()
        self.lineup_version += 1
        self.emit("move", team, i, slot=slot.id)
        self._announce("tactics", team, f"{self.players[i].player.name} moves to "
                                        f"{self.defs.positions[slot.position].name}")

    def set_role(self, team: int, player_id: int, role_key: str) -> None:
        """The role a player on the pitch plays in his position, or that a substitute waiting
        to come on will play (one of the roles of that position's group)."""
        role = self.defs.roles.get(role_key)
        i = self._on_pitch(team, player_id)
        if i is not None:
            if role is None or role.group != self.group[i]:
                raise ValueError(f"{role_key} isn't a role for {self.position[i]}")
            self.role[i] = role
            self._reshaped()
            self.roles[team][self.slot[i]] = role.key
            self.lineup_version += 1
            self._announce("tactics", team, f"{self.players[i].player.name} now plays as "
                                            f"{role.name}")
            return
        for k, (t, off, on, _) in enumerate(self.pending_subs):
            if t == team and on == player_id:
                j = self._on_pitch(team, off)
                if j is None or role is None or role.group != self.group[j]:
                    raise ValueError(f"{role_key} isn't a role for that position")
                self.pending_subs[k] = (t, off, on, role.key)
                return
        raise ValueError("that player isn't on the pitch or waiting to come on")

    def cancel_substitution(self, team: int, out_player_id: int) -> None:
        """Take back a substitution still waiting for a stoppage."""
        for k, (t, off, _on, _) in enumerate(self.pending_subs):
            if t == team and off == out_player_id:
                del self.pending_subs[k]
                self.subs_used[team] -= 1
                self._announce("sub_pending", team, "Substitution called off")
                return
        raise ValueError("no such substitution is waiting")

    def substitute(self, team: int, out_player_id: int, in_player_id: int,
                   role: str | None = None) -> None:
        """Make a substitution: straight away if play is stopped, otherwise at the next
        stoppage (the fourth official waits for the ball to go dead)."""
        if self.played_to is not None:
            raise ValueError("nobody can come on for the shootout")
        if self.subs_used[team] >= MAX_SUBS:
            raise ValueError("no substitutions left")
        idx = next((i for i in self.team_indices(team)
                    if self.players[i].player_id == out_player_id), None)
        incoming = next((sp for sp in self.bench[team] if sp.player_id == in_player_id), None)
        if idx is None or incoming is None:
            raise ValueError("invalid substitution")
        if any(t == team and (out_player_id == off or in_player_id == on)
               for t, off, on, _ in self.pending_subs):
            raise ValueError("that change is already waiting to be made")
        if role is not None:
            known = self.defs.roles.get(role)
            if known is None or known.group != self.group[idx]:
                raise ValueError(f"{role} isn't a role for {self.position[idx]}")
        self.subs_used[team] += 1
        self.pending_subs.append((team, out_player_id, in_player_id, role))
        if self.ball_dead:
            self.apply_pending_subs()
        else:
            self._announce("sub_pending", team,
                           f"{incoming.player.name} is waiting to come on for "
                           f"{self.players[idx].player.name}")

    def pending_for(self, team: int) -> list[tuple[int, int]]:
        """Substitutions waiting for a stoppage: (player off, player on)."""
        return [(off, on) for t, off, on, _ in self.pending_subs if t == team]

    def pending_role(self, team: int, in_player_id: int) -> str | None:
        """The role a waiting substitute will play, if one was chosen."""
        return next((role for t, _, on, role in self.pending_subs
                     if t == team and on == in_player_id), None)

    def apply_pending_subs(self) -> None:
        pending, self.pending_subs = self.pending_subs, []
        for team, out_player_id, in_player_id, role in pending:
            idx = next((int(i) for i in self.team_indices(team)
                        if self.players[i].player_id == out_player_id), None)
            incoming = next((sp for sp in self.bench[team] if sp.player_id == in_player_id),
                            None)
            if idx is None or incoming is None:  # e.g. sent off while waiting
                self.subs_used[team] -= 1
                continue
            self._bring_on(team, idx, incoming, role)

    def _bring_on(self, team: int, idx: int, incoming: SheetPlayer,
                  role: str | None = None) -> None:
        outgoing = self.players[idx]
        self.bench[team].remove(incoming)
        entering = SheetPlayer(incoming.player, incoming.number, self.slot[idx],
                               self.position[idx], self.group[idx],
                               role or self.role[idx].key, incoming.rating)
        self._load(int(idx), entering)
        if role is not None:  # the user chose how he plays the outgoing player's position
            self.role[idx] = self.defs.roles[role]
            self._reshaped()
            self.roles[team][self.slot[idx]] = role
        # The replacement comes on at the halfway line and jogs to his position.
        self.pos[idx] = (MID_X, -0.8)
        self.vel[idx] = 0.0
        # A pending restart's taker was chosen among the players then on the pitch. If he has
        # just gone off, choose again rather than leave it to whoever took his place.
        if self.restart is not None and self.restart.taker == idx:
            self.restart.taker = restarts.pick_taker(self, self.restart)
        self.left[outgoing.player_id] = self.now_played
        self.entered[entering.player_id] = self.now_played
        self.lines[entering.player_id] = PlayerLine(entering.player_id,
                                                    self.sheets[team].club_id, started=False)
        self.record_event("sub", team, outgoing.player_id, entering.player_id)
        if not self.at_break:  # half-time changes don't stop play
            # Changes made together are one stoppage: the referee allows for the first, and a
            # little for each one with it.
            together = self.sub_stoppage == self.tick_count
            self.clock.ledger.add("substitution_extra" if together else "substitution")
            self.sub_stoppage = self.tick_count
        self.emit("sub", team, int(idx), out=outgoing.player_id, entering=entering.player_id)
        self.lineup_version += 1
        self._announce("sub", team, f"Substitution: {entering.player.name} replaces "
                                    f"{outgoing.player.name}")

    def send_off(self, i: int, detail: str) -> None:
        sp = self.players[i]
        team = int(self.team_of[i])
        self.lines[sp.player_id].red += 1
        self.stats[team].red += 1
        self.record_event("red", team, sp.player_id, detail=detail)
        self.clock.ledger.add("red_card")
        self._announce("red", team, f"RED CARD! {sp.player.name} is sent off ({detail})")
        self.active[i] = False
        self._squad_changed()
        self.left[sp.player_id] = self.now_played
        if self.owner == i:
            self.owner = -1
        self.lineup_version += 1

    # --- final report -------------------------------------------------------------------

    def report(self) -> MatchReport:
        total = sum(self.possession_ticks) or 1
        for t in (0, 1):
            self.stats[t].possession = round(100 * self.possession_ticks[t] / total, 1)
            self.stats[t].goals = self.score[t]
            self.stats[t].xg = round(float(self.stats[t].xg), 2)
        end = self.now_played
        for pid, line in self.lines.items():
            start = self.entered.get(pid, 0.0)
            stop = self.left.get(pid, end)
            share = (stop - start) / max(end, 1.0)
            line.minutes = max(1, round(share * self.minutes_played_end))
        actions.rate_players(self)
        fitness = {}
        for i, sp in enumerate(self.players):
            fitness[sp.player_id] = round(float(self.stamina[i]) * 100, 1)
        report = MatchReport(
            self.sheets[0].club_id, self.sheets[1].club_id, self.score[0], self.score[1],
            extra_time=self.extra_time,
            home_pens=self.pens[0] if self.pens else None,
            away_pens=self.pens[1] if self.pens else None,
            events=sorted(self.events, key=lambda e: e.minute),
            players=dict(self.lines), home_stats=self.stats[0], away_stats=self.stats[1],
            injuries=list(self.injuries), fitness=fitness,
            bench=[sp.player_id for sheet in self.sheets for sp in sheet.bench],
        )
        return report
