"""Playing styles: what they're made of, and how well they suit a side."""

import numpy as np
import pytest

from footsim.domain.attributes import ATTR_INDEX
from footsim.match.styles import best_style, playing_style, style_fits, sure
from footsim.match.synthetic import synthetic_sheet
from footsim.match.teams import TeamSheet
from footsim.world.context import get_world

WORLD = get_world()
MADE_FOR = {
    "tiki_taka": "short_passing vision first_touch composure decisions",
    "gegenpress": "stamina work_rate teamwork aggression",
    "counter": "sprint_speed acceleration",
    "low_block": "def_positioning marking standing_tackle concentration anticipation",
    "direct": "strength heading_accuracy jumping long_passing",
    "wing_play": "crossing curve",
}


def side(better_at: str = "", points: float = 10.0) -> TeamSheet:
    sheet = synthetic_sheet(WORLD.defs, WORLD.picker, 1, 75.0)
    idx = [ATTR_INDEX[name] for name in better_at.split()]
    for sp in sheet.starters:
        sp.player.attrs[idx] = np.clip(sp.player.attrs[idx] + points, 1, 99)
    sheet.overall = WORLD.picker.overall(sheet)
    return sheet


def points(sheet: TeamSheet) -> dict[str, float]:
    return {fit.key: fit.points for fit in style_fits(WORLD.defs, sheet)}


@pytest.mark.parametrize("style", MADE_FOR)
def test_a_style_suits_the_players_made_for_it(style: str) -> None:
    plain, made = points(side()), points(side(MADE_FOR[style]))
    gains = {key: made[key] - plain[key] for key in plain}
    assert max(gains, key=lambda key: gains[key]) == style
    assert gains[style] > 3


def test_a_side_better_at_everything_suits_nothing_more_for_it() -> None:
    """It's what they're good at for a side that good, not how good they are."""
    fits = [points(synthetic_sheet(WORLD.defs, WORLD.picker, 1, quality))
            for quality in (60.0, 75.0, 85.0)]
    for key in fits[0]:
        assert max(f[key] for f in fits) - min(f[key] for f in fits) < 3


def test_a_manager_picks_what_suits_his_players() -> None:
    chosen = best_style(WORLD.defs, side(MADE_FOR["gegenpress"], 15))
    assert chosen is not None and chosen.key == "gegenpress"


def test_instructions_are_a_style_only_if_all_of_them_are() -> None:
    press = dict(WORLD.defs.styles["gegenpress"].instructions)
    assert playing_style(WORLD.defs, press) == "gegenpress"
    assert playing_style(WORLD.defs, {**press, "tempo": "slow"}) is None
    assert playing_style(WORLD.defs, {}) == "balanced"


def test_every_style_is_its_own() -> None:
    looks = [tuple(sorted(s.instructions.items())) for s in WORLD.defs.styles.values()]
    assert len(set(looks)) == len(looks)


def test_a_man_is_surer_of_a_job_that_suits_him() -> None:
    def sureness(sheet: TeamSheet, style: str, **changed: str) -> float:
        how = {**WORLD.defs.styles[style].instructions, **changed}
        return float(np.mean([sure(WORLD.defs, sheet, how, sp) for sp in sheet.starters]))

    plain, made, out = side(), side(MADE_FOR["gegenpress"]), side(MADE_FOR["gegenpress"], -10)
    assert sureness(made, "gegenpress") > sureness(plain, "gegenpress") + 2
    assert sureness(out, "gegenpress") < sureness(plain, "gegenpress") - 2
    assert sureness(made, "balanced") == 0  # it asks nothing special
    assert 0 < sureness(made, "gegenpress", tempo="slow") < sureness(made, "gegenpress")


def test_a_side_is_surer_of_a_style_it_has_been_taught() -> None:
    plain, taught = side(), side()
    taught.drills = {"tiki_taka": 0.5}
    how = WORLD.defs.styles["tiki_taka"].instructions
    for a, b in zip(plain.starters, taught.starters, strict=True):
        assert sure(WORLD.defs, taught, how, b) - sure(WORLD.defs, plain, how, a) == pytest.approx(
            0.5 * WORLD.defs.coaches.drilled)
    assert sure(WORLD.defs, taught, {}, taught.starters[5]) == 0
