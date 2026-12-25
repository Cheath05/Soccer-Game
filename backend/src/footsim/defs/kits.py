"""The clubs' kits, for the match viewer to draw (data/config/match/kits.yaml). Pictures only:
nothing here is read by a match."""

import re
from dataclasses import dataclass
from typing import Literal, get_args

from pydantic import Field, model_validator

from footsim.defs.common import DefModel

Pattern = Literal["plain", "stripes", "hoops", "halves", "sleeves", "sash", "band", "pinstripes"]
PATTERNS: tuple[str, ...] = get_args(Pattern)
EVEN_PATTERNS = ("stripes", "hoops", "halves")  # both colours show as much as each other
HEX = re.compile(r"^#[0-9a-f]{6}$")


@dataclass(frozen=True)
class Kit:
    pattern: str
    shirt: str
    second: str  # the pattern's other colour, or the trim on a plain shirt
    shorts: str
    socks: str

    @property
    def shades(self) -> tuple[str, ...]:
        """The colours the shirt reads as from the stands."""
        return (self.shirt, self.second) if self.pattern in EVEN_PATTERNS else (self.shirt,)


class ClubKits(DefModel):
    home: str
    away: str


class KitsDef(DefModel):
    clash: float = Field(gt=0)  # two shirts closer than this (CIEDE2000) are too alike
    below: float = Field(gt=0)  # and shorts or socks closer than this
    readable: float = Field(gt=0)  # a number this far from every colour of the shirt can be read
    colors: dict[str, str]  # name -> #rrggbb, for the kits below
    keepers: list[str] = Field(min_length=3)  # shirts a keeper can wear, by color name
    changes: list[str] = Field(min_length=2)  # change kits for a side whose own both clash
    palette: list[str] = Field(min_length=4)  # shirts for the clubs not listed
    clubs: dict[str, ClubKits]

    @model_validator(mode="after")
    def _all_readable(self) -> "KitsDef":
        for name, value in self.colors.items():
            if not HEX.match(value):
                raise ValueError(f"{name} must be a colour like #1a2b3c, not {value!r}")
        for name in [*self.keepers, *self.palette]:
            if name not in self.colors:
                raise ValueError(f"no colour called {name!r}")
        for text in self.changes:
            self.parse(text)
        for club, kits in self.clubs.items():
            for text in (kits.home, kits.away):
                try:
                    self.parse(text)
                except ValueError as exc:
                    raise ValueError(f"{club}: {exc}") from exc
        return self

    def parse(self, text: str) -> Kit:
        """``stripes white black | black | red``"""
        parts = [part.split() for part in text.split("|")]
        if len(parts) != 3 or len(parts[0]) not in (2, 3) or len(parts[1]) != 1 \
                or len(parts[2]) != 1:
            raise ValueError(f"{text!r} isn't 'pattern shirt [second] | shorts | socks'")
        (pattern, *shades), (shorts,), (socks,) = parts
        if pattern not in PATTERNS:
            raise ValueError(f"no pattern called {pattern!r}")
        if pattern != "plain" and len(shades) == 1:
            raise ValueError(f"{pattern} needs two colours")
        for name in (*shades, shorts, socks):
            if name not in self.colors:
                raise ValueError(f"no colour called {name!r}")
        c = self.colors
        return Kit(pattern, c[shades[0]], c[shades[-1]], c[shorts], c[socks])
