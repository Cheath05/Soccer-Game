"""The transfer market's rules (W4): data/config/transfers/market.yaml."""

from typing import Self

from pydantic import Field, model_validator

from footsim.defs.common import DefModel


class RoleMultipliers(DefModel):
    key: float = Field(gt=0)
    starter: float = Field(gt=0)
    rotation: float = Field(gt=0)
    surplus: float = Field(gt=0)


class AnswerWeights(DefModel):
    """The player's answer to a move: weights of what he weighs up."""

    reputation: float = Field(ge=0)
    wage: float = Field(ge=0)
    starting: float = Field(ge=0)
    listed: float = Field(ge=0)
    noise: float = Field(ge=0)


class LoanLengths(DefModel):
    """An AI borrower's choice of a loan's length (world/loans.py ``LENGTHS``)."""

    weights: dict[str, float]
    two_seasons_max_age: float = Field(gt=0)

    @model_validator(mode="after")
    def _known(self) -> Self:
        if set(self.weights) != {"half", "season", "two_seasons"} or not any(
                w > 0 for w in self.weights.values()) or min(self.weights.values()) < 0:
            raise ValueError("loan_lengths.weights: half, season and two_seasons, not all 0")
        return self


class RenewalDef(DefModel):
    """Renewing a contract for the length the user picks."""

    wage_per_year_off: float = Field(ge=0)
    max_years: list[tuple[float, int]]  # (age up to, the longest he'll sign)


class ClausesDef(DefModel):
    """Sell-on and buy-back clauses in a sale (world/clauses.py)."""

    sell_on_max: int = Field(ge=0, le=100)
    sell_on_step: int = Field(ge=1)
    sell_on_cost: float = Field(ge=0, le=1)
    buy_back_max_years: int = Field(ge=1)
    buy_back_min_ratio: float = Field(gt=0)
    buy_back_free_ratio: float = Field(gt=0)
    buy_back_cost_per_year: float = Field(ge=0)
    max_discount: float = Field(ge=0, lt=1)
    ai_max_age: float = Field(gt=0)
    ai_sell_on_chance: float = Field(ge=0, le=1)
    ai_sell_on_percent: tuple[int, int]
    ai_buy_back_chance: float = Field(ge=0, le=1)
    ai_buy_back_gap: float = Field(ge=0)
    ai_buy_back_ratio: tuple[float, float]
    ai_buy_back_years: tuple[int, int]
    ai_buy_back_trigger: float = Field(gt=0)
    ai_buy_back_level_gap: float = Field(ge=0)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.buy_back_free_ratio <= self.buy_back_min_ratio:
            raise ValueError("buy_back_free_ratio must be above buy_back_min_ratio")
        for name in ("ai_sell_on_percent", "ai_buy_back_ratio", "ai_buy_back_years"):
            low, high = getattr(self, name)
            if high < low:
                raise ValueError(f"{name}: {low} > {high}")
        if self.ai_sell_on_percent[1] > self.sell_on_max:
            raise ValueError("ai_sell_on_percent beyond sell_on_max")
        if self.ai_buy_back_ratio[0] < self.buy_back_min_ratio:
            raise ValueError("ai_buy_back_ratio below buy_back_min_ratio")
        if self.ai_buy_back_years[1] > self.buy_back_max_years:
            raise ValueError("ai_buy_back_years beyond buy_back_max_years")
        return self


class MarketDef(DefModel):
    default_window_nation: str  # whose windows a club from a country without a calendar follows
    interval_days: int = Field(ge=1)
    deadline_days: int = Field(ge=0)
    deadline_activity: float = Field(ge=0, le=1)
    outside_league_activity: float = Field(ge=0, le=1)
    max_in_summer: int = Field(ge=0)
    max_in_winter: int = Field(ge=0)
    max_out: int = Field(ge=0)
    needs_per_day: int = Field(ge=1)
    offer_days: int = Field(ge=1)
    max_bids_for_user: int = Field(ge=0)
    bids_per_window: int = Field(ge=0)
    moved_rest_days: int = Field(ge=0)
    max_news: int = Field(ge=0)
    candidates_per_need: int = Field(ge=1)
    loan_max_age: float = Field(gt=0)
    loan_level_gap: float = Field(ge=0)
    loan_share: float = Field(ge=0, le=1)
    loan_lengths: LoanLengths
    depth_per_slot: int = Field(ge=1)
    keepers_wanted: int = Field(ge=1)
    squad_max: int = Field(ge=11)
    weak_gap: float = Field(ge=0)
    improve_urgency: float = Field(ge=0, le=1)
    min_improvement: float = Field(ge=0)
    upgrade_band: tuple[float, float]
    depth_band: tuple[float, float]
    ageing_from: float
    key_margin: float = Field(ge=0)
    reach: float = Field(ge=0)
    role_multiplier: RoleMultipliers
    contract_multiplier: list[tuple[float, float]]  # (years left under, multiplier)
    listed_multiplier: float = Field(gt=0)
    distressed_multiplier: float = Field(gt=0)
    counter_from: float = Field(gt=0, le=1)
    bid_eagerness: tuple[float, float]
    ai_rebid: bool = True  # turned down, an AI buyer improves its bid once, as far as it'd go
    max_premium: float = Field(gt=0)
    urgent_premium: float = Field(ge=0)
    max_deal_share: float = Field(gt=0, le=1)
    reservation: RoleMultipliers
    reservation_listed: float = Field(gt=0, le=1)
    concession: float = Field(ge=0, le=1)
    insult: float = Field(ge=0, le=1)
    max_rounds: int = Field(ge=1)
    move_raise: float = Field(ge=1)
    free_agent_discount: float = Field(gt=0, le=1)
    max_wage_share: float = Field(gt=0, le=1)
    wage_slack: float = Field(ge=0)
    contract_years: list[tuple[float, int]]  # (age up to, years)
    renewal: RenewalDef
    clauses: ClausesDef
    answer: AnswerWeights

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        for name in ("upgrade_band", "depth_band", "bid_eagerness"):
            low, high = getattr(self, name)
            if high < low:
                raise ValueError(f"{name}: {low} > {high}")
        for name in ("contract_multiplier", "contract_years"):
            limits = [row[0] for row in getattr(self, name)]
            if limits != sorted(limits):
                raise ValueError(f"{name} must rise")
        limits = [row[0] for row in self.renewal.max_years]
        if limits != sorted(limits):
            raise ValueError("renewal.max_years must rise")
        return self
