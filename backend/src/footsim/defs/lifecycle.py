"""Careers ending and starting (data/config/rules/lifecycle.yaml): see world/lifecycle.py."""

from pydantic import Field, model_validator

from footsim.defs.common import DefModel


class RetirementDef(DefModel):
    by_age: list[tuple[int, float]]  # (from age, chance he retires at a season's end)
    keeper_years: int = Field(ge=0)  # keepers play this many years longer
    ageless_factor: float = Field(ge=0)  # an ageless player's chance is scaled by this
    good_from: float  # a player at least this good keeps going longer...
    good_factor: float = Field(ge=0)
    poor_below: float  # ...and one below this stops sooner
    poor_factor: float = Field(ge=0)
    free_agent_factor: float = Field(ge=0)  # nobody has signed him
    free_agent_leave: float = Field(ge=0, le=1)  # an unsigned free agent leaves the game
    news_from: float  # other clubs' players this good make the news when they retire

    @model_validator(mode="after")
    def _ascending(self) -> "RetirementDef":
        ages = [a for a, _ in self.by_age]
        if ages != sorted(ages):
            raise ValueError("by_age must run from the youngest age up")
        return self


class FreeAgentsDef(DefModel):
    """Free agents nobody signs give up during the season, not only at its end
    (world/lifecycle.py ``free_agents_leave``)."""

    monthly_by_age: list[tuple[int, float]]  # (from age, chance a month he leaves the game)
    good_from: float  # a free agent at least this good keeps looking longer...
    good_factor: float = Field(ge=0)  # ...his chance scaled by this

    @model_validator(mode="after")
    def _ascending(self) -> "FreeAgentsDef":
        ages = [a for a, _ in self.monthly_by_age]
        if ages != sorted(ages):
            raise ValueError("monthly_by_age must run from the youngest age up")
        if any(not 0 <= c <= 1 for _, c in self.monthly_by_age):
            raise ValueError("monthly_by_age chances must be between 0 and 1")
        return self


class YouthDef(DefModel):
    intake: list[tuple[int, int]]  # (club reputation from, players a year)
    intake_sd: float = Field(ge=0)  # spread of a club's intake from one year to the next
    ages: tuple[int, int]
    overall: list[tuple[int, float]]  # (club reputation from, mean overall of a new player)
    overall_sd: float = Field(ge=0)
    potential: list[tuple[int, float]]  # (club reputation from, mean potential)
    potential_sd: float = Field(ge=0)
    potential_room: float = Field(ge=0)  # potential at least this far above his overall
    max_potential: int = Field(ge=1, le=99)
    home_nation: float = Field(ge=0, le=1)  # share from the club's own country
    positions: dict[str, float]  # position code -> share of intakes
    contract_age: int  # his first contract runs to the end of the season he turns this
    left_footed: dict[str, float]  # chance he's left-footed: "left" positions and the rest
    weak_foot: tuple[int, int]  # range of his weaker foot (1-5)
    skill_moves: tuple[int, int]  # range of his skill moves (1-5)


class SquadsDef(DefModel):
    max_players: int = Field(ge=11)  # a computer-run club with more releases its weakest...
    keep: int = Field(ge=11)  # ...down to this many
    young_until: int  # a player this old or younger counts some of his remaining potential...
    potential_weight: float = Field(ge=0, le=1)  # ...this share of it
    keepers_kept: int = Field(ge=1)  # the best this many keepers are never released
    user_min_players: int = Field(ge=11)  # the user can't release below this many seniors...
    user_min_keepers: int = Field(ge=1)  # ...or this many keepers

    @model_validator(mode="after")
    def _ordered(self) -> "SquadsDef":
        if self.keep > self.max_players:
            raise ValueError("keep must not exceed max_players")
        return self


class HallOfFameDef(DefModel):
    """Who goes into the user's club's Hall of fame (api/hall_of_fame.py): this many
    appearances for the club, and at least one of the rest."""

    min_apps: int = Field(default=40, ge=1)
    min_rating: float = 7.0  # average match rating
    min_goals: int = 20
    min_assists: int = 20
    national_title: bool = True  # or a national (league or NCAA) title won with the club


class LifecycleDef(DefModel):
    retirement: RetirementDef
    free_agents: FreeAgentsDef
    youth: YouthDef
    squads: SquadsDef
    hall_of_fame: HallOfFameDef = Field(default_factory=HallOfFameDef)
