"""Coaches the manager can hire (data/config/rules/coaches.yaml, world/managing/coaches.py)."""

from pydantic import Field, model_validator

from footsim.defs.common import DefModel


class CoachTierDef(DefModel):
    name: str
    pay: int = Field(gt=0)  # EUR a year
    known: tuple[float, float]  # how well a side can learn his own style from him, and his second
    weeks: int = Field(gt=0)
    growth: float = Field(ge=0)
    reputation: float = Field(ge=0, le=99)


class CoachMarketDef(DefModel):
    size: int = Field(ge=1)
    tiers: tuple[float, float, float]
    second: float = Field(ge=0, le=1)


class CoachesDef(DefModel):
    staff: int = Field(ge=1)
    tiers: tuple[CoachTierDef, ...] = Field(min_length=1)
    pay_range: tuple[float, float]
    signing: float = Field(ge=0)
    leaving: float = Field(ge=0)
    forgets: float = Field(ge=0)
    market: CoachMarketDef
    focus: float = Field(ge=0, le=1)
    drilled: float = Field(ge=0)  # points, on the pitch (match/tactics.yaml sure)

    @model_validator(mode="after")
    def _in_order(self) -> "CoachesDef":
        for low, high in zip(self.tiers, self.tiers[1:], strict=False):
            if high.pay <= low.pay or high.known[0] <= low.known[0]:
                raise ValueError("each tier of coach must be better, and dearer, than the last")
        return self
