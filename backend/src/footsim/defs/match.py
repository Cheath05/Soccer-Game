"""Match-simulation parameters (data/config/match/*.yaml)."""

from typing import Annotated, Self

from pydantic import Field, field_validator, model_validator

from footsim.defs.common import DefModel
from footsim.defs.formations import Phase
from footsim.defs.positions import PositionGroup
from footsim.defs.presentation import PlaybackPaceDef
from footsim.domain.attributes import ATTR_INDEX


class InstructionDef(DefModel):
    key: str
    label: str
    options: list[str]
    default: str

    @model_validator(mode="after")
    def _default_is_option(self) -> "InstructionDef":
        if self.default not in self.options:
            raise ValueError(f"{self.key}: default {self.default!r} is not an option")
        return self


class ClockDef(DefModel):
    """Added time (data/config/match/clock.yaml; match/engine/clock.py)."""

    limits: dict[int, tuple[int, int]]  # per period: the least and most minutes shown
    base_seconds: dict[int, float]  # per period: time lost that's always there
    allowance: dict[str, float]  # seconds per kind of stoppage
    max_overrun_seconds: float = Field(ge=0)

    @model_validator(mode="after")
    def _every_period(self) -> Self:
        for period in (1, 2, 3, 4):
            if period not in self.limits or period not in self.base_seconds:
                raise ValueError(f"clock: period {period} needs limits and base_seconds")
            low, high = self.limits[period]
            if not 0 <= low <= high:
                raise ValueError(f"clock: period {period} limits must be 0 <= least <= most")
        return self


class VenueDef(DefModel):
    """How big a ground the viewer draws, from 0 (a park) to 1 (the biggest there is)."""

    capacity: float = Field(gt=0)  # a ground holding this many is size 1
    reputation: tuple[float, float]  # club reputations of sizes 0 and 1, when it isn't known
    neutral: float = Field(ge=0, le=1)
    smallest: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _ordered(self) -> "VenueDef":
        if self.reputation[1] <= self.reputation[0]:
            raise ValueError("venue: reputation must run from low to high")
        return self


class PresentationDef(DefModel):
    """How a watched match is played back (data/config/match/presentation.yaml). None of it
    changes the match itself: the engine always simulates the full 90 minutes."""

    real_seconds_per_half: float = Field(gt=0)  # a 45-minute half at 1x takes this long
    speeds: list[float]
    default_speed: float
    max_frames_per_second: int = Field(gt=0)
    lookahead_seconds: float = Field(ge=0)  # real seconds of play sent ahead of what's shown
    send_ahead: float = Field(ge=0)  # match seconds of play the viewer has in hand at least
    pace: PlaybackPaceDef  # how the time in a half is shared out
    highlight_before: float = Field(ge=0)  # game seconds shown before a highlight
    highlight_after: float = Field(ge=0)
    highlight_whistle: float = Field(ge=0)  # game seconds shown before a break
    highlight_rate: float = Field(gt=0)  # match seconds per real second in one, at most
    goal_pause: float = Field(ge=0)  # real seconds the picture holds on a goal
    actions_before: float = Field(ge=0)  # match seconds of actions sent with the first frames
    venue: VenueDef

    @model_validator(mode="after")
    def _default_speed_offered(self) -> "PresentationDef":
        if self.default_speed not in self.speeds:
            raise ValueError("default_speed must be one of speeds")
        return self


class RestartTiming(DefModel):
    setup: tuple[float, float]  # match seconds from the award to the earliest kick
    max_setup: float = Field(gt=0)  # taken by then, even if players are still arriving

    @model_validator(mode="after")
    def _ordered(self) -> "RestartTiming":
        low, high = self.setup
        if not 0 <= low <= high <= self.max_setup:
            raise ValueError("need 0 <= setup low <= setup high <= max_setup")
        return self


RESTART_KINDS = ("throw_in", "long_throw", "goal_kick", "corner", "free_kick",
                 "dangerous_free_kick", "quick_free_kick", "offside", "penalty", "kickoff",
                 "kickoff_after_goal")


class FreeKickDef(DefModel):
    """One near their goal: put into the box, or a shot."""

    within: float = Field(gt=0, le=52)  # m from their goal line
    line: float = Field(gt=0, lt=1)  # the defence's line, as a share of the ball's own distance...
    line_between: tuple[float, float]  # ...but no nearer or further out than these (m)
    onside: float = Field(ge=0)  # m the runners wait short of that line
    shot_within: float = Field(gt=0)  # m from the goal line, and across from the middle...
    shot_across: float = Field(gt=0)
    shot: float = Field(ge=0, le=1)  # ...how often one from there is a shot
    into_box: float = Field(ge=0, le=1)  # how often one that isn't a shot is put in there
    # Each runner: where he waits across the line (m from the middle, + towards the side the ball
    # comes from), and where he runs to (m from the goal line, and across).
    runs: tuple[tuple[float, float, float], ...] = Field(min_length=1, max_length=8)


class ShootoutDef(DefModel):
    """A penalty shootout, as it's played out."""

    walk: float = Field(gt=0, le=1)
    keepers: float = Field(gt=0, le=1)
    runs: float = Field(gt=0, le=1)
    ready: tuple[float, float]
    off_line: float = Field(ge=0)
    apart: float = Field(gt=0)
    holds: float = Field(ge=0, le=1)
    after: float = Field(gt=0)
    celebrates: float = Field(gt=0)


