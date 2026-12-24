"""Coaches the manager can hire (data/config/rules/coaches.yaml, world/managing/coaches.py)."""

from pydantic import Field, field_validator, model_validator

from footsim.defs.common import DefModel
from footsim.domain.attributes import ATTR_INDEX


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


class DrilledDef(DefModel):
    """What knowing its style does for a side on the pitch."""

    points: float = Field(ge=0)
    ratings: tuple[str, ...] = Field(min_length=1)
    close: tuple[float, float, float]

    @field_validator("ratings")
    @classmethod
    def _known(cls, ratings: tuple[str, ...]) -> tuple[str, ...]:
        if unknown := [name for name in ratings if name not in ATTR_INDEX]:
            raise ValueError(f"no such ratings: {unknown}")
        return ratings


class CoachesDef(DefModel):
    staff: int = Field(ge=1)
    tiers: tuple[CoachTierDef, ...] = Field(min_length=1)
    pay_range: tuple[float, float]
    signing: float = Field(ge=0)
    leaving: float = Field(ge=0)
    forgets: float = Field(ge=0)
    market: CoachMarketDef
    focus: float = Field(ge=1)
    match: DrilledDef

    @model_validator(mode="after")
    def _in_order(self) -> "CoachesDef":
        for low, high in zip(self.tiers, self.tiers[1:], strict=False):
            if high.pay <= low.pay or high.known[0] <= low.known[0]:
                raise ValueError("each tier of coach must be better, and dearer, than the last")
        return self
