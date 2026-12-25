"""What the manager can see of hidden values (a first cut of design §18).

Potential is never shown exactly: the visible range narrows as a player gets older (there is
less left to find out) and is wider for players at other clubs. The range's centre carries
a fixed per-player bias, so it's an honest-looking estimate rather than a leak of the truth.
"""

from functools import lru_cache

import numpy as np
import numpy.typing as npt

from footsim.core.rng import derive_rng

OWN_CLUB_KNOWLEDGE = 0.8
OTHER_CLUB_KNOWLEDGE = 0.4
RATING_MAX = 99  # the top of the 1-99 rating scale (ratings/overall.py clips overalls to it)


def potential_range(true_potential: int, current: float, age: int, knowledge: float,
                    seed: int, player_id: int) -> tuple[int, int]:
    uncertainty = max(1.0, (24 - age) * 1.1) * (1.6 - knowledge)
    bias = float(derive_rng(seed, "scout-bias", player_id).normal(0, uncertainty / 2))
    centre = true_potential + bias
    # Within the rating scale: a top prospect's bias can carry the whole range past 99.
    low = min(RATING_MAX, max(round(current), round(centre - uncertainty)))
    high = max(low, min(RATING_MAX, round(centre + uncertainty)))
    return low, high


@lru_cache(maxsize=200_000)
def _bias(seed: int, player_id: int) -> float:
    """How far off the scouts are about him, for an uncertainty of 2: his for the whole career."""
    return float(derive_rng(seed, "scout-bias", player_id).normal())


def potential_ranges(true_potential: npt.NDArray[np.int64], current: npt.NDArray[np.float64],
                     age: npt.NDArray[np.int64], knowledge: npt.NDArray[np.float64], seed: int,
                     player_ids: npt.NDArray[np.int64]
                     ) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]:
    """``potential_range`` for many players at once: the lows and the highs."""
    uncertainty = np.maximum(1.0, (24 - age) * 1.1) * (1.6 - knowledge)
    bias = np.array([_bias(seed, i) for i in player_ids.tolist()], dtype=np.float64)
    centre = true_potential + bias * (uncertainty / 2)
    low = np.minimum(RATING_MAX, np.maximum(np.round(current), np.round(centre - uncertainty)))
    high = np.maximum(low, np.minimum(RATING_MAX, np.round(centre + uncertainty)))
    return low.astype(np.int64), high.astype(np.int64)


def potential_label(high: int) -> str:
    if high >= 88:
        return "Could become a world-class player"
    if high >= 82:
        return "Could become a top-level player"
    if high >= 75:
        return "Could become a good first-team player"
    if high >= 68:
        return "Should become a decent professional"
    return "Limited potential"
