"""Off the ball in possession: data/config/match/attack.yaml (match/engine/attack.py)."""

from pydantic import Field, model_validator

from footsim.defs.common import DefModel, Unit
from footsim.defs.formations import Phase
from footsim.defs.positions import PositionGroup
from footsim.defs.roles import RunType


class TucksDef(DefModel):
    """Where the man on a wing who isn't keeping the width there goes."""

    inside: float
    follows: float = Field(ge=0, le=1)
    share: float = Field(ge=0, le=1)
    takes_over: tuple[float, float]
    over: tuple[float, float]
    far: float = Field(gt=0)
    joins: float = Field(ge=0)
    leaves: float = Field(ge=0)


class KeeperUpDef(DefModel):
    """Where a keeper stands with his own side on the ball."""

    behind: float = Field(ge=0)
    out: tuple[float, float]
    across: float = Field(ge=0, le=1)


class CoversDef(DefModel):
    behind: tuple[float, float]
    apart: float = Field(ge=0)
    across: float = Field(ge=0)
    centre: float = Field(ge=0)
    least: float = Field(ge=0)


class AttackShapeDef(DefModel):
    trail: tuple[float, float]
    between: tuple[float, float]
    back: tuple[float, float]
    meets: float
    covers: CoversDef
    length: tuple[float, float]
    pins: float = Field(ge=0, le=1)
    reach: float = Field(ge=0)
    front: float = Field(gt=0, le=105)
    shift: float = Field(ge=0, le=1)
    keeper: KeeperUpDef
    flank: float = Field(ge=0, le=0.5)
    tucks: TucksDef
    phases: dict[Phase, float]  # ball x at which each phase's shape is taken up in full
    lifts: dict[PositionGroup, dict[Phase, float]]
    ease: float = Field(gt=0)
    catch_up: float = Field(gt=0)
    hurries: float = Field(gt=0, le=1)
    onside: float = Field(gt=0, le=1)


class GivenDef(DefModel):
    """A man who has just played the ball."""

    stays: float = Field(ge=0)
    runs_on: float = Field(ge=0)
    within: float = Field(ge=0)


class SpaceDef(DefModel):
    near: float = Field(gt=0)
    holds: tuple[float, float]
    reach: tuple[float, float]  # m, and more per point of the role's freedom
    support: float = Field(gt=0)
    gap: float = Field(gt=0)
    lane: float = Field(ge=0)
    clear: float = Field(ge=0)
    drift: float = Field(ge=0)
    support_drift: float = Field(ge=0)
    travel: float = Field(ge=0)
    danger: tuple[float, float]  # m of room a goal's worth of a spot counts for: off_ball 0, 100
    misjudged: float = Field(ge=0)
    settled: float = Field(ge=0)
    given: GivenDef


class WhenDef(DefModel):
    """When a run is on, in m: the ball's place, and his own from it."""

    ball: tuple[float, float]  # up the pitch
    wide: tuple[float, float] = (0.0, 34.0)  # the ball's distance from the middle
    ahead: tuple[float, float] = (-105.0, 105.0)  # of the ball
    away: tuple[float, float] = (0.0, 130.0)  # from the ball
    out: tuple[float, float] = (-34.0, 34.0)  # his own, on the ball's side of the middle

    def on(self, bx: float, wide: float, ahead: float, away: float, out: float) -> bool:
        return (self.ball[0] <= bx <= self.ball[1] and self.wide[0] <= wide <= self.wide[1]
                and self.ahead[0] <= ahead <= self.ahead[1] and self.away[0] <= away <= self.away[1]
                and self.out[0] <= out <= self.out[1])


class RunDef(DefModel):
    rate: float = Field(ge=0)  # a second, at a full taste for it
    lasts: tuple[float, float]
    rest: tuple[float, float]  # s before the next one
    effort: float = Field(gt=0, le=1)  # share of top speed
    when: WhenDef


class LapsDef(DefModel):
    """Overlaps and underlaps."""

    ahead: tuple[float, float]
    short: float = Field(ge=0)
    overlap: float = Field(ge=0, le=34)
    underlap: float = Field(ge=0, le=34)
    calls: float = Field(ge=0)


