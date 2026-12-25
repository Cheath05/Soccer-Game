"""What the man on the ball does with it, and how soon: data/config/match/choosing.yaml
(match/engine/actions.py decide)."""

from pydantic import Field, model_validator

from footsim.defs.common import DefModel


class SpaceDef(DefModel):
    """How much room the man a pass is for has (m)."""

    least: float = Field(ge=0)
    usual: float
    most: float


class PassPullDef(DefModel):
    safe: float = Field(ge=0)
    zones: list[float] = Field(min_length=2)
    near: list[float]
    usual: float = Field(gt=0)
    far: float = Field(gt=0)
    ahead: list[float]
    back: list[float]
    long: list[float]
    over: list[float]
    over_from: float = Field(ge=0)
    closest: float = Field(ge=0)
    cramped: float = Field(ge=0)
    crowded: float = Field(ge=0)
    throws: float
    free: float = Field(ge=0)
    room: SpaceDef

    @model_validator(mode="after")
    def _by_zone(self) -> "PassPullDef":
        if sorted(self.zones) != self.zones:
            raise ValueError("zones must go up the pitch")
        if any(len(each) != len(self.zones)
               for each in (self.near, self.ahead, self.back, self.long, self.over)):
            raise ValueError("near, ahead, back, long and over need a value for each zone")
        return self


class ShotPullDef(DefModel):
    tenth: float
    per_log: tuple[float, float]
    wide: float = Field(ge=0)
    least: float = Field(ge=0, lt=1)
    far: float = Field(gt=0)


class CrossPullDef(DefModel):
    base: float
    per_10m: float
    per_man: float


class InRangeDef(DefModel):
    within: float = Field(ge=0)
    again: float = Field(gt=0)
    later: tuple[float, float]


class CarryPullDef(DefModel):
    runs: float
    inside: float
    central: float = Field(ge=0)
    at_a_man: float
    waits: float
    before: float = Field(ge=0)
    again: tuple[float, float]
    in_range: InRangeDef


class ClearingDef(DefModel):
    pull: float
    within: float = Field(ge=0)
    pressed: float = Field(ge=0, le=1)
    length: float = Field(gt=0)
    wide: float = Field(ge=0)
    kept: float = Field(ge=0, le=1)


class LeaningsDef(DefModel):
    """How far instructions and roles move a pull."""

    forward: float = Field(ge=0)
    longer: float = Field(ge=0)
    risk: float = Field(ge=0)
    dribble: float = Field(ge=0)
    crosses: float = Field(ge=0)
    shoots: float = Field(ge=0)
    long_shots: float = Field(ge=0)
    ahead: float = Field(ge=0)
    usual: float = Field(ge=0, le=100)


class FirstTimeDef(DefModel):
    most: float = Field(ge=0, le=1)
    per_metre: float = Field(ge=0)
    least: float = Field(ge=0, le=1)
    touch: float


class OnTheRunDef(DefModel):
    faster: float = Field(ge=0)
    leans: tuple[float, float]
    ahead: float = Field(ge=0)
    through: float = Field(ge=0)
    effort: float = Field(gt=0, le=1)


class StrollDef(DefModel):
    effort: float = Field(ge=0, le=1)
    inside: float
    furthest: float = Field(ge=0)
    room: float = Field(ge=0)
    nearly: float = Field(ge=0)
    further: float = Field(gt=0)
    walks: float = Field(gt=0, le=1)


class GuessworkDef(DefModel):
    """How much of a choice is chance (every pull is divided by it)."""

    decisions: tuple[float, float]
    tired: float = Field(ge=0)


class ChoosingDef(DefModel):
    worth: tuple[float, float]
    guesswork: GuessworkDef
    tired: float = Field(ge=0)
    passes: PassPullDef
    shots: ShotPullDef
    crosses: CrossPullDef
    carries: CarryPullDef
    clearing: ClearingDef
    leanings: LeaningsDef
    first_time: FirstTimeDef
    spread: float = Field(ge=0)
    presses: float = Field(gt=0)
    on_the_run: OnTheRunDef
    strolls: StrollDef