class RestartsDef(DefModel):
    """Dead-ball restarts in the agent engine (data/config/match/restarts.yaml)."""

    ball_out: float = Field(ge=0)
    timing: dict[str, RestartTiming]
    second_phase: float = Field(ge=0)  # s everyone stays in the box after a ball into it
    second_phase_range: float = Field(gt=0)
    edges: float = Field(gt=0)  # m each man moves towards the ball at a time meanwhile...
    edges_to: float = Field(ge=0)  # ...up to this near it
    keeper_stays: float = Field(ge=0)
    quick_free_kick_chance: float = Field(ge=0, le=1)
    free_kick: FreeKickDef
    corner_attackers: int = Field(ge=1, le=9)
    min_corner_attackers: int = Field(ge=0, le=9)
    corner_waits: float = Field(gt=0)  # m out that they wait, and how far they run in from there
    corner_run: float = Field(ge=0)
    corner_in: float = Field(ge=0, le=1)
    long_throw_range: float = Field(gt=0)
    long_throw_strength: float = Field(ge=1, le=99)
    late_minute: int = Field(ge=0, le=120)
    time_wasting: float = Field(gt=0)
    hurry: float = Field(gt=0)
    time_wasting_allowance: float = Field(ge=0, le=1)
    shootout: ShootoutDef
    taker_hurry_margin: float = Field(ge=0)  # s; the taker runs to the ball only if late

    @model_validator(mode="after")
    def _all_kinds(self) -> "RestartsDef":
        missing = set(RESTART_KINDS) - set(self.timing)
        if missing:
            raise ValueError(f"restart timing missing for {sorted(missing)}")
        return self


class YellowCardDef(DefModel):
    base: float = Field(ge=0, le=1)
    sliding: float = Field(ge=0, le=1)
    aggressive: float = Field(ge=0, le=1)
    from_behind: float = Field(ge=0, le=1)
    tactical: float = Field(ge=0, le=1)


class RedCardDef(DefModel):
    base: float = Field(ge=0, le=1)
    reckless: float = Field(ge=0, le=1)


class DogsoDef(DefModel):
    """Denying an obvious goal-scoring opportunity (Law 12)."""

    max_distance: float = Field(gt=0)  # m from goal: further out, no foul denies an obvious one
    corridor: float = Field(gt=0)  # m either side of his line to goal a covering defender is in
    care: float = Field(ge=0, le=1)  # the last man fouls this much less: he'd be sent off


class CrowdDef(DefModel):
    """What it adds to have more than one opponent round the man on the ball."""

    within: float = Field(gt=0)
    tackles: float = Field(ge=0)
    edge: float = Field(ge=0)
    most: int = Field(ge=0)


class FacingDef(DefModel):
    """Which way the man on the ball is turned (actions._turn)."""

    opens: tuple[float, float]
    round: tuple[float, float]
    running: float = Field(gt=0)
    tight: float = Field(ge=0)
    held: tuple[float, float]
    passes: float = Field(gt=0, le=180)
    shoots: float = Field(gt=0, le=180)


class CarryingDef(DefModel):
    """What running with the ball looks like to the man on it (actions._carry_options)."""

    met: float = Field(ge=0)
    clear: float = Field(gt=0)
    keeps: float = Field(ge=0, le=1)
    shadowed: float = Field(ge=0, le=1)
    within: float = Field(gt=0)
    gains: float = Field(gt=0)
    effort: float = Field(gt=0, le=1)
    quicker: float = Field(gt=0, le=1)


class PressedDef(DefModel):
    """When the man on the ball moves it on early, with an opponent coming."""

    within: float = Field(gt=0)
    sees: float = Field(ge=0, le=180)
    contact: tuple[float, float]
    settles: tuple[float, float]


class ClaimsDef(DefModel):
    """A keeper coming for a cross."""

    out: float = Field(ge=0)
    reach: float = Field(gt=0)
    chance: tuple[float, float]
    crowded: float = Field(gt=0, le=1)


class HeadedPassDef(DefModel):
    """A header to a team-mate, or away."""

    zones: list[float] = Field(min_length=2)
    clears: list[Annotated[float, Field(ge=0, le=1)]]
    nearest: float = Field(ge=0)
    usual: float = Field(gt=0)
    furthest: float = Field(gt=0)
    room: float = Field(ge=0)
    enough: float = Field(gt=0)
    free: float
    forward: float
    far: float = Field(ge=0)
    careless: float = Field(ge=0)
    strays: float = Field(ge=0)
    fought: float = Field(ge=0)
    leads: float = Field(ge=0)
    pace: float = Field(gt=0)
    height: float = Field(gt=0)
    lands: float = Field(ge=0)

    @model_validator(mode="after")
    def _zones(self) -> "HeadedPassDef":
        if len(self.clears) != len(self.zones) or sorted(self.zones) != self.zones:
            raise ValueError("clears needs a value for each zone, and the zones in order")
        return self


class DropsDef(DefModel):
    """A ball somebody gets his head to that goes to nobody."""

    turns: float = Field(ge=0)
    pace: tuple[float, float]
    lift: tuple[float, float]
    height: float = Field(ge=0)


class AerialDef(DefModel):
    """A ball in the air (match/engine/aerial.py)."""

    jump: float = Field(gt=0)
    lands: float = Field(gt=0)
    reach: float = Field(gt=0)
    scale: float = Field(gt=0)
    facing: float
    foul: float = Field(ge=0, le=1)
    pushes: float = Field(ge=0, le=1)
    high: float = Field(ge=0, le=1)
    goal_side: float
    start: float = Field(gt=0)
    shoots: float = Field(ge=0)
    holds: float = Field(ge=0, le=1)
    alone: float = Field(gt=0)
    heads: tuple[float, float]
    claims: ClaimsDef
    passes: HeadedPassDef
    drops: DropsDef


class FoulTimingDef(DefModel):
    reference: float = Field(ge=0, le=100)
    per_point: float = Field(ge=0)
    least: float = Field(ge=0, le=1)
    most: float = Field(ge=1)


class FoulsByPlaceDef(DefModel):
    """How much likelier a challenge is to be a foul the further it is from the fouler's goal."""

    near: tuple[float, float]  # m from his own goal, and x the foul chance there...
    far: tuple[float, float]  # ...and the same further up, in proportion in between

    def at(self, x: float) -> float:
        (a, low), (b, high) = self.near, self.far
        return low + (high - low) * min(max((x - a) / (b - a), 0.0), 1.0)