class ArrivesDef(DefModel):
    short: float = Field(gt=0)
    across: tuple[float, float]
    onside: float = Field(ge=0)
    calls: float = Field(ge=0)


class DropsDef(DefModel):
    ahead: float = Field(ge=0)
    back: float = Field(ge=0)
    across: float = Field(ge=0, le=1)


class DriftsDef(DefModel):
    ahead: float
    between: tuple[float, float]
    out: float = Field(ge=0, le=34)


class InvertsDef(DefModel):
    wide: float = Field(ge=0, le=34)
    ahead: float
    short: float = Field(ge=0)
    out: float = Field(ge=0, le=34)


class BehindDef(DefModel):
    """The run in behind the last line."""

    start: tuple[float, float]
    room: float = Field(ge=0)
    beyond: float = Field(gt=0)
    short: float = Field(gt=0)
    bends: float = Field(ge=0, le=1)
    last: float = Field(gt=0)
    gap: float = Field(gt=0)
    far: float = Field(ge=0)
    misread: float = Field(ge=0)
    margin: tuple[float, float]
    slip: float = Field(ge=0)
    release: float = Field(ge=0)
    starts: float = Field(ge=0)
    pace: float = Field(gt=0, le=1)
    slants: float = Field(ge=1)
    waits: float = Field(ge=0)
    goes_on: float = Field(ge=0)
    outside: float = Field(gt=0)


class HurriesDef(DefModel):
    away: float = Field(ge=0)
    effort: float = Field(gt=0, le=1)


class BoxDef(DefModel):
    spots: list[tuple[float, float]] = Field(min_length=1)
    within: float = Field(gt=0)
    up: float = Field(ge=0)
    further_on: float = Field(ge=0)
    start: float = Field(gt=0)
    wide: float = Field(ge=0)
    close: float = Field(gt=0)
    lasts: float = Field(gt=0)
    waits: float = Field(ge=0)
    darts: float = Field(ge=0)
    hurries: HurriesDef


class ReboundsDef(DefModel):
    men: int = Field(ge=0, le=5)
    within: float = Field(gt=0)
    to: float = Field(gt=0)
    apart: tuple[float, float]


class SeeingDef(DefModel):
    base: float = Field(ge=0, le=1)
    vision: float = Field(ge=0, le=1)
    busy: float = Field(ge=0, le=1)
    tight: float = Field(ge=0)


class BreaksDef(DefModel):
    """Runs in behind while the side is on a counter."""

    start: float = Field(gt=0)
    behind: float = Field(ge=0)
    rate: float = Field(gt=0)


class AttackDef(DefModel):
    think_every: int = Field(ge=1)
    shape: AttackShapeDef
    space: SpaceDef
    runs: dict[RunType, RunDef]
    laps: LapsDef
    arrives: ArrivesDef
    drops: DropsDef
    drifts: DriftsDef
    inverts: InvertsDef
    wind: float = Field(ge=0, le=1)
    there: float = Field(ge=0)
    off_ball: tuple[float, float]
    counter: float = Field(gt=0)
    counter_runners: int = Field(ge=0)
    breaks: BreaksDef
    pressed: float = Field(ge=0, le=1)
    pressed_within: float = Field(ge=0)
    taste: dict[PositionGroup, dict[RunType, Unit]]
    behind: BehindDef
    box: BoxDef
    rebounds: ReboundsDef
    seeing: SeeingDef

    @model_validator(mode="after")
    def _complete(self) -> "AttackDef":
        if set(self.runs) != set(RunType):
            raise ValueError("runs needs every type of run")
        if set(self.taste) != set(PositionGroup) - {PositionGroup.GK}:
            raise ValueError("taste needs every outfield position group")
        wanted = [Phase.BUILD_UP, Phase.PROGRESSION, Phase.FINAL_THIRD]
        places = [self.shape.phases[p] for p in wanted if p in self.shape.phases]
        if len(places) != 3 or places != sorted(places):
            raise ValueError("shape.phases needs build_up, progression and final_third, in order")
        return self
