"""How clubs' reputations move between seasons: data/config/rules/reputation.yaml."""

from pydantic import Field

from footsim.defs.common import DefModel


class ReputationDriftDef(DefModel):
    drift: float = Field(ge=0, le=1)
    # A club at least this far from its target moves at least this far (reputations are whole
    # numbers, so a quarter of a gap under 2 used to round to no move at all).
    min_step: float = Field(ge=0)
    league_weight: float = Field(ge=0, le=1)
    title_bonus: float = Field(ge=0)
    cup_bonus: float = Field(ge=0)
    news_change: float = Field(ge=0)