class PatienceDef(DefModel):
    after: float = Field(ge=0)
    grows: float = Field(ge=0)


class SmothersDef(DefModel):
    """A keeper going down at the feet of a man in his box."""

    reach: float = Field(gt=0)
    rate: float = Field(ge=0)
    edge: float
    fouls: float = Field(ge=0, le=1)
    sees: float = Field(gt=0)


class SlidesDef(DefModel):
    """When a man goes to ground for the ball."""

    stretching: float = Field(ge=0)
    facing: float = Field(ge=0, le=1)
    chasing: float = Field(ge=0, le=1)


class DuelsDef(DefModel):
    """Tackles, take-ons, fouls and cards in the agent engine (data/config/match/duels.yaml)."""

    engage_radius: float = Field(gt=0)
    slides: SlidesDef
    reaction: tuple[float, float]
    tackle_rate: float = Field(ge=0)
    tackle_rate_deep: float = Field(ge=0)
    patience: PatienceDef
    smothers: SmothersDef
    careful_in_own_box: float = Field(ge=0, le=1)
    box_foul_scale: float = Field(ge=0, le=1)
    poked: tuple[float, float]
    tackle_cooldown: float = Field(ge=0)
    beaten_recovery: float = Field(ge=0)
    take_on_cooldown: float = Field(ge=0)
    contact_radius: float = Field(gt=0)
    take_on_speed: float = Field(ge=0)
    take_on_appetite: float = Field(ge=0, le=1)
    crowd: CrowdDef
    carrying: CarryingDef
    facing: FacingDef
    pressed: PressedDef
    tackle_edge: float
    take_on_edge: float
    keep_after_tackle: tuple[float, float]
    aerial: AerialDef
    foul_chance: float = Field(ge=0, le=1)
    temper_level: float = Field(gt=0, le=99)
    foul_timing: FoulTimingDef
    fouls_by_place: FoulsByPlaceDef
    tactical_foul_chance: float = Field(ge=0, le=1)
    booked_caution: float = Field(ge=0, le=1)
    aggression_cards: tuple[float, float]  # aggression over which a foul's card risk grows
    yellow: YellowCardDef
    red: RedCardDef
    dogso: DogsoDef

    @model_validator(mode="after")
    def _aggression_range(self) -> "DuelsDef":
        if self.aggression_cards[1] <= self.aggression_cards[0]:
            raise ValueError("aggression_cards must run from low to high")
        return self


class MishitsDef(DefModel):
    """Passes a player gets badly wrong."""

    chance: float = Field(ge=0, le=1)
    lofted: float = Field(ge=0)
    pressure: float = Field(ge=0)
    worse: float = Field(ge=1)


class PassExecutionDef(DefModel):
    long: float = Field(gt=0)
    keeper_throws: float = Field(ge=0)
    throw_in: float = Field(ge=1, le=99)
    base: float = Field(ge=0)
    skill: float = Field(ge=0)
    curve: float = Field(gt=0)
    pressure: float = Field(ge=0)
    composure: float = Field(ge=0, le=1)  # how much the passer's composure decides pressure's cost
    fatigue: float = Field(ge=0)
    first_time: float = Field(ge=0)  # share more when it's played first time
    still: float = Field(gt=0, le=1)  # share of it with the ball lying still
    per_metre: float = Field(ge=0)  # any pass
    lofted_per_metre: float = Field(ge=0)  # more for a ball in the air
    lofted: float = Field(ge=0)
    length_skill: float = Field(ge=0)
    length_per_metre: float = Field(ge=0)  # a ground pass's pace
    lofted_length_per_metre: float = Field(ge=0)  # more for where a ball in the air lands
    mishits: MishitsDef


class ControlDef(DefModel):
    slips: float = Field(ge=0, le=1)
    teammate: float = Field(ge=0, le=1)
    read_delay: tuple[float, float]  # s to read a pass's real path: best to worst anticipation
    retouch_lockout: float = Field(ge=0)  # s before a player can touch his own heavy touch again
    lets_it_come: float  # s to spare on every opponent with which he waits for a pass
    pressure_radius: float = Field(gt=0)
    pressure_penalty: float = Field(ge=0, le=1)
    pressure_touch: tuple[float, float]  # x this, for a first touch of 0 and of 100
    least: float = Field(ge=0, le=1)  # his chance of keeping it, however hard it is
    heavy_touch_speed: tuple[float, float]
    heavy_touch_turns: float = Field(ge=0)


class PaceDef(DefModel):
    roll_friction: float = Field(gt=0)  # m/s^2: how fast a ball on the ground slows down
    arrive: float = Field(gt=0)  # m/s a ground pass arrives at, at zero length
    arrive_per_metre: float = Field(ge=0)  # longer passes are struck to arrive faster
    varies: float = Field(ge=0)
    hardest: float = Field(gt=0)  # m/s off his foot
    safer_by: float = Field(ge=0, le=1)
    sees_danger: tuple[float, float]  # how often he thinks of it, decisions 0 to 100
    arrive_back: float = Field(gt=0)  # m/s for a pass back towards our own goal area
    back_zone: float = Field(ge=0)  # m from our own goal line where passes are played softly


class EstimateDef(DefModel):
    """What the passer reckons on beyond the pass itself."""

    strays: tuple[float, float]  # m of room at which its man still gets to one off target, and
                                 # how often
    regather: tuple[float, float]  # heavy touch won back: no opponent near, one on top of him
    closing: float = Field(ge=0, le=1)  # share of his running the nearest opponent spends
                                        # closing the receiver down before the ball arrives
    bends: float = Field(ge=0)  # m a receiver can come to meet one struck off line, for each
    adjusts: float = Field(ge=0)  # second it travels, and one over- or underhit
    reach: float = Field(gt=0, le=1)  # share of a man's reach to the ball he counts on...
    edge: float = Field(gt=0)  # ...and how sharply in reach turns into out of it (m)
    under: float = Field(ge=0)  # m from where one in the air drops a man can be to go up for it


