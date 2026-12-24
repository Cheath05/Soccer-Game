# What real matches look like, measured the engine's way (23–24 Dec)

The match overhaul (`docs/plans/match-overhaul.md`, E1 to E3) was tuned against these. They're here so that the next change to the engine can be checked against the same numbers.

**Where they come from.** StatsBomb's open data, free for research with attribution: [github.com/statsbomb/open-data](https://github.com/statsbomb/open-data).
- **2015/16:** 160 matches of the Premier League, events only.
- **Frames:** 60 matches in which every pass, shot and duel comes with where the players in the picture stood (Euro 2024, World Cup 2022, Bundesliga 2023/24, La Liga 2020/21).

None of the data is in the repo; only these figures are. Everything is on the engine's 105 × 68 m pitch, a match, both sides together, unless it says otherwise. Distances up the pitch are from the goal of the side with the ball.

## Passes

| Ball at (m up the pitch) | 0–20 | 20–35 | 35–52 | 52–70 | 70–85 | 85+ |
|---|---|---|---|---|---|---|
| Passes, 2015/16 | 82 | 123 | 233 | 219 | 129 | 74 |
| ...that come off | .64 | .80 | .81 | .82 | .77 | .57 |
| Passes, frames | 111 | 144 | 248 | 270 | 176 | 84 |
| ...that come off | .78 | .87 | .89 | .90 | .85 | .65 |
| Room round the passer (median, m) | 3.5 | 4.0 | 4.1 | 3.7 | 3.0 | 2.3 |
| Room round the man he picks | 6.4 | 7.6 | 7.9 | 7.1 | 6.0 | 4.8 |

- **How long they take**, median seconds from foot to foot: 0.8 over up to 6 m, 0.96 over 6–10, 1.2 over 10–15, 1.4 over 15–20, 1.8 over 20–30, 2.4 over 30–45, 3.3 beyond.
- **How close to an opponent they go** (frames, open play up to 32 m; the opponent nearest the ball's way as it's played):

| Nearest opponent (m) | under 0.5 | 0.5–1 | 1–1.5 | 1.5–2 | 2–3 | 3–4 | 4–6 | 6 or more |
|---|---|---|---|---|---|---|---|---|
| Share of passes | .04 | .05 | .06 | .07 | .13 | .11 | .16 | .38 |
| ...that come off | .62 | .70 | .79 | .85 | .91 | .94 | .97 | .96 |

- **Played first time:** 22%. They come off 69%, 82% and 88% of the time with an opponent within 2 m, 4 m and further off.
- **Into the box:** from 70–85 m through the middle 53–57% come off, from out wide 45–50%.
- **Into the middle of the box:** 35.5 a match, 19 of them crosses. Of the rest 6.4 go along the ground, and 42% of those come off. Into its wide parts: 28.6.
- **How long a man has the ball:** 1.2 s (median; a quarter under 0.5 s, a quarter over 2.2 s). In the middle of the box he hits it almost at once: 0.1 s.

## Where a side stands with the ball

