# Match overhaul: movement, tactics, ratings and the live view

Asked for on 23 Dec 2026: "an overhaul on the game engine as well as the visuals like how the
football game got overhauled … improve the movement logic and tactic impact on the game alongside
the player stat impact."

It finishes what `match-believability.md` left open (D1, D3-D7, C1-C2, 2.3e) and replaces the
viewer's circles with players. The rules in `CLAUDE.md` hold throughout: one engine for every
league, determinism, tactics change behaviour and never ability, tunables in YAML, no teleports,
golden values only with a reason, and batches of at least 200 matches for a decision.

CFB Coach (`~/Developer/Football-Game`) is the reference for the pictures. It is read only from
here: code taken from it is adapted, and says so in its first line.

## What was wrong (read from the code at v1.169)

**Movement**
- A player has one acceleration for speeding up, stopping and turning, so nobody ever has to slow
  down to change direction. `agility` and `balance` count only inside a duel.
- The team's phase flips at hard ball positions (35 and 70 m), and everyone's target jumps with it.
- Every forward with a taste for runs sprints at the last line for as long as his side has the ball
  past 38 m. No other run exists: overlap, underlap, drop deep, drift wide, invert and arrive late
  are declared on the roles and do nothing.
- Players near the ball pick the best of eight spots again every 0.3 s with no memory, so they
  twitch.
- Two defenders can mark the same man. Nobody passes a runner on or tracks him, which is why
  through balls are held back by a stopgap (`actions._pass_options`).

**Tactics.** `press_bias`, `hold_line` and `cross_bias` do nothing. Each instruction moves one or
two numbers. Slow tempo makes passing more accurate, which breaks the "never ability" rule.

**Ratings.** Eight attributes are never read by the engine: `vision`, `off_ball`, `reactions`,
`concentration`, `curve`, `gk_one_on_ones`, `gk_rushing_out` and `gk_kicking`. They carry a
quarter of a striker's or a number 10's overall and a fifth of a midfielder's. Goal difference per
point of XI advantage is about half of real football's (`calibration/20261018-…`).

**Pictures.** Twenty-two numbered circles on a flat pitch, at one pace (9 match seconds a real
second) for the whole match.

## The engine

| Step | What changes | Settings |
|---|---|---|
| **E1 Running** | Speeding up fades towards top speed; braking and turning are their own limits, from agility and balance; four gaits; a short-term "wind" that sprints use up and jogging gives back; stamina drain by gait | `movement.yaml` |
| **E2 Attack** | Team phases with hysteresis and eased shape; an intent for every player that lasts seconds, not ticks: hold, support, run in behind, overlap, underlap, drop, drift wide, invert, arrive late, attack the box. Width, support, box and rest defence are jobs someone always has | `movement.yaml`, roles |
| **E3 Defence** | One marker a man, with handover and memory; runners tracked after a reaction; the line steps up on a covered ball and drops from an open one; curved pressing that shuts a lane, with cover behind; the far full-back tucks in; a keeper who comes out | `defending.yaml`, `shape.yaml` |
| **E4 Ratings** | Every attribute read somewhere it belongs (table below), then 2.3e's candidate set refitted and tested in ENG1 and ENG4 | `passing`, `shooting`, … |
| **E5 Tactics** | Each instruction changes who runs, who stays, where the press starts and what is played, and each has a cost that plays out; measured against section S | `tactics.yaml` |
| **E6 Acceptance** | 1,000 matches, ENG1 and ENG4; a write-up in `docs/calibration/` | |

Where the unread attributes go:

| Attribute | What it decides |
|---|---|
| `vision` | which forward, through and switch passes the man on the ball sees, and how early he sees a run |
| `off_ball` | how well a player finds space and times a run |
| `reactions` | the first step to loose balls, rebounds and turnovers |
| `concentration` | noticing a runner, holding the line late in a match |
| `curve` | crosses and free kicks |
| `gk_one_on_ones`, `gk_rushing_out` | when he comes out, how much goal he takes away |
| `gk_kicking` | how far and true his long kicks go |
| `agility`, `balance` | turning and braking, with and without the ball |

