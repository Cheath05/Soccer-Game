"""The two sides' kits in a watched match, for the viewer to draw (docs/plans/match-overhaul.md).

The clubs' own colours are in ``data/config/match/kits.yaml``; a club it doesn't list gets
colours picked from its name, the same every time. The home side wears its home kit. The
visitors change if theirs would clash, down to their shorts and socks, and each keeper wears
whatever stands out most from everyone else. Pictures only: nothing here is read by a match.

Two colours are compared as the eye does (CIEDE2000). Plain distances in the Lab space passed blue
against navy, and claret against black, as well apart (25 Dec).
"""

import math
import zlib
from dataclasses import replace
from functools import lru_cache
from typing import Any

from footsim.defs.kits import PATTERNS, Kit, KitsDef

WHITE, BLACK = "#ffffff", "#14161c"
INKS = (WHITE, BLACK, "#e02020", "#ffd21f")  # what a number can be printed in, best first


def match_kits(rules: KitsDef, home: str, away: str) -> list[dict[str, Any]]:
    """Both sides' kits for a match, ready to send: the shirt's number colour and the keeper's
    kit with them."""
    first = _own(rules, home)[0]
    options = [*_own(rules, away), *(rules.parse(text) for text in rules.changes)]
    second = next((kit for kit in options if apart(kit.shades, first.shades) >= rules.clash),
                  max(options, key=lambda kit: apart(kit.shades, first.shades)))
    second = _below(rules, second, first)
    worn: list[tuple[str, ...]] = [first.shades, second.shades]
    out = []
    for kit in (first, second):
        shirts = [rules.colors[name] for name in rules.keepers]
        keeper = max(shirts, key=lambda c: min(apart((c,), shades) for shades in worn))
        worn.append((keeper,))
        out.append({"pattern": kit.pattern, "shirt": kit.shirt, "second": kit.second,
                    "shorts": kit.shorts, "socks": kit.socks,
                    "number": _number(rules, kit.shades),
                    "keeper": {"shirt": keeper, "number": _number(rules, (keeper,))}})
    return out


def _below(rules: KitsDef, kit: Kit, home: Kit) -> Kit:
    """The visitors' ``kit`` with other shorts or socks where theirs would match the home side's:
    from the shirt's own colours if they do, else white or black."""
    def other(own: str, theirs: str) -> str:
        spare = (own, kit.shirt, kit.second, rules.colors["white"], rules.colors["black"])
        return next((c for c in spare if apart((c,), (theirs,)) >= rules.below), own)

    return replace(kit, shorts=other(kit.shorts, home.shorts), socks=other(kit.socks, home.socks))


def apart(a: tuple[str, ...], b: tuple[str, ...]) -> float:
    """How far apart the closest two shades of two shirts look (CIEDE2000: 0 the same, 100 black
    and white)."""
    return min(_differ(x, y) for x in a for y in b)


def _own(rules: KitsDef, club: str) -> tuple[Kit, Kit]:
    listed = rules.clubs.get(club)
    if listed is not None:
        return rules.parse(listed.home), rules.parse(listed.away)
    # Not listed: colours from its name (crc32, as Python's own hash changes between runs).
    seed = zlib.crc32(club.encode("utf-8"))
    names = rules.palette
    at = seed % len(names)
    other = (at + 1 + (seed // len(names)) % (len(names) - 1)) % len(names)
    shirt, second = rules.colors[names[at]], rules.colors[names[other]]
    pattern = PATTERNS[(seed >> 16) % len(PATTERNS)] if (seed >> 12) % 3 == 0 else "plain"
    return (Kit(pattern, shirt, second, second, shirt),
            Kit("plain", second, shirt, second, second))


def _number(rules: KitsDef, shades: tuple[str, ...]) -> str:
    """What the numbers are printed in: white if it can be read on every colour of the shirt,
    else black, red or yellow."""
    return next((ink for ink in INKS if apart((ink,), shades) >= rules.readable),
                max(INKS, key=lambda ink: apart((ink,), shades)))


@lru_cache(maxsize=4096)
def _differ(a: str, b: str) -> float:
    """CIEDE2000 (Sharma, Wu and Dalal 2005)."""
    (l1, a1, b1), (l2, a2, b2) = _lab(a), _lab(b)
    dull = _saturated((math.hypot(a1, b1) + math.hypot(a2, b2)) / 2)
    a1, a2 = a1 * (1.5 - 0.5 * dull), a2 * (1.5 - 0.5 * dull)
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h1, h2 = math.degrees(math.atan2(b1, a1)) % 360, math.degrees(math.atan2(b2, a2)) % 360
    turn = (h2 - h1 + 180) % 360 - 180 if c1 * c2 else 0.0
    light, chroma = (l1 + l2) / 2, (c1 + c2) / 2
    hue = h1 + turn / 2 if c1 * c2 else h1 + h2
    t = (1 - 0.17 * _cos(hue - 30) + 0.24 * _cos(2 * hue) + 0.32 * _cos(3 * hue + 6)
         - 0.20 * _cos(4 * hue - 63))
    dl = (l2 - l1) / (1 + 0.015 * (light - 50) ** 2 / math.sqrt(20 + (light - 50) ** 2))
    dc = (c2 - c1) / (1 + 0.045 * chroma)
    dh = 2 * math.sqrt(c1 * c2) * math.sin(math.radians(turn / 2)) / (1 + 0.015 * chroma * t)
    blues = 30 * math.exp(-(((hue % 360) - 275) / 25) ** 2)
    twist = -2 * _saturated(chroma) * math.sin(math.radians(2 * blues))
    return math.sqrt(max(0.0, dl * dl + dc * dc + dh * dh + twist * dc * dh))


def _saturated(chroma: float) -> float:
    return math.sqrt(chroma ** 7 / (chroma ** 7 + 25.0 ** 7))


def _cos(degrees: float) -> float:
    return math.cos(math.radians(degrees))


@lru_cache(maxsize=512)
def _lab(color: str) -> tuple[float, float, float]:
    r, g, b = (_linear(int(color[k:k + 2], 16) / 255) for k in (1, 3, 5))
    x = _f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047)
    y = _f(0.2126 * r + 0.7152 * g + 0.0722 * b)
    z = _f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def _linear(v: float) -> float:
    return v / 12.92 if v <= 0.04045 else float(((v + 0.055) / 1.055) ** 2.4)


def _f(t: float) -> float:
    return float(t ** (1 / 3)) if t > 0.008856 else 7.787 * t + 16 / 116
