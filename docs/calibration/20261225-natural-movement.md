# Men who move as real ones do (25 Dec 2026)

The user's yes of 25 Dec to three things a survey of the engine had found: team-mates standing on top of each
other, men running back and forth, and too many sliding tackles.

## Against real tracking

Real: Metrica Sports' two open sample matches (github.com/metrica-sports/sample-data; players' positions 25 times a
second). Engine: synthetic sides rated 76, 32 matches before (v1.279) and 48 after. Per 57 minutes of ball in play,
both sides, unless it says otherwise. Two matches are few: the size of a gap is worth something, its last tenth
isn't.

| | Real | Before | Now |
|---|---|---|---|
| Team-mates within 1.5 m for 2 s or more | 39 | 122 | 42 |
| ...of them within 8 s of a dead ball | 10 | 76 | 33 |
| Team-mates within 2.5 m for 4 s or more | 38 | 81 | 23 |
| Runs of 12 m and straight back | 97 | 960 | 603 |
| Turns back, a man a minute | .42 | 3.1 | 1.9 |
| Bursts over 5.5 m/s | 639 | 2,116 | 1,661 |
| Kilometres a man (whole match) | 9.7 | 11.0 | 9.9 |
| Metres a minute in play | 137 | 157 | 135 |
| Share of the time sprinting | .6% | 3.4% | 2.8% |
| Sliding tackles, a match | - | 37 | 13 |

## What changed

| Cause | Now |
|---|---|
| Places were followed at once, so a man turned whenever the ball did | Where he's going shifts over about a second, quicker near his own goal and at once when he's going for something, has just lost it, or is running (`behaviours._make_up_his_mind`, `shape.yaml` `minds`) |
| Both sides changed shape the moment the ball changed sides, 183 times a match | The side that wins it, and men going up the pitch, wait to see that it's won (`shape.yaml` `sure`). Dropping back is at once |
| Nothing kept two places apart | `_spread` (`shape.yaml` `room`: 4.5 m, down to 2.3 near goal and in a packed box) |
| Two men left side by side by a set piece strolled off at the pace their few metres asked for | `_steps_away`: at a jog. This one halved the bunching by itself |
| Finding space, a man chose a new spot every 2 to 4.5 s; after a pass he went back to his place | He leaves a spot only for a clearly better one, and stays about where he passed from for a moment (`attack.yaml` `space`) |
| Defenders were flat out or walking | They run as fast as closing a man down or tracking him takes, flat out near their own goal (`defence._hurries`); whoever presses or covers goes on with it |
| Runs in behind: 486 a match | Rate .34 to .22, and he eases up once his moment has gone |
| Every tackle from over 1.2 m was a sliding one | A quarter of them face to face, 60% from behind, more for a man better at it (`duels.yaml` `slides`) |

`_stay_goal_side` also leaves out full-backs who'd have far to come across. Tackles are tried a third less often
(`tackle_rate` 1.0 to .65), since a man who keeps to his job is there for more of them.

## What it measures now

1,000 matches a league, seed 73 (ENG1 on the Mac, ENG4 on a second machine). `tenth` went from 5.9 to 6.2.

| | Premier League | Range | League Two | Range |
|---|---|---|---|---|
| Goals, xG | 2.78, 2.87 | 2.65-3.05, 2.5-3.1 | 2.45, 2.51 | 2.45-2.85, 2.3-2.9 |
| Shots, on target | 25.7, 8.91 | 23-27.5, 7.8-9.8 | 21.9, 7.43 | 22-26, 7.3-8.9 |
| Home, draw, away | 42 / 26 / 32% | | 41 / 30 / 30% | |
| Six goals or more | 6.9% | to 7% | 3.7% | to 6% |
| Fouls, yellows, reds | 24.4, 3.63, .11 | 20-24 | 23.2, 3.61, .13 | 20.5-24.5 |
| Offsides, penalties | 3.8, .17 | 2.5-4.5, .15-.30 | 2.6, .14 | 2.5-4.5, .15-.32 |
| Goals from set pieces | 31% | to 32% | 30% | to 34% |

The Premier League's big scores, too common before (9.2%), are back in range.

## On the way

- Calmer defenders alone sent the xG to 4.1: they were late to everything. Near their own goal they're as quick as
  they were, and they give themselves 3.8 s to get back to their places, as before.
- Spacing in a packed box took markers off their men: 38% of goals came from set pieces. There it's 2.3 m.
- Slow to follow the offside line, forwards were off 5.3 times a match. Following it at once, 1.8 to 2.5. They now
  get back behind it over .6 s.

- Sides step up less at once, so a high line looks lower to the manager against it: he calls it one from .65 of the
  way to the ball (`tactics.yaml` `high_line`, .66 before).

## Left

- **Running back and forth** is still six times what the two real matches have, and sprinting nearly five. Most of
  what's left is men chasing the ball or a man, who are meant to hurry: calming them costs goals at the other end.
- **League Two** draws (30%), shots and penalties are at the edge of their ranges.
- **After the manager's `high_line` change** only a shorter check was run (200 and 300 matches): goals, shots and xG held
  (2.84 and 2.31 goals), but League Two's home wins came out at 35%, two standard errors under the 41% of the 1,000
  before it. Look at home advantage there first at the next acceptance run.
- **Tackles won** in the Premier League, 49 (range to 45), as before.
- A match takes about 8% longer to play out (6.4 s against 5.9).
