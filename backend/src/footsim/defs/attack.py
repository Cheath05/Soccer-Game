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
    over: float = Field(ge=0)


class AttackShapeDef(DefModel):
    trail: tuple[float, float]
    back: tuple[float, float]
    meets: float
    length: tuple[float, float]
    pins: float = Field(ge=0, le=1)
    reach: float = Field(ge=0)
    front: float = Field(gt=0, le=105)
    shift: float = Field(ge=0, le=1)
    tucks: TucksDef
    phases: dict[Phase, float]  # ball x at which each phase's shape is taken up in full
    lifts: dict[PositionGroup, dict[Phase, float]]
    ease: float = Field(gt=0)
    catch_up: float = Field(gt=0)


class SpaceDef(DefModel):
    near: float = Field(gt=0)
    holds: tuple[float, float]
    reach: tuple[float, float]  # m, and more per point of the role's freedom
    support: float = Field(gt=0)
    gap: float = Field(gt=0)
    lane: float = Field(ge=0)
    drift: float = Field(ge=0)
    support_drift: float = Field(ge=0)
    travel: float = Field(ge=0)
    misjudged: float = Field(ge=0)


class RunDef(DefModel):
    rate: float = Field(ge=0)  # a second, at a full taste for it
    lasts: tuple[float, float]
    rest: tuple[float, float]  # s before the next one
    effort: float = Field(gt=0, le=1)  # share of top speed


class BehindDef(DefModel):
    """The run in behind the last line."""

    ball: float = Field(ge=0)
    start: float = Field(gt=0)
    room: float = Field(ge=0)
    beyond: float = Field(gt=0)
    margin: tuple[float, float]
    slip: float = Field(ge=0)
    release: float = Field(ge=0)
    starts: float = Field(ge=0)
    pace: float = Field(gt=0, le=1)
    waits: float = Field(ge=0)
    outside: float = Field(gt=0)


class BoxDef(DefModel):
    start: float = Field(gt=0)
    wide: float = Field(ge=0)
    close: float = Field(gt=0)
    lasts: float = Field(gt=0)
    waits: float = Field(ge=0)
    darts: float = Field(ge=0)


class ReboundsDef(DefModel):
    men: int = Field(ge=0, le=5)
    within: float = Field(gt=0)
    to: float = Field(gt=0)


class SeeingDef(DefModel):
    base: float = Field(ge=0, le=1)
    vision: float = Field(ge=0, le=1)
    busy: float = Field(ge=0, le=1)


class AttackDef(DefModel):
    think_every: int = Field(ge=1)
    shape: AttackShapeDef
    space: SpaceDef
    runs: dict[RunType, RunDef]
    wind: float = Field(ge=0, le=1)
    off_ball: tuple[float, float]
    counter: float = Field(gt=0)
    pressed: float = Field(ge=0, le=1)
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