Metres ahead of the ball, from its deepest outfield player to its highest (medians; the deepest are often out of the picture with the ball near goal, so there they're too close):

| Ball at | | | | | | | | | | |
|---|---|---|---|---|---|---|---|---|---|---|
| 0–20 | −1.3 | −.6 | 0 | 2.3 | 4.9 | 7.2 | 10.4 | 13.5 | 17.9 | 23.5 |
| 20–35 | −6.1 | −5.3 | −.7 | 0 | 4.1 | 8.1 | 12.1 | 16.5 | 20.6 | 24.0 |
| 35–52 | −8.2 | −6.3 | −1.2 | 0 | 3.9 | 7.5 | 11.3 | 15.0 | 18.5 | 21.6 |
| 52–70 | −9.4 | −7.6 | −3.3 | 0 | 1.6 | 5.9 | 9.6 | 12.6 | 15.5 | 18.0 |
| 70–85 | −12.4 | −10.7 | −6.4 | −2.0 | 0 | 2.7 | 6.1 | 8.3 | 10.1 | 11.8 |
| 85+ | −18.0 | −15.9 | −11.1 | −7.7 | −4.1 | −.9 | 0 | 1.2 | 3.0 | 4.5 |

- **The nearest team-mates to the ball:** 11, 15, 19 and 24 m away in a side's own fifth; 8, 12, 15 and 18 m just past halfway.
- **How it follows the ball:** as if it saw the ball 1.5 to 2 s late lengthways, and 2 to 3 s late across.

## Where a side stands without it

With the ball 92, 61, 44, 28 and 12 m from its goal, the last four stand 58, 41, 27, 18 and 10 m out, 32 to 20 m wide, with nine of the ten outfield players within 27, 21, 18, 15 and 13 m of them.

**Pinned back** (metres from their own goal, the deepest and the two furthest forward):

| Ball from their goal | Deepest | Second highest | Highest |
|---|---|---|---|
| 10–17 m | 9.1 | 22.1 | 25.1 |
| 17–25 m | 13.4 | 27.0 | 30.8 |
| 25–35 m | 17.1 | 32.6 | 35.9 |
| 35–45 m | 22.8 | 40.7 | 43.7 |

**The keeper**, median metres off his line with the ball 0–10, 10–20 … 50–60 m from his goal: 1.7, 2.3, 3.5, 4.6, 6.0, 9.4.

## Winning it back

- **Pressing** (passes a defensive action beyond 42 m from a side's own goal): mean 11.9, median 11.1. Behind it are 53 actions: 17 fouls, 16 tackles, 11 times dribbled past, 9 interceptions.
- **Where defending happens**, by distance from the defender's own goal:

| | 0–16 | 16–35 | 35–52 | 52–70 | 70+ | All |
|---|---|---|---|---|---|---|
| Tackles won | 4.7 | 7.4 | 5.7 | 4.1 | 2.6 | 24.5 |
| Dispossessed | 5.5 | 7.8 | 6.4 | 4.8 | 3.2 | 27.8 |
| Dribbled past | 3.9 | 6.6 | 5.3 | 4.7 | 3.0 | 23.5 |
| Fouls | 1.2 | 4.2 | 6.9 | 6.7 | 6.0 | 25.0 |
| Interceptions | 4.2 | 7.4 | 6.0 | 3.7 | 1.5 | 22.8 |
| Clearances | 32.7 | 15.1 | 8.8 | 1.5 | .3 | 58.4 |

- **Take-ons:** 36 a match, 59% come off.
- **What a contact leads to** (whose the ball is next):

| | A match | Other side | Same side | Throw-in | Corner |
|---|---|---|---|---|---|
| Clearance, kicked | 25.6 | .47 | .24 | .23 | .06 |
| Clearance, headed | 32.6 | .51 | .34 | .11 | .04 |
| Block | 40.5 | .33 | .36 | .17 | .12 |
| Poor touch | 29.7 | .72 | .08 | .15 | |
| Interception | 22.8 | .29 | .57 | .12 | |
| Tackle | 40.6 | .24 | .54 | .18 | .03 |

- **How often each goes out for a throw-in**, by distance from the touchline:

| | 0–3 m | 3–6 | 6–10 | 10–15 | 15–22 | 22–35 |
|---|---|---|---|---|---|---|
| Clearance, kicked | .51 | .53 | .42 | .34 | .25 | .13 |
| Clearance, headed | .49 | .43 | .34 | .22 | .11 | .04 |
| Block | .53 | .44 | .30 | .16 | .08 | .03 |
| Poor touch | .54 | .39 | .21 | .07 | .02 | .01 |
| Interception | .36 | .36 | .19 | .11 | .08 | .02 |
| Tackle | .52 | .40 | .20 | .10 | .04 | .01 |

## Balls in the air

- **Kicked:** 135 a match, of which 41% come off in a side's own half and 50% beyond it. **Headed passes:** 48. **Aerial duels:** 46.
- **Who gets to one first** (defending and attacking side):

| | A match | Defender clears with his head | Attacker shoots with his | Attacker, foot | Defender, foot | Keeper |
|---|---|---|---|---|---|---|
| Corner | 9.8 | .38 | .15 | .15 | .07 | .11 |
| High cross | 17.8 | .35 | .09 | .11 | .17 | .09 |
| Low cross | 7.4 | | | .27 | .58 | |

- **Corners:** 11.0 a match, 11% of them short and 2% straight out of play. A shot follows within ten seconds 29% of the time, and the opponents clear the first ball 30%. A long one comes down 6.4 m from the goal line (median; a quarter within 3.9 m, a quarter beyond 8.6 m), a little to the near side of the middle, after 1.6 s.

## Shots

- **Open play:** 25.8 a match, 21.6 by foot (xG .088) and 4.2 with the head (.107). The shot model fitted to them is in `shot-model.md`.
- **How often a ball played from there is a shot**, by distance from goal: 83% inside 8 m, 65% at 8–12, 44% at 12–16, 33% at 16–20, 21% at 20–25, 7% at 25–30.
- **How they end:** 31% on target, 31% blocked, 37% off, 2% against the woodwork. 13% of headers are blocked, against 34% of the rest.
- **What becomes of a save** (5.6 a match): held 45%, behind for a corner 20%, to a team-mate 20%, to an opponent 14%. From 8 to 16 m he holds 28%, from 16 to 22 m 46%, from 22 to 28 m 59%, and half of all headers.
- **What becomes of a block** (7.9 a match): behind for a corner 24%, out for a throw-in 5%, cleared at once 11%; the rest runs loose, to the attackers 34% and the defenders 26%.
- **A second shot within five seconds** of the side's last: 5.5% of all shots, over half of them after a block.
- **What puts the ball behind for a corner:** the keeper (3.2), blocks (2.8), clearances (2.7), tackles (1.3), interceptions (0.4).

## The clock

- **The ball is dead** for 41 minutes, in 101 stoppages. Throw-ins take 17 s, goal kicks 28–30, corners 29–32, free kicks 25–33, the kick-off after a goal 58–77.
- **What puts it out for a throw-in:** clearances (9.5), long passes (9.0), tackles (7.2), blocks (6.7), short passes (4.9), poor touches (4.5), interceptions (2.8).

## Running

Published tracking figures rather than the data above. An outfield player covers about 10.7 km: 3.6 walking, 4.3 jogging, 1.8 running, 0.75 at high speed (over 5.5 m/s) and 0.2 sprinting (over 7 m/s).