class MarkingDef(DefModel):
    reference: float = Field(ge=0, le=100)
    goal_side: float = Field(gt=0)
    goal_side_per_point: float = Field(ge=0)
    goal_side_min: float = Field(gt=0)
    commitment: float = Field(ge=0, le=1)
    commitment_per_point: float = Field(ge=0)
    commitment_max: float = Field(ge=0, le=1)
    tracks: float = Field(ge=0)
    loosens: float = Field(ge=0)
    loosens_from: float = Field(ge=0)
    loosest: float = Field(ge=1)
    ball_side: float = Field(ge=0)
    ahead: tuple[float, float]
    near_goal: float = Field(ge=0, le=1)
    within: tuple[float, float]
    steps_out: tuple[float, float]
    sinks: float = Field(ge=0)


class AssignDef(DefModel):
    """Who marks whom (match/engine/defence.py)."""

    think_every: int = Field(ge=1)
    zone: float = Field(gt=0)
    now: float = Field(ge=0)
    from_ball: float = Field(ge=0)
    stick: float = Field(ge=0)
    runner: float = Field(ge=0)
    reach_up: float = Field(ge=0)


class TrackingDef(DefModel):
    """Going with a man who runs."""

    notices: tuple[float, float]  # s at concentration, anticipation and positioning 0 and 100
    tired: float = Field(ge=0, le=1)
    running: float = Field(ge=0)
    goal_side: float = Field(ge=0)
    ahead: float = Field(ge=0)
    close: float = Field(ge=0)
    closes: float = Field(gt=0)
    flat_out: float = Field(gt=0, le=1)
    covers: float = Field(ge=0)
    covers_across: float = Field(ge=0, le=1)


class LineStepDef(DefModel):
    """The back line dropping off from an open ball and stepping up on a shut-down one."""

    open: float = Field(gt=0)
    shut: float = Field(gt=0)
    back_pass: float = Field(ge=0)
    drops_at: float = Field(gt=0)
    steps_at: float = Field(gt=0)


class ByDistanceDef(DefModel):
    """A length that grows with how far the ball is from our goal (m)."""

    base: float = Field(ge=0)
    per_metre: float = Field(ge=0)
    most: float = Field(default=200.0, gt=0)

    def at(self, distance: float) -> float:
        return min(self.base + self.per_metre * distance, self.most)


class CoverDef(DefModel):
    """The men behind the one who goes to the ball."""

    behind: float = Field(gt=0)
    further: float = Field(ge=0)
    apart: float = Field(ge=0)
    within: float = Field(gt=0)
    effort: float = Field(gt=0, le=1)
    flat_out: float = Field(gt=0)
    stick: float = Field(ge=0)


class PressDef(DefModel):
    arrives: float = Field(gt=0)  # s he takes to close him down
    shuffles: float = Field(ge=0)
    stand_off: ByDistanceDef
    close: float = Field(gt=0)
    commits: float = Field(ge=0)
    aggression: tuple[float, float]
    from_near: float = Field(ge=0)
    lasts: float = Field(gt=0)
    steady: float = Field(ge=0)
    stays: float = Field(gt=0, le=1)
    danger: float = Field(ge=0)
    danger_within: float = Field(ge=0)
    danger_men: int = Field(ge=1)
    hunts: float = Field(ge=0)
    travelling: float = Field(ge=1)
    meets: float = Field(ge=0)
    beats: float = Field(ge=0)
    goes_up: float = Field(ge=0)
    inside: float = Field(ge=0)
    central: float = Field(ge=0)
    cover: CoverDef
    stick: float = Field(ge=0)
    bias: float = Field(ge=0)


class ReadingDef(DefModel):
    """Seconds before an opponent sets off for a ball, at ratings 0 and 100."""

    passes: tuple[float, float]
    loose: tuple[float, float]


class CatchUpDef(DefModel):
    """Seconds a defender out of his place gives himself to get back to it."""

    near: float = Field(gt=0)
    far: float = Field(gt=0)
    between: tuple[float, float]
    easy: float = Field(ge=1)
    behind: float = Field(ge=0, le=1)
    works: tuple[float, float]  # x this for one who hardly works for the side, and who always does


class OffHisLineDef(DefModel):
    """How far off his line a keeper stands, by how far away the ball is."""

    ball: list[float] = Field(min_length=2)
    out: list[float]

    @model_validator(mode="after")
    def _matches(self) -> "OffHisLineDef":
        if sorted(self.ball) != self.ball or len(self.out) != len(self.ball):
            raise ValueError("ball must go up, with a distance out for each")
        return self


class SpillsDef(DefModel):
    pace: tuple[float, float]
    turns: float = Field(ge=0)


class KeeperOutDef(DefModel):
    """Where a keeper stands, and when he leaves his goal."""

    off_his_line: OffHisLineDef
    hands: float = Field(gt=0)
    sweeps: float = Field(ge=0)
    sure: tuple[float, float]
    surer: float = Field(ge=0)
    outside: float = Field(ge=0)
    leaves: float = Field(ge=0)
    gets: tuple[float, float]
    sets: float = Field(gt=0)
    clear: float = Field(ge=0)
    closes: float = Field(ge=0)
    closes_wide: float = Field(ge=0)
    halfway: tuple[float, float]
    rushes: float = Field(ge=0)
    holds: tuple[float, float]
    quick: tuple[float, float]
    caught: int = Field(ge=0)
    walks_out: float = Field(ge=0)
    spills: SpillsDef


class BlocksDef(DefModel):
    reference: float = Field(ge=0, le=100)
    near: float = Field(ge=0)
    far: float = Field(gt=0)
    reach: float = Field(gt=0)
    reach_per_point: float = Field(ge=0)
    reach_min: float = Field(gt=0)
    chance: float = Field(ge=0, le=1)
    chance_per_point: float = Field(ge=0)
    header: float = Field(ge=0)
    chance_max: float = Field(ge=0, le=1)
    max: float = Field(ge=0, le=1)


