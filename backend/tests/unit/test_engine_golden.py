"""Golden-seed regression for the agent match engine.

Fixed teams and seeds must keep producing exactly these results, so any change in how a
match plays out is a deliberate decision. When a change is intended, record the new values
in the same commit and say why in its message.

Each platform pins its own values in engine_golden.json. The Mac (arm64) and Linux (x86-64)
builds of NumPy and the maths libraries round a few operations differently, and a match
amplifies the smallest difference into a different game; on one platform results never vary
(see test_engine_determinism.py). A platform without values skips these tests.

To record this platform's values: `FOOTSIM_UPDATE_GOLDEN=1 uv run pytest
tests/unit/test_engine_golden.py`, then commit engine_golden.json. After a behaviour change,
also delete the values of any platform you couldn't re-record.

History: added time from the stoppage ledger replaced the random draw (match clock work);
restarts became a state machine with real setup time (restart work); one-challenge duels,
pass execution error and first touch, and instruction costs from tactics.yaml (calibration
and tactical guardrails); computer-controlled sides' in-match managers (tactical guardrails);
values pinned per platform once a Linux run showed the Mac's values don't carry over; home
advantage from the referee and the crowd (Step 2.1, recorded on Linux only); saved shots placed
within the keeper's reach, and the keeper going for them (Step 2.5, Linux only);
synthetic players' attributes fitted to real players' (recorded on the Mac only);
forward runners easing off to stop on their mark (Step 2.3, Mac only); a substitute no
longer inheriting the outgoing player's duel engagements, and a restart's taker chosen again
if he goes off (quick fix 0c, Mac only); a pass receiver reading the ball's real path only
after his read delay, a heavy touch locking its player out briefly, and a cross landing
clear completable like a ground pass (Step 2.3b, Mac only); ground passes struck to match
real travel times, arriving at 6 m/s plus 0.17 m/s a metre (Step 2.3b pace, Mac only);
round 5's measured passing values made the defaults, intercept_scale 0.2 with the e2
distance error, so the playable game is the one Step 2.3 measures (Mac only); a restart's
taker jogging to the ball and stopping on it instead of running past it and back
(play-test fix P2, Mac only); a pass receiver braking onto the ball's line instead of running
through it (Step 2.3c, Mac only); round 5's long-ball errors kept for lofted balls only, the
pressure on a pass scaled by the passer's composure (play-test fix P7, Mac only); a pass's
failure costed where it's lost (where a lofted ball lands, midway for a ground pass) and a
shot's the possession it gives up (P11, Mac only); a passer noticing any offside beyond his
blind spot instead of re-rolling at every decision, and the in-match manager's press reading
re-measured for the more direct play, and a failed pass's cost moved only halfway to where
it's lost (P12, Mac only); overalls counting all six headline ratings, which changes the
attributes synthetic players are drawn with for a given overall, and who's picked (P14, Mac
only); markers staying closer to their man and blockers reaching further the better their
marking, positioning and bravery (2.3f WIP iteration 1, Mac only); a carrier weighing up the
defender in his way as the duel would, and pressure on shooters and on first touches from
the defender's quality too (2.3f WIP iteration 2, Mac only); a booked player's caution
applied once, cards growing smoothly with aggression, red cards for denying an obvious
goal-scoring chance, and lapsed engagements sized up again (2.4, Mac only); the choice to
shoot weighing up the bodies in the way and the chance of a block as the shot plays them,
keepers no longer counted as outfield markers, shooter pressure, blockers or carriers'
tacklers, an engagement kept through one missed tick whatever the clock's rounding, and a
restart's taker already on the ball no longer hurrying onto it as the restart comes due
(engine review fixes, Mac only); a shot's chance from a model fitted to real shots with their
freeze frames (place, header, defenders in the cone, pressure), blocks at the real rate,
finishing and keeping centred on Premier League averages, and shots an option from xG .015
worth twice their xG against keeping the ball (S1 and S2, Mac only); out of possession,
three lines placed from the ball (back line, midfield goal-side of it, forwards upfield)
with the wide players dropping into the midfield line (Phase D2, Mac only); the take-on
duel at the real success rate with carriers daring as often as real ones, interceptions at
the real count, and defenders clearing first time under pressure in their danger zone
(Phase D6, Mac only); counters: after an open-play regain in their own half with at least
two opponents caught upfield, sides play balls in behind and value forward passes more
(Phase E, Mac only); home advantage fitted to real football's home edge, the crowd's
decision noise and pass error under pressure at 0.85 and the referee's card and foul bias at
0.08 and 0.02 (Step 2.1, Mac only); automatic substitutions bringing on whoever rates
highest in the tired player's position, in his best role there, instead of the best
player of the same group in the old role (college fixes, Mac only); running with its own
limits for speeding up, stopping and turning, from the ratings each belongs to, and a wind
that sprints use up (match overhaul E1, Mac only); what every player does off the ball and what
the man on it chooses, made again from real matches with everyone's position: a shape that
moves with the ball, runs with a start and an end, one marker a man, lines that hold and step,
headers and keepers of their own, saves and blocks that leave a loose ball (match overhaul E2
and E3, Mac only); every rating read in what it belongs to (skills.yaml), good decision-makers
looking forward, passes along the ground no harder than anybody hits one, and the crowd's part of
home advantage fitted again at 0.5 (match overhaul E4, Mac only); instructions rebalanced for
playing styles, longer breaks, a deep line that waits near its box, players surer of a job
that suits them, and the crowd at 0.6 (match overhaul E5, Mac only); one set of values that gives
the Premier League and League Two their own real shots, goals and fouls: fouls from a man's
aggression against his level's and how well he tackles, composure worth less to a shooter, closer
marking by better markers, good judges leaving poor shots alone, and keepers and chances fitted
again (match overhaul E6, Mac only); poor passers missing by more, a second man left up by a direct
side and keener breaks from a deep line, stray passes kept out of a side's own net, less help from
the crowd, and free kicks set up as real ones are, with nobody waiting offside (25 Dec, Mac only);
men running in to meet a corner with their markers, nobody rooted to the spot while a ball's loose
in the box, and a man who takes his time on the ball walking on with it (25 Dec, Mac only); two
or three men staying behind the other side's furthest forward, a keeper going down at the feet of
a man who brings it up to him and judging the race for a ball by one clock, defenders near their
goal going in, and the shot model as it was fitted (25 Dec, Mac only); men moving as real ones
do: places that shift gradually, team-mates kept apart, runs only as fast as they need to be, and
sliding only for a ball to stretch for (25 Dec, Mac only).
"""

