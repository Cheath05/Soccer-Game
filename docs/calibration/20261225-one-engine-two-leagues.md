# One set of values, two leagues' real numbers (E6, 25 Dec 2026)

The match overhaul's acceptance: 1,000 mirrored matches each of the Premier League (ENG1) and League Two
(ENG4) with the real squads, in-match managers on, seed 71 (`calibrate-engine --n 1000 --seed 71
--division … --mirror`). ENG4 ran on the Mac, ENG1 on a second machine (Linux).

## Result

Per match; ± is the 95% interval, bold is outside the target range.

| | ENG1 before (v1.254) | ENG1 now | Target | ENG4 before | ENG4 now | Target |
|---|---|---|---|---|---|---|
| Goals | **3.42** | 3.05 ±.12 | 2.65-3.05 | 2.82 | 2.79 | 2.45-2.85 |
| Shots | **31.3** | 25.7 | 23-27.5 | 23.7 | 23.4 | 22-26 |
| On target | 9.76 | 8.80 | 7.8-9.8 | **6.98** | 7.62 | 7.3-8.9 |
| xG | **3.42** | 3.13 (ok per minute) | 2.5-3.1 | 2.63 | 2.91 (ok per minute) | 2.3-2.9 |
| Fouls | 21.2 | 23.0 | 20-24 | **16.6** | 22.2 | 20.5-24.5 |
| Yellow cards | 4.12 | 3.95 | 3.4-4.3 | **3.22** | 3.92 | 3.3-4.2 |
| Red cards | .172 | .153 | .08-.18 | | .148 | .08-.18 |
| Penalties | .257 | .248 | .15-.30 | **.151** | .249 | .15-.32 |
| Home win / draw / away win | .455 / **.212** / .333 | .443 / .232 / .325 | .41-.47 / .22-.29 / .28-.35 | .447 / .262 / .291 | .456 / .248 / .296 | .41-.47 / .23-.29 / .26-.34 |
| Home goal difference | +.27 | +.30 ±.10 | .15-.40 | +.33 | +.39 ±.10 | .15-.40 |
| Nil-nil | .042 | .042 | .04-.09 | | .066 | .05-.09 |
| Shots on target saved | | .666 | .64-.74 | | .657 | .62-.72 |
| Six or more goals | **.141** | **.090** ±.020 | .03-.07 | .058 | **.064** ±.017 | .025-.06 |
| Won by four or more | **.093** | **.075** ±.019 | .02-.06 | .043 | .046 | .025-.06 |

## Why the leagues differed

**Fouls.** Aggression averages 69 in the Premier League and 58 in League Two, and it counted twice: in how
often a man goes in, and in whether it's a foul. Real fouls hardly differ between the leagues (22.1 and
21.5-23.4).

**Shots and goals.** 1,250 matches between equal synthetic sides (72), each of 19 groups of ratings put at the
level usual for 62 or for 82 at random, and what a match held regressed on them. What a group adds to a match,
62 to 82, both sides having it:

| | Shots | xG | Goals |
|---|---|---|---|
| Composure | +3.6 | +.60 | +.58 |
| Passing | +2.4 | +.27 | +.12 |
| Finishing, long shots | +2.2 | +.07 | +.62 |
| First touch | +1.8 | +.17 | +.22 |
| Dribbling | +1.0 | +.37 | +.32 |
| Marking, positioning, interceptions | -1.7 | -.35 | -.28 |
| Tackling | -1.5 | -.36 | -.38 |
| Work rate, teamwork, bravery | -1.1 | -.37 | -.48 |
| Keeper | 0 | -.06 | -.61 |

(± about .57, .12 and .20.) Better attackers gained more than better defenders took back, composure most: it set
how much a defender on top of the shooter counted, 1.39 times at 56 and .78 at 84.

## What changed

