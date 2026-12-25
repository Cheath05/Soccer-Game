"""Penalty kicks and shootouts, shared by the match engines. The agent engine plays its shootouts
out kick by kick (match/engine/shootout.py), by the same chances and the same rules."""

import numpy as np

from footsim.match.teams import SquadPlayer


def penalty_probability(taker: SquadPlayer, keeper: SquadPlayer | None) -> float:
    skill = 0.004 * (taker.attr("penalties") - 70) + 0.002 * (taker.attr("composure") - 70)
    keeping = 0.0
    if keeper is not None:
        keeping = 0.004 * ((keeper.attr("gk_diving") + keeper.attr("gk_reflexes")) / 2 - 70)
    return float(np.clip(0.76 + skill - keeping, 0.55, 0.92))


def shootout(
    home_takers: list[SquadPlayer],
    home_keeper: SquadPlayer | None,
    away_takers: list[SquadPlayer],
    away_keeper: SquadPlayer | None,
    rng: np.random.Generator,
) -> tuple[int, int]:
    """Five kicks each (stopping once decided), then sudden death. Best takers go first."""
    home = sorted(home_takers, key=lambda p: -p.attr("penalties"))
    away = sorted(away_takers, key=lambda p: -p.attr("penalties"))
    scores, taken = [0, 0], [0, 0]
    sides = ((home, away_keeper), (away, home_keeper))
    while decided((scores[0], scores[1]), (taken[0], taken[1])) < 0:
        side = 0 if taken[0] == taken[1] else 1
        takers, keeper = sides[side]
        if rng.random() < penalty_probability(takers[taken[side] % len(takers)], keeper):
            scores[side] += 1
        taken[side] += 1
    return scores[0], scores[1]


def decided(score: tuple[int, int], taken: tuple[int, int]) -> int:
    """Who has won a shootout with these goals from so many kicks each (0 or 1), or -1 while it
    can still go either way."""
    most = max(5, *taken)
    if score[0] > score[1] + most - taken[1]:
        return 0
    if score[1] > score[0] + most - taken[0]:
        return 1
    return -1
