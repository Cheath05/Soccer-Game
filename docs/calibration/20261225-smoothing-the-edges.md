# Smoothing the edges, and free kicks as real ones are (25 Dec 2026)

What E6 left slightly off (`20261225-one-engine-two-leagues.md`), and the user's report that sides taking a free
kick stood offside for it.

## Result

1,000 mirrored matches a league, real squads, in-match managers on, seed 73 (`calibrate-engine --n 1000 --seed 73
--division … --mirror`). ENG1 ran on the Mac, ENG4 on a second machine (Linux).

| | ENG1, E6 | ENG1 now | Target | ENG4, E6 | ENG4 now | Target |
|---|---|---|---|---|---|---|
| Goals | 3.05 | 2.84 | 2.65-3.05 | 2.79 | 2.59 | 2.45-2.85 |
| Shots | 25.7 | 25.9 | 23-27.5 | 23.4 | 22.7 | 22-26 |
| On target | 8.80 | 8.72 | 7.8-9.8 | 7.62 | 7.60 | 7.3-8.9 |
| xG | 3.13 | 3.02 | 2.5-3.1 | 2.91 | 2.77 | 2.3-2.9 |
| Fouls / yellows / reds | 23.0 / 3.95 / .153 | 22.7 / 3.94 / .153 | 20-24 / 3.4-4.3 / .08-.18 | 22.2 / 3.92 / .148 | 21.9 / 3.98 / .135 | 20.5-24.5 / 3.3-4.2 / .08-.18 |
| Penalties | .248 | .276 | .15-.30 | .249 | .230 | .15-.32 |
| Home win / draw / away win | .443 / .232 / .325 | .427 / .228 / .345 | .41-.47 / .22-.29 / .28-.35 | .456 / .248 / .296 | .440 / .264 / .296 | .41-.47 / .23-.29 / .26-.34 |
| Home goal difference | +.30 | **+.14** ±.10 | .15-.40 | +.39 | +.29 ±.09 | .15-.40 |
| Six or more goals | **.090** | .063 ±.015 | .03-.07 | **.064** | .059 ±.014 | .025-.06 |
| Won by four or more | **.075** | .056 ±.013 | .02-.06 | .046 | .039 ±.011 | .025-.06 |
| Tackles won | | 44.2 | 28-45 | | 29.9 | 28-45 |
| Distance, km a side | | 117 | 100-118 | | 109 | 98-116 |
| Throw-ins | | 35.7 | 32-42 | | 52.4 | 50-62 |
| Ball in play, min | | 57.7 | 54-60 | | **54.8** | 48-54 |
| Home side's passing edge, points | | 1.3 | 0-1.5 | | **1.9** | 0-1.5 |
| Goals from set pieces | | .296 | .20-.32 | | .280 | .22-.34 |
| Own goals, share | | .019 | .01-.05 | | .031 | .01-.05 |
| Corners | | **12.1** | 9-11.5 | | 11.3 | 9-11.2 (ok per minute) |

## What changed

| | Before | Now | Why |
|---|---|---|---|
| `passing.yaml` error `skill`, `curve` (new) | .15, 1 | .32, 1.5 | poor passers miss by more, so League Two gives the ball away and out of play more |
| `defending.yaml` clearances `wide`, `passing.yaml` touchline `share` | .45, .78 | .60, .86 | throw-ins |
| `duels.yaml` `take_on_edge`, `choosing.yaml` `at_a_man` | .8, 1.8 | .4, 1.15 | fewer tackles in the Premier League |
| `duels.yaml` `foul_chance` | .145 | .155 | fewer challenges, as many fouls |
| `movement.yaml` `per_metre` | .032 | .028 | distance run |
| `tactics.yaml` line `breaks`, passing `outlets` (new), fast `hurry` | -, 1, .20 | 1.5 deep, 2 direct, .15 | the counter-attack |
| `home_advantage.yaml` crowd `decisions`, `execution` | .6, .6 | .4, .4 | the home side's passing was better by far more than its results |
| `shooting.yaml` `intercept` | -.29 | -.42 | big scores: the engine's shots come from better places than real ones |
| `choosing.yaml` `tenth` | 5.7 | 6.15 | shots lost to the above, and to free kicks nobody would shoot from |
| `skills.yaml` `keeper_pass` (new) | outfielders' passing | his kicking and short passing | a keeper's short passes |

**Own goals.** 8% of League Two's goals: team-mates left a stray pass alone though it was going into their own net,
and the keeper ran past it. They go for it now, and he stops on it: 3.8%.

## Free kicks

711 real ones with every visible player's place (StatsBomb 360 data, 60 matches), against the engine's at the
moment of the kick. Before: 40 matches; now: 120.

| | Real | Before | Now |
|---|---|---|---|
| Attackers more than 1 m beyond the line, near goal (from 35 m or nearer) | .02-.21 | 3.0 | 0 |
| The same, from 35 to 70 m up | .10 | 3.1 | .03 |
| Attackers within 3 m of the line, near goal | 4.2-5.1 | 3.3 | 4.5 |
| Those into the box followed by a shot within 6 s | .17 | .05 (all near goal) | .14 (all near goal) |

They stood where a corner's attackers do, at 3 to 11 m from the goal line, behind a defence that held its line at 8
to 14 m; and nobody was allowed to cross a free kick. Now the defence holds its line at half the ball's distance (7
to 17 m), five attackers wait 1 m short of it, and as it's struck they run in behind it and the defence goes back
with them. Further out attackers come back with the line as it steps up. Nobody shoots from more than 32 m.

## Left

- **Conflict, home advantage.** The crowd's help makes the home side pass better by more than its results: at .6 its
  passing edge was over 2 points against a real .7 or so, and at .4 the Premier League's home goal difference is
  just under its range (its interval reaches +.24) and its home side has 1.1 more shots, against a real 2.5. A
  second source of home advantage would settle it; none was added to hide it.
- Shots from outside the box in the Premier League 29.3% (30-42), corners 12.1, xG a shot .122 in League Two
  (.09-.12), and there high regains 18.7 (10-17) and interceptions 26.5 (14-26).
- Free kicks near goal are about twice as many as real ones (5.2 a match from 35 m or nearer, against 2.75):
  where fouls are given, not how the kicks are set up.
- Defenders set off for a ball in the air up to .3 s before they'd have read it, here as in open play.
- The quick engine's numbers for each instruction are still those of 24 Dec.