class DefendingLinesDef(DefModel):
    back_base: float
    back_least: float = Field(ge=0)
    mid_gap: ByDistanceDef
    front_gap: ByDistanceDef
    outlet: ByDistanceDef
    up_front: float = Field(ge=0)
    width: ByDistanceDef
    slides: tuple[float, float]
    drop_within: float = Field(ge=0)
    drop: dict[PositionGroup, float]
    phases: dict[Phase, float]
    ease: float = Field(gt=0)
    ease_up: float = Field(gt=0)


class ShapeFatigueDef(DefModel):
    """How a tired side's shape loosens (match-believability.md section J). A side's tiredness
    is 1 minus its outfield players' mean stamina: 0 at kick-off, about 0.2-0.3 late on."""

    press: float = Field(ge=0, le=1)  # its pressing trigger shrinks by this x tiredness
    gap: float = Field(ge=0)  # the widest gaps behind its midfield and forwards grow by this


class ChangeOverDef(DefModel):
    """How long a side waits before it takes up its new shape when the ball changes sides."""

    within: float = Field(gt=0)
    slower: float = Field(ge=0)


class MindsDef(DefModel):
    """How long (s) a man in no hurry takes to shift from one place to another."""

    attacking: float = Field(ge=0)
    defending: float = Field(ge=0)
    near_goal: float = Field(ge=0)
    between: tuple[float, float]
    runs_on: float = Field(ge=0)
    onside: float = Field(gt=0)


class ShapeDef(DefModel):
    """Where a side stands out of possession (data/config/match/shape.yaml)."""

    lead: float = Field(ge=0)
    leads_pass: float = Field(ge=0, le=1)
    sure: ChangeOverDef
    minds: MindsDef
    room: ByDistanceDef
    kickoff: tuple[float, float]
    defending: DefendingLinesDef
    fatigue: ShapeFatigueDef


class RatingScale(DefModel):
    """Something a rating (0-100) decides: ``base`` and so much more per point."""

    base: float = Field(gt=0)
    per_rating: float = Field(ge=0)

    def at(self, rating: float) -> float:
        return self.base + self.per_rating * rating


class SpeedDef(RatingScale):
    tired: float = Field(ge=0, lt=1)


class AccelerationDef(RatingScale):
    fades_at: float = Field(gt=1)


class GaitsDef(DefModel):
    walk: float = Field(gt=0, le=1)
    per_metre: float = Field(ge=0)
    jog: float = Field(gt=0, le=1)
    ease: float = Field(gt=0, le=1)
    settle: float = Field(gt=0)


class WithBallDef(DefModel):
    """Shares of his running a player keeps with the ball, at dribbling 0 and 100."""

    speed: tuple[float, float]
    tight: tuple[float, float]
    tight_radius: float = Field(ge=0)
    agility: tuple[float, float]


class WindDef(DefModel):
    """A player's short-term energy: sprints use it up, easier running gives it back. Pairs are
    at stamina 0 and 100."""

    sprint_from: float = Field(gt=0, lt=1)
    lasts: tuple[float, float]
    recovers_below: float = Field(gt=0, lt=1)
    refills_in: tuple[float, float]
    speed_loss: float = Field(ge=0, lt=1)
    acceleration_loss: float = Field(ge=0, lt=1)

    @model_validator(mode="after")
    def _seconds(self) -> Self:
        if min(*self.lasts, *self.refills_in) <= 0:
            raise ValueError("wind: lasts and refills_in are seconds, above 0")
        if self.recovers_below > self.sprint_from:
            raise ValueError("wind: it can't come back at a sprint")
        return self


class StaminaDef(DefModel):
    base: float = Field(ge=0)
    per_speed_sq: float = Field(ge=0)
    rating: tuple[float, float]  # drain multiplier at stamina 0 and 100


class MovementDef(DefModel):
    """How players run (data/config/match/movement.yaml; match/engine/movement.py)."""

    speed: SpeedDef
    acceleration: AccelerationDef
    braking: RatingScale
    turning: RatingScale
    gaits: GaitsDef
    with_ball: WithBallDef
    wind: WindDef
    stamina: StaminaDef


class ShotChanceDef(DefModel):
    """The fitted logistic for a shot's chance of scoring (its xG)."""

    intercept: float
    angle: float
    distance: float
    header: float
    cone: float
    cone_max: int = Field(ge=0)
    closeness: float
    beaten: float
    beaten_below: float = Field(ge=0, le=1)


class ShotReferenceDef(DefModel):
    shot: float = Field(ge=1, le=99)
    first_time: float = Field(ge=1, le=99)
    long_shot: float = Field(ge=1, le=99)
    free_kick: float = Field(ge=1, le=99)
    header: float = Field(ge=1, le=99)
    keeper: float = Field(ge=1, le=99)


class SetShotDef(DefModel):
    """A shot at a set piece, with nobody closing him down."""

    xg: float = Field(gt=0, lt=1)
    on_target: float = Field(gt=0, le=1)


class FreeKickShotDef(DefModel):
    xg: float = Field(gt=0, lt=1)
    within: float = Field(gt=0)  # m from goal it's worth that from
    per_metre: float = Field(ge=0)
    least: float = Field(gt=0, lt=1)
    furthest: float = Field(gt=0)  # m from goal: nobody has a shot from further out


class KeepingDef(DefModel):
    """What the keeper takes off a shot's chance of going in."""

    per_ten: float = Field(ge=0)
    close: float = Field(ge=0)
    far: float = Field(gt=0)
    alone: float = Field(ge=0)
    nobody: float = Field(ge=0)


class BallWorthDef(DefModel):
    base: float = Field(ge=0)
    forward: float = Field(ge=0)
    near_goal: float = Field(ge=0)
    falls: float = Field(gt=0)
    across: float = Field(gt=0)


class OpenedDef(DefModel):
    each: float = Field(ge=0)
    most: float = Field(ge=0, le=10)
    by_goal: float = Field(ge=0)
    per_metre: float = Field(ge=0)