**Limits kept from section S.** One instruction on its own moves goal difference by at most 0.35
and win share by at most 10 points; everything aggressive at once by at most 0.6 and 15, with at
least 10% more xG against, 30% more fast-break shots against and 5 points less stamina.
**Budgets.** 8 s a match headless on this Mac; 100-118 km run a team.

## Playing styles

A style is six instructions under one name (`match/styles.yaml`), so it does nothing an instruction
doesn't. What makes one suit a side and not another is what the instructions ask the players to do.

- **Needs.** Each style lists what it asks for: which ratings, of which positions, with what share.
  `match/styles.py` sets a side's players against what men of their positions usually have in a side
  this good, and says whether it suits them (the Tactics page, and how a computer club chooses).
- **Sureness** (`tactics.yaml sure`). A man asked to do what he's good at does it without thinking; asked
  to do what he isn't, he hesitates. That is points, up or down, on the ratings he reads the game and
  chooses with, only where he does that (`engine.judges`). How well he strikes, keeps or wins a ball is his
  ratings as they are, so "tactics change behaviour, never ability" stands. Balanced asks nothing special.
  Without it, 960 matches found no style that did better with its own men than with the wrong ones (+0.06 xG,
  give or take 0.18).
- **Costs.** Pressing takes legs; passing at speed goes astray for those who can't do it; a high line
  leaves room for quick men; a deep one gives up the ball and the pitch; long balls need somebody to
  win them; a break needs runners.
- **The aim.** Against balanced, with ordinary men, no style is better or worse by much. With men who
  suit it it's clearly better than with men who don't. No style wins everywhere.

**As measured, 25 Dec, with v1.273's values** (synthetic sides of 76, neutral ground, one playing the style
against ordinary men playing balanced; its own men and the wrong men are 8 points up or down at what it asks, so
part of the gap is simply better or worse players; 2,400 matches, 400 a style; xG difference a match, give or
take .22 for the gap between the two, and .11 for their mean):

| Style | Its own men | The wrong men | Mean | Its possession | Shots | xG conceded |
|---|---|---|---|---|---|---|
| Tiki-taka | +0.52 | -0.53 | 0.00 | 55% | 13.0 | 1.31 |
| Gegenpress | +0.44 | -0.45 | -0.01 | 52% | 15.1 | 1.42 |
| Direct | +0.42 | -0.40 | +0.01 | 43% | 11.9 | 1.36 |
| Wing play | +0.23 | -0.14 | +0.05 | 46% | 12.6 | 1.26 |
| Low block | +0.14 | -0.46 | -0.16 | 55% | 8.9 | 1.12 |
| Counter-attack | +0.13 | -0.87 | -0.37 | 41% | 10.6 | 1.54 |
| All | +0.31 | -0.48 | -0.08 | | | |