| | Before | Now |
|---|---|---|
| `duels.yaml` `temper_level` (new), for fouls and their cards | raw aggression | against what's usual for his position in a side of that overall, as in a side of 78 |
| `duels.yaml` `foul_timing` (new) | - | 1.5% more fouls a challenge for each point of tackling under 72, fewer above (.6 to 1.5 times) |
| `duels.yaml` `foul_chance`, `yellow.base` | .150, .13 | .145, .11 |
| `choosing.yaml` `tenth`, `per_log`, `long_shots` | 6.0, [1.15, 1.6], .02 | 5.7, [.35, 2.25], .01: good judges leave poor shots |
| `defending.yaml` `composure_nerveless` | 120 (in the code) | 300 |
| `defending.yaml` `goal_side`, `_per_point`, `_min` | 1.8, .02, .9 | 1.5, .05, .7 |
| `defending.yaml` `shot_pressure.per_point`, `touch_pressure.per_point` | .01, .015 | .015, .03 up to 1.4 times (`most`), and a passer reckons on who marks his man |
| `shooting.yaml` `reference.keeper`, `keeping.per_ten`, `finishing` | 82, .12, .10 | 78, .08, .11 |
| `shooting.yaml` `saved.holds` | .08 | .06, as his hands are judged against the same 78 |
| `shooting.yaml` `on_target` `foot`, `per_ten` | .60, .04 | .62, .02 |
| `shooting.yaml` `chance.intercept` | -.2377 (the fit) | -.29: xG a shot ran .125 against a real .12. The fit's own margin is ±.48 |

## How it was found

Equal synthetic sides of 62 and of 82, and mismatches of eight points, 150 matches each with the same fixtures,
managers off; then the real squads, 400 matches a league for each of three rounds and 1,000 twice: before
the review's fixes, and the ones above after them.

| | 62 v 62 shots / xG / fouls | 82 v 82 shots / xG / fouls | Goal difference, 82 v 74 |
|---|---|---|---|
| Temper only | 23.5 / 2.52 / 17.6 | 31.6 / 3.37 / 22.1 | +2.19 ±.31 |
| + judges leave poor shots | 23.3 / 2.51 / 17.7 | 28.6 / 3.48 / 22.2 | +1.98 ±.30 |
| + defenders' ratings (alone) | 22.8 / 2.47 / 17.6 | 30.4 / 3.13 / 22.0 | +1.94 ±.33 |
| + both | 24.2 / 2.45 / 17.2 | 27.6 / 3.27 / 22.4 | +1.96 ±.28 |
| + composure (200) | 25.6 / 2.71 / 17.2 | 27.3 / 3.17 / 22.0 | +2.15 ±.28 |
| + fouls by tackling | 24.6 / 2.63 / 22.5 | 27.3 / 3.15 / 24.4 | +1.78 ±.30 |

Closer marking for everybody (`goal_side` 1.4) changed little by itself.

## Checked as well

- **The in-match manager** reads his opponent as well as before (48 matches each way, 75 v 75): a high press seen in
  75% (77% before), a high line in 96% (92%), false alarms 4% and 12% (6% and 12%).
- **Playing styles** still suit the right men: `docs/plans/match-overhaul.md`, "As measured, 25 Dec".
- **A better side wins as often:** see the last column above (real goal difference per point of rating: +.18).
- A keeper could, once in 400 matches, hold a shot four metres off, he and the ball jumping together. Now he only
  gets fingers to it.

## A conflict, recorded

The shot model's intercept is no longer the fit's. The mean chance the engine makes is a little too good (.122-.124
a shot against .12), and that may come from which shots are taken, not from what each is worth. Lowering the
intercept puts goals right and stays well inside the fit's error, but the mix of shots is the better place to fix
it if xG by distance is measured again.

## Still off, and left

- **Big scores** a little too often: six goals or more in 9.0% (ENG1) and 6.4% (ENG4). Real Premier League seasons run
  from 4 to 9.5%.
- **Tackles won** 51 in ENG1 (28-45) and **distance** 120 km a side (100-118; the league's highest is 115).
- **The home side's passing** 2.0-2.7 points better than the away side's (0-1.5), which came with the crowd at .6.
- **The ball in play** 56 minutes in ENG4 (48-54), with 48 throw-ins (50-62): League Two plays as tidily as the
  Premier League.
- **Counter-attack** is about .28 xG a match worse than balanced with ordinary men, give or take .15.
