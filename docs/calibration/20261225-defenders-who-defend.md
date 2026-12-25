# Defenders who defend, and nobody freezes (25 Dec 2026)

The user's reports of 25 Dec, playing v1.268: a long ball leaves the striker alone behind a defence that has all
gone up; players walk the ball into the goal; defenders stand in front of a man without a tackle; everybody
freezes for a moment; and a keeper far off his line for no reason, who then dives at a man already past him.

## What was wrong, and what it does now

| Report | Cause | Now |
|---|---|---|
| Nobody left with the lone striker | Markers took their places from the ball and the line, and nothing kept a man behind the furthest forward | `attack._stay_goal_side`: the two deepest (three when defensive) stay goal-side of him (`attack.yaml` `covers`, `tactics.yaml` mentality `covers`) |
| Walking it into the goal | A carry was worth the place it led to, whoever stood there, and a man looked up again only after a second or more | He looks up every .4 s within 20 m; the keeper goes down at his feet (`duels.smother`); and a carry is worth no more than the shot at the end of it (`actions._for_a_better_shot`, `choosing.yaml` `in_range`) |
| Standing off | The rate of tackles didn't grow with time | It grows while he's engaged near his own goal (`duels.yaml` `patience`), and jabs are drawn |
| Freezes | Men held their set-piece places with nothing to do, and a man deciding on the ball stood still | He walks on with it; men move at dead balls and run in to meet corners |
| Freezes on coming back to a match | A viewer who joined while a set piece waited wasn't told about it | `session._waiting` sends it the restart |
| Keeper out for no reason | He and the striker were timed by different clocks in the race for a ball | One clock for both (`defence._keeper`), and he needs to be surer |

## What it measures now

1,000 mirrored matches each, seed 73 (25 Dec, `choosing.yaml` `shots.tenth` 5.9):

| | Premier League | League Two |
|---|---|---|
| Goals, xG | 3.03, 3.06 | 2.38 (range from 2.45), 2.55 |
| Shots, on target | 26.7, 9.02 | 22.4, 7.26 (range from 7.30) |
| Home, draw, away | 43 / 24 / 33% | 43 / 26 / 31% |
| Fouls, yellows, penalties | 23.1, 4.06, .26 | 22.4, 4.04, .21 |
| Teleports | 0 | 0 |

From 60 matches of the new rules, before the last change of `tenth`:

- A chance of .4 xG or more held for a second or longer: .20 a match without the rule that a carry is worth no
  more than the shot after it, .017 with it.
- Nobody goal-side of the furthest forward: 2% of the time.
- Keepers go down at a man's feet about once every two matches.
- Shots by foot from inside 5 m: .2 a match (real .35).

`tenth` was 6.15. At that, the Premier League had 28.3 shots a match (range to 27.5), since clear chances are now
taken instead of carried on.

## Left

- **One value for both leagues:** 5.9 puts League Two's goals and shots on target just under their ranges, 6.15 the
  Premier League's shots over. The xG is right in both, so 5.9 stays.
- **Premier League big scores** are too common (six goals or more in 9.2% of matches, range to 7%; margins of four
  8.9%, range to 6%). Its real seasons run from 4.2% to 9.5%.
- **Shots from 5 to 18 m** are more than real ones by a fifth or so in 60 matches between equal sides.
- **High regains in League Two** 18.5 (range to 17), and the home side's passing edge 2.0 points (range to 1.5), as
  before.

## Method

Counts are from 60 synthetic matches (rating 76), the same fixtures before and after. The real figures are from
StatsBomb's open data: positions for defenders come from the frames of its shots and set pieces, so there is no
real figure for how long a defender stands off, or for chances that end with no shot.