import json
import os
import platform
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.match.engine.engine import MatchEngine
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

GOLDEN_FILE = Path(__file__).with_name("engine_golden.json")
PLATFORM = f"{sys.platform}-{platform.machine()}"
UPDATE = os.environ.get("FOOTSIM_UPDATE_GOLDEN") == "1"


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _engine(world: World, seed: int) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 75)
    away = synthetic_sheet(world.defs, world.picker, 2, 72, formation="4-4-2")
    return MatchEngine(world.defs, home, away, derive_rng(seed, "golden"), record=False)


def _check(case: str, values: dict[str, Any]) -> None:
    actual = json.loads(json.dumps(values))  # tuples become lists, as they're stored
    golden: dict[str, dict[str, Any]] = json.loads(GOLDEN_FILE.read_text("utf-8"))
    if UPDATE:
        golden.setdefault(PLATFORM, {})[case] = actual
        GOLDEN_FILE.write_text(json.dumps(golden, indent=1, sort_keys=True) + "\n", "utf-8")
        return
    expected = golden.get(PLATFORM, {}).get(case)
    if expected is None:
        pytest.skip(f"no golden values for {PLATFORM}: record them with FOOTSIM_UPDATE_GOLDEN=1")
    assert actual == expected


def test_first_twenty_minutes(world: World) -> None:
    """Seed 11, first 20 minutes. Home and away: shots, passes, passes completed, fouls."""
    engine = _engine(world, 11)
    engine.run(max_ticks=12000)
    home, away = (asdict(s) for s in engine.stats)
    keys = ("shots", "passes", "passes_completed", "fouls")
    _check("first_twenty", {
        "score": engine.score,
        "home": [home[k] for k in keys], "away": [away[k] for k in keys],
        "xg": [round(home["xg"], 4), round(away["xg"], 4)],
        "abs_pos": round(float(np.abs(engine.pos).sum()), 2),
    })


def test_full_match(world: World) -> None:
    """Seed 12, full match. Home and away: shots, shots on target, passes, fouls."""
    engine = _engine(world, 12)
    engine.run()
    report = engine.report()
    home, away = asdict(report.home_stats), asdict(report.away_stats)
    keys = ("shots", "shots_on_target", "passes", "fouls")
    _check("full_match", {
        "score": [report.home_goals, report.away_goals], "ticks": engine.tick_count,
        "home": [home[k] for k in keys], "away": [away[k] for k in keys],
        "xg": [home["xg"], away["xg"]],
    })
