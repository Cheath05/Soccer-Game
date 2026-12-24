"""What the man on the ball does with it, and how soon: data/config/match/choosing.yaml
(match/engine/actions.py decide)."""

from pydantic import Field

from footsim.defs.common import DefModel


class PassPullDef(DefModel):
    safe: float = Field(ge=0)
    near: float = Field(ge=0)
    far: float = Field(gt=0)
    high: float
    restarts: dict[str, float]  # x near, for a pass that takes a restart


class ShotPullDef(DefModel):
    tenth: float
    per_log: tuple[float, float]
    wide: float = Field(ge=0)
    least: float = Field(ge=0, lt=1)


class CrossPullDef(DefModel):
    base: float
    per_10m: float
    per_man: float


class CarryPullDef(DefModel):
    runs: float
    at_a_man: float
    waits: float
    clears: float


class LeaningsDef(DefModel):
    """How far instructions and roles move a pull."""

    forward: float = Field(ge=0)
    longer: float = Field(ge=0, lt=1)
    risk: float = Field(ge=0)
    dribble: float = Field(ge=0)
    shoots: float = Field(ge=0)
    long_shots: float = Field(ge=0)


class FirstTimeDef(DefModel):
    most: float = Field(ge=0, le=1)
    per_metre: float = Field(ge=0)
    least: float = Field(ge=0, le=1)
    touch: float


class StrollDef(DefModel):
    effort: float = Field(ge=0, le=1)
    furthest: float = Field(ge=0)
    room: float = Field(ge=0)


class ChoosingDef(DefModel):
    worth: tuple[float, float]
    tired: float = Field(ge=0)
    passes: PassPullDef
    shots: ShotPullDef
    crosses: CrossPullDef
    carries: CarryPullDef
    leanings: LeaningsDef
    first_time: FirstTimeDef
    spread: float = Field(ge=0)
    presses: float = Field(gt=0)
    strolls: StrollDef