(Measured before the free kicks were set up again, which every style shares.) With ordinary men counter-attack is
now level with balanced (-0.07, give or take .09, 500 matches; it was -0.36), but it still loses most by the wrong
ones: a break needs its runners. One
instruction on its own moves xG difference by at most 0.19, but for a high press: +0.37, for 10 points of
stamina (560 matches with everything set at random, give or take 0.23; E5's values).

What it took: a deep line that waits near its box instead of falling back onto its goal, and keeps its shape;
low-pressing sides that tackle like the rest; a fast tempo that costs less, and breaks that go on longer.
Tried and dropped, for no gain in 600 matches: more men between the ball and the goal; lines packed
closer (it was worse).

### Coaches

The user's request of 24 Dec: hire coaches who specialise in a style, by tier, with a second style.

- **His own staff** (`rules/coaches.yaml`, `world/managing/coaches.py`): two at a time, four tiers, paid
  from the manager's savings, so they follow him to a new job. Better ones want a manager with more
  reputation.
- **What his side learns.** How well it knows each style climbs by the week to a limit set by the
  coach's tier, and fades without him. A new side starts from nothing. Not knowing a style costs nothing:
  a side without coaches plays as it always did.
- **In a match.** A side that knows the style it plays is surer of it: more of the same points.
  Knowing it perfectly is worth +0.25 xG a match (480 fixtures, each with and without, give or take 0.13).
  Instructions changed from the style's take that away again. It travels on the team sheet, so a match
  replays exactly.
- **In training.** Players his main style leans on grow a little more, and 60% of the points they gain in
  particular ratings are in what it asks for.
- Computer clubs don't hire coaches. League clubs choose their style each summer, by what suits them; in the
  quick engine it opens a match up or shuts it down, and favours neither side. College programs keep to
  Balanced.

### Training a player towards a style

The user's request of 24 Dec: get a player and progress towards changing his style of play.

- **What it does** (`rules/development.yaml` `style_training`, `world/style_training.py`): on the 1st of each
  month points move into the ratings a style asks of his position, and out of ones it doesn't. Some of
  what he gains as he develops goes there too (not to what a man is born with). In a match it counts through sureness, like any other player's fit.
- **The trade.** Every point costs one elsewhere, worth about as much to his overall, which stays the same.
  Measured on two squads and every style (245 players and styles): +17 points and -22 on average, and an
  overall within -0.11 to +0.13 for 90% of them. Overall alone wasn't enough: decisions or anticipation count
  for nothing in some positions' overall, though they do in a match, so they came free. A rating gains 8 at most and loses 5 at most over a career, and what a man is
  born with (pace, agility, balance, jumping) gains 2.
- **How long.** Half the players under 22 are there within 5-12 months for most styles, 22-28 within 8-22,
  and past 28 it's often years. A side that knows the style perfectly makes it 1.6 times as quick.
- **How many.** Three at once, and two more for each coach. If he lets a coach go, the last to
  start wait for a place. Computer clubs don't train styles.
- **Leaving it to the coaches** (`world/style_coaching.py`, 25 Dec): a setting has them fill the free places
  for the style he plays (or is nearest to), or one he names. They rank his club's players by what they'd gain
  over how long it takes, his best sixteen first. His own picks are never touched, and come before theirs.

## The pictures

| Step | What changes |
|---|---|
| **V1 Protocol 3** | the server sends what players *do* (`actions`), both sides' `kits` and the `venue`; older viewers ignore them |
| **V2 Pace** | the timeline runs near real time where it matters (final-third attacks, set-piece deliveries, breaks, shots) and quickly between, so a half still takes about five minutes at 1x and running looks like running |
| **V3 Players** | jointed players drawn from code: run, jog, walk, backpedal, shuffle, pass, strike, cross, header, first touch, tackle, slide, fall, throw-in, keeper's set, dive, catch and kick, celebrations. They face their job, and nobody stands frozen |
| **V4 Broadcast view** | a side-on camera that follows play, a stadium sized by the club's standing (few capacities are known), a crowd in its colours, goals with nets, a radar of all 22. The overhead view stays as "Tactical", redrawn |
| **V5 Feel** | text pops, net ripple, slow motion, replays, crowd sound, vibration on the phone, all with settings and off under reduced motion |

The engine decides and the picture follows: nothing in the viewer can change a result.

### Protocol 3

`init` adds `kits`, `venue` and `actions`; `update` adds `actions` (what happened since the last
message). `play_rate`, already in every message, now changes with the pace.

An action is `{t, k, p, x, y, …}`: match time, kind, player index (-1: none) and place in pitch
metres. Kinds and their extra fields are listed in `match/live/actions.py`.

A kit is `{pattern, shirt, second, shorts, socks, number, keeper: {shirt, number}}`
(`match/live/kits.py`, colours in `data/config/match/kits.yaml`). A visiting side changes when
the shirts would clash.

`venue` is `{name, size}`, size from 0 (a park) to 1 (the biggest there is). It comes from the
ground's capacity when it's known and from the club's reputation when it isn't, which is nearly
always: the world data has no grounds.

## Checkpoints

Each is a commit on `phase-1-match-believability` with its tests, a golden History note where the
match changes, a changelog entry, and an entry in `progress.md`.

- [x] V1 protocol (backend)
- [x] E1 running
- [x] E2 + E3 attack and defence intents (together: runs without trackers would flood the goals)
- [x] E4 ratings
- [x] E5 tactics, with playing styles and coaches
- [x] V2 pace
- [x] V3-V5 the new viewer
- [x] E6 acceptance (`docs/calibration/20261225-one-engine-two-leagues.md`), then the phone