class WorthDef(DefModel):
    """What having the ball is worth from place to place, and what losing it costs
    (data/config/match/worth.yaml)."""

    ball: BallWorthDef
    reply: float = Field(ge=0)
    opened: OpenedDef


class OnTargetDef(DefModel):
    """How often a shot that isn't blocked is on target."""

    foot: tuple[float, float]
    header: tuple[float, float]
    close: float = Field(ge=0)
    pressed: float = Field(ge=0, le=1)
    per_ten: float = Field(ge=0)
    least: float = Field(ge=0, le=1)


class SavedDef(DefModel):
    """What the keeper does with a shot he gets to: holds it, tips it behind, or pushes it away."""

    holds: tuple[float, float]
    handling: float = Field(ge=0)
    most: float = Field(ge=0, le=1)
    corner: float = Field(ge=0, le=1)
    out: tuple[float, float]
    aside: tuple[float, float]
    lift: tuple[float, float]


class BlockedShotDef(DefModel):
    """Where a shot goes off the man who blocks it: away, behind, or loose."""

    cleared: float = Field(ge=0, le=1)
    corner: float = Field(ge=0, le=1)
    pace: tuple[float, float]
    lift: tuple[float, float]
    spread: float = Field(ge=0)


class ShootingDef(DefModel):
    """A shot's chance, the ratings it stands for, and when a player goes for goal
    (data/config/match/shooting.yaml)."""

    chance: ShotChanceDef
    reference: ShotReferenceDef
    long: float = Field(gt=0)
    finishing: float = Field(ge=0)
    keeping: KeepingDef
    penalty: SetShotDef
    free_kick: FreeKickShotDef
    on_target: OnTargetDef
    saved: SavedDef
    blocked: BlockedShotDef
    header_xg: float = Field(ge=0, le=1)


class ShotPressureDef(DefModel):
    radius: float = Field(gt=0)
    reference: float = Field(ge=0, le=100)
    per_point: float = Field(ge=0)
    composure_reference: float = Field(ge=0, le=100)
    composure_nerveless: float = Field(gt=100)


class TouchPressureDef(DefModel):
    reference: float = Field(ge=0, le=100)
    per_point: float = Field(ge=0)
    most: float = Field(ge=1)


class ClearedDef(DefModel):
    """How a clearance leaves him: m/s along the ground, and up."""

    pace: tuple[float, float]
    lift: tuple[float, float]


class ClearancesDef(DefModel):
    box: float = Field(ge=0, le=1)
    third: float = Field(ge=0, le=1)
    radius: float = Field(gt=0)
    composure_reference: float = Field(ge=0, le=100)
    behind_within: float = Field(ge=0)
    behind: float = Field(ge=0, le=1)
    wide: float = Field(ge=0, le=1)
    near_side: float = Field(ge=0, le=1)
    turns: float = Field(ge=0)
    wide_turns: tuple[float, float]
    kicked: ClearedDef
    headed: ClearedDef


class CrossBlockDef(DefModel):
    within: float = Field(ge=0)
    reach: float = Field(ge=0)
    chance: float = Field(ge=0, le=1)
    per_point: float = Field(ge=0)
    corner: float = Field(ge=0, le=1)
    throw: float = Field(ge=0, le=1)
    turns: float = Field(ge=0)
    comes_off: tuple[float, float]
    lift: tuple[float, float]


class DefendingDef(DefModel):
    """How defenders' ratings decide their marking, blocks and pressure on shooters
    (data/config/match/defending.yaml)."""

    assign: AssignDef
    tracking: TrackingDef
    line: LineStepDef
    press: PressDef
    reading: ReadingDef
    squeeze: float = Field(ge=0, lt=1)
    catch_up: CatchUpDef
    keeper: KeeperOutDef
    marking: MarkingDef
    blocks: BlocksDef
    shot_pressure: ShotPressureDef
    touch_pressure: TouchPressureDef
    clearances: ClearancesDef
    cross_block: CrossBlockDef


class SlowBallDef(DefModel):
    slow: float = Field(gt=0)
    fast: float = Field(gt=0)
    takes: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _in_order(self) -> "SlowBallDef":
        if self.slow >= self.fast:
            raise ValueError("slow must be below fast")
        return self


class BlockedDef(DefModel):
    """A pass struck straight at an opponent, before he can have read it."""

    reach: float = Field(ge=0)
    chance: float = Field(ge=0, le=1)
    comes_off: tuple[float, float]
    turns: float = Field(ge=0)


class AirDef(DefModel):
    """How far a ball to feet has to go before it's played in the air."""

    never: float = Field(ge=0)
    always: float = Field(gt=0)


class LooseBallDef(DefModel):
    """How hard a ball nobody has is to bring down, by its pace."""

    calm: float = Field(ge=0)
    wild: float = Field(gt=0)
    least: float = Field(ge=0, le=1)


class TouchlineDef(DefModel):
    """A ball that comes off somebody near a touchline."""

    share: float = Field(ge=0, le=1)
    falls: float = Field(gt=0)
    pace: tuple[float, float]
    turns: float = Field(ge=0)


class IntoBoxDef(DefModel):
    """A ball into their box."""

    reach: float = Field(ge=0)
    chance: float = Field(ge=0, le=1)
    cuts: float = Field(gt=0, le=2)
    marked: float = Field(ge=0, le=1)


class CutOutDef(DefModel):
    """What becomes of a pass an opponent gets to."""

    keeps: tuple[float, float]
    turns: float = Field(ge=0)
    runs_on: tuple[float, float]
    slowest: float = Field(ge=0)


class ShoulderDef(DefModel):
    """A long ball over the top for a man standing up against their last line."""

    within: float = Field(ge=0)
    beyond: float = Field(ge=0)
    late: float = Field(ge=0)


class FinishDef(DefModel):
    """A man clean through on goal."""

    runs: float = Field(gt=0)
    shoots: float = Field(ge=0)
    shot: float = Field(gt=0)
    in_the_way: float = Field(ge=0)


