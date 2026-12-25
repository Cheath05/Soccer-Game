# Phase P: simulation performance (a late phase: planned here, not implemented)

**Status: planned, with the single-core part started** (what's done and measured: section 8). Written on 6 Oct, from a read-only study of the code. Nothing else here gets built before its place in the roadmap ("Where it goes" below).

On the production VM (Proxmox, i5-9500T, 4 vCPUs), sim-to-date holds one core at 100% while the other three sit idle. The sims finish correctly, but more slowly than on the M3 MacBook Air. That speed is acceptable for now: the game systems come first.

**Rules for when this is done:**
- **No loss of quality.** The simulation stays as detailed as it is. There are no shortcuts by league or for speed, and the same engines stay authoritative.
- **The same results.** A seed must give the same career, sequentially or optimised, on the same machine:
  - fixtures, tables, cups and promotions;
  - injuries, bans and statistics;
  - development and saves.
- **Measured first, measured after.** No change is claimed faster without before-and-after numbers.
- **Any machine.** Nothing is tuned to exactly four cores. Footsim must still work on one core.
- **Production stays as it is:** ports, Tailscale Serve, the systemd services and the update timer (`deploy/README.md`).

## 1. How sim-to-date runs today

### The steps

`api/sim.py:_run` is one daemon thread, one job at a time. It loops on `world/career.py:sim_step` while holding `session.lock`. Each step is **one SQLite write transaction** (`session.write()`; WAL, `synchronous=NORMAL`; one SQLAlchemy Engine with a pool, so reads such as the viewer's polling use other connections).
- If the user has a match today, `sim_step` plays it with `play_user_instant`. That's the **agent engine** (`MatchEngine.run()` headless), about 6.6 s a match on the M3, with `behaviours.update_targets` taking about half of it (`continuation-plan.md`).
- Otherwise it calls `advance()`, which runs day by day until the user's next match day, the season's end or `until`.
- **So one step can span many days** (a summer break, a run of weeks between matches) in a single transaction, and cancelling waits for it to end.
- **Autosave** follows every user match, under the lock (`api/session.py:autosave`, `persistence/saves.py`): an online `sqlite3.backup` of a 12–22 MB save, `PRAGMA integrity_check`, fsync, `os.replace` and a sha256.

### Each day (`career.advance`)

1. **`_play_day`:** the day's AI fixtures, **in fixture-id order, one after another in a Python loop**. Each goes through `play_fixture`:
   - **`squads.team_sheet`, twice.**
     - `load_squad` runs 3 queries, plus 1 for the tactic and 1 for the club name.
     - `LineupPicker.pick` then runs an N×11 Python scoring loop (`slot_rating`, with a linear `list.index` in `role_index`) and `linear_sum_assignment`.
   - **`world.quick.play`:** the fast engine. It's minute-by-minute scalar Python: 4 random draws per side per minute, and a stamina loop over 22 players.
   - **`results.record_result`:** about 45 statements per match. That's one fixture UPDATE, bulk inserts of events and player lines, then one `player_state` UPDATE per player and per injury, issued one at a time.
   - **Measured:** 5,242 league matches in 71 s with `footsim sim-season`, about 13.5 ms each with the database work (`progress.md`, W2).
2. **`season.after_day`:**
   - `cups.progress_cups`, every day;
   - on the 1st of each month, `develop_players`. It's numpy over every player (about 18–26k), but it selects minutes played with a correlated `SUM` over `player_match JOIN fixture`, a table that grows by about 28 rows a match without limit. Measured at 0.7–1 s a month;
   - league finalisation and play-off checks: two count queries per league per day.
3. **`results.daily_recovery`:** two global `player_state` UPDATEs.
4. **`meta.write_meta`:** 6 DELETEs and 6 INSERTs on `game_meta`, every day.

### At the season's end

`season.rollover` runs:
- promotion and relegation;
- `lifecycle.season_turnover`: retirements, youth intake and squad trimming, each with a full-table player query;
- contract renewals;
- `refresh_ai_tactics`: `load_squad` plus `best_formation` (3 × `pick`) for every club;
- the next season's fixtures.

### Why it uses one core

- Everything above runs on one thread, in Python and SQLite. numpy vectorises only inside individual calculations.
- The CPU-bound work is Python bytecode, so the GIL means threads wouldn't help.

### What makes concurrency possible later (checked in the code)

- **Randomness never depends on processing order.** Every draw has its own generator from `core/rng.derive_rng(seed, *parts)` (keyed with blake2b):
  - a match: `("match", fixture_id)`, or `("live-match", fixture_id)` for the user's;
  - development: by date;
  - retirements: by date; the youth intake: by date and club;
  - renewals: by contract; cup draws and drawing lots: by competition and round.
- **Same-day fixtures touch disjoint clubs and players:**
  - a match reads and writes only its two clubs' `player_state`, `tactic` and attributes;
  - every player has one active contract, and transfers don't exist yet.
- **Days depend on each other:** today's results change tomorrow's condition, injuries and bans.
- **Gap: nothing asserts that a club plays at most once a day.** `cups._free_day` can fail to find a date and leave a clash, though `test_cups_season` checks the spacing.
- **Write order matters for identical saves:** `match_event` ids autoincrement, so rows must be written in fixture-id order.
- **No wall clock in the simulation:** `datetime.now` appears only in save timestamps.

### Existing pieces to reuse

- **`calibration/engine_batch.py:run_tasks`:**
  - a `ProcessPoolExecutor` with the spawn method, and an initializer that loads the world and opens the database read-only (`?immutable=1`);
  - frozen task dataclasses, each seeded with its own `derive_rng`;
  - results returned as plain data, and written only by the parent;
  - `cpu_count() - 1` workers by default, running inline when one is asked for.
- **Timing:** `cli.py:_sim_season` holds the only timer (`perf_counter` per season).
- **Budgets** (`design.md` §35): a quick match ≤ 5 ms, a normal day ≤ 250 ms, a season rollover ≤ 60 s for five countries; an agent match ≤ 8 s (Phase D's gate).

## 2. P1: profile first

`footsim bench` runs on a copy of the base world with a fixed seed, never a user's saves. For each scenario it records:
- wall clock, CPU%, peak RSS and matches played;
- time split between the agent engine, the quick engine, `team_sheet`, `record_result`, `after_day` (`develop_players` and `progress_cups` apart), `daily_recovery` and `write_meta`, autosave, and `rollover`;
- SQL statements issued, through a SQLAlchemy event hook in bench mode only.

**Scenarios:**
1. One agent-engine match, headless, with `update_targets`' share.
2. One quick match, split into team sheets, the match and recording.
3. One busy matchday, with every league playing.
4. Sim-to-date for a week, a month and a whole season, with a user club and without (`sim-season`).
5. One rollover.

**Tools:**
- `cProfile` and `pyinstrument` for call trees;
- `time.perf_counter` sections in the bench harness only. The engine stays free of wall-clock reads, by the determinism rule.

**Machines:** the M3 and the VM. The baseline goes in `docs/calibration/performance-baseline.md` before anything changes.

**Decision rule:** the largest measured share goes first. The likeliest candidate is the user's own matches: about 6.6 s each on the agent engine, roughly once a week, against about 13.5 ms per AI match. That's a hypothesis to measure, not a result.

## 3. P2: single-core improvements (low risk, each behaviour-neutral)

- **D-pre (vectorising `update_targets`):** already planned in Phase D. It keeps the golden values identical and targets ≤ 1.5 s, and it speeds up both live and instant matches. It stays in Phase D as a gate: do it when the engine work nears the 8 s budget.
- **Team sheets:** attributes and positions change only monthly (development) and at the season's end. Reuse them within a day or a month, and rebuild only the parts that depend on state (condition, injuries, bans). Remove the linear `role_index` lookups from the scoring loop.
- **`record_result`:** batch the per-player and per-injury UPDATEs (`executemany`, or one `CASE` statement per match).
- **`write_meta`:** upsert only the keys that changed.
- **`develop_players`:** a running minutes total per player for the 12-month window, instead of a correlated `SUM` over all of `player_match`.
- **`progress_cups`:** skip cups and calendars with nothing due today (partly done).
- **`refresh_ai_tactics`:** reuse each club's loaded squad at rollover.
- **Smaller sim steps:** commit (and allow cancelling) after each day, instead of one transaction for many days. P3 needs this anyway.

Each change is measured before and after with `footsim bench`, and keeps the career result hash identical (see Validation).

## 4. P3: multi-core, only if P1 and P2's measurements show it pays

**What can run at the same time:**
- one day's AI fixtures, with each other;
- the user's agent-engine match, with that day's AI fixtures (disjoint clubs; randomness keyed by fixture).

**What can't:**
- different days;
- `after_day` and `rollover`;
- any database write;
- autosave.

**The design, reusing the `engine_batch` pattern:**
1. **The parent prepares each day.**
   - The sim thread commits the previous day first. Workers can't see the parent's uncommitted transaction, which is what multi-day steps hold today.
   - Then either the parent builds the team sheets and passes them pickled, or workers build them from a snapshot committed at the day's start. Bench decides: pickling cost against the cost of building the sheets.
2. **Workers only compute.** A persistent pool (spawn; the world loaded once in the initializer) runs `quick.play`, or the agent engine for the user's match. Each uses `derive_rng(seed, "match" | "live-match", fixture_id)` exactly as now, and returns the `MatchReport`.
3. **The parent records every report in fixture-id order,** inside its transaction, so rows and autoincrement ids are identical to a sequential run. Then it runs `after_day`.
4. **Each day is checked first:** if a club appears twice that day, the day runs sequentially.

**Workers:**
- the count is `FOOTSIM_SIM_WORKERS` (a setting or env var; production can set it in `~/.config/footsim/deploy.env`);
- the default is conservative, `min(4, os.cpu_count() - 1)`, and capped by measured memory per worker;
- `≤ 1` means inline: exactly today's code path.

**Failures:** a worker that crashes or times out sends its day back to a sequential run. Nothing was written yet, so that's safe. The pool is restarted and the event logged.

**Memory:** each worker holds the world definitions and numpy. Measure the RSS per worker on the VM before choosing defaults.

**Is it worth it?**
- **AI matches:** at about 13.5 ms each, per-day parallelism only pays if the pickling and process overhead per fixture is well below the match itself. Busy days carry tens to 100+ fixtures across 19 leagues. Bench measures this.
- **The user's match:** overlapping it with that day's AI matches in a worker is cheaper to build and likelier to pay.
- **Threads:** no gain for this CPU-bound Python, because of the GIL.

## 5. Validation (before any optimisation is switched on)

- **A career-level determinism test.** This is new: today only single matches are tested for determinism.
  - Run the same seed and world for N days twice: sequentially, and with the optimisation or the workers on.
  - Compare the fixture results, a hash of `player_state`, league tables, cup ties, injuries and bans, development and `game_meta`.
  - It must be identical on the same machine. Mac and Linux already differ in the last float bits, which is why golden values are pinned per platform.
- **Keep passing:**
  - `test_engine_golden.py` and `test_engine_determinism.py`;
  - `test_cups_season.py` and `test_lifecycle_season.py` (whole seasons);
  - `test_sim_to_date.py` (stops on the date, cancelling, the user's matches played and autosaved).
- **Add:**
  - cancelling mid-step;
  - a worker failure falling back with an identical result;
  - a day with a double-booked club running sequentially;
  - stopping and resuming from the autosave giving the same state.
- **Performance:** bench before and after every change, on the M3 and the VM, with the numbers recorded in `docs/calibration/performance-baseline.md` and `progress.md`.

## 6. Rollout

- **One change per checkpoint,** each committed with its bench numbers and the career hash test passing.
- **Execution changes go behind a setting:** `FOOTSIM_SIM_WORKERS` defaults to 1, and is raised only after the equality tests pass on both machines.
- **Regression watch:** bench numbers at each checkpoint; the career hash in the test suite.
- **Fallback:** setting the workers back to 1 restores sequential running at once. No migration is needed, since the saves are identical.

## 7. Expected impact (all to be confirmed by measurement)

- **Likely large:**
  - D-pre (`update_targets` is measured at half the agent engine's time);
  - overlapping the user's match with the day's AI matches;
  - cheaper team sheets and database writes, if bench shows them dominating the quick-match cost.
- **Likely moderate:**
  - multi-process AI matches per day (overhead-bound at about 13.5 ms a match);
  - development's minutes total, which grows with a career's length.
- **Likely small:** `write_meta`, `daily_recovery` and the per-day checks, unless bench shows otherwise.

## 8. Done and measured

### The agent engine, 25 Dec (branch `faster-engine`)

The same results to the last bit, about a quarter less work a match. Measured on the M3 while another batch kept every core busy, before and after in turn, four matches twice each:

| a match | before | after | |
|---|---|---|---|
| instructions | 105 G | 76 G | -27% |
| processor cycles | 39 G | 29 G | -26% |
| CPU time (busy Mac) | 17.9 s | 13.2 s | -27% |

CPU time depends on how busy the Mac is, and roughly doubles on an efficiency core; instructions (`proc_pid_rusage`) hardly move between runs, so compare those.

**What changed:**
- **Running** (`movement.py`): the settings it needs are arrays of one, made once (`Rates`). NumPy takes as long to turn a plain number into an array as to work out 22 players from it. Lengths add two columns instead of adding along an axis of two.
- **The ball** (`actions.py`, `engine.py`): each player's distance to its path is worked out in plain numbers, and nothing more when nobody could reach it (at least half of the ticks it's looked at). A keeper no longer looks for a race to his own side's pass that isn't going towards his goal. The error function's usual case is written out (`core/special.py`).
- **Shape and marking** (`behaviours.py`, `defence.py`, `attack.py`, `set_pieces.py`): plain numbers for a handful of men, where arrays of 2 to 11 cost more than the sums; no `np.median` for a back line; the ratings a man gets back by are worked out once.

**Proof:** 32 whole matches (every formation and style, random instructions, managers on and off, neutral grounds, deciders, a user's changes and a sending-off). Every tick's positions, speeds and ball, the log, stats and the random generator's last state all hash the same before and after.

**Safe to swap** (checked on 200,000 random numbers each, on the M3): `v.dot(v)` and `x * x + y * y`; `np.sqrt`, `np.exp`, `np.sin` and `np.cos` for `math`'s. **Not the same in the last bit:** `np.hypot` and `math.hypot`; an array's `** 2` and a plain number's (write `x * x`).

**Tried and dropped:** `move` in plain Python (48 µs against NumPy's 42 for 22 players).

### Simulating a month, 25 Dec (branch `faster-engine`)

The same save to the last value (every table compared row by row). Measured as above, from copies of one career:

| from | instructions before | after | CPU time before | after |
|---|---|---|---|---|
| 1 September, 30 days, no user club (2,418 full matches) | 294 G | 201 G (-31%) | 48.1 s | 33.2 s |
| 1 August, 31 days, no user club (transfer window all month) | 398 G | 314 G (-21%) | 67.5 s | 53.0 s |
| 1 September, 30 days, a League Two manager (his matches on the agent engine) | 907 G | 650 G (-28%) | 155.5 s | 110.7 s |

**What changed:**
- **Saving a match** (`results.py`): the players' condition, form and bans go in as one statement, not one each. That was the biggest cost of a match nobody watches.
- **Loading a squad** (`squads.py`): its two widest queries are built once. SQLAlchemy took longer to build them, with a column for each attribute, than SQLite to run them. During an international window only the squad's own players are looked up.
- **The fast engine** (`quick.py`): what each man on the pitch loses a minute is worked out when somebody goes off or comes on, not every minute.
- **Development** (`development.py`, `season.py`) and **the market** (`market.py`): what's the same for a whole position group is worked out once; attributes are read in order, not by name.

**What's left:** SQLAlchemy's own handling of about 150,000 small statements in a market month, and the market's look at every squad every day. Both would need a bigger change than this one.

## Where it goes in the roadmap

Phase P comes **after** these, in order (`progress.md`, "The approved order (1 Oct)", with the user's 6 Oct additions):
1. the engine work still needed for believable matches: D6, then Phase E. D-pre stays in Phase D as its own gate, per the 8 s budget;
2. W3 finances and W4 transfers;
3. the user's play-test gate;
4. W5 academies, W6 European competitions, W7 other continental competitions, W8 international football;
5. integration and polish of those systems.

It's late on purpose. Transfers, Europe and international football change what a simulated day does (more fixtures, transfer-window processing, new tables), so profiling earlier would measure a workload that's about to change.

**Allowed before then, as observation only:** at engine checkpoints, record the timings that already exist (an agent match's seconds against the 8 s budget; `footsim sim-season`'s time), so regressions show up.

# Opening, pages and buttons (25 Dec 2026)

The other half of speed: what a player waits for between simulations. Measured on the M3 MacBook Air while it was busy with other work, so A (before) and B (after) took turns, and CPU time, queries and bytes count for more than the clock. Every GET a page makes was compared as JSON before and after, on careers at the start, in October and in March, plus an MLS club's and a college program's: the same, apart from the server's version number. So were screenshots of 33 pages of those careers, as on a computer and on a phone: the same pixels (one page differed by 1/255 in 14 of them, as the old build does from itself).

## What it costs now

| What the player does | Before | After |
|---|---|---|
| Press a button that changes something (list a player, sign, set tactics...; about 45 endpoints) | about 1,300 ms | 8 ms |
| Home, coming back to it | 305 ms | 45 ms |
| Squad, coming back to it | 175 ms | 91 ms |
| Club page, coming back to it | 196 ms | 46 ms |
| Hall of fame (October; it grew with the career) | 499 ms | 78 ms |
| Reload the game | 473 ms | 157 ms |
| JavaScript read before the first page shows | 1,332 KB | 851-869 KB |
| First page shown, Safari's engine | 199-214 ms | 180-194 ms |
| First page shown, Chromium slowed 4 times | 600-675 ms | 488-553 ms |
| Reading the definitions when the game starts, on a computer | 1,150-1,230 ms CPU | 140-150 ms |
| The same with the phone's slower parser (measured on the Mac) | 735-743 ms CPU | 31 ms |

The page times are the median of three runs over an October career, a click until the last answer.

## What was done

- **The autosave is made behind the answer** (`api/session.py`, `autosave`). Copying, checking and hashing the career took 380-440 ms of CPU, and every action waited for it. The action is committed to the working copy first, as before. Loading, starting or deleting a career, listing the saves, and stopping or pausing the server all wait for it (`settle`). Sim to date still makes its own in step (`autosave_now`). If one fails, it's logged, and the next action reports it. What's given up: if the app is killed in the second after an action, the last autosave may be from the action before.
- **What hasn't changed isn't worked out again** (`api/unchanged.py`). A page's answers are kept until anyone commits to the career, which SQLite itself reports (`PRAGMA data_version`, on a connection that never writes, so a sim worker's commit counts too). All of the common pages' GETs together, asked again: October 2,405 ms of CPU to 196, March 3,640 to 132, with no queries. At most 16 MB a career. New read-only career endpoints are covered if their prefix is in `CAREER`; an answer that depends on anything but the career file must stay out of it.
- **Slow queries** (March career, first time after a change): the hall of fame 874 ms to 9, a squad 128 to 12, a club's page 144 to 19, contracts running out (on Home) 148 to 11, World Cup qualifiers 99 to 8, coaches 86 to 30. The planner was reading every match ever played; the queries now start from the club's or the season's own matches, on indexes that were already there.
- **One look at the market** serves the overview, searches and asking prices until something changes (`api/market_view.py`). An asking price, once a search has been made, no longer reads every player in the world.
- **A file per page** (`frontend/src/pages/later.ts`), the libraries and shared code apart. The page being opened is asked for at once, the others while the browser is idle, all within about 2.5 s. A click before that waits with the old page showing. `vite.config.ts` turns off Vite's `<link rel="modulepreload">` for them: where one failed (the app left while the pages were being fetched), Safari's engine never asked for that file again, and the page stayed broken.
- **The definitions are read by libyaml** where there is one. The phone has only PyYAML's own parser, so the bundle carries what the files say, already read (`defs/reading.py`), found by the files' contents: an edited file is simply read again.
- **The built files are kept by the browser** (`immutable`; their names change with their contents), and the page that names them is always asked for.

## Tried and dropped

- `staleTime` in TanStack Query: fewer requests, but a page could show something old after an action that forgets to invalidate it. Reusing the server's answer costs about 2 ms a request and can't.
- `quick_check` in place of `integrity_check` for autosaves: weaker, and no longer waited for.
- Splitting shared code automatically: some forty small files, and no faster than the single bundle in Safari's engine.

## Left

- The first search of the market after a change still reads every player (150-210 ms; about 750 for the first of all).
- `/api/europe` (on every page, for the menu) and `/api/manager` make 35 and up to 281 small queries: 20-40 ms after a change.
- A league's whole fixture list is 230 KB.
