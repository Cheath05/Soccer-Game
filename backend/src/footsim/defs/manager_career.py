"""The manager's own career (data/config/rules/manager.yaml, world/managing)."""

from typing import Self

from pydantic import Field, model_validator

from footsim.defs.common import DefModel

Curve = list[tuple[float, float]]


def along(curve: Curve, x: float) -> float:
    """``curve`` at ``x``: straight lines between its points, flat beyond them."""
    if x <= curve[0][0]:
        return curve[0][1]
    for (x0, y0), (x1, y1) in zip(curve, curve[1:], strict=False):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return curve[-1][1]


class PayDef(DefModel):
    club: Curve = Field(min_length=1)
    college: Curve = Field(min_length=1)
    nation_share: float = Field(ge=0, le=1)
    per_point: float = Field(ge=0)
    range: tuple[float, float]
    years: tuple[int, int]
    raise_from: float = Field(ge=1)


class TrainingSkill(DefModel):
    growth: float = Field(ge=0)
    positions: float = Field(ge=0)


class RecruitingSkill(DefModel):
    potential: float = Field(ge=0)
    overall: float = Field(ge=0)
    prestige: float = Field(ge=0)


class PeopleSkill(DefModel):
    wages: float = Field(ge=0, le=0.05)
    stay: float = Field(ge=0)
    talks: float = Field(ge=0)


class ScoutingSkill(DefModel):
    knowledge: float = Field(ge=0)


class SkillsDef(DefModel):
    levels: int = Field(ge=2)
    first_cost: int = Field(gt=0)
    cost_growth: float = Field(ge=1)
    weeks: int = Field(ge=0)
    training: TrainingSkill
    recruiting: RecruitingSkill
    people: PeopleSkill
    scouting: ScoutingSkill

    def cost(self, level: int) -> int:
        """What the course from ``level`` to the next costs (EUR, two significant figures)."""
        exact = self.first_cost * self.cost_growth ** (level - 1)
        return int(float(f"{exact:.1e}"))

    def course_weeks(self, level: int) -> int:
        return self.weeks + level


class ManagerReputationDef(DefModel):
    per_place: float = Field(ge=0)
    most: float = Field(ge=0)
    title: float = Field(ge=0)
    pull: float = Field(ge=0, le=1)
    college_rank: float = Field(ge=0)
    college_title: float = Field(ge=0)


class JobsDef(DefModel):
    sacked: Curve
    moves_on: float = Field(ge=0, le=1)
    summer_moves_on: float = Field(ge=0, le=1)
    college_month: int = Field(ge=1, le=12)
    college_moves_on: float = Field(ge=0, le=1)
    college_sacked: float = Field(ge=0, le=1)
    college_gap: float = Field(ge=0, le=1)
    open_days: int = Field(ge=1)
    max_open: int = Field(ge=1)
    max_applications: int = Field(ge=1)
    answer_days: tuple[int, int]
    scale: float = Field(gt=0)
    per_level: float = Field(ge=0)
    crossing: float = Field(ge=0)
    per_year: float = Field(ge=0)
    offer_days: int = Field(ge=1)
    wait_days: int = Field(ge=0)
    approach_day: int = Field(ge=1, le=28)
    approach: float = Field(ge=0, le=1)
    approach_min_chance: float = Field(ge=0, le=1)
    approach_below: float = Field(ge=0)
    approach_pay: float = Field(ge=1)


class TalksDef(DefModel):
    agree: dict[int, float]  # the rise asked for, percent: the chance they agree
    walk_away: float = Field(ge=0, le=1)


class ManagerCareerDef(DefModel):
    pay: PayDef
    skills: SkillsDef
    reputation: ManagerReputationDef
    jobs: JobsDef
    talks: TalksDef

    @model_validator(mode="after")
    def _curves_rise(self) -> Self:
        for curve in (self.pay.club, self.pay.college, self.jobs.sacked):
            if [x for x, _ in curve] != sorted({x for x, _ in curve}):
                raise ValueError("a curve's points must be in order")
        return self