class FlightDef(DefModel):
    """How long a ball in the air is up."""

    base: float = Field(ge=0)
    pace: float = Field(gt=0)
    least: float = Field(gt=0)
    most: float = Field(gt=0)


class RangesDef(DefModel):
    """The longest ball anybody looks for, m."""

    usual: float = Field(gt=0)
    throw: float = Field(gt=0)
    long_throw: float = Field(gt=0)
    to_keeper: float = Field(gt=0)


class SquareDef(DefModel):
    """How much worse being clean through is out to the side."""

    within: float = Field(ge=0)
    falls: float = Field(gt=0)
    least: float = Field(ge=0, le=1)


class ThroughDef(DefModel):
    """A ball for a man to run on to (match/engine/through.py)."""

    leads: list[Annotated[float, Field(gt=0)]] = Field(min_length=1)
    slowest: float = Field(ge=0)
    hardest: float = Field(gt=0)
    furthest: float = Field(gt=0)
    over_from: float = Field(ge=0)
    shoulder: ShoulderDef
    timing: float = Field(gt=0)
    scale: float = Field(gt=0)
    bends: float = Field(ge=0)
    adjusts: float = Field(ge=0)
    control: float = Field(ge=0, le=1)
    header: float = Field(ge=0, le=1)
    clean: float = Field(ge=0, le=1)
    fades: float = Field(gt=0)
    square: SquareDef
    finish: FinishDef


class CrossDef(DefModel):
    start: float = Field(gt=0)
    wide: float = Field(ge=0)
    set_piece: float = Field(gt=0)
    deep: float = Field(gt=0)
    across: float = Field(gt=0)
    value: float = Field(gt=0)
    corner_out: float = Field(ge=0)
    contest: float = Field(ge=0)
    contesters: int = Field(ge=0)


class RoomDef(DefModel):
    """What having the ball somewhere is worth with an opponent near."""

    tight: float = Field(ge=0, le=1)
    clear: float = Field(gt=0)


class PassingDef(DefModel):
    """Passing, first touch and clearances (data/config/match/passing.yaml)."""

    room: RoomDef
    execution: PassExecutionDef
    control: ControlDef
    offside_blind_spot: float = Field(ge=0)  # m beyond the line a passer may not notice
    target_area: float = Field(gt=0)
    goes_for_it: float = Field(gt=0, le=2)
    in_its_way: float = Field(gt=0)
    intercept_scale: float = Field(gt=0, le=2)
    blocked: BlockedDef
    box: IntoBoxDef
    touchline: TouchlineDef
    cut_out: CutOutDef
    loose_ball: LooseBallDef
    air: AirDef
    flight: FlightDef
    ranges: RangesDef
    slow_ball: SlowBallDef
    through: ThroughDef
    cross: CrossDef
    estimate: EstimateDef
    pace: PaceDef


class MentalityEffect(DefModel):
    push: float
    shoot_preference: float
    rest: int = Field(ge=0, le=10)  # outfield players who stay behind the ball
    covers: int = Field(ge=0, le=10)  # ...and goal-side of their furthest forward
    runners: int = Field(ge=0, le=10)  # forward runs at once
    runs: float = Field(ge=0)
    box: int = Field(ge=0, le=6)


class PressingEffect(DefModel):
    starts: float = Field(gt=0)  # m from our goal the ball is when somebody first goes to it
    trigger: float = Field(gt=0)
    closes: float = Field(gt=0)  # x how far off he stands
    pressers: int = Field(ge=1, le=4)
    commits: float = Field(gt=0)  # x how often they go in for it, and tackle
    all_mark: bool  # its forwards pick men up wherever the ball is
    fatigue: float = Field(gt=0)
    hunt: float = Field(ge=0)  # s after losing it...
    hunters: int = Field(ge=1, le=4)  # ...that this many go straight after it


class LineEffect(DefModel):
    share: float = Field(gt=0, lt=1)  # of the ball's distance from our goal
    most: float = Field(gt=0)  # m from our goal
    drop: float = Field(ge=0)  # m, from a man with time on the ball
    step: float = Field(ge=0)  # m, up on a man who's shut down
    breaks: float = Field(ge=0)  # x the tempo's


class WidthEffect(DefModel):
    width: float = Field(gt=0, le=68)
    touch: float = Field(ge=0)  # m from the touchline the man holding the width stands
    overlap: float = Field(ge=0)
    underlap: float = Field(ge=0)
    invert: float = Field(ge=0)
    crosses: float  # pull of putting a cross in
    defends: float = Field(gt=0)  # x how wide the side stands without the ball


class TempoEffect(DefModel):
    hold: float = Field(gt=0)
    keeper: float = Field(ge=0, le=1)  # between the least and the most he holds it (defending.yaml)
    first: float = Field(ge=0)  # x how often a ball is played first time
    hurry: float
    care: float
    breaks: float = Field(ge=0)  # x how long a counter lasts, and how keenly it goes forward


class PassingEffect(DefModel):
    directness: float
    support: int = Field(ge=0, le=6)
    behind: float = Field(ge=0)
    drop: float = Field(ge=0)
    wary: float = Field(ge=0)  # x how much a pass to a man with room is preferred
    high: float  # pull of a ball in the air to somebody further forward...
    heads: float  # ...and for each 10 points he's better there than his marker
    outlets: int = Field(ge=0, le=3)  # how many stay up the pitch with the side pinned back


class DemandsDef(DefModel):
    """What a way of playing asks of the men who play it: x at 0 and at 100 of what it takes."""

    rushed: tuple[float, float]  # what a fast tempo costs: a pass (composure), a choice (decisions)
    presses: tuple[float, float]  # how far a man goes to the ball (skills.yaml presses)...
    least: float = Field(gt=0)  # ...and at least this
    header: float = Field(gt=0)  # tens of points a man can count as better in the air (heads)


