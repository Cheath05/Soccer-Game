"""How well a way of playing suits a side: what the style asks for (match/styles.yaml), against what
players of those positions usually have in a side this good. It's for people picking a tactic (the
Tactics page, and a computer-controlled club): the match engine never sees it. A style works on the
pitch, or doesn't, because of what the players do."""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from footsim.defs.loader import GameDefinitions
from footsim.defs.styles import NeedDef, StyleDef
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.synthetic import usual_rating
from footsim.match.teams import TeamSheet
from footsim.ratings.overall import RatingModel

# Points better or worse than usual at what it takes: it suits them, or doesn't. Real sides are
# within about 2 points of usual either way, and 5 at the most (300 biggest sides, 24 Dec).
GOOD, POOR = 1.5, -1.5


@dataclass(frozen=True)
class NeedFit:
    name: str
    points: float  # better (or worse) at it than usual for a side this good


@dataclass(frozen=True)
class StyleFit:
    key: str
    points: float
    needs: tuple[NeedFit, ...]

    @property
    def verdict(self) -> str:
        return "good" if self.points >= GOOD else "poor" if self.points <= POOR else "fair"


def style_fits(defs: GameDefinitions, model: RatingModel, sheet: TeamSheet) -> list[StyleFit]:
    """Every style, in the order they're listed, for the eleven ``sheet`` starts with."""
    overall = float(np.mean([model.role_overalls(sp.player.attrs)[model.role_index(sp.role)]
                             for sp in sheet.starters])) if sheet.starters else 0.0
    return [_fit(style, sheet, overall) for style in defs.styles.values()]


def best_style(defs: GameDefinitions, model: RatingModel, sheet: TeamSheet) -> StyleDef | None:
    """What a manager with these players would have them play: the style that suits them best, or
    none if nothing suits them much better than anything else."""
    best = max(style_fits(defs, model, sheet), key=lambda fit: fit.points)
    return defs.styles[best.key] if best.verdict == "good" else None


def _fit(style: StyleDef, sheet: TeamSheet, overall: float) -> StyleFit:
    needs = tuple(NeedFit(need.name, _points(need, sheet, overall)) for need in style.needs)
    total = sum(need.share * fit.points for need, fit in zip(style.needs, needs, strict=True))
    return StyleFit(style.key, total, needs)


def _points(need: NeedDef, sheet: TeamSheet, overall: float) -> float:
    gaps = [sum(share * (float(sp.player.attrs[ATTR_INDEX[name]])
                         - usual_rating(sp.group, name, overall))
                for name, share in need.ratings.items())
            for sp in sheet.starters if sp.group in need.who]
    return float(np.mean(gaps)) if gaps else 0.0


def drilled(defs: GameDefinitions, sheet: TeamSheet, instructions: Mapping[str, str]) -> float:
    """How well a side knows the way it's playing (0-1): the style it has been drilled in that's
    nearest to ``instructions``, less the further they are from it (rules/coaches.yaml close)."""
    best = 0.0
    for key, known in sheet.drills.items():
        style = defs.styles.get(key)
        if style is None:
            continue
        changed = sum(instructions.get(k, defs.instructions[k].default) != v
                      for k, v in style.instructions.items())
        close = (1.0, *defs.coaches.match.close)
        best = max(best, known * close[min(changed, len(close) - 1)])
    return best


def playing_style(defs: GameDefinitions, instructions: Mapping[str, str]) -> str | None:
    """The style these instructions are, if they're one."""
    now = {key: instructions.get(key, d.default) for key, d in defs.instructions.items()}
    return next((s.key for s in defs.styles.values() if dict(s.instructions) == now), None)
