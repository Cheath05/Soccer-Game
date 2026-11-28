"""How a league match moved off a cup or European date is rearranged (world/cups.py _free_day;
data/config/rules/rescheduling.yaml)."""

from pydantic import Field

from footsim.defs.common import DefModel


class ReschedulingDef(DefModel):
    # A moved match first takes a free day this close to its date (a Saturday match after a
    # Thursday European tie goes to the Sunday or Monday), before the nearest free midweek.
    nearby_days: int = Field(ge=0, le=3)
    # The fewest clear days a club gets between two matches when a crowded season has no day
    # with the usual rest left (cups.py REST_DAYS).
    crowded_rest_days: int = Field(ge=1, le=2)