class SureDef(DefModel):
    """How sure of his job a man is in the way his side plays (match/styles.py sure)."""

    ratings: tuple[str, ...] = Field(min_length=1)
    suits: float = Field(ge=0)
    most: float = Field(ge=0)
    close: tuple[float, float, float]

    @field_validator("ratings")
    @classmethod
    def _known(cls, ratings: tuple[str, ...]) -> tuple[str, ...]:
        if unknown := [name for name in ratings if name not in ATTR_INDEX]:
            raise ValueError(f"no such ratings: {unknown}")
        return ratings


class TransitionDef(DefModel):
    reaction: tuple[float, float]
    reaction_fatigue: float = Field(ge=0, le=1)  # alertness x (1 - this x (1 - stamina))
    at_once: int = Field(ge=0)
    runs_on: float = Field(ge=0)
    runs_on_effort: float = Field(ge=0, le=1)
    counter_hold: float = Field(gt=0)
    counter_window: float = Field(gt=0)
    counter_unset: int = Field(ge=0, le=10)
    counter_runs: float = Field(ge=0)
    counter_forward: float = Field(ge=0)


class ManagerDef(DefModel):
    """How a computer-controlled side's manager reads the match (match/engine/manager.py)."""

    review_every: float = Field(gt=0)
    sample_every: float = Field(gt=0)
    memory: float = Field(gt=0)
    min_samples: int = Field(ge=1)
    late: int = Field(ge=1)
    very_late: int = Field(ge=1)
    protect_from: int = Field(ge=1)
    high_line: float = Field(gt=0, le=1)
    press_zone: float = Field(gt=0)
    press_radius: float = Field(gt=0)
    high_press: float = Field(gt=0)


class TacticsDef(DefModel):
    """What each team instruction does in the agent engine (data/config/match/tactics.yaml).
    Keys are the instruction levels in match/instructions/team.yaml."""

    mentality: dict[str, MentalityEffect]
    pressing: dict[str, PressingEffect]
    line: dict[str, LineEffect]
    width: dict[str, WidthEffect]
    tempo: dict[str, TempoEffect]
    passing: dict[str, PassingEffect]
    demands: DemandsDef
    sure: SureDef
    transition: TransitionDef
    manager: ManagerDef


class InstructionEffect(DefModel):
    own_goals: float = 1.0  # multiplier on own expected goals
    opponent_goals: float = 1.0  # multiplier on the opponent's expected goals
    fatigue: float = 1.0  # multiplier on stamina drain


class QuickEngineParams(DefModel):
    """Fast statistical engine for matches nobody watches (Tier 1 in the design)."""

    base_goals: float = Field(gt=0)  # expected goals for level teams, per 90 minutes
    home_advantage: float = Field(ge=1)  # home xG multiplier; away is divided by it
    attack_beta: float  # per overall point of (attack - opposing defence)
    midfield_beta: float  # per overall point of (midfield - opposing midfield)
    second_half_share: float = Field(gt=0, lt=1)
    attack_weights: dict[PositionGroup, float]
    defence_weights: dict[PositionGroup, float]
    midfield_weights: dict[PositionGroup, float]
    scorer_weights: dict[PositionGroup, float]
    assist_weights: dict[PositionGroup, float]
    assist_share: float = Field(ge=0, le=1)
    own_goal_share: float = Field(ge=0, le=1)
    penalty_share: float = Field(ge=0, le=1)
    xg_per_shot: float = Field(gt=0)
    on_target_share: float = Field(gt=0, lt=1)
    yellows_per_team: float = Field(ge=0)
    straight_reds_per_team: float = Field(ge=0)
    red_card_own_goals: float  # multiplier on a side's xG while it's a man down
    red_card_opponent_goals: float
    injuries_per_team: float = Field(ge=0)
    chasing_own_goals: float  # trailing side after chasing_minute
    chasing_opponent_goals: float
    chasing_minute: int
    easing_lead: int = Field(ge=1)  # a side this many goals up eases off...
    easing_own_goals: float = Field(gt=0, le=1)  # ...scoring at this fraction of its rate
    subs_per_team: int = Field(ge=0, le=5)
    instructions: dict[str, dict[str, InstructionEffect]] = {}


class FastResultsParams(DefModel):
    """Fast results for leagues not fully simulated (match/fast.py, fast_results.yaml)."""

    goals_scale: float = Field(gt=0)  # on the fast engine's expected goals
    extra_time_share: float = Field(ge=0, le=1)  # extra time's goals against 90 minutes'
    subs_per_team: int = Field(ge=0, le=5)
    sub_minutes: tuple[int, int]
    rest_chance: float = Field(ge=0, le=1)  # an outfield starter rested for a substitute
    rating_noise: float = Field(ge=0)
    # The minutes the fast engine plays beyond a match's 90 (its added time): fitness and
    # injuries are over 90 plus these.
    added_minutes: float = Field(ge=0, le=15)

    @model_validator(mode="after")
    def _minutes(self) -> Self:
        low, high = self.sub_minutes
        if not 1 <= low <= high <= 89:
            raise ValueError("sub_minutes must be a range within the 90 minutes")
        return self


class RefereeBiasDef(DefModel):
    foul: float = Field(ge=0, le=1)
    card: float = Field(ge=0, le=1)


class CrowdEffectDef(DefModel):
    decisions: float = Field(ge=0, le=1)
    execution: float = Field(ge=0, le=1)


class FamiliarityDef(DefModel):
    """The home side knows its ground: at any pressure, a gap in pass error and in first-touch
    control (Step 2.1's second mechanism)."""

    execution: float = Field(ge=0, le=1)
    control: float = Field(ge=0, le=1)
    decisions: float = Field(ge=0, le=1)


class HomeAdvantageDef(DefModel):
    """How the crowd tilts a match towards the home side (data/config/match/home_advantage.yaml).
    Each value is a relative gap between the sides, split evenly between them."""

    referee: RefereeBiasDef
    crowd: CrowdEffectDef
    familiarity: FamiliarityDef
