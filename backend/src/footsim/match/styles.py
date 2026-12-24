"""How well a way of playing suits a side: what the style asks for (match/styles.yaml), against what
players of those positions usually have in a side this good. People picking a tactic go by it (the
Tactics page, and a computer-controlled club), and on the pitch it's how sure of his job each man is
(``sure``)."""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from footsim.defs.loader import GameDefinitions
from footsim.defs.styles import NeedDef, StyleDef
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.synthetic import usual_rating
from footsim.match.teams import SheetPlayer, TeamSheet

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


def style_fits(defs: GameDefinitions, sheet: TeamSheet) -> list[StyleFit]:
    """Every style, in the order they're listed, for the eleven ``sheet`` starts with."""
    return [_fit(style, sheet, sheet.overall) for style in defs.styles.values()]


def best_style(defs: GameDefinitions, sheet: TeamSheet) -> StyleDef | None:
    """What a manager with these players would have them play: the style that suits them best, or
    none if nothing suits them much better than anything else."""
    best = max(style_fits(defs, sheet), key=lambda fit: fit.points)
    return defs.styles[best.key] if best.verdict == "good" else None


def _fit(style: StyleDef, sheet: TeamSheet, overall: float) -> StyleFit:
    needs = tuple(NeedFit(need.name, _points(need, sheet, overall)) for need in style.needs)
    total = sum(need.share * fit.points for need, fit in zip(style.needs, needs, strict=True))
    return StyleFit(style.key, total, needs)


def _points(need: NeedDef, sheet: TeamSheet, overall: float) -> float:
    gaps = [_gap(need, sp, overall) for sp in sheet.starters if sp.group in need.who]
    return float(np.mean(gaps)) if gaps else 0.0


def nearest(defs: GameDefinitions, instructions: Mapping[str, str]) -> tuple[list[StyleDef], float]:
    """The style (or styles) these instructions are nearest to, and how close they are to it (0-1:
    tactics.yaml sure close)."""
    changed = {key: sum(instructions.get(k, defs.instructions[k].default) != v
                        for k, v in style.instructions.items())
               for key, style in defs.styles.items()}
    least = min(changed.values())
    close = (1.0, *defs.tactics.sure.close)
    return ([defs.styles[key] for key, n in changed.items() if n == least],
            close[min(least, len(close) - 1)])


def sure(defs: GameDefinitions, sheet: TeamSheet, instructions: Mapping[str, str],
         sp: SheetPlayer) -> float:
    """How sure of his job ``sp`` is in the way his side plays, in points on what he reads the game
    with: how well it suits him, for a side this good, and how well the side has been taught it
    (rules/coaches.yaml)."""
    styles, close = nearest(defs, instructions)
    if not close:
        return 0.0
    rules = defs.tactics.sure
    suits = float(np.mean([_suits(style, sp, sheet.overall) for style in styles])) * rules.suits
    known = max(sheet.drills.get(style.key, 0.0) for style in styles)
    return close * (min(max(suits, -rules.most), rules.most) + known * defs.coaches.drilled)


def _suits(style: StyleDef, sp: SheetPlayer, overall: float) -> float:
    """Points better than usual he is at what ``style`` asks of men in his position."""
    asked = [need for need in style.needs if sp.group in need.who]
    if not asked:
        return 0.0
    return (sum(need.share * _gap(need, sp, overall) for need in asked)
            / sum(need.share for need in asked))


def _gap(need: NeedDef, sp: SheetPlayer, overall: float) -> float:
    return sum(share * (float(sp.player.attrs[ATTR_INDEX[name]])
                        - usual_rating(sp.group, name, overall))
               for name, share in need.ratings.items())


def playing_style(defs: GameDefinitions, instructions: Mapping[str, str]) -> str | None:
    """The style these instructions are, if they're one."""
    now = {key: instructions.get(key, d.default) for key, d in defs.instructions.items()}
    return next((s.key for s in defs.styles.values() if dict(s.instructions) == now), None)
