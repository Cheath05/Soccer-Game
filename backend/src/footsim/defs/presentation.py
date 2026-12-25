"""How fast a watched match goes by (the ``pace`` part of data/config/match/presentation.yaml;
match/live/pace.py). Pictures only: none of it changes a match."""

from pydantic import Field, model_validator

from footsim.defs.common import DefModel

Range = tuple[float, float]


class PlaybackPaceDef(DefModel):
    """Rates are match seconds a real second at 1x; the viewer's speed multiplies them."""

    close: float = Field(gt=0)  # around a shot, a save or a goal
    action: float = Field(gt=0)  # attacks, breaks and set pieces in range...
    action_range: Range  # ...moved within these limits so that the half keeps its length
    quick: float = Field(gt=0)  # settled play elsewhere...
    quick_range: Range  # ...and its limits
    dead: float = Field(ge=1)  # times that while the ball is dead...
    fastest: float = Field(gt=0)  # ...but no quicker than this
    gentle: float = Field(gt=0)  # ...or than this for a player who asked not to be hurried along
    setup: float = Field(gt=0)  # but no quicker than this before a set piece in range
    set_pieces: list[str]  # restart variants worth slowing down for
    shootout: float = Field(gt=0)  # the walk up to a penalty in a shootout

    ahead: float = Field(gt=0)  # match seconds the engine keeps ahead of the settled plan
    ease_in: float = Field(gt=0)  # real seconds to slow down from quick to action...
    haste: float = Field(ge=1)  # ...and how much harder it may for what nobody saw coming
    ease_out: float = Field(gt=0)  # real seconds to speed up again
    run_in: float = Field(ge=0)  # match seconds of an attack shown before it's dangerous
    shortest_action: float = Field(ge=0)  # match seconds slow play lasts at least
    shortest_quick: float = Field(ge=0)  # real seconds before an attack can slow it down again
    gap: float = Field(ge=0)  # match seconds: slow stretches closer together than this are one
    linger: Range  # match seconds it stays slow after the danger: when it's over, and when not
    patience: Range  # match seconds over which a long spell round the box wears off...
    worn: float = Field(ge=0, le=1)  # ...to this share of its danger

    danger: Range  # metres up the pitch where danger starts, and where it's at its most
    wide: Range  # metres from the middle of the pitch over which it falls off...
    wide_share: float = Field(ge=0, le=1)  # ...to this share out by the touchline
    breaks: float = Field(ge=0, le=1)  # the danger of a break...
    breaks_from: Range  # ...metres up the pitch where one can start, and where it counts in full
    outnumbered: Range  # ...with so few opponents left behind the ball, and with too many
    price: float = Field(gt=0, le=1)  # the danger (0 to 1) worth slowing down for, on budget...
    price_range: Range  # ...and its limits as the half runs over or under
    thrift: float = Field(ge=0)  # how strongly the price follows the budget
    keep: float = Field(gt=0, le=1)  # share of the price that keeps a stretch going

    build_up: float = Field(ge=0)  # match seconds of ``action`` before a shot
    around: Range  # match seconds of ``close`` before and after one
    taking: Range  # match seconds of ``action`` before and after a set piece is taken
    decision: Range  # ...around a penalty being given or a sending-off
    kickoff: float = Field(ge=0)  # ...at the start of a half
    whistle: float = Field(ge=0)  # ...and before the end of one
    added_time: float = Field(ge=0)  # match seconds of added time expected before it's announced
    dead_share: float = Field(ge=0, le=1)  # share of a half the ball is usually dead
    prior: float = Field(gt=0)  # match seconds before a half is judged by what it has been like

    @model_validator(mode="after")
    def _ordered(self) -> "PlaybackPaceDef":
        for name in ("action", "quick", "price"):
            low, high = getattr(self, f"{name}_range")
            if not low <= getattr(self, name) <= high:
                raise ValueError(f"pace: {name} must be within {name}_range")
        if not self.close <= self.action_range[0] < self.action_range[1] < self.quick_range[0]:
            raise ValueError("pace: close, action and quick must go from slow to quick")
        if not self.action_range[1] <= self.gentle <= self.fastest:
            raise ValueError("pace: gentle must be between action and fastest")
        if self.fastest < self.quick_range[1]:
            raise ValueError("pace: fastest can't be slower than quick")
        for name in ("danger", "wide", "breaks_from", "outnumbered", "patience"):
            low, high = getattr(self, name)
            if low >= high:
                raise ValueError(f"pace: {name} must run from low to high")
        return self
