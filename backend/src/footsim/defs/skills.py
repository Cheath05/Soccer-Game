"""What each thing a player does is made of: the ratings behind it, and their shares
(data/config/match/skills.yaml)."""

from collections.abc import Mapping
from typing import Annotated

from pydantic import AfterValidator

from footsim.defs.common import DefModel
from footsim.domain.attributes import ATTR_INDEX


def _shares(blend: Mapping[str, float]) -> Mapping[str, float]:
    unknown = [name for name in blend if name not in ATTR_INDEX]
    if unknown:
        raise ValueError(f"no such rating: {', '.join(unknown)}")
    if abs(sum(blend.values()) - 1) > 1e-6 or min(blend.values(), default=0.0) <= 0:
        raise ValueError("the shares must be positive and add up to 1")
    return blend


Blend = Annotated[Mapping[str, float], AfterValidator(_shares)]


class SkillsDef(DefModel):
    # On the ball
    pass_short: Blend
    pass_long: Blend
    through_short: Blend
    through_long: Blend
    cross: Blend
    corner: Blend
    long_throw: Blend
    keeper_kick: Blend
    keeper_throw: Blend
    keeper_pass: Blend
    dribble: Blend
    # Going for goal
    shot: Blend
    first_time: Blend
    long_shot: Blend
    free_kick: Blend
    header: Blend
    # In goal
    save_close: Blend
    save_far: Blend
    save_alone: Blend
    # Without it
    tackle: Blend
    slide: Blend
    in_the_air: Blend
    closes_a_shot: Blend
    notices: Blend
    switches: Blend
    works: Blend
    presses: Blend


SKILLS: tuple[str, ...] = tuple(SkillsDef.model_fields)
