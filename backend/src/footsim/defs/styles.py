"""Ways of playing: instructions that go together, and what they ask of a side
(data/config/match/styles.yaml)."""

from collections.abc import Mapping

from pydantic import Field, model_validator

from footsim.defs.common import DefModel
from footsim.defs.positions import PositionGroup
from footsim.defs.skills import Blend


class NeedDef(DefModel):
    name: str  # as a player reads it, e.g. "pace up front"
    share: float = Field(gt=0, le=1)
    who: tuple[PositionGroup, ...] = Field(min_length=1)
    ratings: Blend


class StyleDef(DefModel):
    key: str
    name: str
    about: str
    risk: str = ""
    instructions: Mapping[str, str]
    needs: tuple[NeedDef, ...]

    @model_validator(mode="after")
    def _whole(self) -> "StyleDef":
        if self.needs and abs(sum(n.share for n in self.needs) - 1) > 1e-6:
            raise ValueError(f"{self.key}: the shares of its needs must add up to 1")
        return self
