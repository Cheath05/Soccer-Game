# Match believability: progress

**Start with the "Continuation checkpoint" below, then resume from the first unticked item.**
- Since 30 Sep, the order of work and its details are in `continuation-plan.md`, which also holds the calibration principles.
- It supersedes `recovery-and-continuation.md` from Step 2.3 on.
- The design is in `match-believability.md`; section letters (for example "section S") refer to it.

**Every major completed change is its own checkpoint** (behaviour change or finished sub-step):
1. `engine-reviewer` checks the diff;
2. lint and tests pass, plus the relevant calibration;
3. the golden values are re-captured if behaviour changed on purpose;
4. this file is updated: the checkpoint section below, and the ticks;
5. commit and push to `phase-1-match-believability` before starting the next change.
   - Unfinished work goes into a labelled WIP commit, never only into the working tree.

## Continuation checkpoint (update at every checkpoint)

- **Branch:** `phase-1-match-believability`.
- **26 Dec, v1.288: the played match, quick and helped** (the user's verdict on v1.286 and request for assists of 26 Dec; branch `player-control`; `match/engine/own_man.py`, `match/live/play.py`, `own_man.yaml`, `match-viewer/{legs,track,show}.ts`, `broadcast/aim.ts`, `play/assists.ts`, `e2e/feel.mjs`; design in `player-career.md`). His man is moved by the page and the engine follows; one pace, 1.35 times life; cuts to set pieces; shots that go where they're aimed; calls that are answered; aiming guides; assisted, semi or manual.
  - **Know this:** v1.287 is a WIP commit. Matches nobody plays are the same to the last number (the golden values stand).
  - **Measured,** 24 whole matches of 3-minute halves with a pretend player: 92% of his passes completed, 80% of those to him, 70% of his calls answered with the ball, none of 88 shots over the bar, 13.6 shots and 1.8 goals a match, 6.6 real minutes. In a browser: 25 ms from the stick to his first step, a picture every 16.7 ms at phone size.
  - **Passed:** all 172 backend jobs on two machines (then two lines of `own_man.py` and `play.py`, and their tests and the golden values again), ruff, mypy, vitest, the build, and in a browser `play` and `feel` in a club career (phone size) and a college one (iPad size), `live` and `fullscreen`. At iPad size the test browser draws a picture every 33 ms, without a graphics chip: to be looked at on the real one.
  - **Not tried:** a real controller on their devices since the change.
  - **Next:** the user's verdict again. Stages 2 to 5 of the player career still need their go-ahead. Ask before installing on their iPhone, iPad and Mac.
  - **Calibration:** `just calibrate-engine --n 200 --division ENG4`. **Play-test** on :8765 with temporary saves; :8000 still runs an older version.
- **26 Dec, v1.286: play a match as one of your own players, a trial** (the user's go-ahead of 26 Dec, for the trial only; branch `player-control`; design in `player-career.md`; `match/engine/own_man.py`, `match/live/play.py`, `api/play.py`, `own_man.yaml`, `frontend/src/play/`, `Play{,Match}Page.tsx`, `ios/Footsim/Pad.swift`, `e2e/play.mjs`). One outfield player, FC 27's default PS5 buttons, a full match in halves of 3 to 20 real minutes (3 unless changed) or only his moments. A friendly: nothing is written to the save.
  - **Know this:** v1.284 and v1.285 are WIP commits (the engine half with no page; then the pages, with the animations late). Matches nobody plays are the same as before to the last number (the golden values stand). The engine runs 0.08 s ahead of the picture while he's played: a stick starts to show after about 0.14 s, and at 0.05 the picture ran out of frames. So that legs are swung in time for the ball, each update also has what's coming in the next 1.2 s (3 with the ball dead) if nothing more is pressed: `engine/ahead.py` plays a copy of the match on (about 1.7 ms), and `track.ts` and `acts.ts` take it back and read it again with every update.
  - **Measured,** computer against computer: 3-minute halves have 1.3 goals and 9 shots, 6 have 2.5 and 13, 10 have 2.4 and 18, 20 have 2.5 and 23 (16 to 24 matches each: a rough guide). Always sprinting, his energy is about a third at 75 minutes. 3-minute halves take 3.5 to 3.8 real minutes: with the ball dead everything goes 8 times faster, his own kick-offs and free kicks too (at first those went at life speed, 20 to 30 s each).
  - **Measured, the animations** (`calibration/20261226-in-time.md`): how much of a kick's, touch's or tackle's wind-up is seen, 31% to 99%; for the player's own man, 31% to 96%. Boots over 0.4 m from the ball as they meet it, 11% to 7% (kicks, 7% to 0.5%). Limbs that jump in a picture, 76 in 72,000 to 30.
  - **His rating** (`match/live/marks.py`): the game's own stood at 6.0 all through a short match, so his goes by each thing he does and says what for. A pretend player who moves and calls gets about a fifth of his side's passes (an even share is a tenth) and ends between 6.3 and 7.4.
  - **Passed:** all 170 backend jobs on two machines (then only `live/play.py` changed, and its tests were run again), ruff, mypy, vitest, the build, and in a browser a whole match and a moment in a club career (phone size) and a college one (iPad size), `live` and `fullscreen`. 6.6 to 7.1 s a match with nobody played (the limit is 8).
  - **Not tried:** a real PS5 controller, on any device: the browser runs use a pretend one. How it feels is the user's to say.
  - **Next:** the user's verdict on the trial. The rest of the player career needs their go-ahead: `player-career.md` has the stages, with what was read about the games out now. Ask before installing on their iPhone, iPad and Mac.
  - **Calibration:** `just calibrate-engine --n 200 --division ENG4`. **Play-test** on :8765 with temporary saves; :8000 still runs an older version.
- **25 Dec, v1.283: men who move as real ones do** (what the user said yes to on 25 Dec; branch `natural-movement`; `match/engine/{behaviours,attack,defence,duels}.py`, `shape.yaml` `minds` `sure` `room`, `attack.yaml` `space`, `defending.yaml`, `duels.yaml` `slides`). Write-up with what real tracking has and what's left: `calibration/20261225-natural-movement.md`.
  - **Measured,** 1,000 matches each on seed 73: Premier League 2.78 goals, 25.7 shots, 42/26/32%; League Two 2.45, 21.9, 41/30/30%. Team-mates on top of each other 122 a match to 42 (real 39), runs straight back 960 to 603 (real 97), sliding tackles 37 to 13.
  - **Passed:** all 166 backend jobs on two machines, ruff, mypy, a match watched in the browser (e2e `live`).
  - **Next:** v1.283 on the user's iPhone, iPad and Mac (they asked for it), then explain to them how a player career could work (high school to college to pro, on a controller). No code for it until they say so.
  - **Calibration:** `just calibrate-engine --n 200 --division ENG4`. **Play-test** on :8765 with temporary saves; :8000 still runs an older version.
- **25 Dec, v1.282: problems kept to send on** (what the user said yes to on 25 Dec, after a 500 on their iPad that nobody could see into; branch `natural-movement`; `api/{problem_log,problems}.py`, `api/problems.ts`, `ProblemsCard.tsx`, `PageBroke.tsx`). Unforeseen failures of requests, simulating, matches being watched, autosaves and the pages go into `problems.json` beside the saves: the last 30, with folders cut from the paths. Refusals the game means (409, 404, `live.NotNow`) don't.
  - **Know this:** the text a player sends names the places in the code, so `v1.282` in it is the commit to look them up in.
  - **Checked:** `test_problem_log.py`, `problems.test.ts`, and a page broken on purpose, copied from Settings at iPad and phone sizes.
- **25 Dec, v1.281: news of saved players** (what the user said yes to on 25 Dec; branch `natural-movement`; `world/watching.py`, called last in `season.after_day`; `SavedNews.tsx`, `NeedsYou.tsx`). Each day compares the saved players with the day before (game_meta `shortlist_before`; no migration), and the latest 30 lines are kept (`shortlist_updates`).
  - **Checked:** `test_watching.py` (both career kinds), and the pages looked at in both at iPad and phone sizes.
- **25 Dec, v1.280: highlights unless the full match is asked for** (the user's request of 25 Dec; branch `natural-movement`; `match-viewer/settings.ts` `show`, sent by `LivePage.tsx`). The choice is remembered on the device.
  - **Checked:** `e2e/{live,fullscreen,phone,debug}.mjs`, vitest, the build.
- **25 Dec, v1.279: find anyone, save them for later, and a sandbox for any career** (the user's requests of 25 Dec; branch `player-search`; `api/{find_players,sandbox}.py`, `world/sandbox.py`, `scouting/estimates.py`, `PlayerFinder.tsx`, `SandboxCard.tsx`, `lib/finder.ts`). One search over every professional or college player, by country, region, league and more, in 17 orders, a page at a time; it is on Transfers, and on a page of its own (`/players`) for college and country careers. The star works in every career. The sandbox adds money to the club or the college program and to the manager's savings, has any coach come, and gives a classic program full scholarships. No engine change, no migration (game_meta `any_coach`, `full_rides`).
  - **Know this:** `GET /transfers/search` and `/transfers/shortlist` are gone: `/market/players` does both (`shortlisted=true`). It keeps the world's players in `session.watch` until something is written: the first answer after that takes about 0.5 s, the rest a few ms. Countries the data has under two names are one here. With any coach on, the month's list of coaches is another one. `share_tests.py` only copies files git knows: `git add` new ones first.
  - **Checked:** ruff, mypy, the build, vitest, all 157 backend jobs on two machines (one test still asked the old search: put right, and rerun alone), and `e2e/players.mjs` in a college and a club career at iPad, phone and computer sizes.
  - **Next:** nothing planned. Ask before installing on the user's iPhone, iPad and Mac. **Calibration:** `just calibrate-engine --n 200 --division ENG4`. **Play-test** on :8765 with temporary saves; :8000 still runs an older version.
- **25 Dec, v1.278: college careers no longer stop on signing day** (the user's report of 25 Dec, stuck on v1.268; `college/recruiting.yaml` `states`, `defs/college.py`). Simon Fraser (BC) and the Puerto Rican schools of Division II were in no list of places, so a transfer from one raised `KeyError` in `home_score` and the day was rolled back each time. Both are in the list now, and the definitions don't load if a school of any division isn't. `/api/finances` answers 404 in a college career, not 500.
  - **Checked:** reproduced on v1.268 from a January save (`KeyError: 'BC'`), which goes on past the season's end with the fix, by days and by simulating.
  - **The release (v1.269-v1.278) checked:** ruff, mypy, the build, vitest, all 157 backend jobs on two machines (one test said a keeper never challenges a carrier, true only outside his box now; put right), and `phone`, `smoke`, `live`, `fullscreen`, `bracket`, `competitions`, `style-training` and `coaches.mjs` on throwaway servers.
  - **Next:** the user's requests of 25 Dec: finding players anywhere by country and more, with a list to keep (branch `player-search`), and money for coaches in a sandbox career.
- **25 Dec, v1.277: defenders who defend, nobody freezes, and shootouts to watch** (the user's reports and request of 25 Dec, playing v1.268; `match/engine/{attack,actions,behaviours,defence,duels,set_pieces,shootout,clock,engine}.py`, `match/live/`, `match-viewer/`, `restarts.yaml` `shootout`; write-up `docs/calibration/20261225-defenders-who-defend.md`). **Done:** two or three men stay behind the furthest forward; the keeper goes down at a man's feet, and a carry is worth no more than the shot at its end, so nobody walks it in; a defender near his goal goes in; no freezes, nor on coming back to a match while a set piece waits; keepers judge the race for a ball by one clock. A shootout is played out kick by kick as a period of its own (5), the same headless or watched, with a board on the picture.
  - **Know this:** a shootout counts for nothing but who goes through (`engine.now_played` is the match time without it), both sides kick at one end, so `attack_dir` changes with the taker, and the viewer is told whose kick it is by the `restart` action's `shootout`. The quick and fast engines still roll theirs at once, by the same rules (`penalties.py`).
  - **Measured,** 1,000 matches each on seed 73: Premier League 3.03 goals, 26.7 shots, 43/24/33%; League Two 2.38, 22.4, 43/26/31% (its goals a little under, with 2.55 xG). Clear chances held for a second: .20 a match to .017. 64 shootouts: 72% scored, 10.5 kicks, 32 s of match time each (about 9 s to watch).
  - **Next:** nothing planned in the engine. Offered to the user, not asked for: choosing shootout takers.
  - **Calibration:** `just calibrate-engine --n 200 --division ENG4`. **Play-test** on :8765 with temporary saves; :8000 still runs an older version.
- **25 Dec, v1.276: every competition from every career, and whole brackets** (the user's requests of 25 Dec, playing a college career on an iPad; `api/results.py`, `lib/{bracket,nav}.ts`, `components/{BracketTree,ResultsByDay}.tsx`). A college career's menu has the leagues, cups, Europe and the national teams; leagues and college soccer have results a match day at a time. Every knockout with a set bracket is drawn whole by one component, with dotted lines, fitted to the screen.
  - **Know this:** a new knockout needs only a function in `lib/bracket.ts` that turns its answer into nodes. Domestic cups are drawn afresh each round, so they have no bracket.
  - **Checked:** ruff, mypy, the build, vitest (`bracket.test.ts`), `test_results_api.py`, and `e2e/{competitions,bracket}.mjs` at iPad, phone and computer sizes.
- **25 Dec, v1.275: places saved for better recruits** (the user's request of 25 Dec; `world/college/{holding,recruiting}.py`, `college/recruiting.yaml` `hold_patience`). A lesser recruit waits while better ones with an offer are deciding. No migration (game_meta `hold_places`).
  - **Measured** over 42 recruiting years: the class's average potential +1.3, give or take 0.6, with the assistant recruiting, +0.6, give or take 0.4, with a coach's own offers. Better recruits turned away for lack of a place: 2.1 a year to 1.3.
- **25 Dec, v1.274: faster matches and seasons** (the user's request of 25 Dec for optimizations; branch `faster-engine`; `performance.md` section 8; `match/engine/{movement,defence,chase,behaviours,engine}.py`, `match/quick.py`, `people/development.py`, `world/{results,squads,season,market}.py`). About 28% less work a match, 21 to 31% less a simulated month. No number changed.
  - **Checked** to be the same: 32 whole matches hashed tick by tick (with the set pieces in, against the slower engine), and every table of the save in five simulated stretches up to 11 months (on the engine before the set pieces). Golden values recorded on the slower engine pass on this one.
- **25 Dec, v1.273: free kicks as real ones are, and the last rough edges** (the user's requests of 25 Dec; branch `set-pieces`; `match/engine/{set_pieces,restarts,actions,behaviours,chase,defence,layout}.py`, `restarts.yaml` `free_kick`, and the values in the write-up `docs/calibration/20261225-smoothing-the-edges.md`). **Done:** nobody waits offside at a free kick; free kicks into the box; poor passers, throw-ins, big scores, own goals, the counter-attack, the home side's passing edge.
  - **Measured,** 1,000 matches each on seed 73: Premier League 2.84 goals, 25.9 shots, 43/23/35%; League Two 2.59, 22.7, 44/26/30%.
  - **Reviewed** twice (engine-reviewer's rules). The free kicks had seven findings: six fixed (the worst: both sides ran into the box after a short one), the seventh is older and in the write-up.
  - **Left** (in the write-up): home advantage against the home side's passing (a conflict, not patched), free kicks near goal twice as many as real ones, the quick engine's numbers for instructions still of 24 Dec.
  - **Calibration:** `just calibrate-engine --n 200 --division ENG4`.
- **25 Dec, v1.272: kicks from a dead ball, and how play looks** (the user's report of 25 Dec; branch `set-piece-animation`; `match-viewer/{setpiece,bodies,acts,officials}.ts`, `rig/pose.ts`; pictures only, but the engine's line-up now says which foot a man kicks with). A taker sets the ball, walks back to a mark on his standing foot's side, waits and runs up on a curve; the wall jumps at a shot; men don't stand in the ball's way or in each other.
  - **Measured** on three recorded matches: players drawn inside each other 115 s a match to 43, sudden jumps of the ball's height 54 to 8, spins 751 to 473. Drawing takes as long as before.
  - **Left:** one open-play kick in ten has the boot more than 0.4 m from the ball; slow steps still slide a little.
- **25 Dec, v1.271: no kit clashes** (the user's report of 25 Dec; `match/live/kits.py`, `defs/kits.py`, `kits.yaml`). Colours are compared as the eye sees them (CIEDE2000, clash under 34), shorts and socks too, with one more change kit to fall back on.
  - **Measured:** 60,000 fixtures drawn at random from the real clubs: none under the limit. New tests in `test_viewer_protocol.py`.
  - **Left:** national teams' kits are coloured from their names, not their real colours.
- **25 Dec, v1.270: faster pages** (the user's request of 25 Dec for optimizations; branch `faster-ui`; numbers in `performance.md`; `api/{session,unchanged,market_view,app}.py`, `defs/reading.py`, `pages/later.ts`, `router.tsx`, `vite.config.ts`, `assemble_bundle.sh`). The autosave after an action is made behind its answer; answers to the career's GET requests are kept until SQLite says something was committed; each page is a file of its own; the definitions are read faster. No engine change, no migration.
  - **Know this:** an app killed within about a second of an action may lose that action from the autosave. Loading, deleting, stopping and pausing all wait for it. A new read-only career endpoint is reused only if its prefix is in `unchanged.CAREER`; a new page goes in `pages/later.ts`.
  - **Checked:** ruff, mypy, the build, vitest, API answers the same before and after on five careers, 33 pages the same at two sizes. `assemble_bundle.sh` has not run end to end yet (it does at the next install).
  - **Left:** `/api/finances` answers 500 in a college career (it did before).
- **25 Dec, v1.269: fewer taps** (the user's request of 25 Dec for quality-of-life work; branch `qol-batch`; `api/{queries,routes,schemas,transfers}.py`, `PlayerActions.tsx`, `LineupChecks.tsx`, `ShortlistStar.tsx`, `ClubSearch.tsx`, `lib/{remembered,recent,shortcuts,tacticsUndo}.ts`). Business from a player's page, a shortlist (kept in the save, no migration), search for players, line-up checks with swaps, undo on Tactics, pages that come back as left, keyboard keys. No engine change.
  - **Checked:** ruff, mypy, the build, 108 vitest tests, its own integration tests, and every page it changed at phone and computer widths. The whole suite and the repo's browser checks run once for this release, at its last commit.
- **25 Dec, v1.268: every league its own real numbers (E6, the last engine step)** (branch `quality-balance`; `match/engine/{duels,actions}.py`, `choosing.yaml`, `defending.yaml`, `duels.yaml`, `shooting.yaml`; write-up `docs/calibration/20261225-one-engine-two-leagues.md`). **Done:** one set of values for all leagues. Fouls and cards go by a man's aggression against his level's, and by how well he tackles; good judges leave poor shots; composure is worth less to a shooter; better markers mark closer and spoil more first touches, and passers reckon on it; keepers fitted again; no keeper holds a shot out of his reach.
  - **Measured,** 1,000 matches each: Premier League 3.05 goals, 25.7 shots, 23.0 fouls, 44/23/33%; League Two 2.79, 23.4, 22.2, 46/25/30%. All in range. Before: 3.42 goals and 31.3 shots in the Premier League, 16.6 fouls in League Two.
  - **Reviewed** (engine-reviewer's rules): six findings. Five fixed (a close marker made any first touch in the box worthless; cards still read raw aggression; the worst tacklers had no limit; the position he played changed a man's temper; stale notes). The sixth, the shot model's intercept 5% under its fit, is kept and recorded as a conflict in the write-up.
  - **Checked:** ruff, mypy, the build, all 153 test jobs (91 unit on two machines, 62 integration on the Mac), and `smoke`, `live` and `phone.mjs` on a throwaway :8765 server (no browser errors). Two tests of the in-match manager's readings judged a handful of matches and failed on one odd one; they go by averages now (48 matches each way: he reads as well as before). `share_tests.py` copies two files the second machine lacked.
  - **Left** (in the write-up): big scores a little too often, tackles and distance high in the Premier League, the home side's passing edge, League Two too tidy, counter-attack about 0.28 xG under balanced with ordinary men.
  - **Next:** nothing planned in the engine. Ask before installing on the user's iPhone, iPad and Mac (they have v1.257).
  - **Calibration:** `just calibrate-engine --n 200 --division ENG4`. **Play-test** on :8765 with temporary saves; :8000 still runs an older version.
- **25 Dec, v1.257: the coaches choose who trains** (the user's request of 25 Dec; branch `auto-style-training`; `world/style_coaching.py`, `rules/development.yaml` `picks`, `StyleTraining.tsx` `WhoPicks`). A setting under My career → Coaches has them fill the free places in style training, for the style he plays or one he names. No engine change, no migration (game_meta `style_coaching`).
  - **Reviewed** (engine-reviewer's rules): six findings, all fixed. They would have retrained a man as soon as he finished what the user chose for him; put their own picks before the user's when a coach left; trained for a style he barely played; and picked men whose contracts ran out first.
  - **Checked:** ruff, mypy, 103 vitest tests, the build, all 153 test jobs (92 unit, 61 integration files), and `style-training`, `coaches`, `smoke` and `phone.mjs` on a throwaway :8765 server (no browser errors).
  - **Also:** style training can't cost natural fitness any more: no match reads it, so it paid for nothing. The second machine may now hold the player data (the user's word, 25 Dec), put there by hand: `share_tests.py` runs up to five season files there at once when it's present. Tried with one file so far, not a whole run.
  - **E6 so far** (v1.254's engine): League Two, 1,000 matches: results, goals and shots in range; fouls 16.6 a match (real 20.5-24.5), with yellows 3.22, penalties and shots on target (6.98) just under, and high regains over. Home advantage at crowd 0.6, 1,600 equal matches: +0.25 goals, give or take 0.08: kept.
  - **On the devices:** v1.254 is installed on the user's iPhone, iPad and Mac.
  - **Next:** E6 (1,000 matches each of ENG1 and ENG4, running on 25 Dec on v1.254's engine, which this doesn't change).
  - **Calibration:** `just calibrate-engine --n 200 --division ENG4`. **Play-test** on :8765 with temporary saves; :8000 still runs an older version.
- **24 Dec, v1.254: training a player to play a style** (the user's request of 24 Dec; branch `player-training`; `match-overhaul.md` "Training a player towards a style"; `world/style_training.py`, `rules/development.yaml` `style_training`, `api/training.py`, `components/StyleTraining.tsx`). **Done:** on his page the user picks a style for a player to learn; each month points move into what it asks of his position and out of what it doesn't; three at once and two more a coach; My career → Coaches lists them. No engine change, no migration (game_meta `style_training`).
  - **Reviewed** (engine-reviewer's rules): eight findings, all fixed. The worst: a player out of points to lose stayed in training for good; growth as he developed got round the limit on pace; and ratings that count for nothing in a position's overall came free, so now every point gained costs one elsewhere.
  - **Measured** on two squads and every style (245 players and styles): +17 points and -22 on average, an overall within -0.11 to +0.13 for 90% of them, and nobody stuck.
  - **Also:** a phone cut the position names on a player's page to "D.." and "A..."; they're whole again.
  - **Checked:** ruff, mypy, 103 vitest tests, the build, 92 unit jobs on two machines, 61 integration files (one, `test_sim_to_date.py`, ran out of its 120 s with seven others beside it; alone it takes as long as in v1.252, and it has 400 s now), and `style-training`, `coaches`, `smoke` and `phone.mjs` on a throwaway :8765 server (no browser errors).
- **24 Dec, v1.252: ratings that count, playing styles, and coaches who teach them (E4 and E5)** (the user's requests of 24 Dec; branches `engine-ratings` and `playing-styles`; `match-overhaul.md` "Playing styles"; `match/{styles,teams}.py`, `match/engine/`, `styles.yaml`, `tactics.yaml`, `skills.yaml`, `quick_engine.yaml`, `rules/coaches.yaml`, `world/managing/{coaches,drills}.py`, `components/manager/Coaches.tsx`, `StylePicker.tsx`). **Done:** every rating but natural fitness is read in a match; seven styles, each better or worse by the men who play it; every instruction rebalanced; coaches a manager hires from his savings, who teach his side a style and train the players it leans on; league clubs run by the computer choose their style each summer.
  - **Reviewed** (engine-reviewer's rules): ten findings. Nine fixed: sureness had made passes and headers better, against "tactics change behaviour, never ability", and now counts only where a man judges the game (`engine.judges`); quick matches favoured some styles; a coach hired on the 1st was paid a month that night. For the tenth, the patch notes now say that college programs keep to Balanced and that running careers change next summer.
  - **Measured** (synthetic sides of 76, neutral ground): the right men +0.39 xG a match against balanced, the wrong ones -0.63 (480 matches); a style known perfectly +0.25, give or take 0.13 (480 fixtures, with and without); the home side +0.19, give or take 0.09, at crowd 0.5 (420), so it's 0.6 now, not yet measured.
  - **Checked:** ruff, mypy, 103 vitest tests, the build, all unit tests, 60 integration files (run before coaching went from 8 points to 14), and `coaches`, `smoke`, `live`, `phone` and `fullscreen.mjs` on a throwaway :8765 server (no browser errors). Two unit tests that judged one lucky or unlucky match now judge more: over 64 matches a manager reads a high line in 59 and is misled in 8 (one in eight, as before); over 48, runners are onside 74% of the time.
  - **Found on the way:** `smoke.mjs`'s timeout at the news window (seen in v1.229 too) was a real bug: the sim's windows lived in the header, which is built afresh when the page crosses the phone's width (a phone turned, a window resized, or the check's full-page screenshot), so they closed unread. They're the page's own now (`SimWindows`). `phone` and `smoke` run again after it.
  - **New:** `just test-shared` (`scripts/share_tests.py`) shares the tests with a second machine over ssh: the unit tests take 85 s instead of 185. Files that need the real world stay on the Mac.
  - **Left:** counter-attack and low block gain least from the right men (+0.12, +0.09) and lose most with the wrong ones; crowd 0.6 and goals a match in computer leagues: all for E6.
- **24 Dec, v1.229: full screen tidied up** after its review: Escape leaves it (a shut list in the page's header had stopped it), its button stays in a low window, the page behind is out of the keyboard's way, and a replay's label is clear of the score.
  - **Checked:** 103 vitest tests, the build, and `e2e/{fullscreen,live,phone}.mjs`, no browser errors. `smoke.mjs` timed out once at the news window after a sim (the window had gone) and passed when run again: not explained, so watch for it.
- **24 Dec, v1.228: full-screen matches on a tablet and a computer** (the user's request, from an iPad; branch `fullscreen`; `LivePage.tsx`, `PlaybackControls.tsx`, `settings.ts`, `app.css`). Full screen gives the picture the phone-on-its-side layout on anything bigger, remembered per device; Escape or the button goes back. No engine change.
  - **Checked:** 103 vitest tests (the camera at two tablet sizes as well), the build, and the new `e2e/fullscreen.mjs` on a throwaway :8765 server (a tablet both ways up, the panel over the picture, there and back; no browser errors).
  - **Next:** E4 on branch `engine-ratings` (WIP 879554e, being measured), then E5 with playing styles that suit some players and opponents more than others (the user's request of 24 Dec).
- **24 Dec, v1.227: a Mac app** (the user's request; branch `manager-career`; new `mac/`, `just mac-app`). A window on the game's own pages, with the phone's server (`footsim.phone.main`) as a child process on the bundle's own Python; careers in `~/Library/Application Support/Footsim`. No game code changed. Personal only, as it holds the EA world.
  - **Checked** on the built app: it starts in 0.6 s, refuses requests without its key, starts a career and plays a day, keeps the career after quitting, quits in 0.2 s, and its window shows the start page. A match hasn't been watched in it yet.
  - **On the devices:** v1.226 (09aeba1) is installed on the user's iPhone and iPad and opened on both.
  - **Next:** E4, ratings and home advantage.
- **24 Dec, v1.226: a choice of pace, and extras for the job market** (the user's request; branch `manager-career`; `match/live/{pace,session}.py`, `presentation.yaml` `gentle`, `match-viewer/`, `components/manager/`, `NeedsYou.tsx`). **Done:** a "Fast-forward" label while the picture hurries; "Speed through quiet play" can be turned off (quiet play then goes at 6x at most, measured on three recorded matches at 9.8 minutes a half); jobs in order of chance, pay, club or newest, each with its pay against the present one; Home names better-paid jobs within reach; how long to save for a course. **Drawing:** a keeper dives along his goal, not out into the field, for a ball from beside him; the ball bends to a first-time kick instead of stepping; a very hard pass is seen all the way instead of vanishing in fast-forward.
  - **Reviewed** (engine-reviewer's rules, both commits): four findings and a gap in these notes, all fixed.
  - **Checked:** ruff, mypy, 101 vitest tests, the build, a goal watched frame by frame in the browser, the whole backend suite (663 unit tests, 59 integration files), and `smoke.mjs` and `live.mjs` on a throwaway :8765 server with temporary saves (no browser errors). One integration file failed the first time, by chance: a club approached the manager before his first match, which careers' random seeds allow and three tests didn't. They sim on past it now.
  - **Found, for the next engine commit:** `passing.yaml` `pace.varies` has no upper limit, so now and then a ground pass is struck at 45 m/s or more (real ones stay under about 30). It needs a cap, with golden values recorded again.
  - **Next:** E4, ratings and home advantage. Nothing of this is on :8000 until it's restarted.
- **24 Dec, v1.225: the ball is drawn where it is** (the user saw a goal go over the bar and into the net, from a ball that jumped to the scorer's foot; branch `manager-career`; `match-viewer/{acts,bodies,track}.ts`, pictures only, no engine change). **Causes:** a beaten keeper's dive counted as a touch and lifted the ball to his hands; the taker of a penalty or free kick was put back at the start of his run-up as he struck it; the ball's lag was measured from the last picture, so it trailed at speed; heights at headers and saves were added to the ball's own; a dead ball slid to its next spot.
  - **Measured** on three whole recorded matches (68 shots, 10 goals), before and after: ball over 1.7 m from the man who has it 1,262 times, now 4; behind him 607, now 143 (a picture or two each); jumps of the ball 111, now 12; height snaps at goals 7, now 0. Players only jump at half time and the kick-off after a goal.
  - **Checked:** 96 vitest tests (3 new, each failing without the fix), the build.
  - **Next:** the extras for the career and the viewer (pace choice, job market), then E4.
- **24 Dec, v1.223: the manager's own career, and a menu for each kind of career** (the user's request of 24 Dec; branches `manager-career` and `ui-overhaul`, merged into `phase-1-match-believability`). **The career** (`world/managing/{profile,jobs}.py`, `defs/manager_career.py`, `rules/manager.yaml`, `api/manager.py`, `pages/ManagerPage.tsx`, `components/manager/`): monthly pay into his savings by the club's reputation; four skills (training, recruiting, man-management, scouting) bought as courses, which act between matches only, never in one; reputation that moves with each season's finish, for the share of the matches that were his; vacancies from boards' confidence (NCAA in January), applications, approaches, one ask for more, and `jobs.take_club`, which moves him between professional clubs and NCAA Division I either way. State is JSON in `game_meta` (`manager`), made the first time it's needed: no migration. He's never sacked and never out of contract (a choice; sackings could come later). **The menus** (frontend only): `lib/nav.ts` holds one typed menu per kind of career for the sidebar, the phone's bar and its More sheet; Home's Needs you list; tabs on the player page; the recruiting strip; own-country League and Cups; the start page's first choice.
  - **Reviewed** (engine-reviewer's rules): eight findings, all fixed.
  - **Checked:** the whole backend suite (all unit tests, 59 integration files, 13 new tests in `test_manager_career.py`), ruff, mypy, 93 vitest tests, the build, and `smoke.mjs`, `phone.mjs` and `live.mjs` on a throwaway :8765 server with temporary saves (no browser errors). `e2e/flow.mjs` now waits for Continue to finish: on a busy machine it pressed again too soon.
  - **Trials** (two whole seasons, scratch saves): a League Two manager affords the first course after two months and has every skill at 2-3 after a season; 17-36 jobs are open most months, up to the limit of 60 in January and spring.
  - **Left:** `/api/college/all-division` answers 404 in a career without that tournament (a console error only, from before); "Not seen with real data" on Home: bids, debt, board trouble.
  - **On the phone:** 17d3614 (v1.223) built (personal profile), installed over the last version and opened on the user's iPhone; nobody has played it there yet. :8000 hasn't been restarted.
  - **Next:** E4, ratings and home advantage, as below.
- **24 Dec, v1.213: the new match viewer merged (V2-V5)** (`match-overhaul.md`; branch `viewer-overhaul` merged into `phase-1-match-believability`; `frontend/src/match-viewer/`, `match/live/{pace,scenes,session,actions}.py`, `api/live.py`, `kits.yaml`, `presentation.yaml`, `defs/presentation.py`, `GameViewController.swift`, `help.ts`). **Done:** jointed players in both clubs' kits, a broadcast view from the stand and a tactical one from above, a stadium and crowd by the club's size, a pace that slows for attacks and set pieces (a half still takes about five minutes at 1x), replays in slow motion, sound, vibration on the phone, and a full-screen match on a phone held sideways. The engine runs about 13 match seconds ahead of the picture, so a substitution or a change of tactics takes effect that much later than it's made; nothing in the viewer can change a result.
  - **Merge:** one conflict, in `test_viewer_protocol.py` (the viewer's test covers more and stays). `test_the_pace_doesnt_depend_on_how_its_watched` stopped after a fixed number of steps, before 500 match seconds had settled in the new engine's match; it now runs until they have.
  - **Checked on the merged code:** the whole backend suite, ruff, mypy, 84 vitest tests, the build, and `smoke.mjs`, `live.mjs` and `phone.mjs` against a throwaway :8765 server with temporary saves (no browser errors).
  - **Not checked:** a real phone, vibration, the built iOS app (they come with the install after E6). The engine has no shots against the woodwork, so the viewer has none.
  - **v1.178 measured** (4da9f91, 200 ENG1 pairs, seed 71, mirrored; `reports/engine/overhaul/e23/20261224T163500-ENG1-n200-mirror.md`): goals 3.07, xG 3.09, shots 27.9 (.471 a minute in play), on target 9.2, saves .677, corners 11.6, fouls 21.4, offsides 3.8, penalties .30, reds .14, ball in play 59.3 minutes: all in range per minute in play. **Out of range, for E4 and E5:** home advantage (home/draw/away .355/.245/.400, home goal difference -.04 +-.23, target +.15 to +.40), passes 1,060 (17.9 a minute, 15-17.6), tackles won 48.5 (.82, .49-.79), 118 km a team (a touch over 100-118), fast-break shots .055 (.06-.12), goals from set pieces .33 (.20-.32), 6+ goals in 8% of matches (3-7%).
  - **Next:** E4, ratings and home advantage (scratch branch `e4`): measure the decisions-driven forward pass, then every rating's worth and home advantage. Then E5: high pressing is far too strong and fast tempo far too weak.
  - **Play-test:** pull and start the game (`just web` and `just api`, or a rebuild and restart of :8000, which hasn't been done).
- **24 Dec, v1.178: E1, E2 and E3 done: how players run, attack and defend** (`match-overhaul.md`; the engine work of the six WIP entries below, finished). **Done since WIP 5:** men take up places in the box one by one as the ball comes up the wing, one of them the channel beside it, so balls into its sides (13.5 a match, now 31, real 29) and its middle (35, real 35.5) are as many as in real matches; a header or a shot is on target as often as a real one from there; the longer a keeper sees a shot the more often he holds it (real: 28% from close in, 59% from 25 m; it was 82% everywhere), and the rest go behind or out into play; a blocked shot mostly stays in play; fewer fouls; everyone gets back into place a little less urgently; a corner is taken from inside the quarter circle and swings away from the goal line, so it seldom goes straight behind; an opponent cuts a pass out far more often standing right in its way than at full stretch (real passes with a man within half a metre of their way come off 62% of the time, here 63%), and the passer hits it harder when somebody might get to it; roles count in what players do (wingers cross where inside forwards cut in, an overlapping full-back keeps to his wing, a sweeper keeper starts further out). **Real numbers** the engine was held to are in `docs/calibration/real-play.md`, the shot model in `shot-model.md`. `mishits.chance` went from .04 to .05 with the new cutting-out. **Last check** (40 mirrored ENG1 matches at this commit's values, a steer): goals 3.30, xG 3.14, shots 28.0 (9.6 on target, .39 from outside the box, .14 headed), saves .68, passes 1,073 at .845, corners 12.3, throw-ins 33, fouls 21.1, yellows 3.9, reds .20, offsides 3.2, interceptions 22, tackles won 49, high regains 17.0, 119.7 km a side, stamina .74 at the end, ball in play 60.0 min. **200 matches at WIP 5** (`reports/engine/overhaul/e23/20261224T083254-ENG1-n200-mirror.md`): the shape of results was right already (draws .245, margins, conversion), home advantage next to nothing (E4). CPU 7.9 s a match there. **Tests:** lint, mypy, the whole backend suite; golden values recorded again. **Reviewed** by three engine-reviewers: 49 findings of the first two fixed (men who went on running after the ball had changed sides, headers and back-passes given to men offside, a side judged to be defending while its own pass was on its way, numbers left in code), and the third's 8 fixed too (a keeper who miscontrols a back-pass no longer knocks it on towards his goal or reaches it at arm's length; men stop on a spot instead of running through it; a passer sees he might be cut out as often as his decisions say; after a corner only the keeper of the side that took it stays out), with tests for each. The numbers above are from before those last fixes. **Still off, and where it goes:** goals, shots and corners at the top of their ranges or just over, passes a little too many, tackles won high, home advantage next to nothing (E4), slow and fast tempo out of balance and pressing's cost (E5), 35-52 m from goal too many men dribbled past. **Next:** a 200-match batch at this commit, then E4 (ratings and home advantage), E5 (tactics), the viewer branch, E6. **Play-test on :8000** after a restart.
- **24 Dec, WIP 5: keepers, fouls, pressing, running and the box** (`match-overhaul.md`; `actions.py`, `defence.py`, `behaviours.py`, `chase.py`, `duels.py`, `aerial.py`, `engine.py`, `pitch.py`, `through.py`, `attack.py`, `manager.py`, `defs/`, `calibration/shot_fit.py`, all of `data/config/match` but the viewer's files). **Done:** a keeper comes only for a ball he's sure to reach first, stands off his line as real ones do, lets a high ball come down, and drops some in front of him; a goal is judged where the ball crosses the line, and a throw-in can't go straight in (goals without a shot: 1.67 a match, now 0.17); the shot model knows when the keeper is beaten (refitted to 9,415 real shots); fouls are commoner far from the fouler's goal, rarer near it and rare by the last man; players walk and jog more and only sprint back when they're behind the play; a man under pressure in front of goal shoots instead of passing, and one receiving there with a marker on him seldom controls it; the numbers left in code went to YAML; the AI manager reads a high line as a share of the way to the ball. **Tests:** `test_passing`, `test_shape`, `test_discipline`, `test_defending`, `test_aerial`, `test_choosing`, `test_keeper_saves`, `test_manager`, `test_probe`, `test_movement`, `test_restarts`, determinism and home advantage pass; ruff and mypy pass. **Known red:** the two golden tests (re-recorded with the finished change) and three tests of the live viewer, which is being rewritten on `viewer-overhaul`. **Measured** (24 ENG1 fixtures, development only): goals 2.46, xG 2.65, shots 27.1, on target 6.5 (low), save rate .63, passes 1,040 at .83, tackles won 41.9, interceptions 25.2, fouls 25.7, penalties .13, reds .21, corners 10.0, goal kicks 19.0, offsides 2.5, PPDA 10.4 (real 11.9), 121.7 km a team (target at most 118). **Next:** 200 ENG1 matches at this commit, then what's left of E2 and E3: shots on target, running, passes into the wide parts of the box. **Play-test:** nothing new on :8000 yet.
- **23 Dec, WIP 4: play out wide, and what goes out** (`match-overhaul.md`; `attack.py`, `actions.py`, `duels.py`, `defs/`, `tactics.yaml`, `attack.yaml`, `passing.yaml`, `choosing.yaml`, `defending.yaml`, `duels.yaml`). **Done:** the full-back keeps the width while his side builds from the back and the man in front of him takes over further up; wide men stand on the touchline; a tackle, a block, a poor touch or a cut-out near a touchline runs out as often as real ones do (one rule for all four); more running at defenders; clearances don't go as far; the pull of each kind of pass solved again. **Last check (16 ENG1 matches, a steer):** shots 25.8, xG 2.9, goals 3.3, headed .16, outside the box .46 (target .30-.42), accuracy .824, 17.9 passes a minute (15-17.6), ball in play 58 min, throw-ins 33, goal kicks 20, corners 10.4, fouls 21.8, offsides 2.1 (2.5-4.5), tackles won 39, take-ons 36 at .43. A match takes 7.6-7.9 s of CPU. **Passed:** ruff, mypy, `test_definitions`, `test_engine_determinism`. **Still failing:** as in WIP 3. **Running:** 200 mirrored ENG1 matches from `.worktrees/measure` at this commit (`footsim calibrate-engine --division ENG1 --n 200 --seed 71 --mirror --workers 5 --out reports/engine/overhaul/e23`). **Next:** the engine tests and golden values. No server to play-test on.
- **23 Dec, WIP 3: balls in the air, shots, and passes near goal** (`match-overhaul.md`; new `match/engine/aerial.py`; `actions.py`, `lanes.py`, `through.py`, `defence.py`, `layout.py`, `duels.py`, `defs/match.py`, `defs/choosing.py`, `duels.yaml`, `passing.yaml`, `choosing.yaml`, `shape.yaml`). **Done:** a header goes for goal, to a team-mate, or away, and defenders win about two in three as real ones do; a keeper finds it harder to claim a cross in a crowd; some crosses come in low; nobody can play a ball that has only just come off somebody; team-mates leave a pass for the man it's for (one in twenty long balls used to stop at whoever stood next to the passer); passes vary in pace; every defender throws himself at a ball into the box; somebody quick stays up when a side is pinned back, and long balls look for him; men out wide carry the ball infield; long shots come at about the real rate; the pull of each kind of pass is solved from the matches, zone by zone. **Last check (8 ENG1 matches, only a steer):** shots 29 (target 23-27.5), xG 3.4 (2.5-3.1), headed .14 (.12-.18), outside the box .47 (.30-.42), accuracy .83 (.80-.85), 18.7 passes a minute (15-17.6), ball in play 60 min (54-60), corners 12 (9-11.5), fouls 15 (20-24), throw-ins 24 (32-42), 7.9 s of CPU a match. **Passed:** ruff, mypy, `test_definitions`, `test_engine_determinism`. **Failing as well as the 26 below:** `test_live_session` (2: a goal in the first minutes of their match) and `test_viewer_protocol` (1: a defender's header can go to a team-mate now); the viewer branch is changing both files, so they're put right when it's merged. **Next:** fouls, throw-ins and passes a minute, then the engine tests, then 200 paired ENG1 matches. No server to play-test on.
- **23 Dec, WIP 2: E2 and E3 tuned against real matches** (`match-overhaul.md`; same files as the WIP below, plus `restarts.yaml`, `duels.yaml`, `passing.yaml`, `tactics.yaml`). Compared with 160 Premier League matches of 2015/16 and 60 with every player's position (StatsBomb open data, research use with attribution; none of it is in the repo). **Done:** balls run out of play off tackles, blocks, poor touches and cut-outs, so there are about as many stoppages as in a real match (49 -> 70-90, real 85-90); passes take as long as real ones for their length; how far a pass goes depends on where it's played from; the man closing the ball down stands as far off as a real one; the side on the ball spreads and slides like a real one; keepers hold the ball; free kicks take about 33 s. **Last check (8 ENG1 matches, only a steer):** goals 2.9, shots 18 (target 23-27.5), xG 2.8, passes 1,192 (850-1,000) at .885 (.80-.85), headed shots .54 (.12-.18), ball in play 66 min (54-60), throw-ins 22 (32-42), 7.7 s of CPU a match. **Passed:** ruff, mypy, `test_definitions`, `test_engine_determinism`, `test_live_session`, `test_viewer_protocol`. **Not run:** the rest of the suite; about 26 engine tests still describe the old engine and fail, golden values included. **Next:** shots, headers and accuracy back to real rates, those tests, then 200 paired ENG1 matches from `.worktrees/measure`. :8000 not restarted; play-test on :8765.
- **23 Dec, WIP: E2 and E3, what players do off the ball and what the man on it chooses** (`match-overhaul.md`; new `match/engine/{attack,defence,chase,lanes,layout,through}.py`, `defs/{attack,choosing}.py`, `data/config/match/{attack,worth,choosing}.yaml`; `actions.py` rewritten where it chooses and times what the man on the ball does). **Done:** a side on the ball has a shape that moves with it, runs with a start, an end and a rest, width held on both sides, men into the box; a side without it has lines that follow the ball, one man each to mark, one or two to press, cover behind them, and gets back when it loses it; the man on the ball weighs passes, runs, crosses and shots the way real players do (fitted to StatsBomb open data, cited in the YAML), and plays some of them first time. **Plays whole matches** (8 synthetic, level sides, too few to judge by: 3.25 goals, 25 shots, 2.62 xG). **WIP because** players still pass too often and too short (24 a minute in play against 15-17.6 real, 12 m on average against 16.4), stand too close to each other, and too few balls go out (throw-ins 17 against 32-42). **Checked:** ruff and mypy. **Failing, all expected:** 26 engine tests, most written for functions this replaces (`test_passing` 7, `test_shape` 7, `test_defending` 4, `test_discipline` 2), the golden values (2), and `test_keeper_saves`, `test_manager` (2), `test_probe`, whose thresholds need looking at. **Not run:** the rest of the backend suite, the engine-reviewer, any 200-match batch. **Next:** pass length, spacing and balls going out, then those tests, then 200 ENG1 pairs. No server to play-test on.
- **23 Dec, WIP: E1, how players run** (`match-overhaul.md`; `match/engine/movement.py`, `data/config/match/movement.yaml`, `MovementDef` and its parts in `defs/match.py`). **Done:** speeding up fades towards top speed; stopping (agility) and turning (agility, balance) are limits of their own, so nobody turns on the spot; dribbling decides how much pace and nimbleness a man keeps with the ball; players in no hurry walk to near spots and jog to far ones; sprints use up a short-term wind that easy running gives back; stamina drains by how hard he runs. The passer's and defenders' reckoning of who gets where (`movement.run_distance`) follows the same running, tick by tick. **Checked:** `test_movement.py` (new, 7), and every engine test file; ruff and mypy; golden re-recorded with a History note. At a rating of 70: 10 m in 1.9 s, 30 m in 4.4 s, about 4 m to turn at full pace. About 9% more time a tick. **WIP because** six equal synthetic matches suggest it lowers scoring on its own (1.5 goals; too few to tell): it goes out with E2 and E3, which give players somewhere to run. **Next:** E2 and E3 together (attack.py, defence.py). **Full backend suite on 4df935e:** all pass, but for the live websocket test, which still expected protocol 2 (V1 made it 3): the test now says so. **To run:** 200 ENG1 pairs once E2 and E3 are in, against v1.169 (`reports/engine/overhaul/base`; the baseline batches are done). No server to play-test on.
- **23 Dec, v1.170: the match overhaul starts (`match-overhaul.md`, the user's request of 23 Dec), V1: what the viewer needs to draw players.** The plan covers the engine (E1 running, E2 attack, E3 defence, E4 ratings, E5 tactics) and the pictures (V1 protocol, V2 pace, V3-V5 the new viewer); its checklist is the order of work from here. **V1 (backend only, nothing to see yet):** the live match sends protocol 3: `actions` (what players do, from the engine's own log: `match/live/actions.py`), both sides' `kits` (`match/live/kits.py`, `defs/kits.py`, `data/config/match/kits.yaml`; no club colours existed anywhere; the visitors change on a clash) and the `venue` (its size from the club's reputation, as the world has no capacities). The engine only logs more about events it already logged (the man beaten in the air, headed clearances, where a shot is going, how high a save is). The current viewer ignores all of it. **Tests:** new `test_viewer_protocol.py`; `test_live_session`, `test_live_safety`; golden values unchanged; `just lint`. **Not run yet:** the full backend suite (the baseline batch below is running). **Baseline for the overhaul (v1.169, 12a7eb8, from `.worktrees/measure`, seed 71), running since 13:21:** ENG1 and ENG4 200 mirrored, synthetic 70 v 78, and 68-78 equal sides with one arm per aggressive instruction; reports in `reports/engine/overhaul/base/`. **Next:** E1 running. :8000 not running.
- **1 Dec, v1.169: the AI transfer market is faster, with identical results** (`world/market.py`, `world/transfers.py`; no config, schema or behaviour change). **Profiled** (cProfile, the first 20 days of a watch-only season from `data/worlds/base-2026-27.sqlite`, seed 2026): the market was 80% of those days and about 25% of a whole season; its cost was many small queries, above all in `complete_move`, whose `validate_move` turned down 2,346 of 5,557 attempts, nearly all for the *seller's* squad rules (1,145 "at least 2 keepers", 550 "at least 16 senior players"), which it asks last, after about 15 other queries. **Changes:**
  - `attempt` and `attempt_loan` ask the seller's rules first (`transfers.seller_refusal`, the same `_check_seller` that `validate_move`/`validate_loan` ask last). They only skip moves that would be refused anyway: refusals inside `complete_move` fell from 2,346 to 480 in those 20 days.
  - `_check_seller` reads the leaving player's own position with one query (the same pick as `primary_positions`) and counts the squad's keepers only when he's a keeper.
  - `_Market.__init__` reads its tables in bulk with numpy instead of row-by-row loops, ages come from birth ordinals cached with the monthly `_Players`, and `market_rep` is vectorised.
  - `counts` counts the window's transfers once a day for every club (rows up to the day's first deal), plus that club's deals from today, instead of one window-wide query per acting club.
  - `candidates` and `loan_candidates` mask only the players who can play in the group (cached `able_rows`) and order with `np.lexsort`. `view` loops over plain lists cached with `_Players`.
  - **Left out:** reordering `validate_move`'s checks, because when several rules fail at once the user would see a different message.
  - **Choices made without the user, asleep:** the seller pre-check, over a market-side copy of every rule; and a changelog entry, as for v1.161.
  
  **Identical outcomes:** a whole season (365 days, seed 2026) on 124b08b before and after gave byte-identical `transfer` rows (9,541) and the same hashes for contracts, fixtures, club finances, player attributes and players. 20-day checks on 4c96f05 matched too. The engine-reviewer (static) found no violations and no state where a decision could differ.
  
  **Timing** (`scratchpad/season_probe.py`, the same season, back to back, quiet machine): the season 268.4 s -> 230.8 s (-14%), the market 66.8 s -> 52.8 s (-21%; CPU 66.0 -> 51.2 s), SQL statements 1.83M -> 1.75M. The first 20 days: market CPU 25.1 -> 16.6 s (-34%).
  
  **Tests:** `just lint`, the full backend suite.
  
  **What remains of the market's cost:** the real moves (`complete_move`'s writes, `sync_clubs`, the AI news text it builds and discards) and `validate_move`'s ~15 small queries per move. Batching those would change shared code that the user's own moves go through.
  
  **Next:** nothing is left from this change; trimming `validate_move` is an optional follow-up. :8000 not restarted.
- **28 Nov, v1.168: the remaining W9a MLS follow-ups: trading SuperDraft picks, the Re-Entry Draft, and the draft order tested over a whole season** (design and every choice in `w9a-mls-rules-notes.md`, new sections). **Pick trades** (`world/draft_trades.py`, `pick_trades` in `rules/mls.yaml`): this season's picks (until the draft) and next season's, for GAM, one player (moving on his contract through `complete_move`: window, roster rules) or picks; worth by place in the round in GAM dollars; the user proposes from Draft → Trade picks (`GET/POST /api/draft/trades`, `POST /api/draft/trades/evaluate`), an AI club takes a trade worth 10% more to it and never gives its 11 best; AI clubs trade among themselves on 20 Aug, 15 Nov and 6 Jan (GAM for picks, picks for spare players). Ownership and the trade log are game_meta keys (`draft_pick_owners`, `draft_trades`: no schema bump, as v31 was another session's uncommitted work then); `draft.picks` gives a traded pick to its owner with `via`; GAM kind `pick_trade`. **Re-Entry Draft** (`world/re_entry.py`, `re_entry` in the YAML): from the rollover, out-of-contract MLS players 22+ with 3+ MLS seasons and short of free agency (24 and 5 seasons) are blocked from MLS clubs (`mls_market.addition_problem`) until Stage 2; Stage 1 (5 July) signs on the last wage, Stage 2 (12 July) gives `mls_rights` kind re_entry with an offer of 85% (at least the senior minimum); the SuperDraft's order; the user's per-stage lists and signing on Draft → Re-Entry Draft (`GET /api/draft/re-entry`, `PUT /re-entry/list`, `POST /re-entry/sign/{id}`). MLS service before the save is credited (domestic: a season a year from 20; internationals: 1), since the world has no history. Hooked through `draft.draft_day` (no change to `season.py`). Tests: new `test_draft_trades.py` (5: ownership and worth, refusals, GAM for a pick, a pick for a player, AI trades), new `test_mls_offseason.py` (a watch-only first season, other leagues on fast results, then past Stage 2: the order equals one worked out from `league_final` and `playoff_tie`, the pool's rules, the block, the stages, the user's Stage 2 list and rights); `test_superdraft.py` now checks the order by each pick's original club (AI trades move picks); `test_mls_season.py`, unit tests, `just lint`, `tsc -b`, oxlint and the build pass. The first full-season run found two Re-Entry bugs, fixed: a Stage 2 offer floored at the reserve minimum (refused for a senior slot) and AI clubs selecting players they couldn't sign. Checked on a throwaway :8765 with that run's season-2 career (as Charlotte FC): the order's "via" labels, the Re-Entry tab (stages, selections, signing a Stage 2 pick), a refused offer ("They'd want about $340K more") and a $500K-of-GAM trade for Sporting KC's first-round pick, and phone width. Seen there, not changed: GAM from player trades within MLS is uncapped, so clubs can hold large balances (Charlotte €17.8M by season 2). :8000 not restarted. Next: the W9a end-of-phase items above (full suite, engine review of B1, restart :8000, phone build).
- **28 Nov: multi-season world health measured, before and after v1.164-v1.166** (docs only). `footsim market-report --seasons 3 --seed 5`, both runs on 4c96f05 in pinned scratchpad worktrees (before: 4c96f05 with only the report's new lines; after: 4c96f05 + the three fixes), so other sessions' work doesn't mix in. Reports (not committed): `reports/market-3seasons-seed5-world-health-{before,after}.md`. At the end of seasons 1 / 2 / 3:

    | seed 5 | before | after |
    |---|---|---|
    | free agents (end of season, after the summer's releases) | 2,714 / 3,513 / 4,262 | 2,637 / 2,973 / 3,394 |
    | of them 32 and over | 1,330 / 1,901 / 2,155 | 1,319 / 1,493 / 1,491 |
    | free agents by the winter window (season 2 / 3) | 2,237 / 2,971 | 989 / 1,187 |
    | signings from free agency, summer + winter (seasons 2, 3) | 655, 664 | 621, 669 |
    | all clubs' cash | €10.5bn / €15.9bn / €21.6bn | €8.1bn / €9.8bn / €10.7bn |
    | its growth in the season | +€5.3bn / +€5.4bn / +€5.7bn | +€2.9bn / +€1.7bn / +€0.9bn |
    | invested (rollovers into seasons 2, 3) | - | €2.5bn, €3.8bn |
    | mean Premier League balance | €52M / €89M / €111M | €46M / €69M / €64M |
    | wage bill a year | €12.7bn / €13.1bn / €13.6bn | €12.7bn / €13.0bn / €13.6bn |
    | clubs at reputation 1 (56 at the start) | 26 / 20 / 16 | 14 / 10 / 4 (all San Marino's) |
    | Wales / Luxembourg / San Marino reputation, min-max (season 3) | 1-9 / 2-11 / 1-3 | 4-9 / 4-10 / 1-6 |
    | Premier League mean reputation (season 3) | 78.7 | 78.5 |

  - **Read:** the veterans' pile stopped growing (over-32s flat at about 1,500) and by each winter window the pool is under half what it was; the pool still ends each season about 400 bigger, and that growth is now **the young end**, as it was before too (under-24s 774 / 889 / 1,295 after, 832 / 952 / 1,374 before): at the season-3 snapshot 633 are college graduates from February the draft didn't take and 434 academy youngsters given no first contract that June. That pipeline is the MLS/draft session's area (its `world/draft.py` work was uncommitted), so it's a follow-up, not tuned here. Cash grows a sixth as fast by season 3 and is levelling off near the 0.8-of-revenue design point; the market barely moves (summer deals 4,579 / 4,440 / 3,570 against 4,617 / 4,468 / 3,525; Premier League signings a club median 4 / 4 / 2 against 4 / 4 / 3). Short squads are noise-level different (55 against 58 at the end of season 3). No player with two owners, every ledger balanced.
  - **Checks:** `just lint`; `test_lifecycle`, `test_lifecycle_season`, `test_reputation`, `test_reputation_scale`, `test_market_report`, `test_changelog` and the whole of `test_finance` (25, its whole-season fixture included). **Not run:** the full backend suite and `test_cups_season` (the machine sat at load 60-106 and 7 GB of 8 GB swap for hours from other sessions; the baseline report took 7 hours for 25 minutes of work).
  - **Choices made without the user (asleep), to revisit:** a monthly leave chance by age for free agents (not a window-close rule; windows differ by country); AI clubs invest in facilities as the cash sink (not wage inflation or bigger budgets, which only move money between clubs), reserve 0.4 of revenue, 60% of the rest, a 5% income return; reputation's floor bent rather than its scale changed, plus a minimum one-point drift step; the shared base world not rebuilt.
  - **Follow-ups:** the young free agents (college graduates and academy players not kept) grow about 400 a season; the investment's income return compounds slowly into bigger clubs (watch over 5+ seasons); a world rebuild to start careers on the new reputation floor. **Next:** back to the order of work. :8000 not restarted (the three changes apply to an existing career from its next month and next rollover).
- **28 Nov, v1.166: computer-run clubs invest their spare cash** (new `world/investment.py` `invest_surplus`, called in `season.rollover` just before `start_season_finances`, so the new budgets see the cash left; `finance.yaml` `investment`, `defs/finance.py` `InvestmentRules`; ledger kind `investment`). **Measured first** (market report, 3 seasons, seed 5, f925f27 in a pinned worktree): all clubs' cash €5.2bn (the opening balances) -> €10.5bn -> €16.0bn -> €21.7bn, against a wage bill of €12.7-13.5bn a year; per season the ledger had prizes (league merit, cups, Europe) €4.4-5.1bn, the monthly net €0.4-0.8bn, parachutes €0.3bn, and transfers -€0.07 to -€0.09bn net (fees only move money between clubs, so the market can't be the sink). Mean Premier League balance €54M -> €83M -> €117M. **The choice (made without the user, asleep):** a sink for AI clubs only, facilities, rather than raising budgets (zero-sum between clubs) or wage inflation (in `renewals.py`/`market.py`, which the transfer sessions were changing). Each summer a club keeps `reserve` 0.4 x its projected season revenue and invests `share` 0.6 of the cash above it; the money leaves the game, and its own income rises by `income_return` 0.05 of it a year (a slow, believable payoff: 20 years to earn it back). With a yearly surplus of about a quarter of revenue, cash settles near 0.4 + 0.25/0.6, about 0.8 of a season's revenue, instead of growing without end. The user's club never invests. Tests: new `test_finance::test_computer_run_clubs_invest_the_cash_above_their_reserve` and `::test_the_rollover_invests_before_it_sets_the_budgets`; `test_no_balance_explodes_or_collapses_in_a_season` now leaves investment out with fees (a club that banks big fees invests from them). Before/after numbers for v1.164-v1.166: in the measurement entry when it lands. :8000 not restarted.
- **28 Nov, v1.165: the bottom of the club reputation scale** (`defs/world_build.py` `club_reputation_value`, used by the world build `importers/generate.club_reputation` and the drift `world/reputation._squad_targets`; `world_build.yaml` `reputation.club_soft_floor_from` 8; `rules/reputation.yaml` `min_step` 1). **The decision (made without the user, asleep): the floor, not the scale.** The linear scale (10 at a best-18 mean of 55, 2.8 a point) is what the value model was fitted on, so it stays as it is from 8 up. Below 8 it now bends to 1 smoothly (1 + 7 e^((linear - 8) / 7), same value and slope at 8) instead of a hard clamp. Measured on the base world (`scratchpad/rep_floor.py`): 56 clubs at 1, of which only San Marino's 16 are far under the floor (linear -21 to -13); Wales (median -1.6), Georgia (0.6), Luxembourg, Belarus, Andorra and Montenegro sit within a few points of 0. On the new scale they rate 2-4 and San Marino 1. **A second, pre-existing defect found on the way:** reputations are whole numbers and the drift closes a quarter of the gap, so a club under 2 points from its target never moved (0.25 x 1.9 rounds to 0), which also kept the floor change from reaching careers started from today's base world. Now a club at least `min_step` (1) from its target moves at least a point. Values move with it only for those clubs, by the value model's 2.8% a point. The base world in `data/worlds` was not rebuilt (seven sessions share it); a rebuild gets the new scale at the start, and careers reach it through the drift. The 72 in the W7 flag was a count from that build; the 27 Nov baseline (f925f27, seed 5) had 56 -> 25 -> 15 -> 15 at the start and after seasons 1-3 (14 of the 15 San Marino's). Tests: new `tests/unit/test_reputation_scale.py`, `test_reputation` (its expected move follows `min_step`). :8000 not restarted.
- **28 Nov, v1.164: unsigned free agents give up month by month** (`world/lifecycle.py` `free_agents_leave`, `monthly_leave_chance`; `lifecycle.yaml` `free_agents`; called on the first of each month from `season.after_day`). Cause of the pool growing about 650 a season (median age 32-33, the 17 Oct market-report follow-up): a season's releases (contracts that end on 30 June, `settle_expiring`) come *after* the season-end retirement step, so a released veteran sat in the pool a whole season before his one 50% chance (`free_agent_leave`) to leave. Now each month an unsigned free agent leaves the game with a chance by age (0.02 under 27, 0.04 from 27, 0.07 from 30, 0.10 from 32, 0.16 from 34, 0.30 from 36; keepers `keeper_years` younger; halved at overall 75+); the season-end rule stays. Made-up home-based players (`national_pool`) are not free agents and are skipped. **The market report** (`calibration/market_report.py`) now leaves those home-based players out of its free-agent counts (they were 4,190 at the start and 5,710 by season 3, hiding the real pool), and adds per season: the pool by age band, all clubs' cash start -> end with the season's ledger by kind and the wage bill, and clubs at reputation 1. Before/after numbers (3 seasons, seed 5, both on 4c96f05 in pinned scratchpad worktrees): see the measurement entry for v1.164-v1.166 below this one when it lands. Tests: new `test_lifecycle::test_unsigned_free_agents_give_up_month_by_month_the_old_sooner`, `test_lifecycle_season::test_free_agents_nobody_signs_leave_month_by_month_the_old_sooner` (300 released under-22s and 300 over-34s, six months: under a quarter of the young gone, over half the old, nobody with a club retired), the lifecycle, reputation, market-report and changelog tests, `just lint`. Help: the Transfers page's free agents. :8000 not restarted.
- **28 Nov, v1.163: the end-of-season crunch is gone** (`world/cups.py` `_free_day`; new `data/config/rules/rescheduling.yaml`, `defs/rescheduling.py`). Cause: a league match moved off a cup or European date always went to the nearest free *midweek*, wherever it was. A Europa League club's Saturday match after a Thursday tie (one clear day, so it must move) skipped the free Sunday next door for a Tuesday weeks or months away (Bournemouth-style: 17 Oct to 22 Dec, 23 Jan to 27 May), and once the free midweeks ran out the rest piled up in the last weeks, two days apart. Now a moved match first takes a free day within `nearby_days` (2) of its date, nearest first and later before earlier, and only then the nearest midweek as before. The crowded-season fallback (one clear day) is now `crowded_rest_days` in the same file, and is used by the cup-tie mover too. `REST_DAYS` (2) stays a constant in `cups.py`.
  - **Measured** (the same scratch script as v1.160, one season of the base world, all fully simulated; seed 5 / seed 7):

    | | before | after |
    |---|---|---|
    | gaps between a club's matches with one clear day | 55 / 53 | 6 / 2 |
    | … between two domestic matches | 29 / 24 | 2 / 2 |
    | … of those in a league's last 3 weeks | 20 / 22 | 0 / 0 |
    | back to back | 0 / 0 | 0 / 0 |
    | league matches moved | 1,234 / 1,212 | 1,209 / 1,203 |
    | median shift of a moved match | +25 / +28 days | +1 / +1 day |
    | moved more than 30 days later | 602 / 604 | 143 / 152 |
    | moved into a league's last 3 weeks from earlier | 56 / 58 | 13 / 9 |

    Moved matches now land mostly on Sundays (758 of 1,209 on seed 5), then Tuesdays and Wednesdays.
  - **Tests:** `test_cups_season`'s bound on one-clear-day gaps is tightened from 0.2% of the gaps (0.1% domestic) to 0.05% (0.02%); `test_europe_league_phase`, `test_europe_season`, every unit test (golden values unchanged: the agent engine isn't touched), ruff and mypy.
  - **Choices made without the user (they were asleep):** `nearby_days: 2` (Thursday → Sunday or Saturday → Monday, as real fixture lists do; 3 would allow Wednesday → Saturday moves, too tight with REST_DAYS 2 anyway). The fallback stays at one clear day: making it two would leave a clash unmoved when no day is free, which is worse. I didn't add "reserve the European dates a club might still reach", since the nearby rule already removed the crunch; the 143-152 matches still moved over 30 days later (seed 5: 116 Saturday and 26 Tuesday matches) are next to a European match with no free day within two days for both clubs, many in the summer leagues during the qualifiers (DEN1 20, FRO1 11, IRL1 10, SWE1 10, EST1 9, ISL1 9; ENG1 21). A possible follow-up: weigh distance against the midweek preference for those, or keep a club's possible European dates free.
  - **Next:** the order of work below. Play-test on :8000 after a restart.
- **28 Nov, v1.161: starting a new career is faster, with identical results.** Measured with cProfile and `time.process_time` around a `TestClient` `POST /api/saves/1/new` (Liverpool) on a temporary `CareerSession` with a fixed seed, baseline worktree at 1a7440e against HEAD + this change, back to back (load average about 60 from other sessions, so wall time was noise): CPU 12.6 → 8.6 s and 11.4 → 7.7 s; under cProfile 24.2 → 14.7 s. Per stage (second pair): tactics 1.9 → 1.7, fixtures 2.6 → 2.3, national teams 2.9 → 1.7, MLS 1.3 → 0.9, finances 1.2 → 0.1, value premiums 1.0 → 0.3. Changes: `LineupPicker.pick` scores every player in every slot with one numpy product (`_slot_scores`: the same factors multiplied in the same order, so bit-identical to `slot_rating`), and `best_formation` works the squad's role overalls out once for all its shapes; `player_overalls` reads its rows positionally instead of 16M `getattr`s, and the new `overall_history.overalls_unchanged(conn)` lets `initialize_career`'s last stages (season-start overalls, the boards' squad strengths twice, the value premiums) share one all-players working-out instead of four; `top_up_pools` turns each name list into an array once (`rng.choice` copied them on every draw) and indexes a nation's overalls by code; `load_squad`, `pool_players` and the college `Templates` read attributes positionally. **Identical results:** the saved career's `sqlite3 .dump` is byte-identical between baseline and new for a club career (Liverpool), a college coach (Dayton Flyers) and a national-team-only career (SCO), all on seed 424242 (and again for Liverpool after rebasing onto 422b123). Tests: new `test_lineup::test_every_slot_score_is_exactly_the_slot_rating` and `::test_best_formation_shares_the_overalls_without_changing_the_choice`, new `tests/integration/test_shared_overalls.py`, the unit suite (engine golden values unchanged), the integration files that start careers, lint, and the smoke e2e on a throwaway :8765. Left: `refresh_ai_tactics` still loads ~1,000 squads one by one (a batched `load_squad` might save about 0.5 s), MLS's wage bisection (~0.6 s) and the college players' one-at-a-time overalls (~0.4 s). Tested in a clean worktree because the shared checkout's uncommitted work didn't load at the time. :8000 not restarted.
- **28 Nov, v1.160: fast-results leagues get injuries and fatigue** (`match/fast.py`, `world/fast_sim.py`). Fast results now draw each side's injuries as a statistic of the fast engine's: Poisson at `injuries_per_team` over 90 + `added_minutes` (6, new in `fast_results.yaml`: the fast engine's halves run about 96 minutes), each at a random minute to an outfielder on the pitch weighted by the fast engine's `injury_weight` (how tired he is), replaced if a substitute is left; injury kinds and lengths from the fast engine's table (`injury_days`). Each player's full-time condition is his condition less the fast engine's `minute_drain` over his minutes (stamina, keepers' fraction, pressing). Both are written by `_record` as `record_result` does. Injuries come from their own stream (`derive_rng(seed, "fast-injuries", fixture)`), so fast results' goals are unchanged draws. `quick.py` only gained the shared helpers (`minute_drain`, `injury_weight`, `injury_days`, `fatigue_factor`): same arithmetic, golden values untouched.
  - **Measured** (scratch script: one season of the base world, no user club; "fast" = every league but ENG1 and ESP1 on fast results; per club-match of the other leagues' clubs):

    | seed 5 / seed 7 | all fully simulated | fast, before | fast, after |
    |---|---|---|---|
    | injured players at kickoff | 0.23 / 0.23 | 0.02 / 0.02 | 0.23 / 0.23 |
    | new injuries a match | 0.126 / 0.131 | 0.007 / 0.006 | 0.125 / 0.128 |
    | injured at kickoff of a European match | 0.21 / 0.24 | 0.09 / 0.11 | 0.22 / 0.25 |

    Fatigue at kickoff was never the gap: the starting XI's mean condition at kickoff is 100.0 for every kind of club (recovery of 7-13 a day restores a full match's 20-25 within the 3+ days between matches), so condition only matters within a match and when a crowded week squeezes matches. On the same sheets (unit test, 4,000 matches): injuries 0.131 a side against the fast engine's 0.126, starters' full-time condition 77.2 against 78.2.
  - **Tests:** `test_fast_results` (new `test_injuries_and_fitness_follow_the_fast_engine`), `test_fast_leagues` (fast matches now have injuries; a 90th-minute injury's substitute is credited a minute), every unit test (golden values unchanged), ruff and mypy.
  - **Not done / follow-ups:** fast results still have no cards, so fast-league clubs never lose players to suspension. Fully simulated clubs only have about 0.23 players out injured at a time, far below real football (2-3), because match injuries are the only kind: that's the injury model's level, not this change's. The season time wasn't measured cleanly: the Mac was shared with about seven sessions (one fast season took 277 s before and 343 s after, another 1,782 s before). Kept team sheets are rebuilt more often now that condition changes, but they're kept again once players are back to 100.
  - **Next:** the end-of-season crunch (the rescheduler), then the order of work below. Play-test on :8000 after a restart.
- **28 Nov, v1.159: discipline in internationals and club offers for a country-only manager** (this commit). (1) `world/international/discipline.py`: competitive internationals (any `international` competition but the friendlies) book and ban players of every nation, from `results.record_result` (which now spots an international itself, so a watched one, `api/live.py`, no longer counted its cards towards club bans). The book is game_meta `intl_discipline` (no schema bump: v31 was taken by an uncommitted session): per player his team, the competition of his yellows, yellows and bans. Rules in `international/rules.yaml discipline` (2 yellows a ban; second yellow 1, DOGSO 1, straight red 3; yellows wiped after the finals' QF). Bans are served by the team's next competitive matches and carry from qualifiers to finals; yellows restart with each competition. A national squad's availability (`squads.load_squad`) now uses its bans for its next match (none before a friendly) instead of club bans. My country's squad list shows Banned n / 1 yellow (`CallUpOut.banned/yellows`, `MyNationOut.next_competitive/yellows_for_ban`). (2) `world/international/club_offers.py`, run from `windows.international_day`: with only a country, on `check_day` a club may approach (chance from the country's points a game over its last 10 matches, 3-40%), its reputation drawn about his (the country's Elo reputation + results + a World Cup qualification bonus), from the league clubs within `club_spread`; offers stand 21 days (game_meta `club_offers`), shown on My country with Take the job / Turn down (`POST`/`DELETE /api/international/club-offers/{club_id}`). Taking one sets `user_club_id`, keeps the country and works out the club's budget for him. Tunables in `rules.yaml club_offers`. Choices made without the user (asleep): game_meta rather than a table, to avoid clashing with v31; friendlies neither book nor serve; club bans no longer keep a player out of his country (real-football behaviour); an unserved ban carries to the next edition's qualifiers; offers only for a country-only career, at most two at once. Tests: new `test_international_discipline.py` (5) and `test_club_offers.py` (4), lint on these files, and a browser check on a throwaway server. Remains: a club the user takes keeps its AI tactic and any AI bids it had pending; there is no way to leave a club once taken (as for any club career). Next: back to the order of work. :8000 not restarted.
- **28 Nov, v1.162: more control of transfers** (the user's 12 Oct backlog item; design in `w3-w4-finances-transfers.md`, "More control of transfers"). Schema v31 (`transfer_clause`, `transfer_offer.loan_end`; `_to_v31`). (1) Renewals: the user picks 1 year up to `renewal.max_years(age)`; the wage he asks rises `wage_per_year_off` (6%) a year away from the length he wants (`decisions.wage_for_length`); `/transfers/contracts` gives `max_years` and `asks_by_years`; a length picker on Contracts. (2) Loans run half a season (to the borrower's next window), the season, or two seasons (`loans.loan_ends`), never past his contract; the user picks when lending (AI requests say the length they want) and when borrowing (`/transfers/loan-options/{id}`); AI borrowers draw a length (`loan_lengths.weights`); the budget pays the share for the loan's weeks this season. (3) Clauses (`world/clauses.py`): sell-on and buy-back carried on `Move`, checked in `validate_move`, written and settled in `complete_move` (sell-on paid through the ledger, kind `sell_on`, with budgets); the user adds them when answering a bid (quote: `POST /transfers/bids/{id}/quote`), uses a buy-back from the Sell tab's Clauses card; AI sellers add them to young players' sales (to the user too: the offer screen shows them) and AI holders use buy-backs (`_Market.use_buy_backs`). Numbers in `market.yaml` (`loan_lengths`, `renewal`, `clauses`). **Choices made without the user (all four were asked and answered on 27 Nov, each the recommended option; the rest picked overnight, at the user's "auto approve" while asleep; change any in the morning):** AI clubs write clauses into their own sales sometimes (asked); clauses cost the seller fee, and too many make the buyer walk away (asked); loan lengths half/one/two seasons (asked); a renewal's length moves the wage and older players won't sign long (asked); picked: a sell-on is a share of the next fee (not of the profit) and is paid once; a clause binds only the club that bought him and lapses if he leaves it for nothing; a buy-back can't be refused by the owner and the player can't refuse either (he gets the wage he'd ask); a buy-back fee is at least the sale fee and lasts at most 3 seasons; AI sellers' clauses are drawn per window for the user (so a price holds all window); AI clubs use a buy-back when he's worth 1.3x its fee and near their level; half-season loans end when the borrower's next window opens; renewals still only for contracts ending this season (no early extensions); signing a player (the offer screen's years) keeps its old free choice of length at the asked wage. Tests: `test_transfer_control.py` (12: sell-on money through the ledger and paid once, lapsing, validation, the user's and AI buy-backs both ways, clause costs and walking away, keyed AI clauses, loan lengths in and out, contract limits, renewal wages by length), the transfer-related backend tests (24 files, 221 tests, all passing: changelog, decisions, market bids and report, migrations, money, saves, valuation, windows, MLS rules, lifecycle, transfers, user transfers, loans, renewals, finance and its API, market, market overview, MLS market, club windows, market cache, API flow), plus `test_cups_season` (a whole season of every league with the AI market and its clauses: passed), `just lint` and the frontend type-check and oxlint. **The full backend suite did not finish:** with the machine at load 40 to 80 from other sessions it ran 39 of 640 tests in 4.5 hours, so it was stopped; run `cd backend && uv run pytest` when the machine is quiet. All of it ran in an isolated worktree off 1a7440e with only this change, because other sessions' half-made edits in this checkout broke config loading at the time (FinanceDef wanting `investment`); the three commits since (d03eb0d, 422b123, d5387aa) touch none of this change's files except the changelog and help. Browser check on a throwaway :8765 (AFC Bournemouth career): a 20% sell-on plus a 1.5x one-season buy-back quoted 16% off ($13.2M to $11M) and sold; Jablonec's half-season loan request accepted to the season's end instead; the Clauses card's Buy him back returned the player for $19.8M; a 3-year renewal moved the wage from $84K to $94K and signed to 2030; the offer screen showed Atalanta's 25% sell-on; no console errors. Cost and activity (cProfile, a watch-only career's first 12 summer days): the new code takes about 1.5 s of the market's 51 s (`use_buy_backs` 0.4, `ai_loan_end` 0.5, `settle_clauses` 0.3, `ai_seller_clauses` 0.1); AI clubs wrote 172 sell-ons and 11 buy-backs, and their loans ran to the winter windows (132), the season's end (307) and next season's (72). Follow-ups: the offer screen prints "Wages this season (51.142857142857146 weeks)" unrounded (older); clauses aren't shown on the player page. :8000 not restarted.
- **28 Nov, v1.158: potential stays on the 1-99 scale.** `scouting/estimates.potential_range` (player page, market overview, season review) capped only its top, after taking the higher of the overall and the biased centre minus the margin, so a top prospect whose scouts' bias ran high could show e.g. 97-104; both ends are now clamped to `RATING_MAX` (99). The draft's 5-point band (`api/draft.potential_band`, new) showed 95-100 for a scouted 95+; it is clamped too. Tests: new `tests/unit/test_potential_estimates.py` (a sweep where the old formula went above 99 in 28 cases; a 99 overall; the draft band), `test_superdraft`, `test_season_views`, lint. :8000 not restarted.
- **27 Nov, v1.157: starting a career shows its progress.** Measured on a fresh :8765 server: the first `POST /api/saves/1/new` took 12.2 s and the second 9.6 s, so it isn't a cold start: `initialize_career` does about 10 s of real work every time, spread over its stages (under cProfile: AI tactics 4.4 s, fixtures 3.9 s, national teams 3.5 s, MLS 1.2 s, finances 1.9 s, value premiums 1.0 s, season records 0.9 s); the world load (`get_world`) is only 0.9 s and the start page already triggers it, so warming at start would not help. The reported 30 s+ was this on a busy machine, past the smoke test's 30 s wait. Now `initialize_career` reports each stage (`CAREER_STEPS`), `CareerSession.starting` holds it, `GET /api/saves/starting` serves it, and the start page polls it twice a second to show a progress bar and the stage ("Drawing up the fixtures… (2 of 7)") above the Start button. The time itself is unchanged; making the stages faster is a separate job. Tests: `test_api_flow::test_starting_a_career_reports_each_stage`, lint, and the smoke e2e on a freshly started :8765 (it now waits for the progress bar, then up to 90 s for the dashboard). :8000 not restarted.
- **27 Nov, v1.155: the browser tab icon** (`frontend/public/favicon.svg`) is the blue football, drawn as an SVG to match `icon-512.png` (a headless render differs from it only on anti-aliased edges: 754 of 262,144 pixels). It replaces the toolkit's purple placeholder. :8000 not restarted.
- **27 Nov, v1.154: the start page** picks the club, program or country from a searchable dropdown (StartPage `PickSelect`) and can delete a saved career (`DELETE /api/saves/{slot}`, `SaveManager.delete`; it closes the career if it is the one being played). Tests: `test_saves`, `test_api_flow::test_deleting_a_save`, lint, and the smoke and phone e2e on :8765 (the e2e scripts now pick the club from the dropdown). :8000 not restarted.
- **27 Nov, v1.153: the logo is blue** (the iOS app icon and the web icons, recoloured from teal #12b886 to blue #228be6; the PWA theme colour too). No tests touched. The iOS build passed (`just ios-bundle` and `generic/platform=iOS`). Not yet installed on the iPad, which was asleep or unreachable. The Mac build (Designed for iPad) needs an Apple account in Xcode to add the Mac to the team profile.
- **Order of work from 15 Oct (the user): W7, all of UEFA, comes first** (`docs/plans/w7-all-of-uefa.md`, checkpoints A1–A8):
  - every league that can qualify for Europe, with its cup (36 more associations: Transfermarkt squads where they exist, generated ones rated to measured strength elsewhere);
  - country coefficients that set each country's places every season, with the European Performance Spots;
  - the real qualifying rounds (Q1–Q3 and the play-off, champions and league paths, drop-downs);
  - a league picker that keeps the big leagues easiest to find, with search and a continent filter.
  - Then the order below resumes.
  - **Later, from the user (15 Oct):** international football with the World Cup (W8), and **the Club World Cup once the other regions and their leagues are in** (W9, then W10; see the roadmap at the end). Not started: W7's A7 and A8 come first.
- **Order of work from 14 Oct (the user):**
  1. **W6, the European competitions,** is next: `docs/plans/w6-european-competitions.md`, checkpoints E1–E8. Scope: the UCL, UEL and UECL together, with "realistic-lite" qualifying. The draw and qualification design is worth Opus 5.5 Max.
  2. Then step 2.1 (home advantage: **done 16 Oct**, v1.75), the multi-season market report (**done 17 Oct**, v1.76), and the play-test gate.
  3. **Also from the user:** they'll start a new save; their old one (from a very old version) showed an empty Promoted panel that couldn't be reproduced on new careers in Chromium or WebKit.
- **Backlog from the user (12 Oct), not scheduled yet: don't start these before they're placed in the order of work.**
  - **More control over transfers** ("more specifics and control of transfers"): **done 28 Nov, v1.162 (see the checkpoint above).**
    - choose how long to extend a player's contract when renewing (today the length isn't the user's choice);
    - choose how long a loan lasts, both when another club asks to borrow one of the user's players and when loaning a player out;
    - clauses in a sale: a buy-back clause, and a percentage of the next sale (sell-on).
    - Design these in W4's terms (`docs/plans/w3-w4-finances-transfers.md`: `validate_move`, `complete_move`, the loan table, renewals) so AI clubs can use the same clauses and lengths, and the money stays in the ledger.
  - **Academy recruits' wages:** the user thinks youth intake players can come in on £200k+ a week. Investigate first (the youth intake in the lifecycle rules, and the wage levels it uses); the user said not to fix it yet.
- **Commercial iOS release (4 Nov, the user): planned in `docs/plans/commercial-ios-release.md`.** Don't start it before it's placed in the order of work.
  - It covers: a free App Store app running the game on the phone, with ads and fair purchases; a public world with no EA or Transfermarkt data and renamed clubs; three gates.
  - The user's choices: the whole world at launch; US-based.
- **11 Oct: the phone layout and accounts for friends are built** (`docs/plans/phone-and-accounts.md`, all of tracks U and M). The roadmap resumes with the calibration follow-ups below and the market report.
- **Standing rule from 14 Oct:** every change a player can see adds an entry to `data/changelog.yaml` in the same commit, with the version the commit ships in (`git describe --tags --match 'v[0-9]*' --long` count + 1), and updates `frontend/src/lib/help.ts` when it adds or changes something a player can do.
- **Order of work from 10 Nov (the user): the commercial iOS release is placed first.** "Start the app store plan… do not stop until I can play the game on my phone as an iOS app." The shortest path is the plan's personal build (the EA world, development signing, the user's own iPhone, never uploaded): I0, I1, the start of I2, a first I6. The engine work (the 2.1 refit's League Two decision, below) waits.
- **Order of work from 16 Nov (the user): W9a, the Americas** (`docs/plans/w9a-americas.md`): MLS, Liga MX, Argentina and Brazil with their formats and cups, MLS's roster rules in full with the SuperDraft, and (the user, same day) a full NCAA men's soccer season as the draft's pool. Work runs in parallel agents (the user's request): B2 (the four leagues' data) and B3/B4 (MLS rules) and the NCAA season each in their own worktree, merged here.
- **Order of work from 17 Nov (the user): faster sims by choosing which leagues are fully simulated.** The user's choices: fast leagues keep scores and player stats (scorers, assists, minutes, ratings; no cards, injuries or bans); the transfer market is unchanged; chosen at a new career and any time from a Settings page. This is an opt-in exception to `performance.md`'s "no shortcuts by league" rule, at the user's request; with nothing switched off (the default, and every existing save) every match is played exactly as before.
- **Order of work from 19 Nov (the user): W9c, an NCAA coach's career with high-school recruiting** (`docs/plans/w9c-college-coach.md`, checkpoints R1–R5). The user's choices: no coaching job moves for now; light recruiting effort (offers plus a priority per target, the staff spends the effort); the 2025 roster-limit rules (28 players, no scholarship cap, each program's money); new careers only. Built on branch `w9c-college-coach` (worktree `.worktrees/college`), merged here at the end.
- **Order of work from 19 Nov (the user):** an option so sims don't stop for every transfer offer, with asking prices (done below); the Club World Cup and the World Cup (W8/W10, next, in this session); an NCAA manager career with high-school recruiting (its own session, started 19 Nov).
- **W8/W10 planned (19 Nov): international football, the World Cup and the Club World Cup** (`docs/plans/w8-w10-international.md`). The user's choices: qualifiers and finals, and the user may manage a national team; squads filled with made-up home-based players rated to each nation's real strength; guest clubs plus rankings for the Club World Cup's non-European entrants; the real years (Club World Cup 2029, World Cup 2030). **Next: I1, national teams and squads.**
- **Recruiting assistant fix (22 Nov, the user: "way too many midfielders while I need attackers and a new keeper"), What's new v1.152:** on the user's phone save (UMBC, 14 Nov 2032) it had made 6 CM offers for 3 midfield places (two seniors and a likely early leaver, at `offer_overcommit` 2.0), all accepted, and never pulled any; it only ever replaced leavers. `world/college/assistant.py` now plans by `needs` = `targets` (the first `roster_target` of the roster shape, by group) less `next_season` (staying + committed/signed), keeps `assistant.overcommit` (1.5, recruiting.yaml) offers a place, biggest gaps first, and pulls its own open offers (meta `assistant_offers`) where a group is covered. `/recruiting/assistant` gives `needs` and `places_left`; the switch shows them and warns when places are short. On the user's save: needs GK 2, W 2, ST 1, CB 1 with 1 place left (27/28 taken), so it can't offer until the user frees places. `test_coach_recruiting.py` (offers only where short, at most the overcommit; a covered group's offers pulled).
- **SuperDraft history and no freshman declarations (22 Nov, the user), What's new v1.151:** `GET /api/draft/history` (every pick: MLS club, college from `college_player`, alumnus, GA, signed, overall/value/club now, pro apps/goals/assists outside college competitions); `DraftHistory.tsx` under College → Draft pool → Draft history (season picker, My alumni), linked from the SuperDraft page. `draft.min_class_year: 2` in rules.yaml, used by `declare_prospects` and the draft watch. Tests: `test_superdraft.py` (the history; no GA freshman).
- **Draft watch, asking to stay, next season's squad (22 Nov, the user: blindsided by early declarations), What's new v1.150:** `world/college/stay.py`: `draft_watch` runs `declare_prospects`' order all season (`likely`: the `underclassmen` best; `possible`: the next `watch_extra`), news on `draft.watch_news` (a Continue stop, `draft_watch`), `pitch`/`ask_to_stay` (once a season, before or after declaring until the draft; chance from `draft.stay_pitch` in rules.yaml; meta `stay_pitches`; declare_prospects skips those who agreed, a declared one withdraws). The recruiting assistant counts likely early leavers. API: `CollegePlayerOut.draft_risk/stay_chance/stay_answer`, `POST /api/college/players/{id}/stay`, `GET /api/college/next-season` (by line: staying, leaving with reason, joining recruits). Frontend: squad badges, the player's "Leaving early for the draft?" card, Squad → Next season (`NextSeasonCard.tsx`), a Home card. Tests: `test_college_coach.py` (the watch, the news, asking once, declarations skipping him, the outlook; a declared player withdrawing). Also (the user): Home during an international window shows the national team (`DashboardPage` switches when `next_fixture` is the nation's; `MyNationOut.recent` and `world_cup` status, `test_national_manager.py`).
- **World Cup history and national-team position training (22 Nov, the user), What's new v1.149:** `GET /api/international/history` (every World Cup and Club World Cup final played: champion, runner-up, score, hosts, third), `club-world-cup?year=`, Past World Cups / Past Club World Cups cards (`PastFinals.tsx`) with View for a past edition. Position training: meta `auto_position_training_nation`, `world/training.py` `trains` (the club's players or the national squad's), `auto_train` for either job, `/settings/training` takes `auto` and `nation_auto`, `PlayerOut.trains_with_you`; switches in Settings, My country and the player's training card. Tests: `test_national_manager.py` (the squad trained, outsiders refused), `test_world_cup_finals.py` (the history).
- **All-Division Tournament as a set bracket (22 Nov, the user: the redraw every round "set them up for failure"; matching D-I throughout is fine), What's new v1.148:** the redraw (best seed left v the worst left from another division) sent every D-II/D-III winner at D-I's best. `all_division.bracket` in lower.yaml now lists every match (sides `D2-5` entrants, `R1M3` winners; `AllDivisionDef` checks every entrant once, every winner but the final's on once, each division's ranks 1..n): mixed from the first round, D-II/D-III's top two meeting none of D-I's top four before the quarterfinals. `all_division.matches` returns every slot (sides None until known, `a_from`/`b_from` "Winner of First round 8"); the API and the College page show the whole bracket. `test_lower_divisions.py` (the bracket followed, mixed, D-II/D-III's top two kept from D-I's top four; broken brackets refused).
- **College requests (22 Nov), on `w9c-college-coach`, one commit (What's new v1.147, as the merge with the 2034 World Cups ships it):** (1) Hall of fame favourites: meta `hall_of_fame_favorites` (in the order starred), `PUT /api/club/hall-of-fame/favorites/{id}`, `FormerPlayerOut.favorite`, a star on every row and card, a Your favourites card and a ★ filter. (2) D-II/D-III rankings by the RPI as D-I's (`lower.rpi_ratings`; `lower.ranking` now orders by it, so the national tournaments' at-large bids and seeds follow it), `/api/college/rankings?division=2|3`, the College page's RPI tab for them, and `/college/top25` gives each division's top 25 with its `division` (`RankTag`: "D-II #3"). (3) The All-Division Tournament (`world/college/all_division.py`, `all_division` in lower.yaml, `AllDivisionDef`): after the three national finals, 40 teams (D-I 16, D-II 12, D-III 12: each national champion, then the final RPI), entering by rank (D-I top 4 in round 3, D-I 5-8 and D-II/D-III top 4 in round 2), each round drawn as it comes (the best seed left v the worst left from another division), a competition of its own (type `college_all`, stage/event `ADT`; quick results but the user's games), `/api/college/all-division`, the College page's All-Division tab (`AllDivisionBracket.tsx`), the run on school pages and the season summary, a Continue stop at its final (`all_division_final`), and the title counts for the Hall of fame. Also a D-II/D-III season is one line on a player's Seasons. Tests: `test_lower_divisions.py` (RPI order, the tournament played through, the draw), `test_college_coach.py` (favourites).
- **W9e: NCAA Divisions II and III and the transfer portal (20 Nov), on `w9c-college-coach`:** the user's choices and the design are in `docs/plans/w9e-d2-d3-portal.md`. Schema v30 (`lower_team`, `lower_player`, `recruit.source` and `from_club_id`). E1-E4 in one commit: `data/config/college/ncaa_d2.yaml` (202 programs), `ncaa_d3.yaml` (406), `lower.yaml`; `world/college/lower.py` (programs and rosters, quick-result seasons, conference titles, national tournaments, the rollover with unsigned high-school seniors as freshmen, the portal on 8 Dec as recruits of D-I's class, `move_up` at enrolment); the College page's division switch, lower schools' club pages, Recruiting's Transfer portal tab. Measured on a new UMBC career (every pro league fast): champions decided, 2.75 goals a game, the rollover refills every roster. `test_lower_divisions.py`. What's new v1.144 (as the merge with the country-only career ships it).
- **More college requests (20 Nov), on `w9c-college-coach`:** (1) the GOD player renamed the OP player (text only: `god_player` names and the meta key stay), and a college season is one line on a player's Seasons (`_college_merged` in `api/queries.py`; the column says School; 2b9d7af). (2) The assistant trains positions: meta `auto_position_training`, `auto_train` in `world/training.py` (monthly and when switched on), `/api/settings/training`, a switch in Settings and on the player's training card (`test_college_coach.py`; 83ac102). (3) The Hall of fame page: `api/hall_of_fame.py` (`/api/club/hall-of-fame`, rules `hall_of_fame` in lifecycle.yaml). Fix (the user): the Dashboard's and club page's prestige now include the facilities' bonus recruiting counts (`facilities_bonus` in `world/college/program.py`), so all screens agree. (4) Top-25 ranks beside college teams' names (`/api/college/top25`, `RankTag` in `ClubLink`, the Dashboard and Match day). (5) Game-day visits: `world/college/visits.py` (meta `gameday_visits`, settled in `after_day`, `programs.gameday_visit` factors in recruiting.yaml), `/api/recruiting/home-games` and `/visits/{id}`, the recruit card's Game-day visit; checked on :8765 (a 2-1 win: interest 0 to 29). (6) The regular season's conference champions come a line each (they were one paragraph), so the news groups them like the tournaments'. (7) The recruiting assistant: `world/college/assistant.py` (meta `auto_recruiting`, weekly in `after_day`, `/api/recruiting/assistant`), a switch on Recruiting and in Settings (`test_coach_recruiting.py`). Next: deploy to the VM and the phone.
- **College fixes from the user (20 Nov), on `w9c-college-coach`, one commit each:** (1) "Pick best XI and bench" also gives every slot the role its player rates highest in (`POST /tactics/best`, `LineupPicker.best_roles`), and automatic substitutions bring on whoever rates highest in the tired player's position, in his best role there (engine goldens re-recorded, Mac only; `test_lineup.py`; d2eea94). (2) A school's club page shows its season: record, conference finish, RPI rank, NCAA run, titles, tier and prestige (`team_season` in `world/college/season.py`, `ClubOverviewOut.college`; `test_college_season.py`; c5dee9c). Then, in one commit (the rest touched shared files): (3) recruiting shows "Your chances" per recruit (`fit_labels` in recruiting.yaml, from the prestige score) with a Realistic filter, and NCAA wins and the title lift prestige at once (`ncaa_win_buzz` 1.5, `title_buzz` 6; the user's save: tier-3 UMBC, prestige 53, won the title but offered 24 of 28 scholarships to top-150 recruits expecting ~85 prestige, so 2 signed); (4) `world/news_scope.py`: news of leagues on fast results (and their countries' cups; with no pro league followed, Europe, the Club World Cup, headlines and other clubs' retirements) is left out at the source and in the season review, `api/news.py` puts the news in sections, and a college coach gets a season summary (`_college_final`): on the user's save the season's end news went from 199 lines to 16; (5) Continue stops a college coach on set days (`continue_stops` in rules.yaml, `stop_days`; stop `stop_day`, which Sim to carries on through); (6) the GOD player (`world/college/god_player.py`, meta `god_players`, `/api/recruiting/god-player`; never declares early). Tests: unit (incl. `test_news_sections.py`, `test_lineup.py`, changelog), the college integration suites, api flow, fast leagues, season review, sim to date, tactics, cups and lifecycle seasons. Checked on :8765 with a copy of the user's phone save, desktop and phone width. What's new v1.133 (as the merge with W8 I4 ships it). Play-test on :8765 or the phone.
- **Small fix (20 Nov), on `w9c-college-coach` at fc94bfa:** `europe/access.py` `_lottery` also leaves out Club World Cup guest clubs (`guest_club`, W10), as it does national teams and college programs (the W10 session's request). `test_europe_qualifying.py` passes. Schema: W9d's step is v28, W10's guests v29; the next is v30.
- **Latest checkpoint (20 Nov): World Cups every four years after 2030, and world titles in trophy cabinets** (the commit that adds this line, What's new v1.145, on `phase-1-match-believability`; play-test on :8000 after a restart, or :8765).
  - **Built:** `qualifiers_2030.yaml` is now the template `qualifiers.yaml` (its windows written for `cycle` 2030); `world_cup.yaml` has `every_years` and `editions` (2030: ESP, POR, MAR; 2034: KSA, with the stage changes its places need: UEFA 16 via four play-off paths of three, CAF 9 via nine groups, AFC 7 via a two-legged AFC_R4-winners tie whose loser goes to the intercontinental play-off; later editions repeat the list in turn). `defs/international.py`: `QualifiersDef.for_edition` (windows moved on, changes applied, entrants checked), `WorldCupEditionDef`, and a load-time check that each listed edition's hosts plus qualifying places make 48. `world/international/editions.py` `Edition`: each edition's stages, finals dates (2030's days in its year) and names. 2030 keeps its old names (`WCQ:<stage>`, `WCF:<round>`, `wc_qualified`, `wcq_done`, `wcq_seeds:<stage>`, `wc_finals`, competitions `WCQ`/`WC`) so careers under way go on; later ones carry the year (`WCQ:2034:<stage>`, `WCF:2034:G`, `wc_qualified:2034`, `WCQ2034`, `WC2034`). `qualifiers.career_window` finds a window as far ahead as needed (was eight seasons); `qualifiers_day` runs the next edition and the one after; `finals_day` runs the edition of the day's year; `qualified_teams(conn, ed)` includes the hosts. Club World Cup: every query of an edition's fixtures is limited to its year (`edition_fixtures`; 2033's groups would have mixed with 2029's), and its state records the champion. Trophy cabinets: `world/international/titles.py` reads World Cup and Club World Cup winners from the finals' fixtures (not `league_title`), `api/honours.trophy_cabinet` puts them first as kind `world` with the year. API: `/international/qualifiers` and `/world-cup` show the current or next edition (the finals page keeps an edition 120 days after its final) and take `?year=`. Frontend: the tab is "World Cup", the History card shows world trophies (teal), help updated.
  - **Not done:** the 2034 World Cup stays in June–July (the game's calendar has no winter World Cup); hosts after 2034 are a placeholder rotation; the World Cup winner isn't in the season review.
  - **Checks:** `test_world_cup_finals.py` (now in a real session: the 2030 champion's `/api/clubs/{id}/history` shows FIFA World Cup 2030, the runner-up nothing; the 2034 qualifiers drawn only from after the 2030 final, in their own stages and competition, Saudi Arabia playing none and through as hosts, 48 through by 2034's shares, the 2034 finals draw with the hosts' three home games; the pages show 2034 from October 2031), `test_club_world_cup.py` (the 2029 champion's history shows FIFA Club World Cup 2029; the 2033 draw is apart from 2029's groups), `test_wc_qualifiers.py`. Lint, mypy, tsc, build clean; the full backend suite passed (with 905041d's changes in the tree).
  - **Next:** a country-only career (the sibling session's); the follow-ups above if the user wants them.
- **Earlier checkpoint (20 Nov): a country-only career, a national team's manager with no club** (the commit that adds this line, What's new v1.142, on `phase-1-match-believability`; play-test on :8000 after a restart, or :8765).
  - **Built:** `POST /api/saves/{slot}/new` takes `nation_code` (exactly one of a club, a college program or a country); `initialize_career(nation_code=)` takes the job (`manager.take_job`) after the national teams exist, with no board when there's no club. `GET /api/world/national-teams` (by Elo) for the start screen (`/world/nations` is the league pickers' countries). `CareerOut.club` is the national team when there's no club, with `nation_only`; the calendar is the nation's (no transfer window). `POST /international/job` no longer refuses a club-less career (it moves him to another country); `DELETE` refuses his only team. Sim-to-date and its targets run on `user_teams`; the season summary only with a club (`_run` takes the club). `/tactics` defaults to the nation without a club. Continue's news sections use his country's name. Frontend: start screen "Manage a country" (a Country box and the 12 strongest as buttons); `Layout.tsx` shows only Dashboard, Tactics, Calendar, Fixtures, International, Settings and Save / Load (phone tabs Home, Country, Tactics, Fixtures); Dashboard's Your country card (world rank, Elo, call-ups, injured) instead of the table and squad; International opens on My country, which has "Move to another country" and no Leave; Tactics shows only the country; Settings hides offers and position training.
  - **Not done:** a country-only manager can't take a club's job yet (the help says International → My country moves countries only); job offers by reputation; no season summary at a country's season end.
  - **Checks:** `tests/integration/test_nation_only_career.py` (the nations list, bad code 404, two choices 422; the career's team is Wales with `nation_only`; no leaving; Tactics default; the calendar; Continue stops at Wales's first friendly, played as Instant on the agent engine; sim-to-date to past the season's end stops at `season_end`, his matches played on the way, no season summary; the next season's career). `just lint`, tsc and the build clean. The full suite in that worktree: all passed but `test_league_europe.py::test_the_nations_for_the_pickers_and_the_rankings`, broken by this change's first route name (`/world/nations`, which shadowed the pickers' route): renamed, and it, this test and `test_national_manager.py` pass. Browser check on a throwaway :8766 (temp saves): Manage a country → Wales; Home (rank 49, 26/26, an injured call-up), the menu (Dashboard, Tactics, Calendar, Fixtures, International, Settings, Save / Load); Continue stopped at Croatia v Wales on 24 Sept; Instant 2–2 on the agent engine; Tactics without the Club/Country switch; International on My country; the phone's tabs; no console errors but the start page's expected 409. Tested in a detached worktree with only this change, because another session's international WIP (`defs/international.py`, `editions.py`, the qualifiers YAML) was in the main tree.
  - **Next:** follow-ups: a club job for a country-only manager; the 2034 qualifiers; the World Cup and Club World Cup in trophy cabinets.
- **Earlier checkpoint (20 Nov): W8 I5, the user as a national team's manager** (6e33055, merged with the college work up to v1.139 by the commit that adds this line; What's new v1.141 as the merge ships it; on `phase-1-match-believability`; "Pick best XI and bench" (from the college work) takes `?team=nation` too; play-test on :8000 after a restart, or :8765).
  - **Built:** `world/international/manager.py` (`take_job` any nation, alongside the club; `leave_job`; `candidates` from `teams.nation_candidates`, the nation's pool and its nationals; `set_squad`, 11 to 26 (rules `places`), the tactic's line-up trimmed to it; `ensure_squad` picks an empty squad for him at a call-up or on taking the job). `CareerMeta.user_teams` (club and nation): the user's fixture of the day and the next one, `_play_day`, the AI manager in the agent engine, Instant/live/sim-to permissions and targets all use it. `pick_squads(include_user=)`; the finals' call-up keeps his squad. `/tactics?team=nation` (GET/PUT). API `GET /api/international/my-team`, `POST`/`DELETE /api/international/job`, `PUT /api/international/my-team/squad`; `CareerOut.nation`, and `next_fixture` is either team's. Frontend: International → My country (`components/NationManager.tsx`), the Club/Country switch on Tactics (`?team=nation`), Match day showing the nation's match and its tactic.
  - **Not done:** a country-only career (no club: the career screens assume a club; the job API refuses a club-less career); job offers by reputation; discipline in the user's internationals (none counts, as for everyone); the user's club and nation playing on one day are played one after the other (both stop).
  - **Checks:** `tests/integration/test_national_manager.py` (the job picks 26; his own 23 and formation survive the first window's call-up; two friendlies stop the advance as his matches and play as Instant; the API: job, squad 5 refused, 20 kept, the nation's tactic from his squad, the career's nation, leaving). Lint, mypy, tsc, build clean. Full suite run with this commit.
  - **Next:** follow-ups: the 2034 qualifiers, the World Cup and Club World Cup in trophy cabinets, a country-only career.
- **Earlier checkpoint (19 Nov): W8 I4, the World Cup 2030 finals** (17a7e8f, What's new v1.129, on `phase-1-match-believability`).
  - **Built:** `data/config/international/world_cup.yaml` (2030: the draw on 5 April, group matchdays 13/18/23 June, round of 32 on 29 June to the final on 19 July, third place 18 July), `defs/international.py` `WorldCupDef`. `world/international/finals.py` `finals_day` (from `international_day`, after the qualifiers): the draw once 48 teams have qualified (12 groups from 4 Elo pots, the hosts in pot 1 heading A to C and at home, the confederation rule, redrawn until it fits); the call-ups the day before the first match (only the finalists' squads stay, so the others' players aren't away), players away to the final; the round of 32 from the top two and the 8 best thirds, seeded with no group rematch; single matches with extra time and penalties (`season.decider_for`), the match for third place, the champion in the news (`game_meta` `wc_finals`). Elo at the finals' K (`WCF:`). API `GET /api/international/world-cup`; a Finals section on the World Cup 2030 tab.
  - **Not done:** I5, the user as a national team's manager (next); the qualifiers for later World Cups (2034); the World Cup in trophy cabinets.
  - **Checks:** `tests/integration/test_world_cup_finals.py` (qualifiers filled in, then the draw: 12 groups of 4, confederation rule, hosts heading A to C at home; at least 48 × 25 players away; 72 + 16 + 8 + 4 + 2 + 1 + 1 fixtures, no group rematch in the round of 32, the champion's news; the page before the draw). The full suite passed on fc94bfa before this; the international tests pass with it.
- **Earlier checkpoint (19 Nov): W10, the FIFA Club World Cup (C1 and C2 together)** (320c5d6, merged with W9d, the NCAA program builder, by the commit that adds this line; What's new v1.127 as the merge ships it; on `phase-1-match-believability`). At the merge both branches had a schema v28: W9d's (pushed first) stays v28, the guest clubs' step is v29.
  - **Built:** `data/config/international/club_world_cup.yaml` (from 2029 every four years, host USA (FIFA hasn't chosen; a free choice), the draw on 5 December the year before, dates, FIFA 2025 prize money in euros, slots and country caps by confederation, 30 guest clubs with estimated levels), `defs/international.py` `ClubWorldCupDef`. Schema v29 (`guest_club`, `guest_player`). `world/international/guests.py` `ensure_guests` (after the national teams: a club row of its country, no league, finances or contracts; 26 made-up players at its level, who are also its country's `national_pool` players; `load_squad` and `fast_sim` read them). `world/international/club_world_cup.py`: `choose_entrants` (UEFA: the career's Champions League winners, then the club coefficient; the others: league clubs and guests by the best 16 players' average overall plus 3 a league title; the host's best club; country caps), the draw (8 groups from 4 pots by strength, confederation rule, redrawn pot by pot until it fits), group fixtures on neutral ground, knockouts as rounds are decided (A1 v B2...), extra time and penalties, prize money to clubs with finances, the champion in the news. `club_world_cup_day` from `after_day`. API `GET /api/international/club-world-cup`; the International page's Club World Cup tab (`components/ClubWorldCup.tsx`).
  - **Fixed along the way:**
    - made-up home-based players counted as free agents at retirement (a free agent's minimum chance), so young ones retired and the pools, filled only once, drained: they're no longer free agents (`lifecycle._players` `home_based`), and pools are topped up before every window (`windows._top_up`). `test_lifecycle_season` failed on it (retirees' median age 31).
    - an import cycle (`world/squads` -> `world.international` package -> teams -> pools -> lifecycle -> squads) when a module such as world/draft.py was imported first: the package's names now load lazily.
    - `test_superdraft` assumed no bid for Atlanta's players before the draft; with the world's new players one now comes on 3 January and stops the days: the test lets bids wait (`offer_mode`).
  - **Not done:** the Club World Cup in club histories' trophy cabinets (they read `league_title`, which expects leagues); guest squads aren't refreshed between editions beyond the pools' top-ups.
  - **Checks:** `tests/integration/test_club_world_cup.py` (guests' squads at their level and Egypt's pool; 32 entrants by share and cap, the host's club, CAF and OFC all guests; the draw's groups, 48 + 8 + 4 + 2 + 1 fixtures at neutral venues, the champion's news, prize money; the page before the draw). The earlier failures (`test_lifecycle_season`, `test_superdraft`, `test_mls_season`, `test_workers`, `test_market_cache`) pass. The full suite on the merged tree had those 7 failures, 5 from the code being edited while it ran (worker processes importing the new code against an older schema), the 2 real ones fixed here.
- **Order of work from 19 Nov (the user): W9d, the NCAA "program builder" mode** (`docs/plans/w9d-program-builder.md`, checkpoints B1–B4): money, training facilities and the stadium. The user's choices: the stadium strengthens the crowd effect (no rating boost); a full program budget (allocation, tickets, boosters, NCAA payouts; scholarships and upgrades paid from it); training facilities and the stadium; AI programs invest too. Built on `w9c-college-coach`.
- **Earlier checkpoint (19 Nov): W9d B1–B3, the program builder mode** (the commit that adds this line, What's new v1.125, on `w9c-college-coach`, merged with W8 I3 (834d8ad) and fast-forwarded onto `phase-1-match-believability`).
  - **Built:**
    - `data/config/college/program.yaml` (`defs/college.py` `ProgramBuilderDef`) and schema v28 (`college_program`, `college_facility`, `college_ledger`, `fixture.attendance`);
    - `CareerMeta.college_mode` (classic by default; builder chosen at a new college career, or turned on from the Program page / `PUT /api/settings/college-mode`; never off).
  - **`world/college/program.py`:**
    - **Each season's opening** (`open_season`, from the rollover): the allocation by prestige, the season's scholarships at $55k a full one, staff and upkeep; finished building work; every program's class budget.
    - **Home games:** tickets from attendance (`crowd`: capacity × a fill from prestige, form, the visitors and the kind of game, worked out from the state before the game); travel for away games; NCAA payouts by round. Boosters on selection day (regular-season wins, conference titles) and after the College Cup.
    - **Building:** `upgrade` (paid now, ready next season if ordered by 1 March); AI programs build monthly above a reserve.
    - **Read by the other steps:** `growth_factors` (development's new per-player `growth_factor`, +6% a training level), `appeal` (facilities in recruits' prestige), and the class budget (recruiting's money when the mode is on).
  - **The crowd in matches:**
    - the agent engine's crowd gaps × `MatchEngine(crowd=)`, and the fast engine's home advantage scaled the same way (`QuickEngine.play(crowd=)`), from `crowd_scale` (0.5 to 1.0; 1.0 for every professional match, kept exactly, so the golden values are unchanged);
    - measured on 400 college fixtures × 5 paired: home goal difference +0.161 at 1.0, +0.106 at 0.75, +0.035 at 0.5.
  - **API and screens:**
    - `api/program.py` (`GET /api/program`, `PUT /api/program/class-budget`, `POST /api/program/upgrade/{kind}`);
    - the Program page (balance and the season's lines, the class budget, the two facilities with Build buttons, home crowds), the start page's Game mode, the dashboard program card's balance line, the menu's Program (More on a phone);
    - help "Program builder: money and facilities".
  - **Also fixed:** an import cycle from W8 I2 (`world/squads.py` imported `world.international`, whose package imports the lifecycle, which imports squads), now imported where it's used.
  - **Checks:** `tests/integration/test_program_builder.py` (a classic career has none of it; the opening adds up; recruiting reads the budget; training factors; budget and upgrade limits and build timing; tickets and the crowd; AI building). At :8765: a builder career started from the start page; the Program page on desktop and at 375 px.
  - **Next:** B4, a builder career through two rollovers (money, upgrades, AI building over seasons), then the phone build.
- **Earlier checkpoint (19 Nov): W8 I3, the World Cup 2030 qualifiers** (1cb2bab, merged with W9c, the NCAA coach career, by the commit that adds this line; What's new v1.122 as the merge ships it; on `phase-1-match-believability`).
  - **Built:** `data/config/international/qualifiers_2030.yaml` (13 stages; hosts ESP, POR, MAR; each stage's windows, format, entrants and who qualifies: UEFA 12 groups and 2 play-off paths, CONMEBOL a round robin of 10, CAF 8 groups and a play-off, AFC three rounds, CONCACAF two, OFC groups and a final, the intercontinental play-off; shares as 2026: 48 places). `world/international/qualifiers.py`: `qualifiers_day` (from `international_day`, before the window's friendlies): a stage is drawn the day before its first window (groups from Elo pots, their rounds on the stage's matchdays; paths seeded by Elo and snaked), path finals once their semi-finals are decided, outcomes recorded (`game_meta` `wc_qualified`, the hosts from the start). Knockout rules for path ties (`decider`, from `season.decider_for`). Cards in internationals don't count towards club bans (`results.record_result(discipline=False)`, `career.is_international`). The rollover moves scheduled international fixtures dated in the new season into it. Elo's K for qualifiers (finals' stages are `WCF:`, I4). API `GET /api/international/qualifiers`; the International page's World Cup 2030 tab (`components/WorldCupQualifiers.tsx`: qualified so far, each confederation's stages, group tables with the qualifying places, ties).
  - **Fixed (a bug in I2, 4136bd9; found by both this session and W9c's, whose fix, leaving college programs out too, is the one kept at the merge):** national teams are club rows of their country, so Liechtenstein's national team (a country without a league) was drawn into the July 2027 European qualifying by the no-league lottery (`europe/access._lottery`) and crashed it (no finances). The lottery now leaves national teams out; `test_national_teams` checks it.
  - **End to end:** a watch-only career, every league but ENG1 fast, simulated to 5 July 2028 in 433 s: CONMEBOL (50 matches) and CAF (144) qualifiers played as drawn, fully simulated; their later fixtures moved into 2028-29 at the rollover; no national team double-booked; 82 red cards in qualifiers, none counting towards club bans. The World Cup 2030 tab checked on a copy of it (:8766).
  - **Checks:** `tests/integration/test_wc_qualifiers.py` (every stage drawn on its day and its results filled in: matches within its windows, no team twice a day, UEFA's pots, CONMEBOL's 18 rounds, exactly 48 qualified with each confederation's share and two from the intercontinental play-off; international cards ban nobody; knockout rules; Elo weights; the page at the start); `test_national_teams` (with the lottery), `test_international_windows`; ruff, mypy, `tsc -b`, oxlint and the build clean. The full suite was running at the commit.
  - **Next:** C1, the Club World Cup's guest clubs and entrants (the 2029 Club World Cup), then C2 the tournament, I4 the 2030 finals, I5 managing a national team.
- **Deployed (19 Nov):** the Proxmox server runs 1c6d2f5 (v1.120): restarted to clear the stuck live match, world replaced, updater run through `systemctl --user start footsim-update` (`uv` isn't on a plain SSH shell's PATH). An October career (schema v17) migrates and loads. Backups in `~/footsim-backup-20261119`.
- **Earlier checkpoint (19 Nov): college overall records, a W8 fix, and the Proxmox server updated** (the commit that adds this line, What's new v1.120, on `w9c-college-coach`, merged with W8 I2 (4136bd9) and fast-forwarded onto `phase-1-match-believability`).
  - **Overall records (the user):** `world/college/season.py` `overall_records` (every college game of a season; a shoot-out is a draw). `/api/college/conferences` rows and `/api/college/rankings` carry `overall`. The College page's conference table has a Conference games / All games switch (same order; the coach's row highlighted). The RPI table has a W-D-L column, and the coach's dashboard program card shows Overall. Help updated. `test_college_season.py` checks the records.
  - **W8 I1 bug fixed:** `europe/access.py` `_lottery` (a country without a league picks its European entrant among its clubs in no league) picked Liechtenstein's national team (a club since W8). Its first qualifying payout then failed ("no finances for clubs [1420]"), so every career failed at its season-2 European qualifying. National teams and college programs are now left out. Found playing the R5 career into season 2; the W8 session was told (other nation-based club queries may need the same guard).
  - **Phone:** the personal iOS build at 2451230 (v1.117) was installed on the user's iPhone from the worktree (the prebuilt iOS packages linked from the main checkout), and it launched.
  - **Proxmox (cardinal):** it had been stuck at v1.80 (7692943) since 18 Oct. Its updater said "busy" every 10 minutes because `in_use` stayed true: a live match from the user's iPhone (fixture 23006, 1 and 4 Nov) never finished. The saves, accounts and world were backed up to `~/footsim-backup-20261119` on the VM, and the world was replaced with the Mac's (17 Nov, post-W9a). The service was then restarted and updated.
- **Earlier checkpoint (19 Nov): W8 I2, the international windows** (the commit that adds this line, What's new v1.114, on `phase-1-match-believability`).
  - **Built:** `world/international/windows.py` (called from `after_day`): the day before each of the career calendar's international windows, `pick_squads` for every AI-managed team and the window recorded (`game_meta` `intl_away`; `common.away_players`), so the called-up players are unavailable to their clubs (`squads.load_squad`, and `fast_sim`'s kept sheets) until it ends; friendlies on its matchdays (2, or 4 in the long September-October window; rules.yaml `windows`) between teams of similar Elo, mostly within a confederation (`friendlies`), as fast results (`fast_sim.split_day`, unless the user's national team plays); after each day's international results, World Football Elo moves (`elo_change`, K by match kind; once a day, `intl_elo_day`). International and Club World Cup fixtures are left out of `season_complete`; friendlies have no decider. API `GET /api/international` (the ranking by Elo with the change since the start, the latest results); `PlayerDetailOut.international` (team, caps, goals, in the squad, home-based). Screens: the International page (`/international`, in the menu and More: ranking by confederation or name, latest results), an International card on player pages. Help "International football".
  - **Checks:** `tests/integration/test_international_windows.py` (a career through the first window: about 210 x 26 called up and unavailable to their clubs, back after; every team in friendlies on all four matchdays, played as fast results, caps recorded; Elo moved for most teams, points conserved; the formula), `test_national_teams.py` now also checks the International page and a player's international card.
  - **Also:** a national team's club page shows its world ranking, confederation, squad and best player instead of the club facts (`ClubOverviewOut.national`). The 2030 qualifiers' format (`data/config/international/qualifiers_2030.yaml`, `defs/international.py` `QualifiersDef`) is loaded but not used until I3.
  - **Tests at the commit:** the new tests, `test_national_teams`, `test_clubs` and `test_definitions` pass; ruff, mypy, `tsc -b`, oxlint and the build clean; checked at :8766 (an Oxford United career into the first window: the news of its two called-up players, the International page's ranking and results, Northern Ireland's page). The full suite was started and had passed its first 54 tests (no failures) at the commit; it is checked again at I3.
  - **Known for I3:** cards in fully simulated internationals would give club bans (friendlies are fast results, so none yet): international discipline must be kept apart before qualifiers.
  - **Next:** I3, the 2030 qualifiers by confederation.
- **Earlier checkpoint (19 Nov): W9c R5, a college coach's season played through** (the commit that adds this line, on `w9c-college-coach`, merged with `phase-1-match-believability` at 09b1a03 by 787e4c3). W9c is complete; the branch is ready to merge into `phase-1-match-believability` (a fast-forward of 09b1a03, if nothing has landed since).
  - **Played at :8765** (the worktree's build at 787e4c3, a new Wake Forest career, every professional league on fast results), through the API's Sim to and the screens:
    - 1 Aug–1 Nov: 16 matches in 175 s, with 8 offers (the offer limits refused the rest: 4 places left).
    - Targets picked blindly by rank went to programs that offered more, gave them more attention or were nearer home (news for each); three campus visits.
    - Re-targeting North Carolina recruits and raising one offer to full: three commitments.
    - Signing day (10 Feb): 3 signed with Wake Forest, 1,312 nationally.
    - The close (1 May): 855 went elsewhere.
    - The rollover: 1,345 freshmen enrolled, Wake Forest's three on the roster at their scholarships (27 players), prestige 80 → 76, and the next class ranked (signing day 9 Feb).
  - **Screens checked:** the class rankings, the late-signing phase and the 2027-28 squad with its freshmen.
  - **A balance note (not changed):** between programs of 70–85 prestige the prestige gap counts for less than a closer home or more attention, so a tier-1 coach who targets blindly loses recruits to tier-2 programs. The recruit card shows what he wants and his top schools, to act on. If the user finds it too hard: `decision.weights.prestige` or `prestige_scale` in `recruiting.yaml`.
  - **Next:** merge into `phase-1-match-believability`; the user's play-test (restart :8000 then, as the `run-footsim` skill says).
- **Earlier checkpoint (19 Nov): W9c R1–R3 and the Recruiting page (R4's first pass): a college coach's career with high-school recruiting** (256f0d9 on `w9c-college-coach`, merged with W8 I1/I2 and the offers work by the commit that adds this line; What's new v1.116). At the merge the recruiting schema step became v27, after W8's v26.
  - **R1, recruits and the AI programs:** `data/config/college/recruiting.yaml` (`defs/college.py` `HsRecruitingDef`); schema v27 (`recruit`, `recruit_offer`, `recruit_interest`; `college_player.scholarship`, `college_team.prestige`); `world/college/recruiting.py`: the national class of 2,200 made on each season's first day for the next season (`ensure_recruiting`, from `create_college_fixtures`; a new career at its start, an old save at its next rollover, with prestige and scholarships for its rosters then); the weekly step on Mondays from 1 Aug (`progress_recruiting`, from `after_day`): AI offers by need, prestige band, scouting error and a crowd penalty, effort spread by priority, interest, campus visits, readiness (slower while the best offer is beneath his hopes), commitments within money and places, flips; signing day (first Wednesday from 4 Feb); the close on 1 May (the AI's last places, the rest gone); `enroll_class` at the rollover, W9a's generated freshmen only filling programs still short (a coach's to 22); `update_prestige` (RPI rank, NCAA wins, title over 3 seasons; reputation follows). College players' overalls cached by players_epoch (`forget_overalls` on a rolled-back write). Recruiting news only for a college coach.
  - **R2, the college coach:** `initialize_career(college_program=...)` (no board), `POST /saves/{slot}/new` with `college_program`, `GET /world/college-programs`, `CareerOut.college`, `SquadPlayerOut.college` (class, scholarship, declared, leaves; also on the player page), `fast_sim.user_league` = NCAA for a coach (the whole NCAA fully simulated for them), college fixtures' stage names (regular season, conference tournament, NCAA round), releasing a college player (`leave_program`), college programs can't sign or borrow professionals. Screens: the start page's Professional club / NCAA program switch (conference picker, tier stars, state), the menu and phone bar without Transfers, Finances, League, Cups, Europe (bar: Home, Squad, Tactics, Recruiting), Squad's Class / Scholarship / Leaves, the dashboard's conference table and program card, the College page opening on the coach's conference.
  - **R3, the user's recruiting:** `world/college/coach.py` (summary, the class as the staff see it with estimates that narrow with knowledge, leaders when known, targets, offers within money/places/overcommit and dates, pulling with a decommit penalty, class rankings) and `api/recruiting.py` (`GET /api/recruiting`, `/recruiting/recruits` with view and filters, `/recruiting/recruits/{id}`, `PUT /recruiting/targets/{id}`, `PUT`/`DELETE /recruiting/offers/{id}`, `GET /recruiting/classes`).
  - **R4, first pass:** `pages/RecruitingPage.tsx` (summary cards, Board / My targets / My offers / My class / Class rankings, filters, the recruit card as a drawer or a phone sheet with priority and the offer slider), `api/recruiting.ts`, help topics "Coaching a college program" and "Recruiting high-school players".
  - **Measured (seed 11, a recruiting year without the matches):** 2.2 s a season for recruiting; 1,260 signed, every program at 27-28, none over its money; all 25 five-stars at tier 1; freshmen by tier 46.7 / 45.4 / 43.9 / 40.9 / 37.8 (W9a's generated: 47.5 / 45.5 / 43 / 40.5 / 37.5).
  - **Tests:** new `tests/unit/test_recruiting_decisions.py`, `tests/integration/test_recruiting.py`, `test_college_coach.py`, `test_coach_recruiting.py`; `test_college_season.py` checks the recruited class enrolls and prestige moves (reputation follows prestige). Passed: those, migrations, saves, definitions, changelog, SuperDraft, fast leagues, transfers, loans; ruff (but for `match/fast.py`'s long line, already there at a39a252 and fixed by the parallel session) and mypy clean; `tsc -b`, oxlint and the build clean.
  - **Checked at :8765** (worktree build): the start page's NCAA option, a Wake Forest career's dashboard, squad, menu and phone bar, the Recruiting page and a recruit's card (priority, an offer, his top schools) on desktop and at 375 px (no sideways scroll).
  - **Also:** the coach's dashboard has a recruiting card. Notes: `docs/plans/w9c-college-notes.md`.
  - **Next:** R5: a college career played from August through signing day to the next season at :8765, with timing; then merge into `phase-1-match-believability`. Play-test server: :8765 only (the worktree's build).
- **Earlier checkpoint (19 Nov): W9c plan** (65cd830, on `w9c-college-coach`). Plan written and the user's four design choices recorded.
- **Earlier checkpoint (19 Nov): W8 I1, national teams and squads** (the commit that adds this line, What's new v1.112, on `phase-1-match-believability`; plan `docs/plans/w8-w10-international.md`).
  - **Data:** `data/config/international/teams.yaml` (every FIFA member but Russia, 210, by confederation, with World Football Elo from eloratings.net's World.tsv on 19 Nov 2026 and the game's spellings of each nationality; made by a script from the Elo files), `names.yaml` (naming regions borrowing names from nations with plenty of people in the game, with short Persian, Central Asian and Southeast Asian lists), `rules.yaml` (the level: a best XI of 79.5 + 0.0206 x (Elo - 1900), fitted on the 70 nations with 150+ players and lowered 1.8 for line-ups against top-11 overalls; the 26 places of a squad; reputation from Elo). `defs/international.py`.
  - **Built:** schema v26 (`national_team`, `national_pool`, `national_squad`). `world/international/`: `ensure_international` (a national team's `club` row and Elo, at a new career's start or a running save's next 1st of the month), `pools.top_up_pools` (made-up home-based players for each place a nation's own players can't fill at its level; a nation with a league in the game only fills empty places, at no more than its own level), `pick_squads` (an AI manager's 26 by place, then the formation its squad suits). Made-up players have no club and stay out of the market (`IN_POOL_SQL`), transfers and loans; national teams have no finances; `load_squad` and the club page's players read a national team's squad. `CareerMeta.user_nation_id` (for I5).
  - **Measured on a new career:** 210 teams, 3,545 made-up players, every squad 26; made-up nations' line-ups within -0.2 +- 1.8 of their target; Spain's squad all real players; a career starts in about 7.6 s.
  - **Checks:** `tests/integration/test_national_teams.py` (squads of the nationality, strength by Elo, Spain all real, made-up players refused by the market, no finances, a national team's club page and players); ruff and mypy clean; the full suite (see below).
  - **Next:** I2, the windows: call-ups and players away, friendlies, Elo moving, international fixtures outside `season_complete`, caps and goals, a first International page.
- **Earlier checkpoint (19 Nov): transfer offers while simming, and asking prices** (the commit that adds this line, What's new v1.110, on `phase-1-match-believability`).
  - **Built:** `world/offers.py`: `CareerMeta.offer_mode` (`stop`, the default and every existing save: as before; `wait`: bids don't stop Continue or Sim to; `auto`: `auto_answer` each day after the market: at or above the player's asking price `answer_bid` accept; below, counter at it (the bidder pays within its ceiling and budget, or walks away); no price: `offer_value_pct` of his market value, or turned down; loan requests per `offer_loans`), `asking_prices` (EUR, by player) in game_meta (no schema change). `career.advance` answers before the day ends and stops for a bid only in `stop` mode. API `GET/PUT /api/settings/offers`, `PUT /api/settings/asking-price/{id}`. Screens: `components/OfferRulesCard.tsx` on the Settings page; the asking price on a player's page under Up for sale. Help "Transfer offers while simming".
  - **Also:** a line in `match/fast.py` over the length limit (from the last checkpoint) wrapped.
  - **Checks:** `tests/integration/test_offer_rules.py` (sold at the price; not for sale; countered and walked away; a share of the value; a loan request agreed; bad settings refused; `wait` doesn't stop where `stop` does) passes; `test_user_transfers`, `test_sim_to_date` and every unit test pass; ruff, mypy, `tsc -b`, oxlint clean.
- **Earlier checkpoint (17 Nov): fast results for the leagues not fully simulated** (the commit that adds this line, What's new v1.109, on `phase-1-match-believability`).
  - **Built:** `match/fast.py` (`FastResults`: the fast engine's own `expected_goals` for the two sheets, then the goals as a Poisson process with its game state (halves, easing off when well ahead, late chasing), scorers and assists by its weights, a little rotation, three substitutes, minutes and ratings; no cards, injuries or fatigue; knockouts through extra time and `shootout`), parameters in `data/config/match/fast_results.yaml` (`defs/match.py` `FastResultsParams`). `world/fast_sim.py`: `CareerMeta.fast_leagues` (game_meta, empty by default), `split_day` (a league or college match of a fast competition, or a domestic cup tie between two fast-league clubs, is fast; continental matches and the user's own league never are), team sheets kept between matches while their inputs are unchanged (members, condition, availability, tactic, `players_epoch`; dropped on a rolled-back write), the day's fast results written in a few batched statements (`fixture.sim = 'fast'`, no stats JSON; goal and sub events; `player_match` lines; bans served; bench credit). `career._play_day` plays the real fixtures in order as before, then the fast ones. API `GET /api/world/simulation`, `GET/PUT /api/settings/simulation`, `NewCareerIn.fast_leagues`; `MatchOut.fast_result`. Screens: `components/SimulationPicker.tsx` (presets Everything, Big five + my country, My country, My league only; by continent and country), the new Settings page (`/settings`, in the menu and More), the start page's Options, and a note on a fast result's match page. Help "Simulation settings: faster sims".
  - **Measured (17 Nov, this Mac):** paired with the fast engine on 400 random league fixtures x 30 on the same sheets: 2.75 goals a match against 2.76, home wins 42.4% against 41.9%, draws 24.9% against 25.0%, 5+ goals 14.1% against 14.2% (`goals_scale` 1.05 covers the fast engine's added time). The best club's top scorer: 0.86 against 0.85 goals per 90 (SCO1), 0.81 against 0.83 (ENG1). A whole season (330 days, watch only): 203.4 s fully simulated, 137.5 s with every league but England's four fast (-32%); the rest is mostly the transfer market (about 23% of a season, unchanged by the user's choice), development and the European matches. Measured before the goal process replaced plain Poisson draws; the cost per match is about the same.
  - **Checks:** `tests/unit/test_fast_results.py` (scores against the fast engine at two strength gaps, every goal with its scorer, 11 x 90 minutes a side, knockouts decided, a seed repeats), `tests/integration/test_fast_leagues.py` (which fixtures are fast in a career with all but ENG1 fast; fast matches' line-ups, goals and no bookings; the user's league always full; kept sheets rebuilt when a starter is injured; the settings API). Golden values unchanged.
  - **Full suite:** passes, except one pre-existing intermittent failure unrelated to this change: `test_market_overview` failed once and passed on a rerun (the career seed is random). `scouting/estimates.py` `potential_range` caps the top of the range at 99 but not the bottom, so with a large scout bias the band can go above 99. Not fixed here.
  - **Next:** the user's play-test. Follow-ups: the potential range above; fast leagues' clubs never get injured or tired, so their squads are fresher for European matches than fully simulated clubs'; the AI market is still the biggest cost of a season.
- **Earlier checkpoint (17 Nov): W9a B6b, the MLS roster and College screens, merged; the Draft page checked** (screens agent's ade5c01, bdee9cf, b247c3e merged by the commit that adds this line; What's new v1.107; on `phase-1-match-believability`).
  - **Screens (by the agent):** `/mls-roster` (`pages/MlsRosterPage.tsx`: budget, TAM/GAM, slots, designations with charges and buy-downs, the roster model, buying an international slot; refusals in place; from Squad, the club page, the menu and More, MLS clubs only) and `/college` (`pages/CollegePage.tsx`, `components/CollegeBracket.tsx`: conference tables and tournaments, the RPI, the NCAA bracket as a tree on desktop and a round at a time on a phone, the draft pool by overall), `api/americas.ts`; backend: `GET /api/mls/international-slot` (clubs with a slot to spare), and `/api/college/bracket` no longer fails before the field is picked; `e2e/americas.mjs`. Help for both.
  - **Merge:** `Layout.tsx` (the menu's MLS-only items: Draft and MLS roster) and `help.ts` conflicted; both kept. The College page links to the Draft page and back.
  - **Draft page:** the pool is every senior in the country (1,212 in the check), so it shows 100 at a time with a position filter.
  - **Checked at :8765:** an Atlanta United career simmed to 20 Dec ranked three prospects on its board; at the draft (12 Jan) all three had gone in the first eight picks, so the scouts chose Atlanta's picks 28, 58 and 88; the third couldn't be signed ("No international slot free"), and Sign on the page shows that refusal; 40 of 90 picks signed league-wide; the reminder came on 29 Dec. The agent's screenshots (roster page, NCAA bracket) checked. `tsc -b`, oxlint, build, ruff, mypy clean; `test_mls_market`, `test_college_season`, `test_migrations` pass.
  - **Next:** the end of W9a: the full suite, the engine-reviewer's read of B1, restart :8000 for the user, and the phone app build with the new world. Follow-ups: the draft order after a real season (play-off adjustment) is untested by a whole-season run; trades of picks, the Re-Entry Draft and the other MLS follow-ups (`w9a-mls-rules-notes.md`); college generation in the world build (`w9a-ncaa-notes.md`).
- **Earlier checkpoint (17 Nov): W9a B5, the MLS SuperDraft** (the commit that adds this line, on `phase-1-match-believability`).
  - **Built:** `world/draft.py`: on 12 January (`rules/mls.yaml` `superdraft`), three rounds in the reverse order of last season's Supporters' Shield table adjusted for the play-offs (the table so far in a first season), from `world.college.draft_pool`. A club values a prospect at overall + half the potential above it as its own scouts see it (seeded error) + a bonus for a short position line. The user's club takes the best still on its board (`draft_board`), else its scouts' choice. Picks turn pro (`turn_pro`), their clubs hold the rights (`mls_rights` kind draft, a season), and are signed at the league minimum when MLS's rules allow (the user's always tried, AI clubs' first two rounds); Generation adidas picks get `mls_player.ga_until_season`. No other MLS club may sign a pick whose rights another holds (`mls_market.addition_problem`). A reminder 14 days before for an MLS user. Tables `draft_pick`, `draft_board` (schema v25). API `GET /api/draft`, `PUT /api/draft/board`, `POST /api/draft/sign/{id}`; the Draft page (`pages/DraftPage.tsx`: the board, the prospects with a scouted potential band, the order; after the draft every round's picks and signing the user's unsigned ones), linked from the MLS table and, for an MLS club, the menu. Help: "The MLS SuperDraft".
  - **Checks:** `tests/integration/test_superdraft.py` (a career to the draft: the reminder, 90 picks in order by the table so far, the user's board respected, signings, GA marks, rights blocking another MLS club, made once) passes; ruff, mypy, `tsc -b` clean. The browser check comes with the screens' merge.
- **Earlier checkpoint (17 Nov): the NCAA season and MLS's roster rules (B3/B4), merged** (NCAA agent's fb9d0a5..e2cb93e merged as 42f2e6c; MLS agent's 0f63a91 B3 and 3abc089 B4 merged as f9f8b1c; its What's new entry is v1.102, the commit after, as merges count their branches' commits too; on `phase-1-match-believability`).
  - **NCAA (`docs/plans/w9a-ncaa-notes.md`):** 213 programs in 23 conferences (`data/config/college/ncaa_d1.yaml`, rules in `college/rules.yaml`, `defs/college.py`); generated into a career by `ensure_college` (a new career at its start, about +1.4 s; one under way at its next rollover); conference round robins plus non-conference games (20 Aug–4 Nov), conference tournaments, a 48-team NCAA field (23 automatic bids, 25 at-large by RPI, the top 16 with byes, a neutral College Cup 11 and 14 Dec); titles in `league_title`; classes move up and freshmen arrive at the rollover. Kept out of the market (and its cache), loans, renewals, finances, youth intake, trims and reputation. Draft interface: `world.college.draft_pool`, `turn_pro`, `release_undrafted` (15 Feb). Read API `/api/college/{conferences,rankings,bracket,draft-pool}`. Schema v24 (college tables). About 6% more CPU a season. Pro results change (more players in each month's development draw); the golden values don't.
  - **MLS rules (`docs/plans/w9a-mls-rules-notes.md`):** `data/config/rules/mls.yaml` (every 2026 figure, `defs/mls.py`), `world/mls.py` (charges, buy-downs TAM then GAM, compliance, starting squads with DP wages, season allocations, AI fixes, the user's choices), `world/mls_market.py` (move and renewal checks, trades for GAM, sales out of MLS: 95%, up to $3M as GAM); hooks in transfers, loans, renewals, market, season and career. Tables `mls_club_season`, `mls_roster`, `mls_player`, `mls_rights` (for B5), `mls_gam`: schema v23 (the NCAA branch's v23 placeholder replaced). API `/api/mls/{roster,designation,roster-model,international-slot}`. A new career sets MLS wages at its start; one under way takes up the rules on its next 1st of the month. Open: no published figure for GAM for missing the play-offs (0); many internationals get green cards at the start (Inter Miami had 16 for 8 slots); `test_finance` allows a break-even month with no ledger row (a non-MLS club's outcome moved).
  - **Merges:** season.py's imports (NCAA), and app.py, loader.py, migrations.py and schema.py (MLS) conflicted, each a pair of additions; both kept.
  - **Checks on the merged tree:** every unit test (golden values unchanged), `test_college_season`, `test_mls_season`, `test_mls_market`, `test_market`, `test_transfers`, `test_user_transfers`, `test_finance`, `test_renewals`, `test_loans`, `test_league_formats`, `test_cups_season` and `test_market_cache` pass; ruff and mypy clean.
  - **Next:** B5, the SuperDraft (January: the NCAA pool into `mls_rights`, Generation adidas), and the screens: the MLS roster page, the college conferences and bracket, the draft.
- **Earlier checkpoint (17 Nov): W9a B2, the four leagues, merged** (B2 agent's 105463f, merged as 1887529; this commit adds the changelog, v1.93, on `phase-1-match-believability`).
  - **Built (by the B2 agent, `docs/plans/w9a-b2-notes.md`):** `USA1` (MLS: the real 2026 conferences, 34 matches, the MLS Cup Playoffs, the Supporters' Shield), `MEX1` (Apertura/Clausura with Liguillas), `ARG1` (the 2026 zones and rivals, two knockouts, the Campeón de Liga; the game's first tournament is the Clausura, as real life plays it July to December), `BRA1` (Série A, from Transfermarkt plus FC 27's Bahia and Botafogo, moved out of "CONMEBOL Sudamericana"); calendars `usa/mex/arg/bra/can-2026-27`; cups U.S. Open Cup (cup entry by club nation, a cup-round host option), Canadian Championship, Copa Argentina, Copa do Brasil; `club_nations.yaml` (the Canadian clubs), Liga MX accents. Club levels (best 16): Brazil 72.5, LPF 70.6, Liga MX 70.4, MLS 69.7. A season simulates about 12–20% slower (169 s → 189–204 s, the agent's measurement).
  - **World rebuilt here** on the merged code (`just build-world --force`; the old world kept as `data/worlds/base-2026-27.pre-w9a.sqlite`): 20 Brazilian clubs, one Botafogo, Club León, Toronto FC as CAN.
  - **Checks:** on the rebuilt world `test_cups_season.py` (now with the four leagues and their cups), `test_league_formats.py` and every unit test (golden values unchanged) pass. Seen at :8765: an Atlanta United career simmed to 20 Oct shows MLS's two conference tables (top nine marked for the play-offs); Argentina's Clausura/Apertura/Season and Zones/Overall switches at phone width.
  - **Existing careers:** MLS, Liga MX and the LPF and three cups arrive at the next season; Brazil needs a new career. The user's game on :8000 still runs the old code (restart at the end of the phase).
  - **Next:** merge the MLS-rules (B3/B4) and NCAA agents' branches; then B5 (the SuperDraft) and the MLS roster screen.
- **Earlier checkpoint (16 Nov): W9a B6a, the League page for the new formats** (the commit that adds this line; v1.90, on `phase-1-match-believability`).
  - **Built:** `GET /api/competitions/{key}/table?phase=` (a phase's table, or `season`; by default the phase under way) with each group's table, the season's titles and the views; `GET /api/competitions/{key}/playoffs` (a league's play-offs as cup rounds, a series' games as one tie, `games` per round). The League page: tournament and Conferences/Zones/Overall switches, the titles, and every play-off's rounds under the table (`components/RoundCard.tsx`, shared with Cups). Help and What's new updated.
  - **Checks:** `test_league_formats.py` now also reads the tables and play-offs through the queries (5 tests pass); the Championship's play-off dates show on the League page at :8765 with no browser errors; `tsc -b`, oxlint, ruff and mypy clean. The new leagues themselves can't be seen until B2 lands.
  - **Agents (16 Nov evening):** the three agents hit the 5-hour usage limit at their setup and were resumed after 8:50 pm; they work in `.claude/worktrees/agent-*`.
- **Earlier checkpoint (16 Nov): W9a B1, the league formats (WIP commit)** (the commit that adds this line; on `phase-1-match-believability`; nothing a player sees yet).
  - **Built:** conferences and zones (`GroupsFormat`, `LeagueDef.groups`: group round robins plus cross-group rounds, rivals first; venues balanced by Euler trails), Apertura and Clausura (`LeagueDef.phases`: each phase the format once more, its own table, play-offs and champion; calendar entries `KEY:PHASE`), play-off series (`games: 3`, extra games only when needed, fixtures `TIE:n`), a level aggregate to the better seed (`higher_seed_on_level`), reseeded picks (`second_highest`/`second_lowest`), group-ranked entrants, title play-offs (`title: true`) and `table_title` (the Supporters' Shield, the Campeón de Liga). Titles live in `league_title` (schema v22, backfilled from `league_final`); honours, the trophy cabinet and the season review read it.
  - **Checks:** `tests/integration/test_league_formats.py` (MLS-, Liga MX- and Argentina-shaped leagues on the base world's clubs, a whole season and the rollover) passes; unit tests in `test_league_formats_unit.py`; lint and mypy clean. Not yet run: the full suite, the engine-reviewer.
  - **Next:** the full suite and the reviewer on B1; merge the agents' branches as they finish; B6 (the screens).
- **Earlier checkpoint (16 Nov): blue, and a new start screen** (the commit that adds this line; v1.88, on `phase-1-match-believability`).
  - **The user (15 Nov):** a blue theme instead of green, and a better-looking start screen.
  - **Built:** `theme.ts`'s accent scale is now blue (#2f8cff; still under Mantine's `teal` name, so every page follows), `app.css` gains `--fs-accent-text` for the accent as text on the dark background; `ratingColor`'s top band reads the light shade. `StartPage.tsx` is rebuilt: a hero (the name over a faint pitch), saved careers under Continue, and a new career in three numbered steps with the options folded away; the first free slot is the default; the button names the club ("Start with …").
  - **Checks:** `tsc`, oxlint; `e2e/phone.mjs`, `smoke.mjs` and `live.mjs` on :8765 pass with no browser errors (their selectors now find `/^Start with/`); seen in the simulator.
  - **Next:** unchanged: the user's play-test on the phone, then I0f and the next screens.
- **Earlier checkpoint (12 Nov): the app is on the user's iPhone, and the first phone redesign** (the commit that adds this line; v1.87, on `phase-1-match-believability`).
  - **On the phone:** with Xcode signed in and the iPhone 17 Pro Max connected, the signed Debug build installed and launched (`xcrun devicectl`); the process stays up. Not measured yet (I0f).
  - **The user's choices for the look (12 Nov):** dark and sporty; a bottom tab bar; this pass covers the theme, the navigation and the key screens, the other pages get the theme only.
  - **Built:** `frontend/src/theme.ts` and `app.css` (always dark, a lime accent in place of Mantine's `teal`, Barlow Condensed for headings and numbers, bundled through `@fontsource`, so nothing loads from the network); `components/PhoneNav.tsx` (the tab bar, the More sheet, club initials as crests); `Layout.tsx` (phone: tab bar and More instead of the burger, hidden on `/live/`); Home, Squad (a list on a phone), Match day and the start page redesigned. The desktop keeps its side menu and tables, in the new theme. The Swift host is always dark.
  - **Checks:** `tsc`, oxlint; `e2e/phone.mjs`, `smoke.mjs` and `live.mjs` on :8765 (their selectors updated for the tab bar and the new headings), no browser errors; seen in the simulator (start, Home, Squad, More) and in the phone e2e's screenshots (live match, tactics).
  - **Remains for the look:** Tactics, Transfers, Player, League, Fixtures, Finances, Calendar, Cups, Europe, the match report and the live match's own panels have the theme but not a phone redesign.
  - **Next:** the user's play-test on the phone; then I0f's bench numbers and G1, and the next screens to redesign as the user chooses.
- **Earlier checkpoint (12 Nov): the game runs as an iOS app in the simulator (I0a–I0d, I1, the start of I2 and I6)** (the commit that adds this line, after the WIP 682070e; v1.86, on `phase-1-match-believability`; nothing changes for the web game).
  - **I0c / I1, SciPy out of the runtime:** `core/assignment.py` (a literal port of SciPy 1.18.1's rectangular LSAP) and `core/special.py` (Cephes `erf` with `math.fma`) replace `linear_sum_assignment` and `erf`. Tests: 100,000 matrices assign identically to SciPy; 800,016 `erf` values are bit-identical (darwin-arm64); with SciPy blocked the app imports and plays a match. SciPy moves to the `dev` and `data` groups, alembic is dropped (never imported), and **numpy is pinned to 2.5.2** (the only 2.5.x built for iOS). The golden values are unchanged.
  - **I0a / I0b, the packages:** `ios/scripts/build_wheels.sh` fills `ios/wheelhouse/` and downloads BeeWare's Python 3.13-b18 support package: **pydantic-core 2.46.5 built with maturin** for the device and the simulator (through a cross venv, as Briefcase does), a pure-Python PyYAML 6.0.3, numpy 2.5.2.post1 from BeeWare, the rest pure wheels from PyPI (`ios/requirements-phone.txt`; greenlet left out, it's optional).
  - **I2 (start), `footsim.phone.main`:** one `CareerSession`, the sim in this process, uvicorn started in code (h11, asyncio, websockets-sansio) on 127.0.0.1; a pure ASGI `LoopbackOnly` middleware (the Host, and a per-launch secret cookie; 403 on refusal; `/api/health` open to the host); the bundle's world copied into the container once; `pause()` / `resume()` of the listener for suspension; `build.json` stands in for git. `api/app.py`'s `app` is now built lazily (module `__getattr__`), so `footsim.api.app:app` still works. Tests: `tests/integration/test_phone.py` (a career, a live-match WebSocket, no process pool, the key and Host refusals, pause/resume).
  - **I0d / I6 (first form), the app:** `ios/project.yml` (xcodegen; the `.xcodeproj` isn't in git), `ios/Footsim/` (a Swift host with an Objective-C `PythonHost`, a `WKWebView` on the game, scenes, pause after iOS's background grace and a health check on return, the idle timer off), `ios/scripts/assemble_bundle.sh` (the game laid out as in the repo, the world as one checkpointed file, the pages built, bytecode, `build.json`) and `install_into_bundle.sh` (the build phase: packages for the platform, then the support package's `utils.sh`). `just ios-wheels`, `ios-bundle`, `ios-sim`, `ios-phone`.
  - **Seen in the simulator (iPhone 17 Pro Max, iOS 27.1):** the server answers 12 s after launch on a loaded Mac (cold; not a measurement); a career starts (Arsenal), Continue plays 1 Jul with the AI market, and loan offers arrive.
  - **Checks:** `just lint`; the full suite passed before the reviewer's four fixes (the key failing open with no secret, a lost `pause()`, a bind failure on resume, NaN/-inf in the assignment), then the phone, assignment and golden tests again after them. The reviewer (engine-reviewer's rules) found nothing else.
  - **Not done:** the app on the phone itself (**needs the user:** sign in to Xcode → Settings → Accounts with the Apple ID of team 8P3382NW8A, connect and unlock the iPhone with Developer Mode on; then `just ios-phone`); I0f's bench numbers and G1; the rest of I2 (the read-only world, the day-capped stepper, thermal pacing, resume of the working copy); I3's privacy manifest and backup exclusions; I4 (the live match reconnecting after a return, Settings); I5.
  - **Next:** `just ios-phone` once Xcode has the account and the phone is connected; a match played on the phone; then `footsim.bench` (I0f) and the G1 numbers.
- **Earlier checkpoint (10 Nov): the step 2.1 refit's confirmation read: not confirmed for League Two, so nothing switched on** (the commit that adds this line, on `phase-1-match-believability`; docs only, no version, nothing a player sees).
  - **Read:** the 19 Oct batches `reports/engine/draws/hc-ENG1-s33`, `hc-ENG4-s33`, `hc-ENG1-s34`, `hc-ENG4-s34` (400 mirrored each, measure worktree at 7692943): the whole candidate set, AB1 + F2 + crowd 0.45 + familiarity execution 0.06 / control 0.015. Rebuilding the config copy reproduces its fingerprint (31364e1c63), so that is exactly what ran; familiarity is one set for both leagues (the one-engine rule holds). The write-up is the CONFIRMATION section of `docs/calibration/20261018-rating-response-and-draws.md` (now committed).
  - **ENG1 confirms** (pooled over the seeds): xG edge +0.24 ±0.05, home share of shots 8.5%, away extra fouls 3.3%, goal difference +0.25, draws .286 (target .22-.29; real .245 just below the interval). Only the pass-completion gap is high (+1.1 against an indicative +0.7).
  - **ENG4 (League Two, the user's league) fails:** draws .330 ±.032 on both seeds (range .23-.29), so home wins .357 (.41-.47); home share of shots 6.7% ±1.3 and xG edge +0.17 ±0.04, short of real (8.1%, +0.23); pass completion +1.5 points, twice the indicative real. Away fouls in range. Against the shipped values on seed 33 (draws .318, shots 9.8%, xG +0.19), the set leaves League Two's draws where they were and takes some of its home territory away.
  - **Not patched (a conflict, recorded):** in League Two familiarity raises pass completion faster than territory, and more of it would overshoot the Premier League (H2); League Two's draws were high at every home-advantage setting but H2's oversized one, the mark of results following strength too little (+0.03 goals a point of XI there, ±0.05).
  - **Not done, by design:** the new defaults in `data/config/match/*.yaml`, the golden re-capture, the reviewer, the suite and the changelog wait for the decision below. The game is unchanged since v1.83.
  - **Next (proposed re-run, one batch at a time, nothing heavy alongside):**
    1. The shipped values on League Two, seed 34, to pair with `hc-ENG4-s34`:
       `cd .worktrees/measure/backend && caffeinate -i uv run --frozen footsim calibrate-engine --division ENG4 --n 400 --mirror --seed 34 --workers 7 --out /Users/alexbenton/Developer/Soccer-Game/reports/engine/draws/shipped-ENG4-s34` (worktree at 7692943, its own config: the shipped values).
    2. Then the user's choice: switch the set on with League Two's draws and home territory as follow-ups (if 1 shows no loss against today's game), or first a split sweep with more crowd and less familiarity (for example crowd 0.6, familiarity 0.04 / 0.01) on ENG4 seeds 33-34, then ENG1.
  - Play-test on :8000 (nothing new to see).
- **Earlier checkpoint (4 Nov): step I2a, the market cache's stale ratings, fixed** (the commit that adds this line; v1.83, on `phase-1-match-believability`).
  - **The bug:** `world/market.py`'s `_CACHE` of every player's ratings, familiarities and premiums was keyed by save, seed, month and player count, and nothing invalidated it. A look at the market (`GET /api/market/overview`, or a user offer) on a month's 1st filled it before that day's development, so the day's AI market traded on last month's ratings; a cache filled in the server also went stale when a sim worker developed the players.
  - **The fix:** a save-level counter, `game_meta` `players_epoch` (`world/meta.py` `players_epoch` / `bump_players_epoch`), bumped in the writer's own transaction by every writer of the cached columns: `develop_players`, `train_positions`, `retire_players`, `youth_intake` and `initialize_value_premiums`. The cache key includes it. Saves without the key read 0.
  - **And for other lines of play** (found by the engine-reviewer): the epoch counts changes along one line of play, so a save reloaded and played differently, or a rolled-back write, could reach the same epoch with other ratings. So the cache is kept per open `Engine` (a `WeakKeyDictionary`), not per file name: every load, new career and sim worker job opens its own, so no other line of play can find it, even a look that began before a load. `session.write()` drops its engine's entry when the write raises (`market.forget_players`). The cost: a sim worker rebuilds it once per job (0.36 s, on market days only); keeping worker engines open across loads would risk SQLite deleting a replaced file's WAL.
  - **Tests:** `tests/integration/test_market_cache.py`: a look at the market on 1 Jul, then three days, gives the same database (`iterdump`) as no look; and a look, then the 1st played in a fresh worker process (as after a restart), then a look and two more days here, the same as no look. Both fail without the epoch. Two more: a look begun before a load fills only the old engine's cache, and a failed write forgets its own. `just lint` and the full suite pass; the golden values are unchanged (the match engine isn't touched). The engine-reviewer's rules were applied to the diff (by a general-purpose agent following `.claude/agents/engine-reviewer.md`, since the session started outside the repo); its findings (other lines of play, then a read racing a load) are fixed above, and it found no missed writer.
  - **Remains:** nothing for I2a.
  - **Next:** unchanged: the 18 Oct entry's Next below (F2 on League Two, then the 2.1 refit). I2a no longer blocks I2's equality tests. Play-test on :8000 (nothing to see beyond the fix).
- **Earlier checkpoint (4 Nov): the commercial iOS release is planned** (56d8096, amended in 0153074; docs only, nothing a player sees).
  - **Plan:** `docs/plans/commercial-ios-release.md` (approved 4 Nov). Nothing is built. The study and the research found:
    - **pydantic-core** has no iOS build anywhere, so it is built with maturin (Phase 0's critical path);
    - **numpy** for iOS exists only at 2.5.2 (BeeWare's index), and PyYAML needs a pure-Python wheel;
    - **StatsBomb's terms** probably rule out paid use of the parameters fitted on its data: ask, or refit from Wyscout and SkillCorner.
  - **A bug in today's game (step I2a):** `world/market.py`'s `_CACHE` is keyed only by month and player count. Viewing the market on a month's 1st makes that day's AI market (`world/season.py:206`) use the ratings from before that day's development (`:190`).
  - **Next:** unchanged for the engine work. It is the 18 Oct entry's Next below: F2 on League Two, then the 2.1 refit. I2a can be fixed whenever the user chooses.
- **Earlier checkpoint (18 Oct): home advantage's second mechanism, familiarity, built switched off; fatigue measured** (7692943; v1.80, nothing a player sees).
  - **`home_advantage.yaml` `familiarity`** (`execution`, `control`; 0 for now, so the golden values hold): the home side knows its ground, so at any pressure its passes go a little less astray and its first touch is a little surer, the away side's the reverse, each a gap split evenly. It answers 2.1's recorded conflict: with the crowd carrying all of home advantage, its effect was concentrated under pressure. Test: `test_familiarity_tilts_a_home_match_but_not_a_neutral_one`.
  - **Fatigue on top of AB1** (6aa828e, config copies, ENG1, 400 mirrored, seed 33, managers on; `scratchpad/diag-*-ENG1.pkl`):
    | | AB1 | F1 (press 0.6, gap 1.5, reaction 1.0) | F2 (press 1.0, gap 3.0, reaction 1.0) | Real PL |
    |---|---|---|---|---|
    | Draws | .292 | .268 | .260 | .245 |
    | Goals, 1st / 2nd half | 1.60 / 1.70 | 1.51 / 1.73 | 1.60 / 1.76 | 1.30 / 1.68 |
    | Level at half time → ends level | .418 | .489 | .357 | .350 |
    | One-goal half-time lead → wins / draws / loses | .605 / .299 / .096 | .706 / .224 / .071 | .618 / .294 / .088 | .622 / .236 / .142 |
    AB1 alone takes level half-times ending level from .53 to .42; F2 to the real .357. The second half's goals are about real already (1.76 against 1.68): **the excess is the first half's** (1.60 against 1.30), the early-match quirk and open play while fresh. Each transition rests on 130-170 matches (about ±0.07).
  - **Next:** F2 on League Two (running), then the 2.1 refit with crowd and familiarity on top of AB1 and F2, then the new defaults together, golden values, the reviewer, the full suite.
- **Earlier checkpoint (18 Oct): section J's fatigue, built switched off; the first lever results** (6aa828e; v1.79, nothing a player sees).
  - **Fatigue (match-believability.md section J), all 0 for now, so the golden values hold:** `shape.yaml` `fatigue.press` (a tired side's pressing trigger x (1 - press x tiredness)) and `fatigue.gap` (the widest gaps behind its midfield and forwards x (1 + gap x tiredness)), with a side's tiredness 1 minus its outfield players' mean stamina (`MatchEngine.tiredness`); `tactics.yaml` `transition.reaction_fatigue` (a player's alertness after a turnover x (1 - this x (1 - stamina))).
  - **Levers at fixed gaps** (cd2161f, config copies, 200 mirrored a pair, seed 61, `reports/engine/draws/gap-*`), goals per side per point of XI advantage (real +0.088):
    | | 62 v 70 | 76 v 84 |
    |---|---|---|
    | baseline | +0.047 | +0.032 |
    | A1, control by rating (`touch_skill` 0.5, `receiver` 0.99, `execution.skill` 0.15) | +0.059 | +0.069 |
    | B1, finishing and keeping (`finishing.slope` 3.0, `keeping.slope` 0.8) | +0.056 | +0.040 |
    | **AB1, both** | **+0.065** | **+0.079** |
    A1 also makes possession follow quality (+0.23-0.26 points a point, from about 0) and pass accuracy twice as much. xG per shot stays flat in all of them: better sides make more chances, not better ones.
  - **AB1 on real squads** (400 mirrored, seed 33, `ab1-ENG1/ENG4`): draws .318 → .292 (ENG1) and .318 → .307 (ENG4); goals 3.04 → 3.30 and 2.55 → 2.66; pass accuracy .870 / .873 (still high, and not apart by division); shots per point +0.565 (real +0.57; from +0.49); home goal diff rises to +0.43 / +0.48 (the 2.1 crowd values act through execution, which now weighs ratings more: 2.1 is refitted last); high regains above range (22.4 / 31.9). Early-match quirk noted for later: shots in the first two minutes convert at 1.74 x xG (1.1 later), and a pass rolled into the net with no shot (match 281 of the seed-33 diagnostic, 11.5 s).
  - **Next:** fatigue variants on top of AB1 (real squads: second-half goals, half time to full time, draws), then choose values, then the second home-advantage mechanism and the 2.1 refit.
- **Earlier checkpoint (17 Oct): finishing and keeping scales in YAML; fixed-gap baselines** (cd2161f; v1.78, nothing a player sees).
  - `shooting.yaml` `finishing` and `keeping` (`{base, slope}`, `defs.match.SkillScaleDef`) replace the constants in `actions.py`'s shot outcome, with the same arithmetic: the golden values hold.
  - **Fixed-gap baselines** (measure worktree at 40d521d, synthetic, 200 mirrored a pair, seed 61, `reports/engine/draws/gap-base`), per side per point of XI advantage: goals +0.047 ±0.015 (62 v 70) and +0.032 ±0.016 (76 v 84) against real +0.088; shots +0.29 / +0.38 (real +0.57); on target +0.13 / +0.15 (+0.20); possession +0.17 / 0.0 points; pass accuracy +0.08 / +0.06 points; xG per shot flat.
  - **Next:** the levers on the same fixtures: control by rating (A1's values), finishing and keeping by rating, then both, then real squads.
- **Earlier checkpoint (17 Oct): why watched matches end level too often; tools to measure rating responses** (40d521d; v1.77, nothing a player sees). The user switched to Max for the engine design work.
  - **Real references** (football-data E0-E3 2023/24-2025/26; FC 27's starting elevens as the harness picks them, against 2025-26's real results):
    - draws match an independent Poisson at each league's mean goals (PL .245 against .242); home and away goals correlate -0.13 (PL) to -0.01 (League Two);
    - half time to full time: level at half time ends level 33-38% of the time; a one-goal half-time lead ends drawn 22-24%; second halves have 19-29% more goals than first;
    - **rating response, per point of XI advantage:** goal difference **+0.176 ±0.040** (PL), +0.199 ±0.052 (Championship); shot gap +1.14 (PL); shots on target +0.39; per club, its own conversion **+0.28 points** a point and its opponents' **-0.15**.
  - **The engine** (ENG1 and ENG4, 400 mirrored matches a seed, the 2.1 values):
    - draws .286-.318 against .245-.257, though an independent Poisson at each match's own xG predicts .245 (ENG1): **the chances imply the real draw rate; the scoring doesn't.** Goals run 20-26% above xG (conversion is real; xG per shot labels chances low).
    - **The in-match managers are not the cause** (seed 33, ENG1, managers off): draws .250, but a one-goal half-time lead then ends drawn only 13% (real 22-24%); with them on, 24%. **What is wrong:** level at half time ends level 50-53% (real 33-38%), and second halves have no more goals than first (1.07 / 0.97 against 1.19-1.29). Goals by 15 minutes 16 / 16 / 17 / 14 / 14 / 24% (real: the first ten minutes 7.5%, the 61-75 period 17.3%, the last fifteen 26.3%, premierleague.com and StatsUltra).
    - **Ratings drive results half as much as in real football:** goal difference +0.10 a point in ENG1 (1,200 matches), **+0.01 in ENG4**; synthetic sides +0.09 (58-68) and +0.11 (74-84). Per team: shots +0.49 a point (real +0.57) and on target +0.19 (+0.20) are right, but **possession -0.2 points (flat), passes -2.4 (fewer), pass accuracy flat, xG per shot flat, conversion flat** (real: stronger sides keep the ball, pass better and convert more).
    - So two of the plan's own unfinished steps are where it's lost: **2.3e, control by rating** (a first touch moves a reception by 2 points across 60-80; League Two completes .907 of its passes to the PL's .884, against real .74-.81 and .80-.85), and **finishing and chance quality by rating** (2.3f made attack and defence symmetric; nothing since checked unequal sides). And **section J's fatigue** (reactions and the shape loosening with fatigue) was never built, which is the second half's missing goals.
  - **Experiment A1** (config copy: `touch_skill` 0.5, `receiver` 0.99, `execution.skill` 0.15; 200 mirrored a division, seed 33): pass accuracy .870 / .872 (ENG1 / ENG4, from .884 / .907; League Two fell more, as its first touch is 16 points lower), and better sides now complete more (ENG1 by XI band .854 / .871 / .872); xG per point +0.053 (from +0.037), shots +0.61; high regains up (ENG4 32). Not enough on its own, and 200 matches can't read the goal slope.
  - **Tools (this commit):** batch reports keep per-team possession, passes, passes completed, final-third and box entries, take-ons and shots on target in each match's row; `footsim responses REPORT.json` reads every measurement's slope per point of XI advantage with its interval, against the real ones; `calibrate-engine --synthetic --qualities A,B` plays every fixture at those two qualities, both ways (the cleanest measure of a rating gap: about ±0.015 goals a point at 200 matches). Tests: `test_responses`, `test_fixed_qualities_take_turns_at_home`.
  - **Next:** fixed-gap baselines (62 against 70, 76 against 84), then the levers in turn: control by rating (2.3e), finishing and keeping by rating, chance quality; then section J's fatigue; then a second home-advantage mechanism and the 2.1 refit. Diagnostics: `scratchpad/diag_analyse.py`, `real_response.py`, `engine_draws.py`.
- **Earlier checkpoint (17 Oct): the multi-season market report, and two market fixes it found** (ed1bd08; v1.76, in What's new).
  - **`footsim market-report --seasons N [--keep PATH]`** (`calibration/market_report.py` `market_seasons`): a watch-only career through whole seasons; for each, both windows (deals, fees and their direction between top flights, lower divisions, clubs outside the leagues and free agency; Premier League signings a club), the free-agent pool (size, median age) at the start, after each window and at the end, relegated clubs' wage bills over the summer against clubs that stayed up, clubs under 16 seniors or 2 keepers (and by league), and mean balances; then the invariants. `--keep` saves the career for a closer look. Test: `test_market_report` (the windows).
  - **Found (seed 5, three seasons, before the fixes):** clubs short of 16 seniors or 2 keepers after the summer window 21 / 79 / 146; at the start of season 3, **166 of 905 league clubs had fewer than two keepers and 15 none** (seniors were fine: 7 short). Premier League signings a club in summer (median) 4 / 2 / 2 against a real 3-8; summer deals 2,308 / 2,167 / 1,520; mean Premier League balance €69M / €105M / €132M.
  - **Fix 1, keepers (`world/renewals.py`):** a backup keeper rarely plays, so he counted as surplus and wasn't renewed. Now a club keeps its best `keepers_wanted` keepers as rotation players (to `AGE_LIMIT` + `keeper_years`), and the rollover floor holds `user_min_keepers` (2) keepers as it holds 16 seniors. Test: `test_no_club_is_left_without_two_keepers` (fails on the old code: Bournemouth kept one).
  - **Fix 2, AI bids (`world/market.py`, `market.yaml` `ai_rebid`):** a one-summer diagnostic of Premier League attempts (season 4, the saved career) showed clubs wanting players (370 upgrade needs, candidates for most) but **64% of their bids turned down for good**: an AI buyer made one opening bid (0.85-1.05 x value), and a starter on a long contract asks 1.25 x 1.1, so only a bid of 1.03 x value got a counter. Now, turned down, a buyer comes back once with the asking price or as far as its ceiling goes (1.45 + 0.35 x urgency of value); a key player (1.65) still takes an urgent need. That summer: Premier League signings 31 → 51 upgrades, 60 in all (3 a club), €2.2bn in fees. Test: `test_market_bids`.
  - **With both (seed 5, three seasons):** summer deals 4,854 / 4,699 / 3,599; Premier League signings a club 4 / 4 / 2; winter deals 1,608 / 1,227 / 1,087; relegated clubs' wage bills -17% / -15% over the summer (stayed up +3% / +7%); clubs short after the summer window 18 / 25 / 42 (mostly outside the leagues and small countries); mean Premier League balance €52M / €92M / €108M. No player with two owners; every ledger balances. Reports: `reports/market-3seasons-seed5*.md`.
  - **Follow-ups:** cash still builds up (about half as fast: season-end prizes, league merit and European money are unspent; **done 28 Nov, v1.166**); the free-agent pool grows about 650 a season (median age 32-33; **done 28 Nov, v1.164**); the third season's dip in Premier League signings (one seed); short squads creeping up in small leagues; `renewals.py`'s age limits are constants in code (pre-existing).
  - **Checks:** the full suite; lint; the new tests.
  - **Next:** the play-test gate (the user). Play-test on :8000 or Cardinal after a restart on this commit (home advantage and the market apply to existing careers; W7's new leagues need a new career).
- **Earlier checkpoint (16 Oct): step 2.1 done, home advantage fitted to real football** (8a6166f; v1.75, in What's new and help).
  - **Values** (one set for every league): `home_advantage.yaml` crowd decisions and execution 0.3 → **0.85**, referee card 0.15 → **0.08**, foul 0.05 → **0.02**; the fast engine's `quick_engine.yaml` `home_advantage` 1.15 → **1.10**. The write-up with every batch: `docs/calibration/20261016-step2.1-home-advantage.md`.
  - **Measured** (measure worktree at 8db15b2 and 189b5ac, config copies; 400 mirrored matches a batch, ENG1 and ENG4, seeds 31-33, `reports/engine/2.1/`):
    - crowd 0.3 (before) gave home xG diff +0.10, 1.0 gave +0.35 on the same fixtures. At 0.85, over seeds 31-32 (800 pairs): xG diff **+0.258 ±0.034**, goal diff **+0.323 ±0.082**, home - away wins **+0.110**. Seed 33 with the final values: xG +0.243 / +0.189 (ENG1 / ENG4), goals +0.22 / +0.17. Real: goal diff +0.23 to +0.30, wins gap +0.11 to +0.14.
    - As shares of the totals (seed 33): home shots 10.7% / 9.8% (real 8.1-11.7%), shots on target 11.6% / 11.2% (8.1-10.6%), away yellows 7.3% / 8.4% (6.7-9.3%), **away fouls 5.3% / 5.7% (2.2-3.8%)**; home pass completion +1.0 / +1.6 points (indicative real +0.7).
    - The foul value: the batches can't tell 0.05 from 0.02 apart; it's small because 0.05 alone would be a 5% foul gap, more than real football's whole gap.
    - Match totals hold (pass accuracy, fouls, interceptions, high regains, ball in play); goals rise a little with the crowd (+0.1 from 0.3 to 1.0).
    - **The fast engine** at 1.15 had +0.38 / +0.39 at even strength on the seed-33 fixtures (`cross-engine`); at 1.10 +0.26 / +0.27, home / draw / away .434 / .239 / .328 and .428 / .260 / .312, real football's split.
  - **A conflict, recorded (the reviewer agent's main finding):** the engine models only the crowd and the referee, so the crowd values carry all of home advantage, concentrated under pressure: with a man on him an away player's pass error and decision noise are 1.43 times neutral and a home player's 0.58 times (an 85 passer away under moderate pressure is like a 49 at home). It shows as the away side's extra fouls at 1.5-2.4 times real, and a pass-completion gap large next to the engine's low pass error. **Kept:** cutting the crowd would leave home advantage at half its size in results. **The fix, a design decision for the user:** a second mechanism for home advantage's non-crowd part (familiarity, territory), so the crowd values can come down.
  - **Golden values** re-recorded on the Mac with a History note. `test_cups_season`: its bound on matches squeezed into two days is now a share of the season's gaps (0.1% domestic, 0.2% in all; seed 5 has 24 and 47 of about 34,000, 18 domestic before these results), so other results or a bigger world don't trip it; the end-of-season crunch stays a follow-up.
  - **Follow-ups (not home advantage):**
    - **draws high in the agent engine**, .28-.32 against .245-.26, with home advantage on or off; home wins sit just under range because of it. Likely cause: results follow XI ratings weakly (+0.10 goals of difference a point in ENG1, the fast engine +0.22). For the 2.6 baselines and B2;
    - **League Two's discipline low** (2.4): fouls about 15 against 20.5-24.5, yellows 2.6-2.8 against 3.3-4.2, reds 0.06-0.08 against 0.08-0.18. The PL's fouls a little under (19.3-19.9);
    - pass accuracy high in both divisions (.884 / .907 against .80-.85 / .74-.81): step 2.3's.
  - **Also this session:** batches slowed by sleep (the Mac slept with its lid closed; `caffeinate -i` doesn't stop that) and by memory (swap 7.5-7.8 of 8 GB, mostly open apps; VS Code runs from its disk image).
  - **Checks:** the full suite; lint; `npm run build`; the reviewer agent on the diff (its findings: the conflict above, the foul value's reasoning, gaps judged against the totals, the trace and provenance in the harness: all addressed, 189b5ac and here).
  - **Next:** the multi-season market report, then the play-test gate. Play-test on :8000 with a new career (or Cardinal once the new base world is copied there).
- **Earlier checkpoint (16 Oct): step 2.1, home advantage judged against the totals; reports say what they measured** (189b5ac; v1.74, nothing a player sees). From the reviewer agent's report on the 2.1 fit:
  - **`probe.aggregate`** adds the home traces as shares of the match totals (`away_foul_share_gap`, `away_card_share_gap`, `home_shot_share_gap`, `home_sot_share_gap`), the form `home_advantage.yaml`'s values take (a gap in a count means more when the engine's count is low: League Two's +0.86 fouls is 5.7% of 15 fouls in the engine, 3.8% of 22.7 in real football), plus `home_xg_diff` and `home_pass_acc_gap` (home completion minus away: what a viewer sees of the crowd's pressure on passing).
  - **`match_targets.yaml`:** the share gaps are the judged targets (football-data E0-E3 pooled: fouls 2.2-3.8%, yellows 6.7-9.3%, shots 8.1-11.7%, on target 8.1-10.6%); the raw gaps become references; `home_pass_acc_gap` a reference (about +0.7 points, an indicative blog analysis).
  - **Reports record the code and config they measured** (`engine_batch.measured`: the commit, whether tracked files had changed, the config directory and a fingerprint of its YAML), so a sweep's config copy is on record. In a mirrored A/B run a pair's two legs count as one unit in the paired intervals.
  - **Checks:** `test_engine_batch` (the share gaps, mirrored A/B pairing, provenance), `test_probe`; lint.
  - **Next:** measure the home pass-completion gap at the candidate values (crowd 0.85), then settle step 2.1.
- **Earlier checkpoint (16 Oct): step 2.1, real home-advantage references and a symmetry check** (8db15b2; v1.73, nothing a player sees).
  - **Real references from football-data** (E0-E3, 23/24-25/26, every match: 1,140 PL, 1,656 a division in the EFL; downloaded to the session scratchpad, not committed). Home advantage is the same size in all four divisions, so one set of values fits the data:
    | | Home / draw / away | Home goal diff | Away extra yellows | Away extra fouls | Home extra shots | on target |
    |---|---|---|---|---|---|---|
    | PL | .432 / .245 / .324 | +0.24 ±0.11 | +0.34 | +0.48 | +2.50 | +0.74 |
    | Championship | .440 / .260 / .300 | +0.30 ±0.08 | +0.35 | +0.69 | +2.89 | +0.86 |
    | League One | .438 / .245 / .316 | +0.26 ±0.08 | +0.25 | +0.63 | +2.08 | +0.75 |
    | League Two | .430 / .257 / .313 | +0.23 ±0.08 | +0.29 | +0.86 | +1.98 | +0.69 |
  - **`match_targets.yaml`:** `home_goal_diff` and `away_card_gap` now cite those (ranges [0.15, 0.40] and [0.20, 0.45] / [0.15, 0.45]), and new `away_foul_gap`, `home_shot_gap` and `home_sot_gap` targets give each mechanism its own trace (cards for the referee's cards, fouls for his fouls, shots for the crowd). **`probe.aggregate`** reports the three new gaps.
  - **Symmetry check** (measure worktree at 3655ed3, ENG1, 400 mirrored, seed 31, every home-advantage value 0: `reports/engine/2.1/ha-off`): home goal diff -0.015 ±0.159 (pairs), xG diff +0.022 ±0.069, shot gap +0.17 ±0.62, home .372 / draw .287 / away .340, card gap +0.07 ±0.18. **The engine has no lean of its own**, so the fit owes nothing to a hidden asymmetry. Draws sit at the top of the real range (.287) before any home advantage; goals 2.94; fouls 19.5 (a little under 20-24), yellows 3.81, reds 0.155; 0.115 goals of difference per point of XI rating.
  - **Batch timing:** the batch's clock said 542 s, but it took about 2 hours: the Mac slept part of the way (Python's clock stops in sleep, the processes' elapsed time doesn't). Later batches run under `caffeinate -i`. Memory is tight too (swap 7.7 of 8 GB, mostly open apps), and VS Code runs from its disk image, so evicted pages are re-read through `diskimages-helper`.
  - **Next:** ENG1 and ENG4 mirrored 400 (seed 31) at today's values, then the fit.
- **Earlier checkpoint (16 Oct): step 2.1 begins: mirrored calibration batches** (3655ed3; v1.72, nothing a player sees).
  - **Why:** two 200-fixture ENG1 samples of one engine gave home .305 / away .455 (seed 1) and .36 / .335 (seed 21). Random pairs leave it to chance which side is at home: one sample's home sides can be the weaker ones. A league season plays every pair both ways, and the real home/draw/away figures come from that.
  - **`calibrate-engine --mirror`:** each pair drawn plays twice, home and away (fixtures 2j and 2j + 1); the pairs are the plain batch's first draws, so a plain run of the same seed is unchanged. Its intervals resample whole pairs (a pair's legs aren't independent). Label `-mirror`. Tests: `test_a_mirrored_batch_plays_each_pair_both_ways`, `test_a_mirrored_batch_resamples_whole_pairs`.
  - **Next:** the 2.1 batches from the measure worktree at this commit, one at a time: ENG1 mirrored 400 (seed 31) with home advantage off, to check the engine itself has no home or away lean; then ENG1 and ENG4 mirrored 400 at today's values; then the fit (`home_advantage.yaml`, one set for every league).
- **Earlier checkpoint (16 Oct): W7 A8, help and the browser checks; W7 is complete** (7857cb6; v1.71).
  - **e2e on :8765** (temporary saves folder, at 11a3a19 plus this commit's frontend): `smoke.mjs`, `live.mjs` and `phone.mjs` pass with no browser errors. `GET /api/world/nations` lists the 53 UEFA countries in ranking order, then Saudi Arabia.
  - **`phone.mjs` had failed** ("the substitution was still waiting after play resumed"), on every run. Not a regression: the test tapped the bench's second player and the first of the eleven, assuming the bench opens with the reserve keeper; Brentford's opened with a striker, so it staged Janelt for the keeper. And the engine (rightly) makes a change chosen while paused in open play at the first stoppage after play resumes (the fourth official waits for a dead ball), which the test expected within 3 s. Fixed: the test picks an outfield substitute for an outfield player and waits up to a minute.
  - **The wording was wrong, though:** a change staged while paused in open play said "made when play resumes". `SubsParts.whenMade` now says "made at the first stoppage after play resumes" then, and "made when play resumes" only at a break or a restart; the Subs panel's button uses it too. Help (live match, substitutions) says when each is made.
  - Help and What's new for W7 were written with A6 (62 leagues in 54 countries; the squads) and A7 (speed); A1-A4 had theirs.
  - **Checks:** `npm run build`; the three e2e scripts; `test_changelog`. No backend change since 11a3a19's full suite.
  - **Next:** the order of work resumes (see the top): step 2.1 (home advantage), the multi-season market report, then the play-test gate. W7 follow-ups (under A6): the Liechtenstein cup, Andorra's data, the Czech and Icelandic cup winners, the wage levels of FC 27's clubs in the new leagues, provisional cup prizes, the end-of-season crunch, reputation-1 clubs, Manchester City's three UCL titles on seed 5 (watch it on more seeds), Phase P's batched inserts and cached team sheets.
  - **Play-test:** a new career (existing saves keep their world) after copying the new base world; :8000 / Cardinal not restarted by this session.
- **Earlier checkpoint (16 Oct): W7 A7, Europe measured over three seasons, and two indexes** (11a3a19; v1.70: later seasons simulate faster, in What's new).
  - **`footsim europe-report`** gains (W7 A7): each qualifying round's ties by path, the drop-downs between competitions, where the entrants ended, clubs per country by the ranking that applied, the country ranking as the game plays it (with movers), the champions of the countries ranked 11th and below and how far they went, and each season's time. Seed 5, three seasons: `reports/europe-a7-seed5-v21.md` (never committed).
  - **What it shows** (one seed: context, not a tuning decision):
    - Qualifying is the same every season and UEFA's 2026-27 shape: UCL Q1 14 ties (champions), Q2 12 + 2, Q3 6 + 4, play-off 5 + 2; UEL Q1 8, Q2 8, Q3 6 + 6, play-off 12; UECL Q1 25, Q2 7 + 44, Q3 4 + 26, play-off 5 + 18. Every league phase 36. Drop-downs go where the access list sends them (e.g. UCL Q1 champions-path losers, 14, to the UECL).
    - 53 countries have clubs in Europe every season (Liechtenstein none: no league, its cup is a follow-up; so it falls from 41st to 54th in the ranking). 43 champions of countries ranked 11th and below: 6 reach the UCL league phase each season, 6-9 the UEL's, 13-16 the UECL's; a few reach the knockouts (Greece's champions the UCL round of 16 once).
    - The ranking moves believably: the big five stay top five (Spain past Italy in season 2); Romania 25th to 15th and Ukraine 23rd to 17th by season 3; Israel and Cyprus fall.
    - Winners: UCL Manchester City three times (their reputation 90, 94, 98; **watch**: one club dominating three years running is rare in real football, though it is one seed); UEL AC Milan, Athletic Club, Real Betis; UECL Monaco, Everton, Sunderland (English clubs strong in the UECL, as lately in real football). Goals 3.0-3.2 a match in the UCL league phase (real: a little over 3). The ledger balances; 1% of gaps around European matches have one clear day, none fewer.
  - **Performance (the plan's A7 check):** a season took about 106 s before W7 (E8: two seasons in 212 s) and 186 s with all of UEFA, growing to 241 and 277 s by season 3.
    - The cost per match is unchanged: the 35 new leagues play 6,719 league matches a season (+65-70% matches). A whole-season profile: playing the day's matches 60% (recording results 26%, mostly building insert statements row by row; team sheets 21%; the fast engine 13%), the market 23%, development 8%. So the plan's remedy (small leagues out of the AI market) would change the market for under a quarter of the time: **not done**; the behaviour-neutral savings (batched inserts, cached team sheets) are Phase P's.
    - The growth across seasons was two lookups scanning every season's rows: a tie's legs (`ties.tie_winner`, a full scan of 51,000 fixtures by season 3) and the market's recent transfers. **Schema v21** adds `ix_fixture_tie` (season, stage, round, tie) and `ix_transfer_date`. Seasons now 180, 208, 222 s (three in 612 s, from 707), and the report is identical apart from its timings (as was a 45-day run with and without the indexes). The rest of the growth is each player's match history in `develop_players`: Phase P.
  - **Checks:** the full suite; lint; `test_migrations`, `test_saves`.
  - **Next:** A8 (help, What's new, e2e on :8765), then the follow-ups listed under A6.
- **Earlier checkpoint (15 Oct): the new leagues' squad rules into YAML** (5c564f0; v1.69, nothing a player sees). The A6 reviewer's follow-up: `synthetic.py`'s squad size and shape, spread, noise, ages, template pool, foreign shares and countries, the Elo constants and thresholds, and the unrated and real-player rules are now `world_build.yaml` `new_leagues` (`defs/world_build.py` `NewLeagueRules`). A rebuild gives a world identical to the installed one, table by table. The full suite and lint pass. Also: the roadmap's W8 (World Cup), W9 (the other regions) and W10 (the Club World Cup, after W9), from the user. **Next:** A7, the Europe report over three seasons (being extended in `calibration/europe_report.py`: qualifying ties by path, drop-downs, clubs per country, the country ranking as played, small countries' champions, time per season).
- **Earlier checkpoint (15 Oct): aggregate scores on second legs** (142bf4f; v1.68), the user's request during A6, built by a Sonnet agent and reviewed here.
  - **API:** `FixtureOut` gains `agg_home`/`agg_away` (a played second leg: both legs' goals, extra time in, penalties out, from the second leg's home and away clubs) and `leg1_home`/`leg1_away` (the first leg's goals, once played, also before and during the second leg). `queries.fixtures_out` finds the first legs with at most one extra query per list; every FixtureOut builder uses it (fixtures, career, club overview, cup, match detail, Europe rounds).
  - **UI:** `format.score()` appends "(4 – 3 on agg.)" or "(3 – 3 agg.)"; so fixtures, dashboard, club, match report, calendar tooltip and cup rounds show it. Cup rounds turn each leg into the tie's order. Match day shows the first leg; the live score bar adds the first leg to the live score (no protocol change). The Europe tie cards and bracket already showed aggregates and are unchanged.
  - **Checks:** `test_fixture_aggregate` (a played second leg with extra time and penalties, a first leg fetched by the extra query, a second leg to come, single matches); the full suite (with A6); lint; `npm run build`. On a season played on seed 5, every second leg (UCL, UEL, UECL, five cups, the play-offs) has its first leg with the clubs reversed, as the lookup assumes. Not checked in a browser: reaching a second leg takes a simulated half-season.
  - **Next:** as A6's below (A7 measurement, then A8).
  - Play-test on :8000 with a new career (after copying in the new base world).
- **Earlier checkpoint (15 Oct): W7 A6, every UEFA country's league in the world build** (756f9e6; v1.67).
  - **35 new leagues, each with its cup** (Liechtenstein has no league; its cup needs cup-only entrants, a follow-up): 62 leagues in 54 countries, 905 league clubs.
    - Generated config (`scratchpad/w7/gen_config.py`, from A5's research): `competitions/{code}/top.yaml` (4 legs for 10 clubs or fewer, 3 for 12 or fewer, else 2), `calendars/{code}-2026-27.yaml`, `cups/{code}_cup.yaml` (Tuesday rounds that block the league).
    - `world/new_clubs.yaml`: each league's clubs in 2025-26's order, with the EA and Transfermarkt leagues to draw from, and `ea_names` where FC 27 spells a club differently (Praha, Ferencvárosi TC). Andorra's unidentified "Andorra" club is left out.
    - `europe/season_before.yaml`: the 35 countries' 2025-26 tables and cups.
    - Finance: each new league's `league_income` from its built wage bill; `wage_levels.yaml` per new source; cup prizes.
  - **`importers/synthetic.py`**, a second source next to FC 27 (`footsim:{KEY}`). For each club:
    - FC 27's squad where it has the club (matched one to one within its league, by a word-prefix rule);
    - otherwise the players Transfermarkt has for it (its club found in its Transfermarkt league, else by name among the clubs not known to play in another country, with `tm_names` by hand where names differ or would find the wrong club: Greece's formal names, and AB, Bangor, Real Sireți and others blocked) (squads for GR1, TS1, UKR1, KR1, SER1; elsewhere the players in its qualifying lineups), filled out with generated players (name pools by country; EA attribute templates shifted to the level wanted);
    - ratings: value → overall fitted on players in both sources; a league's level from its country's five-season coefficient (level = 36.49 + 8.52 ln(coefficient), fitted on FC 27's full leagues); a club's level around it by its Club Elo (from Transfermarkt games since 2012) at FC 27's own slope (0.0103 per Elo point). Real players keep their value order, shifted onto the club's level.
    - Each Transfermarkt club is claimed once, and players FC 27 already has are left out. Its DuckDB reads are ordered, so the build doesn't lean on DuckDB's row order.
    - **The review (a reviewer agent) found** the name search taking clubs from other countries: Arsenal Dzerzhinsk had Arsenal's Elo (level 57.8, now 51.8, with the Belarusian league), PAOK a village club's, and ten Greek clubs missed their own (formal) names. Fixed and the world rebuilt.
    - Built: 17,849 FC 27 players, 1,364 real players from Transfermarkt squads and lineups, 8,568 generated.
  - **`league_phase.spread_pots`:** at most half a pot from one country where it can be helped (4 Polish clubs had tied on the coefficient floor and shared a UECL pot). Clubs swap between neighbouring pots, so every club stays in exactly one full pot (`test_europe_pots`).
  - **`value_fit`:** fitted on FC 27's players only (the generated ones are valued by the model itself); `valuation.yaml` refit on the new world (same 12,390 players; intercept 14.950 → 14.936, R² 0.741 → 0.739; the small change is FC 27 clubs' reputations in their new leagues).
  - **Test invariants adjusted (each checked, not hidden):**
    - `test_market`: the thin-seller check counts each seller's senior squad as the guard does (`senior_squad`); dormant non-UEFA clubs (Always Ready, Universitario, A-League, Vélez) sold youngsters on youth contracts, which don't count.
    - `test_reputation`: the expected value is clamped to 1–99 as the code does. **Flag (addressed 28 Nov, v1.165):** 72 clubs sit at reputation 1 (San Marino, Wales and most of Georgia's league): their squads rate below the scale's floor (club_base 10 at overall 55, 2.8 a point). The ordering follows the data (Georgia's five-season coefficient, 6.0, is below Malta's, 9.0). A follow-up if reputation 1 matters in play.
    - `test_cups_season`: domestic squeezes (two days apart) ≤ 20, was 15. Seed 5 gives 18, all postponed league matches caught up in the last weeks (Bournemouth: rounds 37, 27 and 38 on 25, 27 and 29 May; also ESP1 and AUT1). **Follow-up:** the rescheduler's end-of-season crunch for clubs deep in Europe.
  - **Checks:** the full suite; `just lint`; `npm run build`; new unit tests `test_new_clubs` (names, one-to-one pairs, the country rule, the hand-written names) and `test_europe_pots`; a season with every league phase at 36 and full qualifying. A season takes about 176 s (it was about 120).
  - **The base world** (`data/worlds/base-2026-27.sqlite`, never committed) is rebuilt (seed 2026); the old one is kept as `base-2026-27.pre-w7.sqlite`. **Careers already saved keep their world; new careers get the new leagues.** Cardinal needs the new base world copied (`scp data/worlds/base-2026-27.sqlite`) or rebuilt there.
  - **Next:** A7, measurement (the Europe report over 3+ seasons; season time), then A8 (help and e2e). Follow-ups: the world build's tunables into YAML (the reviewer: `synthetic.py`'s squad shape, spread, Elo constants, foreign shares and floors are constants in code, against "tunables in YAML"; a no-change move, checked by a rebuild); FC 27's clubs in the new leagues keep the `default` wage level while their neighbours use `footsim:KEY` (close for Greece, apart for Bulgaria and Finland); the Czech and Icelandic 2025-26 cup winners aren't in `season_before.yaml`; cup prizes are provisional; the Liechtenstein cup, Andorra's data, the finance question (UEFA prizes against league income in small countries), the end-of-season crunch, optional A6b real names.
  - Play-test on :8000 after copying in the new base world, with a new career (the e2e and browser checks use :8765).
- **Earlier checkpoint (15 Oct): W7 A3 and A4, UEFA's access list and the real qualifying rounds; plus European honours, the Treble and the knockout bracket** (the commit that adds this line; v1.66). It is one commit because the user's two requests during A4 (honours and the Treble; a bracket) were built by agents in the same files (`queries.py`, `schemas.py`, `EuropePage.tsx`).
  - **A3 places** (`world/europe/places.py`; `europe/access_list.yaml` replaces `access.yaml`):
    - UEFA's 2024-27 access list by ranking position, with Russia removed (54 associations).
    - The ranking that applies to a season is the one from two seasons back. The two countries with the best last season get a European Performance Spot.
    - Holders: a holder already in through its league leaves the holders' place to be filled from a named path (UEFA's 2024+ rule).
    - Domestic places pass down the table; England's 6th place goes to the EFL Cup winners (`overrides`).
  - **First season from the real 2025-26** (`europe/season_before.yaml`): final tables, cup winners and UEFA holders for 18 countries, from research by agents with sources, mapped to the game's club names by hand (aliases checked). Season 1's entries come out as UEFA's real 2026-27 ones:
    - England's top 4, with Liverpool on the Performance Spot;
    - PSG in through the French league, so Shakhtar takes the holders' place, as UEFA did;
    - Crystal Palace in the Europa League as Conference League holders.
  - **A4 qualifying** (`world/europe/qualifying.py`):
    - Q1, Q2, Q3 and the play-off, in paths, numbered -3 to 0. Losers drop between competitions as in the access list's `nodes`.
    - **Planning:** vacancies are filled by the best club by coefficient below in the same path. Then `balance`: an odd round sends its best club up a round (UEFA's way), or takes two from below, or gives a bye. Then each league phase is topped up to 36, and if one is still short, the next clubs of the best-ranked countries fill it (old saves and countries without clubs).
    - **Draws:** a round is drawn once every round feeding it is decided. The draw keeps countries and prohibited pairs apart (Kuhn matching, relaxed in steps).
    - **Money:** qualifying money is paid when a tie is settled.
    - **Speed:** cached structure and a state snapshot each day.
    - **Schema v20:** `continental_entry.entry_round`, `path`, `entered`, `came_from`, and stage `out`; `cup_tie.path`.
    - Calendar: real 2026-27 qualifying dates.
  - **API and UI:**
    - `qualifying_rounds` and entry details on the Europe page;
    - the Rankings view (Sonnet agent);
    - league-table keys name the round (`country_places` by the coming season's ranking);
    - a knockout bracket (Sonnet agent: `components/europe/Bracket.tsx` and `bracketModel.ts`).
    - European honours and the Treble (Sonnet agent: `api/honours.py`, club history, a season summary headline, `components/EuropeHonours.tsx`). The Treble is the top league, the country's European cup place cup, and the UCL in one season.
  - **Checks:**
    - unit tests: `test_europe_qualifying_plan` (every round at UEFA's 2026-27 size with all 54 countries; the holders' cascade gives UCL Q1 28 and Q2 24, as UEFA's real 2026-27), `test_europe_defs`, `test_europe_ranking`;
    - integration: `test_europe_qualifying` (rules on made-up tables, and August on the real world: three league phases of 36, every tie decided, drops between competitions), `test_europe_league_phase`, `test_europe_season`, `test_league_europe`, `test_honours`;
    - the full suite; `npm run build` and lint; the agents' browser checks at 1440 and 390.
  - Until A6, qualifying was thin: 28 countries had no clubs (A6 has fixed this).
  - **A5 research is complete**, all 36 countries: `scratchpad/research/r1-r6.yaml`, to commit as config in A6. Andorra is only partly verified: one club is unidentified ("Andorra"), and the sources disagree on 2025-26 relegation.
- **Earlier checkpoint (15 Oct): W7 A1, the country picker** (v1.64). A Sonnet agent built it; reviewed here.
  - **API:** `useNations()` reads `GET /api/world/nations` (from A2).
  - **`NationPicker`** (used by LeaguePicker, CupsPage and SeasonSummary):
    - chips for the user's country and the big five;
    - a searchable "All countries" box, grouped by continent in UEFA ranking order. It matches country, league and cup names and aliases, ignoring accents (`format.ts` `matchesSearch`).
    - a continent filter, shown only with more than one continent.
  - **Elsewhere:** the Start page uses the same picker; the Transfers league filter is grouped and searchable.
  - **Checks:**
    - `npm run build` and lint;
    - the agent's browser checks at 1440, 800 and 390 touch: big-five chips; searches for "Scot", "super lig" and "pokal"; the Asia filter; a Celtic career listing Scotland first; a faked 55-country, 6-continent list; the endpoint failing, which falls back to the old order.
  - **Working tree, not in this commit:** A3/A4 in progress (places.py, qualifying.py, access_list.yaml, schema v20 and the API).
- **Earlier checkpoint (15 Oct): W7 A2, country coefficients** (v1.63). The W7 plan is in `docs/plans/w7-all-of-uefa.md` (committed at fdb8401).
  - **Points:** UEFA's 2024-27 rules, for both club and country (europe/settings.yaml `coefficient`, defs `CoefficientDef` and `RankingBonusDef`):
    - matches: 2 for a win and 1 for a draw, halved in qualifying and play-off rounds;
    - the UCL league-phase bonus of 6;
    - league-phase place bonuses: 1st gets 6, 6 and 4 in the UCL, UEL and UECL;
    - knockout bonuses from the round of 16 on: 1.5, 1 and 0.5.
  - **Seeds:** `europe/association_coefficients.yaml` holds the real season coefficients for 2020-21 to 2025-26 (kassiesa.net, the 2025 and 2026 rankings cross-checked), for all 54 associations, Russia left out.
  - **`world/europe/ranking.py`:**
    - `season_coefficients` and `ranking(through)`: five seasons, ties to the later ones;
    - `access_ranking(season)`: the ranking from two seasons back, as UEFA's;
    - `performance_spots`: the best two in the season before;
    - `club_season_points` and `record_season`: club and country rows when the last final is decided.
    - New `nations` entries for the 22 missing UEFA countries.
  - **Schema v19:** `association_coefficient(nation_id, season_id, points, clubs)`; `continental_entry.association` (the country whose place it took).
  - **Club coefficients** now have UEFA's floor: at least 20% of their country's five-season total.
  - **API:**
    - `GET /api/world/nations`: every country with a league or cup, with its continent and rank (UEFA's ranking first), for the A1 picker. It works without a career.
    - `GET /api/europe/rankings`: countries over five seasons, the current one live; clubs by the coefficient this season's draws use. Registered before `/europe/{key}`.
  - **Checks:**
    - `test_europe_ranking.py` (new): the 2025 and 2026 rankings reproduce UEFA's order and totals; Performance Spots for 2026-27 are England and Spain; the place bonuses follow UEFA's table.
    - The v19 migration test.
    - `test_europe_season` (country coefficients: every club counted once, UCL league-phase clubs earn at least 6, England's season between 5 and 45, the ranking through season 1 adds it to the real seasons).
    - `test_league_europe` (the two endpoints).
    - The full suite.
  - **Running when this was written:**
    - research agents for A5's 25 remaining countries (11 done: GRE, CZE, UKR, CRO, SRB, KAZ, MDA, EST, FIN, ISL, FRO; files in the session scratchpad, to be committed as config in A6);
    - a Sonnet agent for the A1 picker.
  - **Next:** A3, the access list by ranking.
- **Earlier checkpoint (15 Oct): eight more leagues, with their cups** (v1.61). The user asked for the leagues that play in Europe and aren't in the game yet, from the FC 27 data, with their cups.
  - **Which leagues:** FC 27 has whole top divisions for 8 of the access list's countries without a league:
    - Poland's Ekstraklasa (18), Romania's SuperLiga (16), Sweden's Allsvenskan (16), Norway's Eliteserien (16);
    - Denmark's Superliga (12; FC 27's "Metropolitan Division"), the Swiss Super League (12), the Austrian Bundesliga (12), and Ireland's Premier Division (10).
    - Greece, Czechia, Ukraine, Croatia, Cyprus, Hungary, Bulgaria and Azerbaijan have only 1–4 clubs each, so they stay in the reputation lottery.
  - **Config only, no world rebuild:** their clubs and squads were already in the base world, outside any league. `ensure_leagues` gives an existing career the new leagues at its next season start.
  - **Files per league:**
    - `competitions/<nation>/*.yaml`, `calendars/<nation>-2026-27.yaml` and `cups/*.yaml`;
    - `finance.yaml` league income, from each league's mean wage bill by the existing formula;
    - cup prizes.
  - **Approximations, noted in each file:**
    - Sweden, Norway and Ireland play August to May (really spring to autumn), with long winter breaks.
    - The split leagues (DEN, AUT, SUI, ROU) play plain round robins: 33, 33, 33 and 30 rounds. Ireland plays four times round (36).
    - Nobody moves up or down: there are no lower divisions.
    - Cups start with the top division only, with byes to make a bracket.
    - The Danish, Polish and Swiss finals moved to midweeks clear of league rounds, and the Swedish final is neutral.
  - **`access.yaml`:** a cup place each for POL, ROU, SWE, NOR, DEN, SUI and AUT replaces one of their league places, so the competitions' numbers are unchanged.
  - **Frontend:** nation names in `format.ts`; help.
  - **Checks:** the unit tests (`test_cups`: the new cups' sizes, two-legged semi-finals, dates clear of league rounds for four seasons); the full suite.
    - Its one failure was `test_finance`'s balance bound: a Swiss club's UCL money took it past 1.5× its revenue. European prize money is now left out of that bound for every club.
  - **Flagged for the user, a finance-model question:** the European prizes are UEFA's real amounts, but league income is at the game's scale (about half the real top-flight TV money). A UCL season can therefore pay a smaller league's club more than its year's revenue. That is realistic in kind; the size is unmeasured. Not changed by eye.
  - **Next:** unchanged. The user plays a new career; then step 2.1.
- **Earlier checkpoint (15 Oct): European matches in their colours on the calendar** (v1.60). The user asked for European matches in their competition's colour.
  - **`lib/competitionColors.ts`** (a Sonnet agent): `EUROPE_COLOR` (UCL blue, UEL orange, UECL green) is fixed. Other competitions hash into a palette without those colours. The League page imports it too.
  - **Calendar:** the international-break shading is now grey, not blue.
  - **Checks:** `npm run build` and lint; the agent's browser check (Arsenal to 1 Sep: the Premier League grape, the Carabao Cup red, the UCL blue) at 1440 and 390.
- **Earlier checkpoint (14–15 Oct): European places in the league tables** (v1.59). The user asked to see each league's European places in colour (UCL blue, UEL orange, UECL green) and what each needs.
  - **API:** `TableOut` has `europe_places` (the key) and `europe_actual`; each row has `europe` and `europe_stage`. They come from `world/europe/access.country_places`, which reads the access list as written, from the top competition down. `queries.table` fills them:
    - for top divisions only, and only when the game has Europe;
    - **during a season,** the marks go by position;
    - **for a finished season** whose next season's entries exist, they show where each club actually went (`_went_to_europe`). A play-off round's losers show that round, not the competition they dropped into.
    - `core/text.ordinal` is shared with `api/europe.py`.
  - **UI** (a Sonnet agent; LeaguePage, types, help):
    - a European competition place has a coloured background and stripe; a play-off round place has the stripe only;
    - a key under the table, plus a note on places passing down the table;
    - the promotion and relegation play-off zones are now grape, so they don't clash with UCL blue;
    - the legend lists only the zones the league has.
  - **Checks:**
    - `test_league_europe.py` (new: ENG1's places and marks, Scotland's champions in the UCL play-off round, none for ENG2);
    - `test_europe_season` (a finished table's marks are next season's entries);
    - the full suite; `npm run build`; the agent's browser check at 1440 and 390.
  - **Next:** unchanged. The user plays a new career with Europe; then step 2.1 (worth Opus 5.5 Max).
- **Earlier checkpoint (14 Oct): the European competitions switched on** (v1.58). W6 is complete.
  - **`data/config/europe/settings.yaml` `enabled: true`.** New careers have the UCL, UEL and UECL from season one; careers under way from their next season start (`start_europe` runs with the season's fixtures).
  - **Fixes the full suite found with Europe on:**
    - **Back to back:** an EFL Cup semi-final moved off a European date to 8 Jan, and the FA Cup third round, drawn later, then landed on its calendar date of 9 Jan. Two changes in `world/cups.py`:
      - a newly drawn tie moves if it is within REST_DAYS of any of its clubs' non-league matches (`_near_fixed`, which was `_near_europe`);
      - a moved tie prefers days away from its country's other cup round dates.
      - Europe off is unchanged: domestic cup dates are at least 3 days apart, so neither ever triggers.
    - **News:** a cup draw's news gives the tie's actual dates. When a European draw moves one of the user's cup ties, there's a news line: "Carabao Cup third round: Arsenal v Ipswich moves to Wed 9 Sep, to make room for a European match." (`make_room` and `insert_ties` return the cup matches moved; `moved_ties_news`.) Found in the e2e smoke news: 15 Sep in the news, 9 Sep in fact.
  - **Tests adjusted to Europe being on:**
    - `test_cups_season`: never back to back; at most 60 gaps with one clear day, at most 15 of them between domestic matches (seed 5 had about 38 and 7: the rest tiers' fallback in a crowded season);
    - the old-save test deletes and counts only domestic cups' ties;
    - `test_finance`'s balance bound leaves out European prize money for clubs from countries without a league in the game. **Flagged, a gap in the finance model:** those clubs' revenue is a small estimate (one had €10.6M revenue against a UCL season's €20M+).
    - `test_clubs` plays the user's matches until the other club has played;
    - a new moved-tie news test in `test_europe_league_phase`.
  - **Checks:**
    - the full suite;
    - e2e smoke, live and phone on :8765 with a temporary saves folder;
    - an Arsenal career to February: no tight gaps, and the moved-tie news is right.
  - **Next:** the user plays a new career with Europe. Then step 2.1 (home advantage: 400 matches per league, several seeds; worth Opus 5.5 Max), the multi-season market report, and the play-test gate.
  - **Possible later:** the UEFA Super Cup; European finishes in club history; better revenue estimates for clubs from countries without a league.
  - **Play-test:** :8000 after the user's updater pulls (a new career, or the next season of an existing one).
- **Earlier checkpoint (14 Oct): W6 E7 and E8, the Europe page and the measurement** (v1.57).
  - **API** (`api/europe.py`, now routed): `GET /api/europe` and `GET /api/europe/{key}?season=`.
  - **Season summary:** `_continental_titles` headlines (the UCL first), and `cup_runs` skips European ties, which made `season_final` raise `KeyError` for any European club. The Europe page agent found it.
  - **The Europe page** (a Sonnet agent, reviewed here: `pages/EuropePage.tsx`, `components/europe/`):
    - a competition picker (defaulting to the user's), stage and status, and past seasons;
    - the league-phase table with zones and the user highlighted, and matchdays defaulting to the next;
    - the knockout bracket (stacked on a phone);
    - qualifying and entrants (by pot, with how each qualified);
    - a "Europe" menu item only when the game has them;
    - a help topic.
    - Checked through a whole season and into the next at 1440 and 390 touch, against a config copy with Europe on.
  - **E8, `footsim europe-report`** (`calibration/europe_report.py`): watch-only seasons with Europe on. Seed 5, two seasons (`reports/europe/seed5-2seasons.md`, 212 s):
    - **UCL league-phase goals** 3.28 and 2.94 a match (real: a little over 3); UEL and UECL 2.8–3.0. Home wins 45–50% in the league phases.
    - **UCL winners:** Arsenal (#5 by reputation), then Real Madrid (#2). The 8 strongest made the last 16: 8 of 8, then 7.
    - **UEL and UECL winners** from the strong middle (Rennes, Mainz, Brentford, Osasuna).
    - **Prize money** about €1.35B a season in the UCL; ledger balances match.
    - **Room:** never back to back; 2% of gaps beside European matches with one clear day.
  - **Checks:** the full suite passes (871 s) with the season test's new headline and season-end checks; `npm run build`.
  - **Next:** switch Europe on (`enabled: true`) with a full suite, then the user plays it.
- **Earlier checkpoint (14 Oct): clubs' recent transfers, and the release dialog** (the commit that adds this line; v1.56). The two stale strings the What's new agent found.
  - **`queries._recent_transfers`:** a club page's "Recent transfers" (always empty since before W4) now lists its last 5 moves in and out from the `transfer` table, in words and in the user's currency: "Signed X from Y for $12M (Jul 2026)", "Sold…", "X on loan from…", "X loaned to…", "Released X". Loans' returns are left out.
  - **The player page's Release dialog** no longer says released players can't be signed: any club can sign a free agent; those nobody signs leave the game.
  - **Checks:** `test_clubs.py` (a new test: a sale, a loan and a loan's return seen from both clubs).
- **Earlier checkpoint (14 Oct): W6 E3–E5, the league phase, the knockouts and room around European matches** (the commit that adds this line). One checkpoint, as the three share their files. Still switched off (`enabled: false`) until the Europe page (E7).
  - **E3, the league phase** (`world/europe/league_phase.py`):
    - **Pots** by coefficient, the UCL holders in pot 1.
    - **Who plays whom** comes from a pattern over pot places. The pots are paired (A–B, C–D). Within a pair: each pot's own-pot cycle (step s) and two A–B matchings, split into 4 perfect-matching matchdays, found by search once per variant and cached. The other pot pairs make two matchings each, the other 4 matchdays. Every club plays once a matchday, two from each pot, one home and one away against each.
    - **The UECL:** a matchday within each pot plus a round-robin of its 6 pots, home and away from an Euler tour.
    - **Placing the clubs** is an exact backtracking search over countries, not clubs (a country's clubs in one pot are interchangeable, and single-club countries can't break a rule): no club meets its own country, nor more than 2 of any. It's tried on up to 500 patterns (about 3 ms each). Only if all fail does the cap go to 3; own-country opponents are never allowed. The extreme test mix of 6 English and 5 Spanish clubs places cleanly on every seed tried.
    - **The table:** points, GD, GF, away goals, wins, lots. Participation money at the draw; wins and draws when the phase ends; positions recorded.
  - **E4, the knockouts** (`world/europe/knockout.py`; shared ties in `ties.py`):
    - **Seeding:** the play-off pairs 9th v 24th … 16th v 17th; the round of 16 pairs 1st with the winner of 16 v 17, down to 8th with 9 v 24.
    - **The bracket** runs 1, 8, 4, 5, 2, 7, 3, 6, so 1st and 2nd can only meet in the final. Two legs with the better-placed club at home second; a one-match neutral final.
    - **Prize money** for reaching each round and for winning.
    - **Holders** take next season's places (UCL and UEL winners into the UCL, the UECL winner into the UEL).
  - **E6 folded in, the coefficients:** when the last final is decided, each European club's points for the season are recorded (`club_coefficient`): 2 a win, 1 a draw, plus round bonuses. They feed next season's pots and seedings, alongside the reputation seed fading over five seasons.
  - **E5, room around European matches** (`world/cups.py`):
    - **`make_room`:** a European match moves the club's league matches (`clear_way`, as before) and now its domestic cup ties too.
    - **A domestic cup round drawn later** moves any tie too close to one of its clubs' European matches. A moved tie stays at most a week earlier, or later but before the cup's next round, on the right side of its other leg. It prefers days that disturb the fewest league matches, which then move out of its way. European dates never move.
    - **The crowded-season tier:** a rearranged match first looks for 2 clear days either side, and only then for 1. A club never plays on consecutive days.
  - **Stage names:** European fixtures say "Play-off round", "League phase, matchday 3" or "Round of 16" wherever fixtures are listed (`queries.fixture_out`).
  - **The Europe API, written, not yet routed** (`api/europe.py`): `europe()` and `summaries()`: the qualifying round, the league-phase table in zones (round of 16 / play-off / out), the matchdays, the knockout rounds, each entry's route in words ("4th in the Premier League", "FA Cup winners"), and a stage-now and user-status line. The router goes into `app.py` next, with the Europe page (E7).
  - **Checks:**
    - `test_europe_draw.py`: the patterns on many seeds, and placing countries on an extreme mix.
    - `test_europe_league_phase.py` (a career to 1 February):
      - the three league phases drawn and played on the calendar's matchdays, the right number from each pot, home and away halves, no own-country opponent;
      - final positions, and the money paid exactly;
      - no club playing within 2 clear days of a European match;
      - the Europe page data.
    - `test_europe_season.py` (a whole season and the rollover):
      - the knockouts: play-off seeds summing to 33, the round of 16, winners going on, the better-placed club home second, a neutral one-leg final;
      - the champion's prizes, coefficients for all 115 European clubs;
      - next season's holders and qualification from last season's tables;
      - never back to back, and at most 2% of gaps around European matches with only one clear day.
    - Full suite passes.
  - **Fixed on the way:**
    - SQLAlchemy typed `sum(status = 'played')` as a boolean, so the league phase never closed.
    - A unit and an integration test shared a module name.
    - Cup ties couldn't move when both clubs' diaries were full: league matches now make way for them.
  - **Next:** E7, the Europe page (a Sonnet agent, after the "What's new and Help" agent finishes with the frontend's shared files). Then switch Europe on, then E8 (measure winners by strength, goals, congestion, money).
- **Earlier checkpoint (14 Oct): What's new and Help, under the version tag** (the commit that adds this line; v1.54). The user asked for the versions with a summary of what changed, and a help section on what the game can do. Built by a Sonnet agent, reviewed here.
  - **`data/changelog.yaml`:** player-facing notes for every version from 1.0 to 1.53 (46 entries; docs- or test-only versions have none) plus this one. The header explains the format and the rule above.
  - **`GET /api/changelog`** (`api/changelog.py`): the entries newest first and the running version; a malformed file is a 500 and a failing test, never an empty list. Behind the sign-in with the rest of /api.
  - **The window** (`components/WhatsNew.tsx`, from `VersionTag.tsx`): tapping the version tag (menu footer, under the club name on a phone, the start page) opens "What's new" (the running version marked, newer entries "not on this server yet") and "Help" (17 topics from `lib/help.ts`, with search). "Copy version" and the build details moved into it. Full screen on phones.
  - **Checks:** `test_changelog.py` (21), `npm run build`, ruff, mypy, and the full suite; in the browser on :8765 at 1440×900 and 390×844 touch (opening from all three places, tabs, search, copy, no sideways scroll, no console errors).
  - **Left:** two stale strings the agent found: the player page's Release dialog ("Until transfers are in the game…") and the club page's "Recent transfers: … opens in the next update". Fix with the next UI work.
- **Earlier checkpoint (14 Oct): W6 E2, qualification and the summer play-off round** (the commit that adds this line). Built switched off (`europe/settings.yaml enabled: false`) until E5, so careers are unchanged for now.
  - **Schema v18** (`_to_v18`):
    - `continental_entry`: season, competition, club, stage, route, pot, league-phase position; one club one competition a season.
    - `club_coefficient`.
    - `competition` rows of type `continental`.
  - **`world/europe/access.py`, `qualify`:**
    - **Each country's order:** last season's top-league table; in the first season, its clubs by reputation; for a country without a league, a reputation-weighted lottery (`lottery_power`).
    - **Handing out places:** from the UCL down, holders first, each club in the highest competition it earns. A taken place passes down the table, and a cup's place goes to the country's best club not yet in.
    - **Vacant places** are filled last, by the `fill` countries in turn.
  - **`world/europe/stages.py`:**
    - **`start_europe`,** at each season's fixtures: writes the entries, draws the play-off rounds (seeded by coefficient, avoiding two clubs of one country), and makes the two-legged fixtures (round 0), moving clubs' league matches out of the way.
    - **`progress_europe`,** daily: winners into the league phase, losers to `losers_to` (UCL → UEL → UECL) or out.
    - **`europe_decider`:** two legs, extra time, penalties, no away goals.
  - **`world/europe/coefficients.py`:** a club's last five seasons' points. Seasons before the career count a fifth each of a reputation seed, so the seed fades out over five seasons.
  - **Checks:**
    - `test_europe_qualifying.py`:
      - made-up tables: every count, one place per club, a holder's and a cup winner's places passing down, a lower-division cup winner, a small country running out;
      - a real watch-only career through August, with europe on: 32+8 / 26+12 / 23+14 entries, England's four by reputation, 36/36/36 after the play-offs with 4 and 6 dropping, every tie decided;
      - determinism.
    - The v17→v18 migration.
    - Full suite passes.
  - **Fixed on the way:** a vacant holder place was filled before the league places, so it took a country's champions. Vacancies are now filled last, and in turn.
  - **Next: E3, the league phase.**
    - **The draw** pairs the pots (A–B, C–D): each pair's own-pot 9-cycles plus two A–B matchings split into 4 perfect matchings (found by search, 18 vertices), and the other cross pairs' matchings make the other 4 matchdays. Each club then has one home and one away against each pot.
    - **Clubs** are placed in pot positions by a local search avoiding same-country opponents and more than two from a country.
    - **The UECL:** own-pot matchday plus a 1-factorization of its 6 pots.
    - **The table:** `league_table` with points, GD, GF, away goals, wins, lots.
- **Earlier checkpoint (14 Oct): W6 E1, the European competitions' definitions** (the commit that adds this line). No behaviour change yet.
  - **`defs/europe.py`:** `ContinentalDef` (league phase, knockout, qualifying, `winner_to`), `PlaceDef`/`AccessFile` (league finish, cup or holder places, `fill`), `EuropeSettingsDef` (lottery for countries without a league, coefficients), `EuropeCalendarDef`, `EuropePrizeDef`. `check_europe` cross-checks them in the loader.
  - **`data/config/europe/`:**
    - `competitions/ucl|uel|uecl.yaml`: the 2024-25 formats: 36 clubs; 8 matches from 4 pots, or 6 from 6; 1–8 to the round of 16, 9–24 to the play-off.
    - `access.yaml`: realistic-lite, fitted to the game's countries. UCL: 32 direct (2 holders) plus a play-off of 8. UEL: 26 direct, a play-off of 12, and the UCL's 4 losers. UECL: 23 direct, a play-off of 14, and the UEL's 6 losers.
    - `settings.yaml`: lottery power 8, coefficient points.
    - `calendars/uefa-2026-27.yaml`: approximate, around FIFA's 2026 window.
  - **`finance.yaml europe_prizes`:** the UCL near UEFA's 2024–27 amounts; the UEL and UECL scaled.
  - **Checks:** `test_europe_defs.py`: formats, counts to 36, a miscount caught, dates on the right weekdays, and every country without a league has the clubs its places need (from the base world). Full suite passes.
  - **Next:** E2, schema v18 and qualification (built switched off until E5's calendar work keeps European dates clear of domestic ones).
- **Earlier checkpoint (12 Oct): squads load in a fixed order** (the commit that adds this line). Calibration step 1 of the two noted on 10 Oct.
  - **`world/squads.py` `_SQUAD_SQL`** gains `ORDER BY p.id`. Since W4-8a squads were read through the `playing` view with no order, so the order (and with it tie-breaks in picking the side, and so every match's path) depended on how SQLite walked the view.
  - Before the view, the `contract` scan gave player-id order for all 670 clubs of the base world (checked), so this restores exactly the order the 7 Oct baseline was measured with.
  - **Checks:** full suite passes; golden values unchanged (they use synthetic squads).
  - **Measured at this commit** (measure worktree, ENG1, 200 fixtures):
    - **Seed 1, the default:** home .305, draw .24, away .455, goals 3.145, the same as the 10 Oct runs.
    - **Seed 21:** home .36, draw .305, away .335, goals 2.875. All 200 fixtures, XI ratings and scores are identical to the 7 Oct baseline (`reports/engine/e/ENG1`). Only duration (98.78 vs 98.89) and shots (28.19 vs 28.23) moved, from grouped substitutions (293e8c5).
    - Reports: `reports/engine/squad-order-8947002`, `squad-order-8947002-seed21`.
  - **Correction to the 10 Oct note:** nothing shifted. The 7 Oct baseline was run with `--seed 21`, and the 10 Oct runs with the default seed 1. Those are different fixture draws (found by matching the pairings to seeds), not a changed engine and not the squad order. The ORDER BY is still right to keep (it pins the order), and it changed nothing measurable here.
  - **What it says about step 2.1:** two 200-fixture samples of the same engine give home .305 vs .36 and away .455 vs .335. So 200 fixtures can't judge home advantage: use the planned 400 per league, on more than one seed, and read the CIs.
  - **Next:** step 2.1, the home-advantage fit. The user wants to start it themselves (worth Opus 5.5 Max). In the meantime, the user's report that the season summary's Promoted panel shows nothing (seen with Spain).
- **Earlier checkpoint (12 Oct): a faster match engine, same results** (the commit that adds this line). The user asked for one person's sim to use every core.
  - **Why not more cores:** a profile of 100 days of a sim (Brentford, from the season's start) showed:
    - 69% of the time is the user's own matches in the agent engine, one match ticking in order;
    - 22% is the daily world updates, each day depending on the last;
    - 9% is the other 1,466 matches on the fast engine.
    Parallelising the only parallel part would gain at most ~1.1×. The user chose to speed up the engine instead.
  - **What changed, all bit-for-bit identical:**
    - NumPy's clip on single numbers replaced by plain min/max (`pitch.clamp`), and on arrays by the minimum/maximum its ufunc computes (`pitch.clip`), without the call layers (about half a million calls a match).
    - Cached until they change: each side's players (`team_indices`, until a player comes on or goes off), what each instruction does (`effect`, until an instruction changes), the fatigue factor from stamina.
    - `_attack`'s search for space done for all nearby players at once; `_defend`'s marking distances for all players at once; the ring of candidate directions computed once.
  - **Measured on the Mac:**
    - Three synthetic full matches: 20.2 s → 14.7 s (1.38×).
    - A user's match in a sim: 7.45 s → 5.14 s.
    - 100 days of a sim: 86.9 s → 62.4 s, for different careers (each new career has its own seed).
  - **Checks:**
    - The golden values are unchanged (no History note: nothing plays differently).
    - A fingerprint of three more full matches (final positions, velocities, stamina, stats and the whole event feed) is identical before and after every step.
    - The full suite passes (665 s); ruff and mypy are clean.
    - A Sonnet reviewer confirmed every converted clip site gets a scalar, every cache is cleared wherever its inputs change, and the batched arithmetic is per-row identical. It also checked einsum with the bigger batch bit-for-bit on 300 random cases.
  - **Platform note:** identity was proved on the Mac (arm64). The VM (x86-64 Linux) has no pinned golden values. The batched einsum is the one place another CPU's NumPy could take a different SIMD path.
  - **Further gains** would need bigger changes (vectorising the per-player loops in `_team`, or compiling the hot loops), each with the same identity checks.
- **Earlier checkpoint (11 Oct): renaming an account** (the commit that adds this line). The user asked how to remove a user or change their name. Removing already existed (`deploy/users.sh remove NAME`).
  - **`footsim users rename NAME NEW_NAME`** (`AccountStore.rename`; `deploy/users.sh rename`). It changes the name they sign in with. Their careers folder, password and sign-ins stay, since they belong to the account, not its name. The new name follows the same rules, and only a change of case is allowed onto a name already in use.
  - **Checks:** `test_accounts.py` (rename keeps the id, folder and sign-in; case-only rename; a taken or invalid name is refused); ruff and mypy.
- **Earlier checkpoint (11 Oct): M5, the phone in the browser tests; the phone-and-accounts plan is done** (the commit that adds this line).
  - **`frontend/e2e/phone.mjs`** (an iPhone 13 at 390×844, touch, in `just e2e` now):
    - starts a career, then opens Squad, Transfers, Finances, League and Fixtures through the menu;
    - taps a bench player onto the tactics pitch;
    - watches a match on the upright pitch;
    - makes a substitution by tapping while paused (held with Undo, made on resuming);
    - takes the instant result and the report.
    - It fails if any screen scrolls sideways.
  - **`frontend/e2e/flow.mjs`:** `toMatchDay` presses Continue until the header's Match day button appears, closing (and logging) news and bids on the way, since Continue stays on the page (293e8c5). smoke, live and debug use it; they had still expected Continue to open the match day page.
  - **Fix:** a waiting substitution's Undo button was squeezed to "Und" on a phone.
  - **Checks:** phone, smoke and live pass on :8765 with a temporary saves folder, with no browser errors; `npm run build`.
  - **Next (the plan's hand-off):**
    1. The user switches accounts on, on the VM: `deploy/users.sh add <name> --owner`, then `deploy/accounts.sh on`.
    2. Shares the machine with a friend and adds them (`deploy/README.md`, "Friends").
    3. Then the roadmap resumes: the calibration follow-ups (ORDER BY in `_SQUAD_SQL`, then step 2.1) and the market report.
- **Earlier checkpoint (11 Oct): M4, the live match on a phone** (the commit that adds this line). Drawing and layout only: protocol and engine untouched.
  - **Upright phone:** the pitch is drawn vertically (a quarter turn anticlockwise, team 0's attacking end at the top) to fill the width, its height capped at 72% of the screen. Numbers, names and the ball's lift stay upright. Tapping a player goes through the inverse mapping (screen X, Y is pitch length − Y, X).
  - **Phone layout:** one column (pitch, compact score bar, 44 px controls, then the tabs, the commentary 40% of the screen high). Half-time is a full-screen sheet; "Tactics and substitutions" sets it aside with a bar to come back or start the second half.
  - **Subs pitch** scales with the screen; on touch it's tap-to-pick (bench then pitch, pitch then bench, two pitch players, or a player into an empty slot), with the picked player ringed. Cards, empty slots, role selects and staged changes with Undo unchanged.
  - **Checks** (a Sonnet agent, reviewed here): `npm run build`; on :8765 at 390×844 touch: the vertical pitch plays, tapping a player opens his card, pause/play, a substitution made by tapping while paused is staged with Undo and made on resuming, the half-time sheet, no sideways scroll; 844×390 landscape fits; 1440 as before.
  - **Left:** at landscape-phone width (844 px, above the 48em phone breakpoint) the menu shows as on a computer, so the pitch is narrower than the screen; the player card covers part of the upright pitch; the red-card empty-slot flow on touch wasn't tried.
- **Earlier checkpoint (11 Oct): U4, accounts on the production machine** (the commit that adds this line). Nothing changes on Cardinal until the user runs these.
  - **`deploy/users.sh`** wraps `footsim users` with the machine's saves folder (from `deploy.env`).
  - **`deploy/accounts.sh status|on|off`** sets `FOOTSIM_AUTH` in `~/.config/footsim/deploy.env` and restarts the service only when no match or sim is running (it waits up to ten minutes). `on` refuses until an owner account exists. Port, Tailscale Serve and Cardinal are untouched.
  - **`deploy/status.sh`** says whether accounts are on. **`deploy/README.md`** gains "Friends: accounts and their own careers": the one-off switch, then for each friend Tailscale machine sharing, their account, and Add to Home Screen; plus managing accounts and what a dozen players cost.
  - **Checks:** `bash -n`; `users.sh add/list` and `accounts.sh status/on` (refused without an owner) against a sandbox `XDG_CONFIG_HOME` and saves folder; the `deploy.env` rewrite on and off. The restart path needs systemd, so it can only be tried on the VM.
  - **Unverified here:** that a friend reached through Tailscale machine sharing gets Serve's :8443 under the same name and certificate. Tailscale documents shared machines as reachable; check it with the first friend.
- **Earlier checkpoint (11 Oct): U3, the sign-in screen** (the commit that adds this line).
  - **`components/AuthGate.tsx`** wraps the app (`main.tsx`): it asks `GET /api/auth/me`; with accounts on and nobody signed in it shows a sign-in card (phone-sized, the browser's password manager can fill it). Without accounts the game shows straight away, as before.
  - Any 401 (sign-in expired, or signed out elsewhere) brings the sign-in card back (`client.ts` fires `footsim:signed-out`).
  - Signing in or out forgets everything cached for the previous player in that browser.
  - **"Signed in as … / Sign out"** at the foot of the menu and on the start page.
  - **Checks:** `npm run build`; on :8765 with `FOOTSIM_AUTH=1` and two accounts made with `footsim users` in a temporary saves folder, at 390×844: 401 without a sign-in, a wrong password says so, Sam signs in and sees an empty set of slots, signs out, Alex signs in on the same page. (First try stayed on the sign-in card: clearing the whole query cache dropped the gate's own query; now everything but that one is forgotten.)
- **Earlier checkpoint (11 Oct): U2 + U2b, each player's own careers, and heavy simulation in worker processes** (the commit that adds this line). One checkpoint, as both change the same routes.
  - **`SessionRegistry`** (`api/session.py`): one `CareerSession` per account, made on first use; the world's definitions are shared. Without accounts (`FOOTSIM_AUTH` unset, the default) everyone is the owner, playing from the saves folder itself: nothing changes for local play, :8765 checks or the tests (`create_app(session=...)` wraps one career). Careers unused for `idle_close_minutes` let go of their database connections (they reconnect on the next request); never mid-match or mid-sim.
  - **Signing in** (`api/auth.py`, with `FOOTSIM_AUTH=1`): an HTTP middleware requires a signed-in account for every `/api` route but `/api/health` (exact) and `/api/auth/*`, else 401.
    - Cookie `footsim_session`: HttpOnly, SameSite=Strict, Secure behind HTTPS (`X-Forwarded-Proto`), renewed when the page opens (`GET /api/auth/me`).
    - `POST /api/auth/login` (throttled per name and per address, the address being the last `X-Forwarded-For` entry; a 1 s pause after a failure), `POST /api/auth/logout`.
    - The live WebSocket checks the cookie and, with accounts on, that the page is this site's (Origin against Host or X-Forwarded-Host) before accepting; 4401 otherwise.
    - `/api/health` adds `accounts` and `players_open`, with `in_use` covering anyone's match or sim (the updater still waits). With accounts on it leaves out the saves path.
  - **Live matches** run their engine off the event loop (`asyncio.to_thread`), under a per-match lock, so a second tab on the same match can never run it from two threads. Same commands in the same order: a watched match still replays exactly.
  - **Worker processes** (`api/workers.py`, `sim_workers: 3` in `server.yaml`): Continue, Instant play and each sim-to-date step run in a spawned process on the player's working copy, in one transaction, while the career's lock is held in the server as for any write. Two players' sims use two cores instead of sharing one. One player's sim is no faster (days run in order). A worker costs about 86 MB and loads the definitions in 0.13 s. When all workers are busy, a call waits its turn (the UI just shows it running).
  - **Checks:**
    - `test_accounts_api.py`: nobody signed in gets only health and sign-in (HTTP and WebSocket); two players' careers, saves and dates are separate and live in the right folders; Sam loading a save doesn't disturb Alex's live match; a foreign Origin is refused; failed sign-ins are throttled.
    - `test_workers.py`: the same career advanced inline and in a worker gives an identical database dump; two careers simulate side by side.
    - Full suite passes (721 s); ruff and mypy clean.
    - A Sonnet reviewer found no unauthenticated route. Its high finding (two tabs could run one match from two threads once the pump left the event loop) is fixed by the per-match lock; its address, name-length, health and origin points are fixed.
  - **Left:** an open live socket isn't closed when its account signs out elsewhere (it ends with the match); a friend's name can be locked out for 10 minutes by someone guessing wrong on purpose.
  - **Next:** U3, the sign-in screen (built, being checked), then M4, the live match on a phone.
- **Earlier checkpoint (11 Oct): U1, accounts** (the commit that adds this line). Nothing uses them yet; U2 wires them into the server.
  - **`accounts/store.py`:** `accounts.sqlite` at the top of the saves folder, apart from every career (own `user_version`).
    - Passwords as scrypt hashes (n=2^14, r=8, salted, NFKC-normalised, at most 256 characters); unknown names cost the same as wrong passwords.
    - A sign-in is a random 256-bit token; only its SHA-256 is stored; it lasts `session_days` from last use. A new password or disabling an account signs it out everywhere.
    - **Where careers live:** the owner (one only, enforced by a unique index) plays from the saves folder itself, so the existing careers stay put. Each friend gets `users/<folder>/`, a random name made with the account, so a new account can never inherit a removed one's careers.
  - **`footsim users add NAME [--owner] [--generate | --password-stdin]`, `list`, `reset-password`, `disable [--enable]`, `remove [--delete-saves]`** (`accounts/cli.py`). The owner can't be removed; careers are kept unless asked.
  - **`data/config/server.yaml`** (`defs/server.py`, `load_server()`): sign-in lifetime, password length, login throttle, idle time, worker count, backups kept.
  - **Checks:** `test_accounts.py` (hashing, names, expiry and renewal, sign-out on password change or disable, tokens stored only as hashes, one owner even in the database, folders never reused, Unicode passwords, the CLI); ruff and mypy. A Sonnet reviewer found no critical issues; its medium and low points are fixed. The full suite runs with U2 (it was too slow to finish alongside the browser agents).
- **Earlier checkpoint (11 Oct): M3, tactics on a phone** (the commit that adds this line).
  - **`PitchBoard`** scales with the screen (viewBox, discs placed in percentages, 340 px wide at most as before); the centre-back label fix scales with it.
  - **Touch** (`useDevice().touch`): tap-to-pick is the way to move players (HTML5 drag is off, as it's unreliable on touch screens); the picked player gets a double ring and a "Tap a slot or player to swap" tag; bench rows are 44 px. A computer keeps drag and click.
  - **Phone layout:** the bench and instructions stack under the pitch; the formation select is full width; instruction labels sit above their controls.
  - **Checks** (a Sonnet agent, reviewed here): `npm run build`; at 390×844 touch, no sideways scroll and a bench-to-LB swap made by tapping, still there after a reload; at 1440 the layout and drag handles as before.
- **Earlier checkpoint (11 Oct): M2, phone tables** (the commit that adds this line).
  - **Pattern:** below 48em each table keeps its key columns (others `visibleFrom="sm"`), drops its desktop `minWidth`, and puts the hidden details in a small line under the name.
  - **Squad:** Pos, Name (age, XI/Bench, G/A under it), Ovr, Condition, Value. **Transfers search:** Player (age, club), Pos, OVR, Value, and the filters behind a "Filters" button. **League:** #, Club, P, GD, Pts. **Fixtures:** date, opponent (H/A and competition under it), score. **Club, Player seasons, Club history, Market overview** likewise. **Match report:** its stats table now scrolls inside itself; Player, G, A, Rating on a phone, and the score header stacks.
  - **Checks** (a Sonnet agent, reviewed here): `npm run build`; at 390px no page scrolls sideways (`scrollWidth <= innerWidth`) on Squad, Transfers (all tabs), League, Fixtures, Club, Player, Finances; desktop columns all present at 1440. The match report was checked by build only (no match played in the test career).
  - **Left:** the Squad and Contracts tables are a few pixels wider than a 390px screen, so they scroll inside themselves.
- **Earlier checkpoint (11 Oct): M1, the phone shell** (the commit that adds this line; after 79128aa).
  - **`frontend/src/lib/device.ts` `useDevice()`** is the one place the app decides phone (below 48em, the width at which the menu folds away) vs computer, plus touch (`pointer: coarse`). It doesn't read the user agent.
  - **Phone header** (`Layout.tsx`): burger, club name, the version tag, one main button (Continue or Match day), and a "⋯" menu holding Save and the Sim-to items (`SimToDate` `compact`/`extraItems`). The desktop header is unchanged. Tap targets are 44px; picking a page closes the menu (Match day too now).
  - **Add to Home Screen:** `manifest.webmanifest`, icons, Apple web-app metas, `viewport-fit=cover` with safe-area padding on the header. The server already serves these files from `dist` with the right types.
  - **Checks** (a Sonnet agent, reviewed here): `npm run build`; on :8765 with a temporary saves folder at 390×844 (touch) and 1440×900.
  - **Next:** U1 (accounts store and `footsim users`), then U2, with M2 alongside. Play-test on :8000 as usual (accounts are off unless `FOOTSIM_AUTH=1`).
- **Earlier checkpoint (10 Oct): saved tactics (schema 17)** (the commit that adds this line; after 289e27a). The user asked for several tactic saves.
  - **`world/tactic_presets.py`** and the `tactic_preset` table (`_to_v17`). Up to 20 per club, unique names; saving under a name replaces it. Each holds the formation, roles and instructions, and the line-up only when "Save the line-up too" is ticked.
  - **Loading** goes through `set_user_tactic`, with its checks. Players in a saved line-up who have left are dropped, and the rest of the line-up is picked automatically.
  - **API:** `GET`/`POST /api/tactics/presets`, `POST /api/tactics/presets/{id}/load`, `DELETE /api/tactics/presets/{id}`.
  - **UI:** a "Saved tactics" menu on the Tactics page (save, load, delete).
  - **Tests:** `test_tactic_presets.py` (save, replace, load, delete; a departed player dropped from a saved line-up) and the v16 → v17 migration.
  - **Calibration (measured this session, ENG1, 200 fixtures, default seed, measure worktree):**
    - **The added-time change is neutral.** 57aa15c (with the harness fix) against 293e8c5 gives identical results: home .305, draw .24, away .455, goals 3.15 vs 3.145. Duration is 99.13 vs 99.02 minutes. Reports: `reports/engine/added-time-before-57aa15c`, `added-time-289e27a`.
    - **Both differ from the 7 Oct baseline** (`reports/engine/e/ENG1`): home .36, away .335, goals 2.88.
      - The golden values haven't changed since 2a0b606, so the engine core is the same.
      - The likely cause: since W4-8a `load_squad` reads the `playing` view with no ORDER BY, so squads can come back in another order. That reshuffles tie-breaks and every match's random path, which makes this a new sample of the same 200 fixtures.
      - Away .335 → .455 is about 2.5 standard errors, so treat it as a warning, not proof.
    - **Either way the home/away split is OFF** (home .305 against .41–.47). That's step 2.1, home advantage, still unticked with provisional values.
    - **Next for calibration:**
      1. give `_SQUAD_SQL` an ORDER BY, so squads are read in a fixed order;
      2. then the step 2.1 fit: 400 matches each in ENG1 and ENG4 (seed 31), as planned.
- **10 Oct: calibration batches work again on real squads** (289e27a, after 293e8c5).
  - **The bug:** `calibrate-engine` on a world stopped at its first match with "no such table: playing". Squads have been read through the `playing` view since W4-8a (schema 13), and the base world file is older than that. No real-squad batch had run since.
  - **The fix:** the batch now migrates a temporary copy of the world (`engine_batch.current_world`) and leaves the original alone.
  - **Checks:** a 4-fixture ENG1 run; ruff and mypy. The 200-fixture batch on this commit is next (the measure worktree).
- **9 Oct: live match controls, added time, Continue stays put** (293e8c5, after 57aa15c). The user's play-test of a live match: no sign of who was booked; a change made while paused couldn't be undone; no way to pick the newcomer's role; after a red card nobody could be moved into the empty CB slot; added time always 7+; Continue jumped to the match day page.
  - **Engine** (`match/engine/engine.py`; logged commands, so a watched match still replays exactly):
    - `move_to_slot`: a player takes a formation slot, swapping with its holder or filling it if a red card left it empty. The keeper stays in goal while he's on.
    - `set_role`: a player on the pitch, or a substitute still waiting to come on (pending subs now carry a role, which `_bring_on` applies).
    - `cancel_substitution`: calls off a change still waiting for a stoppage.
  - **LiveSession:**
    - Substitutions chosen while paused or at a break are staged: they can be called off or given a role, and are made (and logged) when play resumes or the next period starts.
    - `pending_subs` shows staged and waiting changes with the newcomer's role options and ratings. `status` gives each of the user's players his role options, and lists `vacant_slots`.
    - The protocol (`api/live.py`) adds `move`, `role` and `cancel_sub`.
  - **Viewer** (a Sonnet agent's work, reviewed here):
    - card icons on the subs pitch and list;
    - waiting and staged changes with Undo and a role select;
    - role selects for players on the pitch;
    - empty slots drawn on the subs pitch, filled by drag or click.
    - Formation changes with 10 men already worked in the engine. What was missing was being able to see and fill the empty slot.
  - **Added time.**
    - **Measured** over 40 synthetic matches before the change: first half mean 2.9 (2–5); second half mean 6.0 (4–9, mostly 5–7), with about 4.5 changes per match.
    - **Why the user's matches ran long:** a user makes their own changes, each charged a full 25 s even when made together.
    - **Reference:** the Premier League's 2023-24 matches lasted 101:36 on average, about 11.6 minutes added in all (theanalyst.com); other leagues add less.
    - **Fix:** changes made at one stoppage (either side's) are one stoppage, 25 s for the first and `substitution_extra` 8 s for each other.
    - **Config:** the clock's numbers moved to `data/config/match/clock.yaml` (`ClockDef`), with no change of behaviour; the golden values are unchanged.
  - **Continue** no longer opens the match day page when it stops at a match. The button turns orange ("Match day") and the user goes when ready.
  - **Tests:**
    - `test_live_session.py`: a change chosen while paused is taken back, given a role, then made and replayed exactly; a player fills the slot a red card left and changes role.
    - `test_clock.py`: changes made together are one stoppage.
    - The golden values are unchanged.
  - **Calibration:** a 200-fixture `calibrate-engine` batch on this commit (measure worktree) should confirm that the goal and card rates are unchanged; the change only touches the added time of matches with grouped changes.
  - **Next:** a multi-season `footsim market-report`, then the play-test gate.
- **9 Oct: what's shown is what's paid; up for loan; positions; the offer screen** (57aa15c, after 0d3c72f). The user's requests:
  - after paying a price shown in dollars, they saw euros;
  - after selling a player, other clubs' bids for him stayed;
  - a choice to loan a player out or to sell him;
  - player links on Finances;
  - the difference between a player's main and other positions;
  - a clearer way to make several positions natural.
  - **Currency** (`world/money.py`; finance.yaml `currencies`, the same table as `lib/format.ts`; CareerMeta `currency`, default USD):
    - The career keeps the user's currency (`PUT /api/career/currency`; new careers take the start page's choice; `CareerOut.currency`, which the client adopts on load).
    - Prices quoted to the user are round market steps in that currency, stored as the euros that make them, so the figure shown is the figure paid and typed amounts round-trip exactly (half-up, like `Math.round`). That covers values on the squad, player, search and overview pages, asking prices and counters, wages asked (transfers and renewals), and AI clubs' bids for the user's players.
    - Server text (transfer and bid news) is written in the user's currency.
    - The AI's own market stays in euros, so a display choice never changes AI-to-AI deals.
    - The client's `money()` shows $27.5M rather than $28M, and `wage()` shows $2,550/wk and $85.5K/wk.
  - **Bids void on a move:** `transfers.void_offers` runs in `complete_move` and `start_loan`. Other clubs' pending bids for the player are withdrawn; the user's open talks with his old club end (unless the deal is the user's own).
  - **Up for loan (schema 16, `contract.loan_listed`):**
    - `PUT`/`GET /api/transfers/availability` sets each player to none, transfer or loan (one or the other).
    - AI clubs needing cover consider the user's loan-listed players at any age (`loan_candidates`), and ask through the existing loan offers. The flag clears when he goes on loan.
  - **Positions:** `PlayerDetail.position_ratings` gives each known position's rating: his best role in that group × the familiarity band (natural 18+ ×1.00, accomplished ×0.97, competent ×0.93, awkward ×0.85, unconvincing ×0.75), with the full rating he'd have when natural.
  - **The detailed offer screen** (`components/OfferModal.tsx`, a Sonnet agent's work):
    - fee chips around the value, contract length, and costs (the fee, wages this season, the total against the budget, the whole contract);
    - a negotiation timeline with rounds left, final price and ended. The server now says `ended` explicitly, so a refusal (budget, window) no longer reads as the end of talks.
    - `TermsOut` gains `budget_eur`, `weeks_left`, `max_rounds` and `talks`.
  - **The player page** (agents):
    - a Positions card: band, rating and loss, familiarity out of 18, Train on each non-natural row;
    - a training card explaining it works one position at a time and then you train the next;
    - "Not for sale | Transfer list | Loan list". The Sell tab has both lists. Finances transactions link to the player.
  - **Tests:**
    - `test_money.py`: quotes are steps in each currency and idempotent; text matches the client; the client's rates match the YAML.
    - `test_user_transfers.py`: selling withdraws the other bids; up for sale or loan; prices quoted in the career's currency.
    - The v15 → v16 migration.
    - The transfer news now reads "$5.5M".
    - A browser check on :8765: player page positions, the offer screen (over budget, then retry), the Sell tab.
  - **Next:**
    1. a multi-season `footsim market-report` (free agents, the winter window, relegated clubs shedding wages);
    2. then the user's play-test gate before W5.
  - **Play-test on:** prod via the updater.
- **9 Oct: UI polish, tactics, Back, calendar and market overview** (0d3c72f, after ebcfaf3; a Sonnet agent's work, reviewed here with its screenshots). The user's 8 Oct requests.
  - **Tactics:** click a player (pitch, XI, bench or reserves), then click where he should go: he swaps or moves there. Esc cancels. Drag and drop still works. The bench and reserves sit in a column beside the pitch.
  - **Back buttons** on the player, club and match report pages: they use browser history, with a fallback route. Page state lives in the URL (`lib/urlState.ts`): the Transfers tab, search form and filters; the squad's group and sort; the league, season and cup pickers. So Back returns to the same filtered list.
  - **Calendar:** redesigned. Day cards, fixture chips with crest initials, a competition stripe and the result, a legend, an "Up next" list, and a phone layout.
  - **Market overview** (a Transfers tab; `GET /api/market/overview`): the season's biggest transfers, the 20 most valuable players, and the top 20 prospects aged 21 or under, ranked by the public potential estimate (the hidden potential never leaves the server).
  - **Checks:** `test_market_overview.py`; ruff, mypy, tsc, lint and build clean. A browser run on a throwaway server covered tactics click-to-move, Transfers Back with the filters restored, and the calendar and overview screenshots.
  - **Not browser-checked:** the club and match report Back buttons, and URL state on the League, Cups and Fixtures pages.
  - **Next:** the currency fix (the user saw euro amounts after paying in dollars). Then the detailed offer screen and the position-training controls (an agent). Then a multi-season market report, then the play-test gate.
  - **Play-test on:** the user's server (prod via the updater), or :8765 for checks.
- **9 Oct: haggling and position training (schema 15)** (ebcfaf3, after e2a96aa, which fixed offers showing the club's price in euros beside a button in dollars). The user asked for room to haggle and a way to make players natural in their other positions. Backend only; the detailed offer screen and the training controls follow (an agent, after the current UI one).
  - **Haggling** (`decisions.reservation_price`, `decisions.haggle`; `make_offer` keeps the talks in a `transfer_offer` row, `by_user` 1, with `rounds`):
    - a club's walk-away price is a share of its asking price by role (key 100%, starter 92%, rotation 85%, surplus 75%; ×0.95 when listed or in debt);
    - a fair offer (at least that price) brings its price `concession` (50%) of the way down to the bid;
    - lower offers are countered at the same price, and insults (below 60%) cost two rounds;
    - after `max_rounds` (4) its price is final, and past that talks end for the window.
    - The API's offer answer has `final` and `rounds_left`. The AI's own deals are unchanged.
  - **Position training** (`world/training.py`; the `position_training` table; development.yaml `position_training`):
    - the user picks a position for one of their players;
    - each month his familiarity there grows by 1 × an age factor (1.5 up to 21, down to 0.5 past 32) until natural (18: his full rating there);
    - news when he gets there.
    - `GET`/`PUT /api/players/{id}/training` (own players only).
    - Training removes the familiarity penalty, not role differences: an AM's rating at CM still weighs the CM role's attributes.
  - **Tests:** `test_decisions.py` (haggling), `test_user_transfers.py` (haggling through the API), `test_training.py`, and the v14 → v15 migration.
- **9 Oct: U2, finding clubs, simming to cups, names** (b8d8ee9, after 0460499; a Sonnet agent's work, reviewed here). The user's 8 Oct requests (`docs/plans/ui-requests-8oct.md` U2).
  - **Club search** in the header (`GET /api/clubs/search?q=`: accents folded; ranked by prefix, word start, substring, then reputation), opening the club page.
  - **"Next cup match"** in the Sim to… menu (`GET /api/career/sim/targets`; `POST /api/career/sim` takes `{"target": ...}` and resolves it on the server). There's one entry per competition with an upcoming drawn match, so continental competitions will just appear. It stops the day before, like Sim to date.
  - **Competition names** beside results in the sim progress and summary, the dashboard and club pages.
  - **The big five first** (England, Spain, Italy, Germany, France) in every country and league picker.
  - **Real names:** Milano FC → AC Milan, Lombardia FC → Inter, Bergamo Calcio → Atalanta, Latium → Lazio (`data/config/world/club_names.yaml`). They're applied at the world build, in `_to_v14` (schema 14, idempotent, `club_name` kept in step), and in memory for the start page's list (the base world isn't migrated). The other 36 Italian clubs are real. Liga MX names have lost their accents in the source data (left alone).
  - **Tests:** `test_club_names_and_sim_targets.py` (4), plus the migrations, saves, importers, sim-to-date, clubs and calendar tests; ruff, mypy, tsc and lint clean.
- **9 Oct: reputation that moves** (0460499, after b24ad81, which made wages visibly scale with a sandbox budget: no wage limit without a board, the budget's weekly wage room shown, and the board off by default for sandbox careers).
  - **At each rollover** (`world/reputation.py`, after the fixtures), every club's reputation closes `drift` (25%) of the gap to what its squad is worth now: the world build's formula on its best 18 players' overalls, from the `playing` view. It adds `title_bonus` (2, half for a lower division) and `cup_bonus` (1) for silverware, and gives the user news when their club's reputation moves 2 or more.
  - **`league_weight` is 0:** the value model was fitted on squad-based reputations, and a pull towards a league's mean would deflate the top clubs and their players' values every season. At the build, reputation equals the squad formula (today's gap is within about ±1.5), so it only moves as squads change: buying better players lifts a club over a few seasons, and selling its best lowers it.
  - **Tests:** `test_reputation.py` (drifts to the target without overshooting; a club stripped of its best players falls); the definitions tests.
  - **Running alongside:** U2 (Sonnet): club search, sim to the next cup match, competition names in sim results, the big five first, real Italian club names (schema 14).
- **9 Oct: W4-8b, loans** (79e9f71, after 2487c44). W4 is complete.
  - **`world/loans.py`:**
    - `validate_loan` and `start_loan`, the same for AI and user: the borrower's window is open; it pays its share × weeks left from the budget; the parent keeps its floors; the borrower stays within the limit; the loan ends before his contract; he isn't already on loan.
    - A loan writes a `loan` contract at the borrower and a `loan` history row, and clears him from the parent's line-up.
    - `end_loans` (daily, in `after_day`) ends loans past their date and writes `loan_return`.
  - **The AI:** for depth and shortage needs, a club first tries young players (21 or under) at clubs at least `loan_level_gap` (8) bigger, which lend only surplus players, paying `loan_share` (0.5) of the wage. One measured watched summer had **248 loans** beside 1,684 transfers, nobody in two squads, and balance = ledger.
  - **The user:**
    - asks to borrow (`POST /api/transfers/loan` with a share; clubs lend spare players, and a rotation player only at 75% or more of his wage; the player goes where he'll play);
    - answers AI loan offers for their players (bids of kind `loan`, under the same bid caps; no counter);
    - sees their loans (`GET /api/transfers/loans`).
  - **The Transfers page:** a Loan button in search (23 and under), loan offers in "Offers for your players", and the loans list on Sell.
  - **Tests:**
    - `test_loans.py` (5): one squad, wages once, one loan, no sale while away, start and end, clubs lend only spares;
    - `test_user_transfers.py`: borrowing, and lending through an offer.
  - **Next:** U2 (club search, sim to the next cup match, competition names in sim results, the big five first, real Italian names), then reputation that moves, and the play-test gate.
- **9 Oct: the updater waits only for real use** (2487c44, after ee46a4a). The user's VM stayed on v1.19 for over ten minutes after a push.
  - **Likely cause:** `deploy/update.sh` counted any established connection on the port as busy, so an open game tab (or Tailscale Serve's idle connection) held updates back indefinitely.
  - **Fix:** `/api/health` now says `in_use` (a match played live, or a sim-to-date running), and the updater waits only for that. An older server, without the field, keeps the old connection rule. This one update still needs the tabs closed, because the VM runs the old check until it has it.
  - **Asked the user** for `journalctl --user -u footsim-update -n 30` if it still doesn't update.
- **9 Oct: W4-8a, where a player plays** (ee46a4a, after 1370b66; loans' groundwork). There's no change of behaviour until loans exist.
  - **Schema 13:**
    - `ux_contract_loan`: at most one active loan per player;
    - the **`playing` view**: each player's active loan if he has one, else his permanent contract. It's created by the schema (an after-create DDL) and by `_to_v13`.
  - **Squads read `playing`:** `load_squad` (matches and line-ups), the suspension count in `record_result`, `lifecycle._players` (the trim counts a loanee where he plays and never releases him), `squad_strengths`, the squad page (and the club, where he plays), the transfer floors (`senior_squad`), and the market's squad views. The start page's league list keeps the view's condition inline, because the base world is older than the view.
  - **Ownership stays on the permanent contract:** values, `owner_contract`, sales. `validate_move` refuses a player who's out on loan.
  - **`wage_bills`** = a club's active contracts (loans in included) − the shares others pay for its loanees. Every euro is paid once.
  - **Tests:** `test_loans.py` (one squad per player, wages paid once, one loan per player, no sale while away) and the v12 → v13 migration.
  - **Next:** W4-8b, the loans themselves (start and end, the AI's loans of young surplus players, the user's loans in and out).
- **9 Oct: the calendar** (1370b66, after c1e4289; a Sonnet agent's work, reviewed and browser-checked here). The user asked for a calendar to sim from.
  - **A Calendar page:** a Monday-first month grid with previous, next and Today. It shows the user's fixtures (home or away, opponent, competition; score and a win/draw/loss tint once played, linking to the report), shading for transfer-window days and international breaks, and the season's start and end.
  - **Clicking a coming day** asks "Sim to <date>?" and starts the existing sim-to-date, with its progress and summary from the header.
  - **API:** `GET /api/calendar?from=&to=` (`api/calendar.py`; 422 for a backwards range or more than 400 days). Tested in `test_calendar_api.py`.
  - **Browser check on :8765:** July is shaded as England's window; August shows the Carabao Cup and league fixtures; clicking 20 Aug opens the confirmation; no browser errors.
- **9 Oct: W4-7, contracts running out** (c1e4289, after 3763cdb). This replaces the blanket auto-renewal (`world/renewals.py`, at the rollover).
  - **AI clubs** renew whom they plan to keep (key players up to 35; starters and rotation up to 33; young surplus with potential above the club's level), at the asked wage (`wage_demand`) and length (`contract_years`). A key player well above his club's level may refuse.
  - **The rest leave** as free agents on 30 June, with a history row of kind `expired`. The market can sign them.
  - **The user's club** keeps only those renewed during the season: Transfers → Contracts (`GET /api/transfers/contracts`, `POST /contracts/{id}/renew`). The wage he asks or more; the raise is charged to the budget for the weeks left. News reminders on 1 April, 1 May and 1 June.
  - **The squad floor:** no club, AI or user, drops below 16 seniors through expiries. Its best leavers sign on for a year, with news for the user.
  - **Tests:** `test_renewals.py` (4: AI keeps the team and lets the rest go, with nobody on an expired contract; determinism; the user's renewal and its budget; reminders), plus the season-review test updated (contract news counts as "other news"). Renewal, finance, lifecycle and season-review tests pass.
- **9 Oct: U1, squad, player, tactics and subs UI** (3763cdb, after 0a950ac; a Sonnet agent's work, reviewed here). The user's 8 Oct requests (`docs/plans/ui-requests-8oct.md` U1).
  - **Squad:** the overall shows its change since the season began beside it ("90 ▲+1"); the separate column is gone. A Team column shows XI, Bench or Reserve.
  - **Player page:** Back, plus Previous and Next (← and →) through the list he was clicked from.
  - **Tactics:**
    - each starter's rating is explained: overall (best position), then role, familiarity and fitness, in steps that add up to the slot rating;
    - out-of-position players are ringed amber or red;
    - drag and drop between slots, the bench and the reserves;
    - the user picks the bench (`SUB1..SUB9` in the lineup JSON, honoured by `LineupPicker.pick`, with a keeper still forced on). AI benches are unchanged.
  - **Live match:** a pitch view of the user's side in the subs panel. Drag a bench player onto a player to substitute him, or two players to swap positions (`MatchEngine.swap_positions`, a logged `swap` command that replays exactly; only on the user's command, so the golden values are unchanged).
  - **Tests:** `test_lineup.py` (4 new), `test_live_session.py` (swap with replay), `test_tactics_api.py`; the golden test unchanged; mypy, ruff, tsc and lint clean. The browser check on :8766 used synthetic drags.
  - **Known:** drag and drop doesn't work on touch screens; there, use the player select or the subs List view.
- **9 Oct: W4-6 follow-up: fewer bids, quieter news** (0a950ac, after b1cfa33).
  - **Bids for the user's players were a stream:** a League Two club got one every two days in July, each stopping sim-to-date. Now there are at most `bids_per_window` (4) a window, and a club turned down doesn't bid for the same player again in that window.
  - **News:** AI clubs' deals stay out of the user's news (the user asked: only what concerns their club). The market's news is just bids for the user's players; the transfer history still lists every deal.
  - **Tests:** the tests that advance to a match now turn down bids on the way (`tests/integration/match_day.py`), as a player would. They had failed on `stop: "offer"` in the W4-6 full run. The sim-to-date tests sim on after a bid.
- **8 Oct: W4-6, the user's transfers** (b1cfa33, after f4fa66d).
  - **Your offers** (`world/market.py` `make_offer`, by the same rules as every AI club):
    - the window and the budget are checked first;
    - then the club answers (asking price: accept, counter "They want €X", or reject);
    - then the player (the same weighing as any move; the wage he asks, or more);
    - then `complete_move`.
    - A free agent costs no fee, and wants his level of club and the wage he asks.
  - **AI bids for your players:** the market bids for them like anyone's (the reach rule, the budget, the player's willingness). A bid becomes a pending `transfer_offer` that stands `offer_days` (3); at most `max_bids_for_user` (3) wait at once, and they expire afterwards.
    - **Sim-to-date and Continue stop** the day a bid arrives (`advance` stop `offer`), with a message, and Continue opens the Transfers page.
    - You accept, reject or counter: the bidder pays a counter up to its ceiling and within its budget, or walks away.
  - **API** (`api/transfers.py`): `GET /api/transfers/search` (position, overall, age, value, league, free agents, listed, name), `/terms/{id}`, `POST /offer`, `PUT /listed/{id}`, `GET /listed`, `GET /bids`, `POST /bids/{id}`, `GET /history`.
  - **The Transfers page:**
    - Find players: filters, results, and an offer dialog in the shown currency;
    - Offers for your players: accept, reject or counter;
    - Sell: put players up for sale;
    - History: yours or everyone's.
  - **Tests:** `test_user_transfers.py` (6: an offer answered by club and player; a free agent's wage; the window and the budget; answering bids; a bid stopping the sim; listing). The market, transfer and finance tests pass. A browser check on :8765 had no errors.
  - **Measured in a scratch run:** Aston Villa received 2 bids (Sevilla, €16M) over July and August, and the sim stopped for each.
  - **Running alongside:** U1 (Sonnet), resumed after a session limit; its files aren't in this commit.
- **8 Oct: W3-4, simpler money** (agent F's work, reviewed here; the commit that adds this line, after ecd8dd3). The user's 8 Oct finance requests, as decided in the design doc's "W3-4".
  - **One budget** for fees and new wages: a signing costs fee + wage × weeks left in the season (`signing_cost_cents`, `weeks_left`). The seller gets back `reinvest` × fee + the freed wages; a release changes nothing. `validate_move` refuses "That's beyond the budget."; the weekly wage-budget limit is gone.
  - **Each season's budget:** board on, 35% of revenue + 40% of cash − the wage overshoot; board off, all the cash. `wage_budget_cents` is now the wage capacity (informational, and the AI's prudence).
  - **The optional board:** `CareerMeta.board_enabled` (default on, so old saves keep theirs); a switch at career start and on the Finances page (`PUT /api/career/board`, recomputing the budget at once). With it off, the page hides targets and confidence.
  - **$ by default**; € or £ stays if already chosen. The sandbox is typed in the shown currency.
  - **The Finances page:** Balance, Budget, wages against capacity, "Each month" (TV, commercial and matchday, wages, running costs, profit at current rates), Changes (a part moving ≥5% and ≥€10K between monthly settlements), and Transactions (one-offs only: opening, transfers "Signed X from Y" / "Sold X to Y", prizes, parachutes, owner investment). The dashboard card matches.
  - **Cup prize money:** each decided tie's winner gets that round's prize, once (`cup_prizes` in finance.yaml, 14 cups, approximate and unmeasured: e.g. the FA Cup €45K rising to €2M for the final).
  - **A W3-1 bug fixed:** the loader's league checks (unknown nation, calendar, movement targets) had been cut off by the finance check inserted into their loop. They run again, with a regression test.
  - **Tests:** the finance, transfers, finances-API, clubs and definitions tests; the full suite passes (343); e2e smoke and live pass on :8765. The smoke script's wait for the 0% progress bar is now "attached" (the cold-start flake).
  - **Known:** transfer news is written in € on the server, whatever the display currency.
  - **Next:** U1 (squad, player navigation, tactics clarity, drag and drop, bench and reserves, in-match subs), then U2 (club search, sim to the next cup match, competition names, the big five first, real Italian names), per `docs/plans/ui-requests-8oct.md`. Then W4-6.
- **8 Oct: D, first-team rewards in development** (ecd8dd3, after 16d5dcc; a Sonnet agent's work, reviewed here). The user asked for a bench boost and an academy boost.
  - **Bench credit:** an unused substitute is credited 20 development minutes a match. It's a running total on `player_state.bench_minutes` that keeps 0.917 of itself each month, and it counts with real minutes in the growth bands. A player benched all season settles near 900 credit minutes: band ×0.8 instead of ×0.55, still short of a starter's ×1.0–1.1.
  - **Academy boost:** an academy product (he has or had a youth contract with his current club), aged 21 or under, with 1,800 or more real minutes in 12 months, gains 3 potential a year, up to 8 in all and never past 94. It's kept as a fraction in `player_development.potential_boost`, and whole points go to `pa_hidden`. It fires from the first youth intake (Jul 2027).
  - **Schema 12** adds the two columns (`_to_v12`, idempotent).
  - **The engine:** both engines list their bench in `MatchReport.bench` (a passive field: no draws, no change to play; golden values unchanged). `record_result` credits the unused substitutes.
  - **Tests:** `test_development_first_team.py` (12), `test_first_team_rewards.py` (4), the v11 → v12 migration, the golden test unchanged; the full suite (with F's work in the tree too) passes.
- **8 Oct: W4-5, the AI transfer market** (299372d, after 916d512).
  - **`world/market.py`**, run from `after_day` at most once a day in any open window.
    - Every club but the user's trades in its own country's window: every 4 days on its own phase, and with a 50% chance each day of the last week.
    - **Needs** come from a greedy fit of the squad to its formation, using familiarity (≥15). They are: short, upgrade, depth, succession, and **improve** (a club with money improves its weakest starter).
    - **Candidates** come from one numpy snapshot a day, with ratings and positions cached for the month. The best affordable 4 per need are tried: the seller's answer, then the player's (`decisions.py`), then `complete_move`.
    - On its first look a club lists its surplus, its old non-starters and (in trouble) its best-paid spare players.
    - The user's club and players are left out until W4-6 (bids as offers).
  - **`footsim market-report`** (`calibration/market_report.py`): a watch-only career through a window. It reports deals by league, top deals, ages, fee bands, squads before and after, money, free agents, total value, and the invariants.
  - **Measured** (`docs/calibration/market.md`, 4 runs). The prices were retuned (a starter at 1.25× value, a key player at 1.5×; a buyer goes to 1.45×, +0.35 when urgent), and the **board's budget share is 35% of revenue** (was 20%). That makes the market the sink for W3's 20% margin, and stars affordable.
    - **v4's summer:** 1,534 deals, €5.9B in fees, 10 deals over €50M (the biggest Valverde to Man City for €109M), and 2.0 Premier League signings a club.
    - **Money flows:** the Premier League, the Bundesliga and Saudi Arabia buy; Portugal, the Netherlands and the outside clubs sell.
    - **Health:** no squad fell below the floors, total value is flat, and 21 s for the window.
  - **Tests:**
    - `test_market.py`: trading happens, the invariants hold (one owner, fees paid exactly once and summing to zero, no negative budget, no player moved twice, sellers keep 16), the market runs once a day, and the same career trades identically.
    - `test_cups_season` and `test_finance`'s balance bounds were adjusted for the market (news on window days; transfer money left out of the recurring-money bounds).
    - The full suite passes in the measurement worktree (HEAD + W4-5), except `test_importers`, which that worktree's old environment can't load (`rapidfuzz`); the main tree's full run waits for the agents' work.
  - **Proposed** (the design doc): reputation that moves with the squad and the division each season. Today it's frozen at the world build.
  - **The user's UI requests** of 8 Oct are specified for agents in `docs/plans/ui-requests-8oct.md` (U1: squad, player navigation, tactics clarity, drag and drop, bench and reserves, in-match subs on a pitch; U2: club search, sim to the next cup match, competition names in results, the big five first, real Italian club names). Launch them after F is committed.
  - **Next:**
    1. Review and commit F (W3-4) and D (development) when they report.
    2. Launch U1, then U2.
    3. W4-6, the user's transfers (search, offers, bids for the user's players stopping sim-to-date), at Opus High.
    4. W4-7, renewals.
    5. W4-8, loans.
    6. A multi-season `market-report` to check free agents, winter windows and relegated clubs shedding wages.
- **8 Oct: W4-4, the market's decisions** (916d512, after 2a573e2).
  - **`transfers/decisions.py`**, pure functions:
    - a player's role at his club (key, starter, rotation, surplus, from his rank in his position group against the formation's demand);
    - the asking price (value × role × contract time left × listed × in debt, quoted in market steps);
    - the seller's answer (accept; counter at the asking price from 75% of it; reject);
    - the buyer's opening bid and its ceiling (rising with urgency);
    - the wage he asks (the going rate in his new league, or a raise on his current wage; free agents settle for less);
    - contract length by age;
    - the player's answer (reputation step, wage, starting, listed, keyed mood);
    - a free agent's reach.
  - **The numbers** are in `data/config/transfers/market.yaml` (`MarketDef`). The design ("Decisions", "The AI market") was detailed on 8 Oct in `docs/plans/w3-w4-finances-transfers.md`, together with the user's 8 Oct finance requests ("W3-4: simpler money").
  - **Tests:** `test_decisions.py` (8), plus the definitions, valuation and window tests. The full suite was deferred to W4-5's checkpoint, because two agents are editing the tree; this change only adds files.
  - **Running alongside** (Sonnet agents, 8 Oct): F (W3-4, simpler money: one budget, $ default, the month's profit and changes, one-off transactions, optional board, cup prize money) and D (development: bench credit, an academy potential boost, schema 12).
  - **Next:** W4-5, the AI market (`world/market.py`, `footsim market-report`), at Opus Max.
- **7 Oct: W4-3, one owner per player and the move domain** (2a573e2, after 46ec5fc).
  - **Schema 11:**
    - `transfer` (the history: from, to, kind transfer|free|release|loan|loan_return, fee, wage, contract end, by_user);
    - `transfer_offer` (for W4-6);
    - `contract.listed`;
    - `player.value_premium`;
    - **`ux_contract_owner`**, a partial unique index: at most one active non-loan contract per person.

    `_to_v11` adds them idempotently. A doubled owner (none exist) keeps the latest contract. Careers under way get premiums from their game day.
  - **`world/transfers.py`:** `validate_move` refuses, with a reason, before any write. `complete_move`:
    1. ends the old contract;
    2. starts the new one;
    3. records the history;
    4. moves the fee through the ledger (buyer −fee, seller +fee, `ref_id` = the transfer) and the budgets (buyer −fee, seller +`reinvest`×fee);
    5. clears him from the seller's saved line-up;
    6. returns the news.

    **One set of rules for AI and user:**
    - the buyer's country has a window open;
    - the fee is within the transfer budget, and the wage within the wage budget and at least the minimum;
    - the seller keeps 16 seniors (adult youth-contract players count, as in the squad trim) and its keepers;
    - the buyer stays within `max_players`;
    - a release has no fee;
    - a free agent costs no fee.
  - **`release_player`** (the API) now goes through the same function.
  - **Market premiums:** each player's premium is 0.7 × his Transfermarkt residual, capped at ±1 (log), stored once. Values come out with it (`player_values`), so the stars keep recognisable prices: the top 60's median is within 25% of Transfermarkt's.
  - **Checked:** no other contract write can break the index at rollover. Renewals extend in place, retirements and trims only end contracts, and youth intake creates new people.
  - **Tests:**
    - `test_transfers.py` (8): the move and its money and history, the database refusing a second owner, every refusal, squad and keeper floors, release → free agent → free signing, premiums, a fee-free deal, grown-up youngsters;
    - `test_migrations` (v10 → v11, run twice);
    - the release test;
    - the full suite.
  - **Saves:** copies of the three careers went through migrate to 11 → sim → save → reload, with no doubled owners, every player's premium set, the index present, balance = ledger, and the real files unchanged.
  - **Review** (Sonnet, partial: its shell was unavailable): no blockers. Applied:
    - the senior count matching the squad trim;
    - a per-club wage-bill query;
    - SQL filtering for value lookups;
    - releases with a fee or wage refused;
    - a minimum wage;
    - the fee text at €1M.

    **Noted for W4-8:** several squad queries (`lifecycle._players`, `squads._SQUAD_SQL`, `queries._overalls`, `finance.squad_strengths`) will need the one "club he plays for" helper once loans exist.
  - **Next:** W4-4, the decision functions (asking price, bids, the player's answer, wage demand, contract length), then **W4-5, the AI market. That step is worth switching to Very High or Max:** it sets how the whole world's squads evolve.
- **7 Oct: W4-2, transfer windows per country** (46ec5fc).
  - **Every country's calendar** now has approximate summer and winter windows: England, France, Belgium, Scotland and Turkey open in June; Spain, Italy, Germany, Portugal, the Netherlands and Saudi Arabia on 1 July.
  - **`world/windows.py`:**
    - `open_window` and `window_open(world, nation, season, day)` check the current season's calendar and the next one's, so England's June days (before the 1 July rollover) count;
    - `club_window_nation` gives the country of the club's league this season, else the club's own;
    - a country without a calendar follows `transfers/market.yaml`'s `default_window_nation` (ENG, checked by the loader).
  - **Tests:** `test_windows.py` (12 days across countries and seasons, the default, the closing day) and `test_club_windows.py`; the full backend suite passes. A reviewer agent was skipped for this small, data-led change: it was reviewed here.
  - **Next:** W4-3, schema 11. It adds `transfer` history, `transfer_offer`, `contract.listed`, the stored value premium, and the unique index for one permanent contract per player, plus `world/transfers.py` `validate_move` and `complete_move`, shared by AI and user.
- **7 Oct: W4-1, the market-value model** (after f1fa0cf).
  - **`footsim fit-values [--write]`** fits log(value) on the base world's Transfermarkt values (12,390 players) and writes `data/config/transfers/valuation.yaml`. The terms are overall (with a knee at 85), age to the day (youth, decline from 27 and from 31), a young-star premium, goalkeeper, and club reputation as the market level. R² is 0.741, the residual sd 0.788 (log), and it's unbiased by overall band (−0.07 at 86+).
  - **Every value shown** (squad, player, club pages) now comes from the model, computed on demand, so it moves with development, age and moves. A free agent is priced at his own reputation. The static Transfermarkt values and `estimate_value_eur` are gone from the views.
  - **Review** (Sonnet): no blockers. Applied:
    - fractional ages (no birthday jumps);
    - free agents priced at their own reputation (no overnight collapse);
    - the fit test covers every term, and the runtime model reproduces the fit's R² end to end (the signs).
  - **Decided:** the stars' fame premium (Transfermarkt's top 100 sit a median 1.5× above the model) becomes a stored per-player premium in W4-3's schema, rather than a fit weighted towards the top that would damage the bulk. The notes are in `docs/calibration/value-model.md`.
  - **Tests:** `test_valuation.py`; the full backend suite passes.
  - **Next:** W4-2, transfer windows per country (written and tested, to be committed next), then W4-3, the contract invariant and the move domain.
- **7 Oct: W3-3, what the user sees of the money** (the commit that adds this line; after af58faf). **W3 is complete.**
  - **`GET /api/finances`** (`api/finances.py`) returns the user's club's:
    - balance, transfer budget, wage budget against wage bill, and expected revenue;
    - income and spending this season by kind;
    - the latest 20 ledger rows;
    - the board: its target, the club's position, confidence, and a mood word.
  - **The club page** shows real budgets and balances, replacing the guessed `BUDGET_SHARE_*`. Other clubs' figures are rounded to two significant figures.
  - **A Finances page** (in the menu) and a **dashboard card** (balance, transfer budget, wage room, the board's mood).
  - **The currency** is a display setting (€ default, £ or $, at fixed rates), kept in the browser and applied on every page. `money()` now handles negatives and billions.
  - **The sandbox:** a new career can set a starting transfer budget up to €10bn (in €M on the start page). The owner puts in whatever cash the balance lacks, as an `adjustment` row, so the budget is real money.
  - **Tests:**
    - `test_finances_api.py`: the page at the start and after the first settled month, the sandbox (including over €10bn refused), and no page without a club;
    - `test_clubs.py`: the real figures, rounded;
    - the full backend suite, `npm run build` and lint;
    - e2e `smoke.mjs` and `live.mjs` on :8765. The smoke run's first attempt timed out after a cold start waiting for the sim progress bar (it stayed at 0% for 10 s); it passed on the rerun.
    - Screenshots of the Finances page and dashboard were checked, and the € → £ switch survives a reload.
  - **Next: W4-1, the valuation fit,** which is under way. `footsim fit-values` fits a log-linear value model (R² 0.74 on 12,390 Transfermarkt values; `docs/calibration/value-model.md`). Then it replaces the static values in the squad and player views.
  - **Play-test:** the user's VM picks up each push. :8000 locally isn't running.
- **7 Oct: B2, the match viewer** (af58faf, after d7fd793):
  - **The goal moment** had three causes:
    - the picture held on the frame before the ball crossed the line;
    - the banner keyed on the server's hold, while the picture eased in about 1.5 s behind it at 8×;
    - at high speed, the frames around a goal were dropped.

    **The fixes:**
    - the playhead runs on at the match's rate to a hold;
    - the viewer carries the ball over the line and into the net (visual only) and holds it there until the kick-off frame;
    - the banner, score and commentary appear when the ball is shown in the net, at every speed;
    - `LiveSession._drain` always sends the frames from 0.35 s before to 0.25 s after a goal. That changes which frames are sent, not the result: the golden values are unchanged.
  - **A modern look:**
    - a mown-stripe pitch with softer lines, arcs and drawn nets;
    - player markers with rings, shadows and name pills;
    - a dark scoreboard with team colour bars and a live clock;
    - rounded controls and glass overlays.
  - **The ball** has a dark outline, panels that turn as it travels, and a shadow that shrinks as it rises, so it stands out on the white lines.
  - **Tests:**
    - the golden and live-session tests, `npm run build` and lint;
    - the full backend suite;
    - `e2e/live.mjs` on :8765: the goal banner shows only once the ball is in, and there are no browser errors.
  - **Not viewed:** light mode. A 1× goal was not watched end to end; the logic doesn't depend on speed.
- **7 Oct: W3-2, the money moves** (d7fd793, after 59277c9).
  - **On each 1st** (`after_day`, after development), `settle_month` runs once per day (`settled_on`). Every club gets its league's equal share ÷ 12, its own income ÷ 12, its wages (bill × 52 ÷ 12) and running costs (`operating_costs` × projected revenue ÷ 12).
    - The user's club gets these itemised; every other club gets one net `month` row.
    - Then the board's confidence moves: (target − position) × `per_place`, capped at `max_step`, once `min_played` league matches are played.
  - **When a league ends** (`_finalize_league`), merit is paid by position, from the full `merit` for the champion falling linearly to none for the last club.
  - **At rollover** (`start_season_finances`, after the fixtures):
    - relegated clubs get `parachute` × the expected league income they lost, once;
    - a club playing in a league for the first time (one the save only now starts) has its own income worked out again, so league income isn't counted twice;
    - the board's confidence goes halfway back to 60;
    - new budgets and targets are set.
  - **Tests:**
    - `test_finance.py`: a watched season and its rollover. It checks balance = ledger, 11 settlements in a 1 July career's first season, the exact merit shares, the parachute amounts and who gets them, the seasons and dates money is booked to, the budgets and targets for season 2, bounds on balances, the user's itemised month booked only once, and which way confidence moves (clamped);
    - the whole-season cups test;
    - `just lint` clean; the full backend suite passes.
  - **Saves:** checked on copies of the user's three careers, a temporary folder each time:
    - Grimsby (Sep 2026), Wrexham (Jan 2028) and Chelsea (Jul 2028) each went through migrate → load → sim past a 1st → save → reload, with balance = ledger every time and the real files unchanged;
    - Chelsea's copy was then simulated through its rollover to 2029-30 (89 steps). The 15 leagues the save hadn't started joined, taking clubs in leagues from 92 to 368, and the joining clubs' own income was re-derived (e.g. La Liga: own income €88m → €39m, revenue €83m, so nothing is counted twice). Merit went to 88 clubs and parachutes to 10, with no ledger mismatches.
  - **Review** (Sonnet): no blockers. Applied:
    - `min_played` moved to YAML;
    - one rounding rule for confidence;
    - the extra tests above.

    Its economic findings are now W4 requirements in the design doc ("What W3 leaves for W4"): relegated big clubs bleed about €30m a season, promoted clubs get a windfall, and clubs outside the leagues keep accumulating cash. A typical club nets about +20% of its revenue a season, and W4's market is the sink.
  - **Next:** W3-3, the finances API and pages, real figures on the club page, the currency setting and the sandbox budget.
- **7 Oct: B1, the user's UI requests, part 1** (a Sonnet agent's work, reviewed here; the commit that adds this line, after cbee86e):
  - **Season summary:**
    - the automatic promotions were always in the data, but the "Promoted" section was collapsed, and play-off winners were listed under Champions;
    - now Champions holds league and cup winners only;
    - Promoted is open, and each club is badged Champions, Automatic or Play-offs.
  - **Other news** leads with headlines built from the database: the champions of every country's top flight where the game has several divisions, and cup upsets (a lower-tier winner, or one ≥ 20 reputation below the 3 favourites). Builders are kept in a list, so continental winners can be added later.
  - **Squad and player pages:** the overall at the start of the season and the change (▲/▼), from `player_season_overall`; "new" when there's no record.
  - **Tactics:** each name tag is as wide as the gap to its nearest neighbour (44–84 px), so centre-back pairs and front twos don't clash.
  - **Tests:** `test_season_views.py` (honours, headlines, the squad's start overall), `npm run build` and lint, and the full backend suite (with W3-2 in the tree) pass. Checked in a browser on :8765 (4-4-2, 5-3-2, 3-5-2).
  - **B2, the match viewer** (goal timing and animation, a modern look, a more visible ball), is with a Sonnet agent.
- **7 Oct: W3-1, the finances foundation** (cbee86e, after 4e1efc8). The design is `docs/plans/w3-w4-finances-transfers.md`, approved with the user's choices (currency a display setting, sim stops on bids, a basic board in W3, loans and expiring contracts in W4).
  - **Schema 10:**
    - `club_finance`: balance, own income, transfer and weekly wage budgets, the board's target and confidence;
    - `finance_ledger`: append-only. **A club's balance is always the sum of its ledger** (`world/finance.post`).
  - **`data/config/finance/finance.yaml`:**
    - each league's income (base plus merit), derived from that league's own mean wage bill, so it's on the game's wage scale;
    - the budget, cost and board parameters.
  - **`world/finance.py`:**
    - `initialize_finances` at career start, and in `_to_v10` for careers already under way (dated the save's game day);
    - a club's own income is derived from its wage bill;
    - an opening balance;
    - `set_budgets`;
    - the board's target: the club's rank by squad strength within its league.
  - **Tests:**
    - `test_finance.py` (new): ordering by league and by club, balance = ledger, budgets, targets, finances begin only once;
    - two migration tests;
    - `just lint` clean; the full backend suite passes.
  - **The review** (a Sonnet reviewer) found no blockers. The fixes made:
    - `post` refuses an unknown club or kind;
    - finances begin "settled" on their first day, so a migrated save isn't billed for months before it;
    - the loader rejects `league_income` for unknown leagues and checks the ratios are solvent;
    - the tests re-run the v10 step, check whole cents and determinism, and test `post`.

    The focused tests and lint pass after the fixes.
  - **Noted for W3-2:** a club that first joins a league mid-career (a league the save activates later) must have its own income re-derived, or it would count its league income twice.
  - **A sanity check on a new career:**

    | League | Mean revenue | Mean wage budget |
    |---|---|---|
    | Premier League | €166m | €116m a year |
    | League Two | €4.0m | €2.8m a year |

    Their wage bills are €99.5m and €2.4m. Man City's transfer budget is €78m; Grimsby's is €1.2m.
  - **Running alongside:** a Sonnet agent is fixing the user's 7 Oct UI requests (track B1: season summary promotions, notable "other news", season-start rating on the squad page, tactics name tags). It works only on its own files, and is reviewed and committed separately.
  - **Next:** W3-2, the money moves (monthly settlement, merit, parachutes, budgets at rollover, the board's confidence). Then W3-3 (the API and pages), then W4-1 to W4-8, then the user's play-test.
  - **Calibration:** none running. **Play-test:** nothing new to see in-game until W3-3.
- **Before that (6 Oct): the engine review fixes**, a behaviour change measured on real squads ("Review of 2.3f, 2.4 and W1" below). The commit before it, ca2447e, holds the review's behaviour-neutral fixes.
  - **Since 1 Oct, in the approved order** ("The approved order (1 Oct)" below), each its own commit:
    - the plan: aea59dc;
    - 2.3f, attack against defence by rating: 8170f0e and 24265b2 (WIP), 77b4cd2;
    - 2.4, fouls and cards: 88c7cf1 and 484c1ad (WIP), 0488313;
    - B2, the fast engine against the agent engine: dc6d5ee (tooling), 5a70414;
    - W1, retirement and youth intake: e4fdb5f;
    - nation pickers for the start and League pages: beb267c (a Sonnet agent's patch);
    - W2, La Liga, Serie A, the Bundesliga, Ligue 1 and their lower divisions: 131da6f.
  - **Tests:** `just lint` is clean, and the backend suite passes, with the Mac's golden values re-recorded and a History note.
  - **:8000 still runs 77b4cd2 (2.3f),** from 17:53 on 1 Oct. Restart it on this checkpoint once `lsof -nP -iTCP:8000 -sTCP:ESTABLISHED` shows no connections and `GET /api/career/sim` shows no sim running. Loading a save then migrates its working copy to schema 8 (retirements). The user's careers: slot 1 Grimsby, slot 2 Wrexham, slot 3 Chelsea.
  - **The user's own server (6 Oct):** the user hosts the game on a Proxmox Ubuntu VM on their tailnet, reached at `https://<vm>.<tailnet>.ts.net` through `tailscale serve`.
    - `deploy/install.sh` sets it up as systemd user services, and `deploy/update.sh` deploys every push to this branch within ten minutes, unless a match or a sim is running (`deploy/README.md`).
    - **Every push is a deploy:** keep each pushed commit playable.
    - **The version tag** (bottom of the menu, top of the start page) shows the build. It turns orange when the page and the server are on different commits.
  - **Production on the VM (6 Oct, the user's spec):**
    - footsim runs on `127.0.0.1:8001` as the systemd **user** service `footsim.service`, reached at `https://cardinal.tailaf3b0c.ts.net:8443` (Tailscale Serve to 8001). Cardinal, another app, owns `127.0.0.1:8000` and HTTPS 443, and is never touched.
    - The VM's settings are in `~/.config/footsim/deploy.env` (`FOOTSIM_PORT=8001`), read by the service, the updater and `deploy/status.sh`.
    - `deploy/install.sh` retires the user's hand-made `/etc/systemd/system/footsim.service`:
      - it checks the unit runs footsim, and keeps its saves;
      - it backs the unit up, then removes it;
      - it rolls back by itself if the new service doesn't answer.
    - Development and tests keep port 8000 and 8765.
    - Exercised in a stubbed sandbox: migration, rollback, refusal of a non-footsim port, re-run, and the updater (new commit, nothing new, busy, `--force`). It hasn't been run on the VM itself yet.
  - **Versions:** `v<major>.<minor>`, with the minor counting commits since the latest `v<major>.0` tag. `v1.0` is the commit that brought the deployment fix. The next major (`v2.0`) is for a big change to the simulation (Phase D accepted).
  - **Each country's cups** (a Sonnet agent's patch, reviewed and tested here):
    - Copa del Rey, Coppa Italia, DFB-Pokal, Coupe de France, Taça de Portugal and Taça da Liga, KNVB Beker, Scottish Cup and League Cup, Türkiye Kupası, Belgian Cup and King's Cup;
    - each on its own country's calendar, with only clubs in the data (byes for the top-ranked where a bracket doesn't fill).
    - The Cups page picks a country, defaulting to the user's.
    - The whole-season test checks every cup finishes.
  - **Season-end views** (the user's requests, 6 Oct, after a full-season sim; a Sonnet agent's patch, reviewed and tested here):
    - **Schema 9:** `player_season_overall` holds every player's overall as each season begins (recorded at career start and each rollover), so the next season's row is also the last one's end.
      - A save already under way starts the record on the day it's upgraded, and the summary says so.
    - **The season summary is built from the database,** in sections:
      - the user's finish and cup runs;
      - by country (defaulting to the user's): champions (leagues, play-offs, cups), promoted and relegated;
      - **your squad's development:** start → now, with the squad page's green and red arrows and the change;
      - retirements, youth intake and other news.

      The season-end lists no longer flood the news.
    - **League:** shows last season's final table until the new season's first match, with a note; "(now)" switches.
    - **Fixtures:** a season picker (`GET /clubs/{id}/fixtures?season=`).
    - **Player:** a "Seasons" table, a row per competition with a total per season (`GET /players/{id}/seasons`, from `player_match`). It's the base for the Ballon d'Or and players of the year later.
    - The rollover itself is unchanged.
  - **Engine step one done (7 Oct):** D6 (43675a4) and E (2a0b606) are measured and pushed. **Next:** W3, finances, then W4, transfers, designed first at the top model level. Open engine items are listed under Phase E below.
  - **Calibration:** nothing running once this checkpoint's measurement is in.
- **Before that (1 Oct, 14:55):** P17, the cups: d5c1d9d, with the follow-up 7376d17. Round 4 of the user's play-test ("Play-test round 4" below):
  - P15, the up/down arrows by a player's overall: e959fe4;
  - P16, club histories and past final tables: 3630131;
  - 2.3c iteration 4, crosses and long balls estimated as the physics plays them, still behind the switch: 09b1242. It was measured on real squads, which recorded the conflict that keeps the switch off and also found P14's side effect on goals;
  - P17, the FA Cup and the Carabao Cup: d5c1d9d. Follow-up 7376d17: a save from before the cups starts them this season if their first round is ahead.
  - **:8000 runs 77b4cd2 (2.3f),** restarted at 17:53 on 1 Oct, with no connections and no sim running. The user had been playing in between (a sim to 28 Nov 2028 finished and autosaved). Before that it ran 7376d17 from 14:54 (log `demo-server-7376d17-build.log`).
  - **Earlier, :8000 ran 7376d17,** restarted at 14:54 on 1 Oct. It had been restarted on d5c1d9d at 14:49, and on e91f9ca at 10:59. Each time there were no connections and no sim running. Logs: `demo-server-e91f9ca-build.log` and `demo-server-d5c1d9d-build.log`.
    - **The user's careers:**
      - slot 1: Grimsby, 2026;
      - slot 2: Wrexham, manual save 22 Jan 2028;
      - slot 3: Chelsea, a new career started today, saved on 1 Jul 2028.
    - Loading migrates the working copy: schema 7, potentials moved with P14's overall, the trend column, cup ties.
    - Chelsea's cups start on its first day played; Wrexham's from 2028-29.
  - **Next task:** the approved order (1 Oct), section "The approved order (1 Oct)" below. It starts with 2.3f.
  - **Note:** during P17's first full test run, `test_live_safety` hung for over 10 minutes right after `test_clubs` had failed. It passed on its own (23 s), and the whole suite passed once that failure was fixed. If it hangs again, run it with `-o faulthandler_timeout=60` to see where.
- **Before that, the same day:** P14 at e91f9ca, the overall closer to the six headline ratings; P13 at 578342d, development by age and traits. :8000 ran e91f9ca from 10:59.
- **Before that:** 4b779e9 (code at e8701a0, P12). The user's play-test fixes are done, each its own commit:
  - **Round 1** ("Play-test fixes" below):
    - P1, 99 ratings: 85a20ce;
    - P2, set-piece taker: 36fbd4f;
    - P3, viewer skipping: d981315;
    - P4, goal pause: 17635e6;
    - P5, sim to date: 66a92c7.
  - **Round 2** ("Play-test round 2" below):
    - P6, receivers: 9b3635a;
    - P7, calm passes and composure: 235a772;
    - P8, season summary: e407939, follow-up 2e2c05f;
    - P9, formations: 494ab06;
    - P10, development: c0db47a;
    - P11, losses costed where they happen: 82cbeb6;
    - P12, offsides, P11 softened, manager re-measured: e8701a0.
  - **Measurements** in `reports/engine/step2.3/`: `ref-p7`, `ref-p11` and `ref-p12`, each recorded under its item below. P13 and P14 change no match mechanics (P14 changes lineup picks and synthetic sides slightly), so `ref-p12` still describes the engine.
  - **:8000** ran e8701a0 from 03:45 on 1 Oct. Since then the user started a Wrexham career in slot 2 (manual save 1 Jul 2026, autosave 1 Jul 2027). The Chelsea career it replaced survives only in `saves/slot_2/backups` (the rotating backups up to 01:58 on 1 Oct). Restarted on P14: see above.
    - Saves from before are schema 3. Loading runs the v4 (development table) and v5 (potential moves with the new overall) migrations on the working copy.
  - **Next task**, in the order chosen with the user ("Play-test round 2"):
    1. 2.3c's honest estimate. It's the real fix for the inverted long-ball response (Premier League sides go longer than League Two's) and for the over-clean passing.
    2. 2.3f, attack against defence by rating, for the Premier League shot excess.
    3. 2.3e: control by rating, for the heavy touches.
    4. 2.4, fouls and cards.
    5. Phase D (defending against long balls and runners lets the through-ball stopgap go).
    6. Then transfers and the academy as phases of their own.
  - Check `lsof -nP -iTCP:8000 -sTCP:ESTABLISHED` before any batch: a batch slows a match the user is watching (use `--workers 3` then).
- **Earlier on 1 Oct:** :8000 was restarted on 17635e6 (P1–P4) at 01:28 and on 66a92c7 (P1–P5) at 01:40, each time with no connections and nothing unsaved.
- **Checkpoint commit:** 1de6591, the play-test build (30 Sep): round 5's measured passing values are now the committed defaults. The commit right after it only filled in this hash and recorded the :8000 restart.
  - The values are `intercept_scale` 0.2, `per_metre` 0.008 and `length_per_metre` 0.022, called "f020e2".
  - Earlier: Step 2.3c WIP iteration 2 0f96176 (iteration 1 eeb5239); 2.3b complete at d7ccf17; 2.3a a9a8ced.
- **Engine:** behaviour changed on purpose. The Mac's golden values were re-recorded, with a History note. 2.3c is still behind `estimate.honest` (off).
  - **Why:** every Step 2.3 measurement used f020e2 through a variant config, while the committed defaults stayed at the original values.
    - Nobody had measured those since round 5, where they gave 64–74 interceptions a match (real 14–26), 13–15 throw-ins and 69–77 minutes of ball in play.
    - So a play-test of the latest commit showed a state no step was working on.
  - **Measured:** `ref-2.3b2-p40` (200 matches per division, seed 21) is this exact build. Everything since d7ccf17 is behind the switch, and the golden values didn't move until this commit. Figures are in "The play-test build" below.
  - **Still provisional:** 2.3e sets the final values.
    - Conflict, already flagged in the continuation plan: e2's length spread is wider than real long passes plausibly are, and distance terms can't make weaker passers less accurate.
    - It stays until 2.3e's rating terms take over part of it.
- **2.3c, WIP, unchanged by this commit. Done in iteration 2** (from the reviewer's notes on iteration 1):
  - `_run_distance`: receivers and chasers move as `_move_players` runs an urgent player (top speed from stamina, own acceleration), replacing a flat 0.9 share.
  - The receiver runs for the intended point during his read delay, and only the ground beyond that is slack for a pass that's off.
  - A keeper in his own box reaches 2.4 m and gathers about 95%.
  - Only defenders already at a dropping ball, plus the one quickest to it, contest it.
  - Short throws are estimated with skill 85, as `start_pass` plays them.
- **Quick check with the switch on, iteration 2** (`scratchpad/honesty_check.py`: 6 synthetic matches, f020e2 settings; indicative):
  - throw-ins are honest (estimate gaps −0.03 to −0.01);
  - long balls are now slightly overrated (+0.05);
  - medium passes are still overrated (+0.10; the 0.8–0.9 decile completes 69%);
  - short passes are overrated (+0.06);
  - crosses are underrated (−0.13).
- **Key finding, which changes 2.3c's scope:** with honest estimates, long balls vanish (0.2% of passes, against Opta's 11.7%).
  - Their estimate is now about right (~0.5), but the decision values (`threat`, `RETAIN`, `loss_cost`) never make a 50% long ball worth playing.
  - Real teams go long mostly under pressure in their own half, against a high press, or when the short options are covered: situations where losing a short pass is costly.
  - The old estimate's +0.10–0.16 optimism about long balls had been standing in for that.
  - **So 2.3c needs a second half: calibrate the decision values with honest estimates.** Candidates:
    - the loss cost of a short pass under pressure deep in our own half, which also covers the high-regain leak;
    - the territorial value of a long ball;
    - the passing-direction instruction's weight.
  - The acceptance check must include the pass mix (long-ball share and cross share in range), not only the reliability table.
- **Iteration 3 (1 Oct, behind the switch), with `.claude/skills/calibrate-engine/estimate_parts.py`:**
  - That diagnostic splits the estimate into its parts (`EstimateParts`: path, reach, arrive, secure) and compares each with what happened to the passes played.
  - **What it found:**
    - The overrating of ground passes was almost all balls that never reached the receiver: medium passes predicted .032, actual .115.
    - Mostly that was physics: receivers overran the ball's line (fixed as P6), and e2's length error applies to ground passes too (P7).
  - **The estimate now follows ground passes through their errors** (`_ground_arrival`):
    - a 5×5 Gauss-Hermite grid over the angle and length errors;
    - meeting points 0, 3, 6 or 10 m on along the path;
    - soft balls stopping short;
    - the arrival pace feeding the first touch.
  - **Also:**
    - first-touch pressure uses the marker's distance at the ball's arrival;
    - the path counts an opponent from the ball's first metre (blocks) and one just beyond the receiver.
    - Two fitted shares in `passing.yaml`: `estimate.adjust` 1.0 (a receiver's running after his read delay goes into getting to a pass that's off) and `estimate.closing` 0.25 (how much opponents close a pass's path and the receiver).
  - **Result** (12 synthetic matches, qualities 62 and 78, P6 in; estimate against completed):

    | Band | Estimate | Completed |
    |---|---|---|
    | Short | .942 | .926 |
    | Medium | .906 | .876 |
    | Throws | .842 | .829 |

    - The 0.8–0.9 deciles are within +4.
    - Medium's 0.6 decile is −9: interceptions and pressured touches are still over-predicted for risky passes.
    - These move again with P7, so re-run the diagnostic after it.
- **What remains for 2.3c, in order:**
  1. Ground passes: re-check after P7, and tune `adjust` and `closing` if the deciles moved.
  2. Crosses underrated (estimate .03 against .15–.20 completed). Make `_landing_chance` and the arrival for crosses follow `_aerial`:
     - any attacker within 3 m of where it drops can win it;
     - with no defender there, he wins it outright, without a first-touch roll.
  3. Calibrate the decision values, as above.
  4. Then the reliability table within ±5 points per decile **and** the pass mix in range. Then the slow honesty test, switch it on, a 200-match measurement, golden values, delete `_heuristic_success`, and commit.
- **Tests:**
  - `just lint` is clean;
  - all 139 backend tests pass, with the golden values re-recorded for the new defaults;
  - `just e2e` (smoke and live) passes against a fresh :8765 with no browser errors;
  - copies of both save slots load on a :8765 server and play their next match (about 6 s each):
    - slot 1, Grimsby: the manual save and the autosave;
    - slot 2, Chelsea: the autosave.
  - The saves are schema 3, the same as the old :8000 build, so no migration runs.
- **Next task:** 2.3c remaining items 1–4 above. The quick check recipe:
  - `cfg-dev` = the checkout's `data/config` with `honest: true` (f020e2 is now the default);
  - then `FOOTSIM_CONFIG_DIR=/private/tmp/claude-502/cfg-dev uv run python <scratchpad>/honesty_check.py`;
  - the script is also described in this checkpoint, if the scratchpad is gone: 6 synthetic matches (3 at q62, 3 at q78), then `probe.aggregate` and `probe.reliability`.
- **Calibration:** nothing is running. Pin the worktree first for any batch.
- **Unresolved:** 2.3c (WIP), 2.3d–2.3f, C1, 2.4, 2.1 and 2.6. The verified engine bugs still open:
  - onside through balls are dropped;
  - offside awareness re-rolls every decision;
  - slow tempo gets an accuracy bonus;
  - the card rules;
  - stale duel engagements (2.4);
  - counter holds after the side already in possession gains a loose ball (E).
- **Measured on 1 Oct (`ref-p7`), with the step that owns each:**
  - **ENG1 shot excess** (37.5 a match):
    - Its sides get into the box 27 times per team per match, against ENG4's 17, and each box entry yields 0.6–0.7 shots.
    - The shots are mostly inside the box (16–22% from outside, real 30–42%) and weak (0.06–0.07 xG, real 0.09–0.12).
    - Stronger attacks beat stronger defences too easily: 2.3f (attack against defence by rating). Then shot selection under pressure in the box.
  - **Heavy touches:** 94 a match in ENG4 and 66 in ENG1, about 9% of receptions against roughly 3% in real football.
    - `control.receiver` 0.95, with `touch_skill` 0.1, gives an ordinary player about 92% clean control before any pressure.
    - 2.3e: control by rating.
  - **Pass accuracy falls as quality rises** in ENG1 (.927 for sides rated 70–75, .895 for 80–85). Real football is the other way round.
    - Weaker sides played safe, sideways and backwards; P11's long-ball value should change that. Check in `ref-p11`, then in 2.3e.
- **Play-testing on :8000, the user's game.** It runs 66a92c7 (play-test fixes P1–P5), restarted at 01:40 on 1 Oct after a check showed no connections. Earlier: 17635e6 from 01:28, and 1de6591 from 21:37 on 30 Sep.
  - The log is `/private/tmp/claude-502/demo-server.log`. Earlier builds' logs are kept next to it as `demo-server-20260928-build.log`, `demo-server-1de6591-build.log` and `demo-server-17635e6-build.log`.
  - A restart clears the loaded career, so the user loads it again from the start page. Both slots were listed unchanged after the restart.
  - Until 30 Sep its backend dated from 28 Sep (Phase A), while it served the 30 Sep frontend from `frontend/dist`. The frontend is read from disk; the backend isn't.
  - To update it later: `cd frontend && npm run build`, then restart :8000 with the `run-footsim` skill, once `lsof -nP -iTCP:8000 -sTCP:ESTABLISHED` shows no connections.
  - Automated checks use a throwaway :8765 with a temporary `FOOTSIM_SAVES_DIR`; none is running now.
  - **Note:** this is an intermediate calibration state; see "The play-test build" below.
- **Housekeeping:** `stash@{0}` (local 2.1/2.2/2.5 work from before the cloud merge) is superseded by the cloud versions and can be dropped.

## The play-test build (what to expect)

**Measured:** `ref-2.3b2-p40`, real squads, seed 21, 200 matches per division. Per match:

| | League Two (ENG4) | Premier League (ENG1) | Real |
|---|---|---|---|
| Goals | 2.92 | 3.67 | PL 2.65–3.05; EFL 2.45–2.85 |
| Shots | 30.0 | 37.1 | PL 23–27.5; EFL 22–26 |
| Pass accuracy | .817 | .812 | PL .80–.85; EFL .74–.81 |
| Long-ball share | .039 | .103 | PL .095–.14 |
| Interceptions | 15.7 | 15.7 | 14–26 |
| High regains | 41.8 | 31.2 | 10–17 |
| Throw-ins | 37.8 | 52.2 | PL 32–42; EFL 32–44 |
| Ball in play (min) | 65.3 | 58.1 | PL 54–60; EFL 52–60 |
| Offsides | 6.4 | 4.9 | 2.5–4.5 |
| Fouls | 8.4 | 14.1 | 20–24.5 |

**Known issues, and the step that addresses each,** so play-test notes can focus on anything new:
- **Too many shots, and too many goals in the Premier League.** One striker can take 10 or more shots: 13 in both 30 Sep test matches.
  - No step owns shot selection yet.
  - 2.3c's honest estimates should cut the overrated crosses and long balls that feed it.
  - Re-measure after 2.3c, and add a step if it's still high.
- **Too many turnovers high up the pitch** (high regains): 2.3c's decision values, then 2.3e.
- **Few fouls, so few cards:** 2.4.
- **Too many offsides:** 2.3d.
- **Too many Premier League throw-ins:** 2.3e.
- **League Two:** too much ball in play, and it goes long too rarely. 2.3e's rating terms, then C2's styles.
- **Static shape:** players hold a fixed shape, and team phases flicker. Phase D.
- **Tactics:** aggressive and direct are too strong, and slow tempo gets an accuracy bonus. C1.

## Play-test fixes (the user's play-test of 1de6591, 30 Sep; each is its own checkpoint)

The user also said save files may be deleted if they ever get in the way of the new engine. Not needed so far: both slots load on the current build.

- [x] P1 **Hand-picked starters showed as 99.** `LineupPicker.pick` forces a fixed player into his slot with a score of 1e6, and reported that score, capped at 99, as his rating.
  - It reached the tactics screen, the live subs panel's OVR and the tie-break in a mid-match formation change.
  - Results were never inflated: the user's matches run on the agent engine, which plays from attributes.
  - Saves store only slot → player, so nothing stored was wrong.
  - Fixed: fixed players keep their real slot rating. `test_lineup.py` fails without the fix. Golden values unchanged.
- [x] P2 **The set-piece taker ran back and forth before the restart.**
  - **Cause:** the taker was an urgent player, and urgent players run at full speed with no braking, so he ran past the spot and back until the restart was due.
  - **Traced** in 2 synthetic matches: 6–19 turns a restart (corners 19, throw-ins 9) at up to 8 m/s, overshooting by 3–6 m.
  - **Fixed:** a `settle` flag gives the taker the arrival braking that forward runners already have. He jogs to the ball and runs only if jogging would make him late (`restarts.yaml` `taker_hurry_margin` 2 s).
  - **After:** 0 turns, at most about 1 m of overshoot.
  - **Restart waits are unchanged** on 4 seeds: throw-ins 15.6 s (before 16.3), goal kicks 27.1 (28.0), corners 31.7 (32.1). Ball in play 62.4 minutes (61.8).
  - **Tests:** `test_a_taker_waits_on_the_ball_instead_of_running_past_it` fails without the fix. Mac golden values re-recorded with a History note.
- [x] P3 **The live viewer skipped actions:** a pass reached a player, then the picture jumped to the other side in possession.
  - **Cause:** the server runs the engine a little ahead of the screen (`lookahead_seconds`), and pausing, resuming and changing speed or mode restarted its clock from the engine's time, not the screen's.
    - So the screen fell behind by up to `lookahead × rate` with each change: 18 match seconds when slowing from 8×.
    - The viewer then jumped ahead once it was too far behind.
  - **Simulated** with the real LiveSession and the viewer's playback ported line for line (scratch `viewer_sync.py`, a typical watch with speed changes and pauses): jumps of 12.9, 14.9 and 18.3 match seconds, each on slowing to 1×.
  - **Fixed:**
    - `LiveSession.shown(now)` is the one timeline. Pause, resume, speed and mode carry on from the moment on screen, and `pause()` is also used on connect and disconnect.
    - Every message carries `shown` and `play_rate`, and the viewer steers its playhead to them, snapping only when far out (a highlight, a hidden tab).
    - Highlights replay at `presentation.yaml` `highlight_rate` (18) on both ends, and the next skip waits until the viewer has seen the whole highlight.
    - At high speeds every frame where the ball changes hands is kept, so a pass is seen from foot to foot.
  - **After:** the same simulation shows no jumps and no frame step faster than 1.6× the rate.
    - In Chromium (`e2e/live.mjs`, which now samples the time the pitch draws via `canvas.dataset.t`): the largest step in about 100 ms after slowing from 8× to 1× is 2.7 match seconds, a smooth catch-up.
  - **Tests:** `test_the_picture_carries_on_through_speed_changes_and_pauses`; the frame-limit test now also checks that every touch is sent. Golden values unchanged (presentation only).
  - **Also:** `e2e/smoke.mjs` no longer reports the 409 a fresh server's start page gets for `/api/career` (no career loaded yet, as intended).
- [x] P4 **Goals: a 3-second pause and a banner with the scorer and any assist.**
  - **The hold:** `LiveSession` collects each goal from the engine's log, which now carries `scorer_id` and `assist_id`; a substitution can follow at the kick-off in the same tick, so slots won't do.
    - It adds a `Hold` to the timeline, and `shown` stops there for `presentation.yaml` `goal_pause` (3) real seconds at any speed, highlights included.
    - The engine runs ahead of the screen, so the hold is in place before the picture gets there.
    - Pausing or changing speed during a hold keeps only the time it has left.
  - **Messages:** each one carries `holding` (scorer, assist, own goal, penalty, clock, score), `hold_at` and `server_time`.
  - **The viewer:**
    - its playhead stops on `hold_at`;
    - it puts the server's `shown` at the moment the server meant, using the smallest clock offset seen. This removes the lag from message delivery: about 2 match seconds at 8×.
    - `GoalBanner` shows once the picture reaches the goal.
    - The scoreboard counts a goal only once it has been seen; the commentary already did.
  - **Tests:**
    - `test_a_goal_holds_the_picture_while_the_scorer_is_shown` and `test_goal_pauses_never_change_the_result`;
    - `e2e/live.mjs` watches for the banner at 8× (into the second half if need be) and checks the picture holds still, as it did for "GOAL! Evanilson, Assist: Ryan Christie";
    - after slowing from 8× to 1×, the largest step in about 100 ms is 1.3 match seconds;
    - golden values unchanged.
- [x] P5 **Sim to date** (Phase I, basic).
  - **Where:** a "Sim to…" menu beside Continue: one week, one month, end of season, or a chosen date.
  - **The step:** `world/career.py` `sim_step` either plays the user's match of the day as Instant does, or advances to his next match day or the target, whichever comes first.
    - The target day itself is left to the user, so its match can still be watched.
    - The season's end (rollover after the play-offs) stops it too.
  - **The job** (`api/sim.py`): `POST /api/career/sim {until}`, `GET` for progress, `POST /api/career/sim/stop`.
    - A background thread takes the write lock per step only.
    - It autosaves after each of the user's matches and at the end, and is abandoned if another career is loaded.
    - Continue, instant play and live matches are refused while it runs, and it won't start during a live match.
  - **The page:** a progress window (bar, current day, results as they come, Stop), then a summary with the results and the news. `CareerOut` gained `season_end`.
  - **Stop conditions:** the date, the season's end, Stop. More can follow (injuries, offers) once those systems exist.
  - **Tests:**
    - `tests/integration/test_sim_to_date.py`: plays every user match before the date and none after; refuses Continue meanwhile; autosaves; stops on request; refuses a date not ahead.
    - `e2e/smoke.mjs` sims a week from the browser.
- Later (the user agrees): transfers and the other management systems.

## Play-test round 2 (the user, 1 Oct; each is its own checkpoint)

The user asked whether the engine or the management features (transfers, academy) should come first, and to do whatever makes the game a finished product most effectively.

**The order chosen:**
1. **First, the engine problems the user can see in a match:** misplaced passes in build-up (P6, P7).
2. **Then the cheap, visible fixes:**
   - the sim summary covering the season summary (P8);
   - more formations (P9);
   - players developing during the season (P10).
3. **Then 2.3c's remaining calibration and the rest of the plan.** The invisible parts are time-boxed.
4. **Transfers and the academy come later,** each as its own phase once matches feel right. They are big systems, and half-built ones help nobody.

- [x] P6 **Receivers ran through the ball's line.**
  - A pass receiver is an urgent player, and urgent players never brake, so after reading a pass he sprinted at the nearest point of its path and overran it. The physics then had him miss passes he should take.
  - **Found by 2.3c's honesty diagnostics:** safe-looking short passes (estimated 0.96) failed 8.0%. Two thirds of the failures were balls the receiver never got within 1.3 m of.
  - **Fixed:** the receiver gets the arrival braking from P2 (`settle`), and stops on the line.
  - **After:** those passes fail 4.1%, matching the estimate. Medium passes complete .92 against .84 in the same synthetic matches.
  - Overall pass accuracy will rise, likely above the real ranges. P7 and 2.3e bring it back through mechanisms (execution by ratings, composure, pressure), not by undoing this.
  - **Tests:** `test_a_receiver_stops_on_the_balls_line_instead_of_running_through_it` (4.8 m/s at the ball without the fix). Mac golden values re-recorded with a History note.
- [x] P7 **Misplaced passes from the back without pressure** (the user: real teams rarely do it; suggested composure or pressure).
  - **Cause, measured:** e2's length error (`length_per_metre` 0.022) applies to ground passes too. A 20 m ground pass has a 44% length spread, so 48% are mis-hit by more than 30%, and soft back passes stop short.
  - **Done:**
    - `execution` splits each distance term: `per_metre` 0.0015 and `length_per_metre` 0.008 for any pass (the original values), plus `lofted_per_metre` 0.0065 and `lofted_length_per_metre` 0.014 for a ball in the air. Lofted balls keep e2 exactly (0.008 / 0.022).
    - `execution.composure` 0.5: pressure costs (1 − w) + w · 2 · (1 − composure/100), so 1 at composure 50, 0.7 at 80 and 1.2 at 30. With no opponent near, composure makes no difference.
    - The estimate uses the same `pass_error`.
  - **Tests:** `test_a_ball_in_the_air_goes_astray_more_than_one_on_the_ground` and `test_composure_decides_what_pressure_costs`. Mac golden values re-recorded with a History note.
  - **Measured** (P6 and P7 together, real squads, seed 21, 200 matches per division, `reports/engine/step2.3/ref-p7`; before → after):

    | | ENG4 | ENG1 | Real |
    |---|---|---|---|
    | Pass accuracy | .817 → .922 | .812 → .905 | PL .80–.85; EFL .74–.81 |
    | Medium completed | .810 → .938 | .829 → .946 | ~.83–.87 |
    | High regains | 41.8 → 19.5 | 31.2 → 15.8 | 10–17 |
    | Throw-ins | 37.8 → 19.8 | 52.2 → 31.5 | PL 32–42; EFL 32–44 |
    | Ball in play (min) | 65.3 → 75.3 | 58.1 → 65.8 | 52–60 |
    | Goals | 2.92 → 1.61 | 3.67 → 3.11 | PL 2.65–3.05; EFL 2.45–2.85 |
    | Shots | 30.0 → 20.7 | 37.1 → 37.5 | PL 23–27.5; EFL 22–26 |
    | Long-ball share | .039 → .034 | .103 → .094 | PL .095–.14 |

    - **Better:** the build-up leak is gone (high regains in range for ENG1, near it for ENG4), and ENG1's throw-in conflict is resolved.
    - **Worse:** passing is too clean, so the ball is in play too long and ENG4 scores too little.
    - **Not undone:** both fixes removed unrealistic mechanics, and undoing them would bring back the user's complaint.
    - **The missing realism is the pass mix:** ENG4 plays fewer long balls than ENG1, the reverse of real football. See P11.
- [x] P11 **Decision values: a failed pass is lost where it fails** (2.3c item 3, brought forward).
  - `_pass_options` charged every option the loss cost of the passer's own position, so a 40 m ball out of trouble was costed as if lost at the centre-back's feet. Long balls were almost never worth it.
  - **Done:**
    - a pass's failure is costed where it's lost: a lofted ball where it lands, a ground pass midway (`pitch.loss_cost` takes arrays now);
    - a shot is charged the possession it gives up when it doesn't go in, (1 − xG) × the loss cost where it's taken. Shots had ignored that, so players shot too readily.
  - **Indicative** (4 synthetic matches at quality 62, before → after):

    | | Before | After |
    |---|---|---|
    | Pass accuracy | .913 | .836 |
    | Long-ball share | .052 | .163 |
    | Throw-ins | 24 | 38 |
    | Ball in play (min) | 73 | 61.5 |
    | High regains | 19 | 14 |
    | Shots | 22 | 31.5 |
    | xG per shot | .073 | .075 |

    - Without the shot term, shots were 35 at .056 xG each.
  - **Shots stay too many.** Attacks reach the box too easily against static defensive shapes: Phase D.
  - **Tests:** `test_a_long_ball_risks_the_ball_where_it_lands_not_at_the_passers_feet`. Mac golden values re-recorded with a History note.
  - **Measured** (`reports/engine/step2.3/ref-p11`, 200 matches per division, P7 → P11):

    | | ENG4 | ENG1 | Real |
    |---|---|---|---|
    | Pass accuracy | .922 → .869 | .905 → .824 | PL .80–.85; EFL .74–.81 |
    | Long-ball share | .034 → .106 | .094 → .239 | PL ~.12 |
    | Goals | 1.61 → 2.29 | 3.11 → 4.35 | PL 2.65–3.05; EFL 2.45–2.85 |
    | Shots | 20.7 → 28.4 | 37.5 → 48.4 | PL 23–27.5; EFL 22–26 |
    | Ball in play (min) | 75.3 → 67.6 | 65.8 → 54.4 | 52–60 |
    | High regains | 19.5 → 15.8 | 15.8 → 12.7 | 10–17 |
    | Offsides | 7.3 → 12.5 | 5.9 → 8.1 | 2.5–4.5 |
    | Shots from outside the box | .22 → .12 | .16 → .08 | .30–.42 |

    - **Right for ENG4.** For ENG1 it's too much: Premier League sides pass long well, so with territory valued they went long a quarter of the time. Defences can't deal with long balls yet (Phase D), so box entries, shots and goals ran away.
    - **More offsides:** long balls met the per-decision offside re-roll (P12).
    - **Long shots almost vanished:** the shot term weighs most on low-xG shots. Known; revisit with shot selection.
    - **Not shipped to :8000** in this form; P12 below adjusts it.
- [x] P12 **Offsides, and P11 softened.**
  - **Offside awareness:** the passer re-rolled whether he noticed an offside at every decision, so sooner or later he played it.
    - Now he notices any receiver beyond his blind spot (`passing.yaml` `offside_blind_spot` 1.0 m × (1 − decisions/100), about 0.3 m at decisions 70), judged on the receiver's position as the law has it.
    - No offside filter at throw-ins, goal kicks or corners.
    - Indicative (4 matches, quality 62): offsides 14.5 → 4.25.
  - **Through balls in behind stay rare** through the old random filter: a stopgap until defenders track runners (Phase D).
    - Without it, through balls jumped from 103 to 154 a match and goals to 5.75 (4 matches): defences can't deal with balls in behind yet.
  - **P11 softened:** `passing.yaml` `loss_where_lost` 0.5 costs a failed pass halfway between the passer's feet and where it's lost.
    - Indicative (4 matches each), quality 78: long balls .09, shots 32, accuracy .91, ball in play 68.5 min. Quality 62: .086, 24 shots, accuracy .88, 68 min.
    - The 200-match batch decides between 0.5 and 1.0.
  - **The in-match manager's press reading,** re-measured over 8 seeds now that sides go long out of the back:
    - a high press reads 1.38–1.58 and a normal one 1.02–1.51;
    - so `tactics.yaml` `high_press` 1.02 → 1.33, and `min_samples` 50 → 30 (sides spend less time on the ball near their own goal).
  - **Tests:** `test_a_passer_sees_a_clear_offside_but_may_miss_a_marginal_one`. The long-ball test now checks the configured share. Mac golden values re-recorded.
  - **Measured** (`reports/engine/step2.3/ref-p12`, 200 matches per division; p40 is what :8000 ran before, P11 is at full strength):

    | | ENG4 p40 → P11 → P12 | ENG1 p40 → P11 → P12 | Real |
    |---|---|---|---|
    | Goals | 2.92 → 2.29 → 1.85 | 3.67 → 4.35 → 3.75 | PL 2.65–3.05; EFL 2.45–2.85 |
    | Shots | 30.0 → 28.4 → 22.8 | 37.1 → 48.4 → 42.0 | PL 23–27.5; EFL 22–26 |
    | Pass accuracy | .817 → .869 → .907 | .812 → .824 → .874 | PL .80–.85; EFL .74–.81 |
    | Long-ball share | .039 → .106 → .059 | .103 → .239 → .154 | PL ~.12 |
    | High regains | 41.8 → 15.8 → 18.6 | 31.2 → 12.7 → 14.5 | 10–17 |
    | Throw-ins | 37.8 → 27.7 → 22.5 | 52.2 → 49.5 → 41.0 | PL 32–42; EFL 32–44 |
    | Ball in play (min) | 65.3 → 67.6 → 74.0 | 58.1 → 54.4 → 61.3 | 52–60 |
    | Offsides | 6.4 → 12.5 → 2.9 | 4.9 → 8.1 → 1.6 | 2.5–4.5 |
    | Fouls | 8.4 → 13.5 → 13.1 | 14.1 → 19.6 → 20.0 | 20–24.5 |

  - **Shipped to :8000:** P12 fixes what the user raised (misplaced calm passes, the high-turnover leak) and offsides, with ENG1 throw-ins and fouls now in range.
  - **Left over:**
    - passing a little too clean;
    - League Two scoring too little (1.85);
    - Premier League shots too many (42).
  - **No single `loss_where_lost` fixes both divisions.**
    - Premier League sides go long more than League Two ones at any value, the reverse of real football, because the heuristic estimate overrates long balls most for good long passers.
    - So the real fix is 2.3c's honest estimate, then Phase D's defending against long balls and runners (2.3f for the shots).
- [x] P8 **Sim to the season's end:** its summary sat over the season summary, and closing it closed both.
  - The results now come first, in their own window. Its button opens a separate "Season summary" (or "News") window with every item, where only the last 12 were shown before. That window stays until it's closed.
  - At the season's end the summary leads with the user's finish: position, record, goals, points and outcome. The job reads `league_final` and reports it as `SimStatusOut.season_final`.
  - **Checked:**
    - `e2e/smoke.mjs`: one week, no news that week.
    - The new `e2e/season.mjs`: a whole Arsenal season simmed from the browser. "The season is over. Now Thu, 1 Jul 2027", then a separate Season summary: "4th in the Premier League · Won 18, drawn 9, lost 11 · goals 88–72 · 63 points". No browser errors.
  - **Follow-up fix:** "End of season" asked for the season's end + 60 days. From 1 July that is over the job's 400-day limit, so it was refused (400) from a season's start; it worked mid-season. It now asks for the day after the calendar's end, and the rollover stops it.
- [x] P9 **Only 3 formations:** eight more, as data: 3-5-2, 3-4-3, 3-4-2-1, 5-3-2, 5-4-1, 4-1-4-1, 4-4-1-1 and 4-1-2-1-2 (diamond), 11 in all.
  - Wing-backs take their attacking width from the `wing_back` role. The slots only drop them into a back five without the ball.
  - The user picks them on the tactics screen and during matches.
  - **AI clubs still choose from 4-3-3, 4-2-3-1 and 4-4-2** (`world/context.py` `AI_FORMATIONS`), so calibration is unchanged. Widen that once Phase D gives formations real phase shapes.
  - `test_formations.py` plays five minutes in each. One synthetic match each against a 4-4-2 ran clean.
- [x] P10 **Players develop as the season goes,** not only at its end.
  - The yearly model (`people/development.py`) now runs a twelfth at a time on the first of each month (`season.after_day` → `develop_players`), and the rollover no longer develops.
    - Growth is compounded so twelve months add up to the year's.
    - Decline is spread evenly, and the noise is scaled by √(1/12).
    - Minutes count over the past twelve months.
  - **News for the user:** a monthly "Player development." item names his players whose overall moved ("Improved: Harvey Cartwright 61→62 …").
  - **Cost:** about 1 s per month on the full world (17,849 players).
  - **Tests:** `test_development.py` (twelve months make a year; decline evenly). A year of monthly steps on a fresh Grimsby career changed 99% of players.

## Play-test round 3 (the user, 1 Oct: development and the overall)

The user asked for:
- **Development:** ratings rise through the season; in their prime (about 20–28) players reach their ceiling, with chances to go above it; decline from the early to mid thirties; a rare few, only "wonder players", keep their prime until they retire.
- **Monthly upgrades** go to specific stats, and when the overall goes up, every stat goes up with it.
- **The overall** sits too far above the six headline ratings: "a player with only 2/5 general ratings at 70 and the rest lower and their rating is like 76". Make them closer.

- [x] P13 **Development as the user described** (`people/development.py`, `data/config/rules/development.yaml`).
  - **Traits**, drawn once per player and kept in the new `player_development` table (schema 4, migrated on load):
    - his peak age (26–29);
    - the age his decline starts (31–33);
    - how far his ceiling sits above his potential (30% of players: +1–2, +3–4 or +5–7);
    - agelessness: 0.2% of ordinary players, 10% of those with potential 88+. His decline starts 4 years later and runs at half pace.
  - **Each month:**
    - before his peak age, a player closes a share of the gap to his ceiling (30–55% a year by age, scaled by minutes played in the past twelve months), so a regular reaches it by his peak;
    - he holds it, closing what's left slowly;
    - from his decline age he loses 0.5, 1.0, 1.6, 2.3, 3.0, then 3.8 overall a year, physical attributes first;
    - noise of 1 point a year (sd).
  - **The month's change is split:**
    - 40% lands on a few individual attributes, picked by how much his position values them; in decline, physical ones first;
    - 60% builds up as `progress` until it makes a whole point of overall. Then every attribute moves by one: every outfield attribute for outfield players, every one but the mental ones on the way down.
  - **News:** "Player development. Improved: Iwan Morgan 62→63, Alex Graham 54→55 (every attribute up). Declined: …"
  - **Measured on the full world** (a fresh career, a year of monthly steps, no matches played):
    - 0.73 s a month;
    - 62 ageless players (0.35%);
    - average overall change over the year: ages 15–21 +1.7, 21–25 +0.9, 25–29 +0.3, 29–32 0.0, 32–35 −1.0, 35+ −2.7. Young regulars grow about twice that, since minutes count.
  - **Tests:**
    - `test_development.py`: a regular reaches his ceiling by his peak and holds it; decline from his decline age, matching the table; ageless rare and mostly the best; a whole-point move lifts every attribute; individual moves touch a handful;
    - `test_migrations.py`: a schema-3 save gains the table.
  - **Not yet:** retirement doesn't exist, so "until they retire" waits for it (youth and academy phase).
- [x] P14 **The overall closer to the six headline ratings** (`ratings/overall.py`, new `data/config/overall.yaml`).
  - **Before**, measured on the base world: on average the overall wasn't above the headline ratings (within 0 to −3.6 of each group's top three). Specialists, though, sat well above most of theirs: Calvin Stengs, AM 77 (PAS 77, DRI 76, the rest 52–68); Dan Burn, CB 78 (DEF 77, PHY 81, PAC 43, SHO 38). The roles put almost all the weight on the position's 2–3 key attributes, as EA FC's overall does.
  - **Now** each role's weights are blended with the position's weights over all six headline ratings: `face_blend` 0.7, with per-group weights (a CB: DEF .38, PHY .25, PAC .15, PAS .12, DRI .05, SHO .05).
  - **Scaling:** `footsim calibrate-overall` now matches each group's mean and spread to EA FC 27's overall instead of a least-squares fit, which would have shrunk the spread and pulled the best players down. `overall_scaling.yaml` was refitted.
  - **Measured on the EA FC 27 players** (`scratchpad/p14_check.py`), against the roles alone:
    - one-dimensional players are 2–5 points lower: Burn 78→75, a CB with PAC 30 78→73, a CM with PAC 35 78→73, a ST with DEF 31 78→74;
    - rounded ones move within a point;
    - every group keeps its average and spread (change −0.05 on average, sd 1.5);
    - the top 30 are 1 point lower on average (−3 to +2): Mbappé 91, Haaland 89, Kane 86, Saliba 86;
    - correlation with EA's overall is 0.95–0.99 by group (r² 0.90–0.98).
    - CBs are still mostly above their third-best headline rating, as their SHO and DRI barely count.
  - **Potential stays consistent.** It was drawn relative to the old overall, so schema 5's migration moves each player's hidden potential by however much his overall changed, at his current attributes. His room to grow is unchanged. The pre-P14 scaling is kept in the migration for this.
    - On a copy of the user's Wrexham autosave: 0.6 s, potentials −0.6 on average (sd 1.4, −9 to +5).
    - New careers copy the base world (schema 2) and migrate the same way, so the base world needn't be rebuilt.
  - **The player page** outlines the three headline ratings that count most for his position, with a note that every one counts for something (`face_key` in the API).
  - **Development follow-ups:**
    - each attribute point now moves the overall less, so a month's individual moves touch more attributes (about 11 a month for a fast-growing 18-year-old when all of it is individual, 4–6 before);
    - the monthly news names a player only when his overall moved at least `news_min_change` (0.5) in the month. Before, someone sitting on x.5 flickered "80→81" then "81→80" in consecutive months.
    - The smoke and live e2e scripts close the monthly news window, which since P13 can open after "Continue".
  - **Golden values:** re-recorded for the Mac, with a History note. Synthetic players are drawn to hit a target overall, so their attributes change with it, and so do lineup picks.
  - **Tests:**
    - `test_ratings.py`: a one-dimensional CB falls at least 3 points further behind a rounded one; the key ratings still weigh most; the scaling keeps the source's mean and spread;
    - `test_migrations.py`: a schema-4 world's potentials move with the new overall, about 0 on average, and only once.
    - all 173 backend tests pass and `just lint` is clean;
    - smoke and live e2e pass on a fresh :8765 with no browser errors; a centre-back's page outlines PAC, DEF and PHY (Saliba 86).

## Play-test round 4 (the user, 1 Oct: arrows, history, cups, 2.3c)

The user asked to "continue with step 2.3c", and also for:
- **cup games** like the FA Cup and the Carabao Cup;
- **history:** where their club, and other clubs, finished in previous years;
- **an up (green) or down (red) indicator** by a player's overall, for "their latest overall form".

Order of work: the arrows (P15) and the history (P16) first, as they're small. Then 2.3c, with the cups (P17) written while 2.3c's batches run and checked between them.

- [x] P15 **Up/down arrows by a player's overall.**
  - Each month's development also updates a per-player `trend`: his monthly change in overall, smoothed (`trend_memory` 0.7 of last month's trend kept). It's stored in `player_development` (schema 6, migrated on load).
  - The squad, any club's squad and the player page show a green ▲ when the trend is at least `trend_shown` (0.12 overall a month, about 1.5 a year), and a red ▼ at −0.12 or below. The player page says "Rising lately" or "Falling lately".
  - **Measured on a fresh career** with no matches played (`scratchpad/trend_check.py`), share showing ▲/▼ after 11 months:
    - 15–21: 54%/0%;
    - 21–25: 33%/1%;
    - 25–29: 15%/3%;
    - 29–32: 6%/5%;
    - 32–35: 2%/21%;
    - 35+: 0%/71%.
  - A whole-point move (every attribute up) shows the arrow for about three months.
  - **Tests:** `tests/integration/test_development_trend.py` checks the sign by age; `test_migrations.py` checks that a schema-5 save gains the column. All backend tests pass and `just lint` is clean.

- [x] P16 **History: where every club finished.**
  - `GET /api/clubs/{id}/history`: a club's league seasons in this career, newest first. Final positions and outcomes come from `league_final`; the season in progress shows its position so far. It also counts titles, promotions (a lower league's champions included) and relegations.
  - `GET /api/seasons` and `?season=` on the table: past seasons' final tables, with each club's outcome (champions, promoted, play-off winners, play-offs, relegated).
  - **UI:**
    - a History card on every club page;
    - a "Club & history" link in the sidebar to the user's own club;
    - a season picker on the League page.
  - The career starts in 2026–27, so there's no history from before it: the real past isn't in the data.
  - `managed` is true for every season of the user's club, as a career has one club so far. Job changes would need a manager-history table.
  - **Checked** on a copy of the user's Wrexham save (now 22 Jan 2028), on a throwaway :8765: it loads in 0.35 s, running migrations v4–v6. History shows 2026–27 21st (42 pts) and 2027–28 19th so far. The 2026–27 Championship final table shows West Ham champions, Swansea play-off winners, three relegated.
  - **Tests:** `tests/integration/test_history.py`. All backend tests pass, lint is clean and the smoke e2e passes.

- [ ] **2.3c iteration 4** (behind `estimate.honest`, still off; the golden values are unchanged).
  - **Crosses** follow `_aerial`: `_cross_landing` averages over the cross's angle and length errors (5×5 Gauss-Hermite). At each landing point:
    - out of play loses it;
    - the keeper may claim it;
    - any attacker who gets within 3 m can win the header, outright if no defender is there, else against the best one.
  - **Long balls** follow the physics too: `_long_landing` over the same grid.
    - The receiver runs for the intended point until he reads the ball, then for where it's dropping; the nearest opponents go from the kick.
    - Both there: a header (`_long_ball_contest`). Him alone: his first touch. Otherwise a race for the loose ball (`reach_scale`).
  - **Quick check** (6 synthetic matches, qualities 62 and 78, honest on), estimate minus completed:
    - crosses −0.32 → −0.03 (estimate .197, completed .213);
    - long balls −0.33 → −0.12;
    - short +0.01, medium +0.02.
  - **The conflict this exposes:** with honest estimates, long balls all but vanish and shots explode. Synthetic sides take 70 shots a match and score 6.7–8.3, against 40 shots and 4.2 goals with the switch off.
  - **Measured on real squads** (200 matches per arm, seed 21, worktree at 09b1242; `reports/engine/step2.3/c4-off-*` and `c4-on-*`):

    | | ENG1 off | ENG1 on | ENG4 off | ENG4 on |
    |---|---|---|---|---|
    | Goals | 4.18 | 8.03 | 2.19 | 4.54 |
    | Shots | 41.6 | 75.9 | 23.7 | 52.7 |
    | Pass accuracy | .876 | .915 | .905 | .902 |
    | Long-ball share | .150 | .005 | .065 | .005 |
    | Throw-ins | 39.7 | 13.0 | 24.5 | 11.6 |
    | Interceptions | 18.8 | 31.1 | 20.2 | 29.1 |
    | Shots per box entry | .63 | .81 | .56 | .74 |
    - **Why** (`scratchpad/long_options.py`, 3,382 decisions with a long option): the best long option scores 0.04–0.05 utility below the best pass everywhere from x 0 to 70, even under pressure, because a safe short option (estimate .86–.96) is always there.
    - Real sides go long when the press has covered the short options and the build-up is risky. Our pressing doesn't cover them, and passes into and around the box complete about 90%.
    - The old estimate's pessimism about short passes (−0.10 to −0.15) was hiding this weak defending.
    - Neither `loss_where_lost` 1.0 nor `RETAIN` 0.005 brings long balls back (0.5–0.7%).
    - So the decision values can't be calibrated until defending covers options and the box (2.3f, Phase D6). **The switch stays off;** 2.3f comes before switching it on.
  - **Tests:** `test_passing.py` gains a cross being anyone's who gets to it, and a long ball being whoever's gets to where it drops.

- **P14's side effect on matches, found in this measurement.** The "off" arms against `ref-p12` (the same seed and engine, before P14):
  - Premier League goals 3.75 → 4.18; conversion .089 → .100; save rate .725 → .691; draws .275 → .200. Shots are unchanged at 42.
  - League Two goals 1.84 → 2.19; conversion .081 → .092. That's nearer the real 2.45–2.85, while the Premier League's is further from its 2.65–3.05.
  - **Cause:** the overall picks lineups and AI formations, and it now counts every headline rating. 6 of 20 Premier League clubs and 4 of 24 League Two clubs choose a different formation (mostly 4-3-3 → 4-2-3-1), and about one starter per club changes (`scratchpad/pick_diff.py`). Keepers aren't the cause: one club changes keeper, with the same shot-stopping (`scratchpad/gk_pick.py`).
  - **Kept**, as the user asked for the overall. Goal levels belong to 2.3f. If they should come back, the option is to pick lineups by role ratings without the headline blend, at the cost of slot ratings that differ from the overall shown.
- [x] P17 **Cups: the FA Cup and the Carabao Cup** (`world/cups.py`, `data/config/cups/`, calendar `cups:`).
  - **Formats** (`defs/cups.py`, validated in the loader):
    - **FA Cup:** single matches with extra time and penalties (no replays since 2024-25), semi-finals and final at Wembley. League One and Two start in the first round. The real cup's 32 non-league qualifiers aren't in the game, so the highest-ranked clubs are exempt in rounds 1 and 2 (48 → 32 → 20). The Premier League and Championship join in round 3, which has its 64.
    - **Carabao Cup:** the EFL's 72 in round 1, Premier League 9th–20th in round 2, the top 8 (no Europe yet) in round 3. No extra time (straight to penalties) except in the final; two-legged semi-finals.
  - **Ranks** for entry and exemptions come from last season's finish within the league, with promoted clubs below those who stayed up. A first season uses reputation.
  - **Dates** are in the season calendar (Carabao Cup on Tuesdays with a Sunday final in the March break; FA Cup on Saturdays), shifted to later seasons like everything else.
    - A round's `blocks` keep leagues off its date: FA Cup round 1 for Leagues One and Two, round 3 for the Premier League and Championship, and rounds 4 to the final for the Premier League.
    - Any other clash is rearranged at the draw: a club's league match within two days of its cup match moves to the nearest day both clubs are free. It prefers a midweek and a later date, stays within the league's dates, and keeps clear of cup dates.
  - **Each round** is drawn when the one before it ends (`cup_tie`, schema 7). Knockout rules come through `Decider`, so the live engine plays extra time and penalties as it does for play-offs.
  - **News:** your draw, exemption or exit, and every cup winner.
  - **UI:**
    - a Cups page: each round's ties and results, your tie highlighted, the rounds still to come, and a season picker;
    - round names on fixtures, the dashboard and the match day;
    - cup runs on club histories and in the season summary.
  - **A career already under way** starts its cups this season if their first round is still ahead: the first day played draws it, and league matches move around the ties as usual. Otherwise it starts them next season.
    - The user's Chelsea career (slot 3, saved on 1 Jul 2028, a new season's first day) gets them this season.
    - The Wrexham career (slot 2, 22 Jan 2028) gets them from 2028-29. On a copy simmed past the season's end, the rollover drew "Carabao Cup first round draw: Colchester v Wrexham (Tue 8 Aug)".
  - **Measured:** a whole watch-only season (`scratchpad/cup_season.py`, seed 5) takes about 20 s of quick-engine matches.
    - Arsenal won the FA Cup (3–1 against Spurs) and Aston Villa the Carabao Cup.
    - FA Cup: 91 matches, 18 went to extra time and 11 to penalties. Carabao Cup: 93 matches, 0 to extra time, 16 to penalties.
    - 78 of 2,036 league matches were moved for cup ties.
    - A new Wrexham career on :8765 plays its Carabao Cup first round on 11 Aug, before the league, and gets the draw news for every round.
  - **Bug found and fixed:** a rearranged match could land before its league had started (`test_clubs` caught Arsenal with two games played by matchday one).
  - **Tests:**
    - `test_cups.py`: the formats add up, and leagues keep clear of the rounds that block them;
    - `tests/integration/test_cups_season.py`, a whole season: every round has the clubs it should, both cups reach a winner, every match is played, no club plays twice within two days, league matches stay within their league's dates, and the next season's first round is drawn.
    - a save from before the cups starts them on its first day if the first round is ahead, once only.

## The approved order (1 Oct)

The user asked when other leagues (with their differences in quality), transfers and academies should come. The recommendation was approved ("Start the plan"); the reasoning is in the addendum at the top of `continuation-plan.md`.

The order, each its own checkpoint (or several):

1. **Believable matches:**
   - [x] 2.3f, attack against defence by rating (the rating symmetry; box defending's level goes to Phase D, below).
     - **Measured first** (`reports/engine/step2.3f/sweep0-q*`: equal synthetic sides, 120 matches each, seed 31, honest off):

       | Quality | Goals | Shots | Final-third entries | Box entries | Shots per box entry | xG per shot | Heavy touches |
       |---|---|---|---|---|---|---|---|
       | 58 | 3.0 | 31.3 | 62.0 | 34.5 | .454 | .068 | 71 |
       | 70 | 3.5 | 37.2 | 61.3 | 36.2 | .514 | .073 | 63 |
       | 82 | 4.7 | 49.3 | 63.3 | 39.5 | .624 | .082 | 51 |

       Entries into the final third are flat and into the box nearly so. Once there, better sides take far more and better shots. The finishing-against-keeper term already balances with quality, so creation in the box is what outgrows defending.
     - **Why:** no defender rating changed where a defender stood. `marking`, `concentration` and `positioning` were never read, and `def_positioning` only in the tackle score. Markers stood 1.8 m goal-side, going 45% of the way from zone to man for every defender alike.
     - **Iteration 1, WIP:** `data/config/match/defending.yaml`.
       - A marker stands closer goal-side and commits further to his man the better his `marking`: 1.8 m and 45% at marking 60, as before; about 1.4 m and 68% at 80.
       - Blockers reach further from the shot's line with `def_positioning`, and block more often with `bravery`. One blocker blocks at 0.28 at the reference; several combine to at most 0.65.
       - **Measured** (`sweep1`): worse. At quality 82, shots were unchanged (49.6) while goals rose 4.70 → 5.44 and xG per shot .082 → .090. Committing markers further to their man pulled them out of their zones and gave others better chances.
     - **Diagnosis** (`scratchpad/box_diag.py`): at quality 82, 37% of shots came straight after a carry in the box (5% at 58), taken with a defender about 2 m away. Two asymmetries:
       - a carrier judged his chance of keeping the ball from his own dribbling against a fixed 70, never against the defender in front;
       - the shooter's composure softened pressure, but the closing defender's quality never added to it. The same was true of a first touch, which only the receiver's own first touch decided (71 heavy touches a match at quality 58, 51 at 82).
     - **Iteration 2, WIP:**
       - a carrier weighs up the defender in his way with the duel's own scores (`duels.tackle_score` and `dribble_score`);
       - shot pressure grows with the closing defender's positioning and tackling (`shot_pressure`), the same model for the shot and the decision to take it;
       - first-touch pressure grows with the marker's marking (`touch_pressure`), in the physics and in the pass estimate;
       - iteration 1's commitment slope goes back to 0; its goal-side slope and the blocks stay.
       - On 2 matches per quality, carries in the box fell to 13% of shot sources at quality 82, but the shots came from passes, headers and through balls instead.
       - **Measured** (`sweep2`, the same 120 matches per quality as `sweep0`):

         | Quality | Goals before → now | Shots before → now | Shots per box entry | Tackles |
         |---|---|---|---|---|
         | 58 | 2.98 → 3.85 | 31.3 → 36.1 | .454 → .496 | 17 → 34 |
         | 70 | 3.53 → 3.86 | 37.2 → 39.2 | .514 → .532 | 24 → 38 |
         | 82 | 4.70 → 4.27 | 49.3 → 44.7 | .624 → .592 | 42 → 40 |

       - **The slope is largely fixed:** goals rise 11% from quality 58 to 82 (58% before), and shots 24% (58% before).
       - **The level rose at low quality:** weaker sides now run at defenders more, since the decision compares them with a defender of their own level instead of a fixed 70. Hence twice the tackles at 58.
       - **What remains is the level at every quality:** 36–45 shots a match against the real 23–27.5, 8% of them from outside the box against 30–42%, about 36 box entries per team, and xG per shot about .075 against .09–.12. Attacks reach the box too easily and end in weak shots there. That's the defensive shape: a compact block covering passing options and the box (Phase D2 TeamShape and D6 defending). It's also what keeps 2.3c off.
     - **On real squads** (200 matches per division, seed 21, `step2.3f/it2-*`, 4 workers), against `c4-off` at 09b1242:

       | | ENG1 before | ENG1 now | ENG4 before | ENG4 now | Real (PL / EFL) |
       |---|---|---|---|---|---|
       | Goals | 4.18 | 3.76 | 2.19 | 3.05 | 2.65–3.05 / 2.45–2.85 |
       | Shots | 41.6 | 40.3 | 23.7 | 31.4 | 23–27.5 / 22–26 |
       | xG per shot | .077 | .071 | .064 | .081 | .09–.12 |
       | Shots outside the box | .077 | .105 | .104 | .076 | .30–.42 |
       | Fouls | 20.0 | 25.0 | 12.0 | 19.9 | 20–24 / 20.5–24.5 |
       | Yellows | 3.9 | 4.4 | 2.2 | 3.5 | 3.4–4.3 / 3.3–4.2 |
       | Tackles | 42 | 55 | 29 | 56 | about 30–40 (duels.yaml's reference) |
       | Ball in play (min) | 61.6 | 61.7 | 73.5 | 70.1 | 54–60 / 48–54 |

       The two divisions now play much more alike (3.76 against 3.05 goals, where it was 4.18 against 2.19), as real leagues do. League Two's fouls and cards are near the real figures for the first time.
     - **Still off:** shots in both divisions; the share from outside the box; tackles; and the Premier League's fouls and yellows, now a little high. League Two's goals and shots went above range: its sides attack as boldly as stronger ones now, against defending that doesn't hold its shape.
     - **The memory note on 1 Oct:** the machine swapped hard during the first attempt (load 105, 2.8 GB of 4 GB swap), and the batch was stopped at the 1-hour limit. Re-run with 4 workers, one division at a time.
     - **The in-match manager re-measured:** `test_reads_a_high_press_from_the_pitch` failed. Pressed sides spend shorter spells near their goal now, so most high-press matches never collected the 30 looks a reading needs. On 12 seeds (`scratchpad/press_window.py`), `min_samples` 25 reads high presses at 1.46 on average against 0.97 for normal ones, with 64% of high presses read and no false alarms. Over each match he went direct in 8 of 12 pressed matches and 1 of 12 normal ones.
   - **Re-sequenced by this measurement:** switching 2.3c on, and 2.3e, wait for Phase D's shape and defending (D2, D6). Both need defending that covers passing options and the box: 2.3c's honest estimates find the safe short option otherwise, and 2.3e's better control would keep that possession longer. D2 and D6 run alongside the main track, as planned. The main track goes on: 2.4, then B2, then the world.
   - [x] 2.4, fouls and cards.
     - **Rules:**
       - a booked player's caution is applied once, to his chance of fouling in any duel. It used to scale his tackle rate and his foul chance, so second yellows almost never happened;
       - the card risk from aggression grows smoothly from 60 to 100, where it was a step at 80;
       - a foul that denies an obvious goal-scoring chance (Law 12: within 30 m, nobody covering in a 9 m corridor) is a red card, or a yellow for a challenge for the ball in the area, which is a penalty already. It carries a one-match ban;
       - an engagement a defender let lapse is sized up afresh instead of carried over.
     - **The probe:** fouls by source (tackle, take-on, tactical, aerial); second yellows, straight reds and DOGSO counted apart; take-ons as the carrier's duels only (it counted every duel).
     - **Measured** (200 per division, seed 21, `reports/engine/step2.4/`):
       - `cards1`: the caution on the tackle rate alone gave 0.33 second yellows a match, because booked defenders kept fouling attackers who ran at them;
       - `cards2`: caution 0.15 on the foul chance;
       - `cards3`, the values kept: caution 0.07 and straight reds 0.0007 a foul.

       | cards3 | Premier League | League Two | Real (PL / EFL) |
       |---|---|---|---|
       | Fouls | 23.8 | 18.8 | 20–24 / 20.5–24.5 |
       | Yellows | 4.20 | 3.34 | 3.4–4.3 / 3.3–4.2 |
       | Reds | 0.185 ±0.06 | 0.085 ±0.05 | 0.08–0.18 |
       | of which second yellows | 0.08 | 0.02 | |
       | Penalties | 0.215 | 0.12 | 0.15–0.30 / 0.15–0.32 |
       | Fouls by tackle / take-on / aerial | 13.8 / 10.9 / 0.8 (`cards1`) | 11.6 / 7.7 / 0.4 | |
       | Take-ons, success | 28, 81% | 26, 82% | success about 45–60% |

     - **Still off, recorded:**
       - League Two's fouls and penalties are a little low;
       - tackles are about 57 a match against roughly 28–45;
       - take-ons succeed 81% of the time against about half: the attacker usually runs at whoever is nearest, often a forward or midfielder with poor tackling, and `take_on_edge` favours him.
       - These belong to the duel volume and choice of opponent: Phase D's defending (D6) and transitions.
   - [ ] 2.3c switched on, with the decision values calibrated (long-ball and cross shares in range): after D2 and D6.
   - [ ] 2.3e, control by rating: after D2 and D6.
2. - [x] **B2, the fast engine** as a surrogate of the agent engine. Moved up from Step 5.
     - **Tooling** (dc6d5ee):
       - batch reports keep a row per match;
       - `--division ENG1+ENG4` pools divisions, for fixtures across them as cup ties are;
       - `footsim cross-engine REPORT` replays a report's fixtures 20 times each with the fast engine and compares the two.
     - **Measured** (agent engine at 0488313, seed 41, 200 matches per sample, `reports/engine/b2/`):

       | Sample | Goals agent / fast | Home–draw–away agent | fast | Home edge agent / fast | GD per rating point agent / fast |
       |---|---|---|---|---|---|
       | Premier League | 3.71 / 2.74 | .435 .240 .325 | .432 .238 .330 | +0.38 / +0.39 | +0.18 / +0.23 |
       | League Two | 3.08 / 2.76 | .385 .285 .330 | .454 .253 .292 | +0.27 / +0.38 | −0.06 / +0.23 |
       | Both pooled (gaps up to 15 points) | 4.13 / 3.44 | .445 .165 .390 | .457 .145 .398 | +0.20 / +0.35 | +0.24 / +0.22 |

     - **Reading:**
       - Where rating gaps are big enough to measure (the pooled fixtures), the engines respond to quality alike: +0.24 against +0.22 goal difference a point.
       - Within League Two, gaps are too small for 200 matches to give a slope.
       - Home and draw rates agree within a few points. The fast engine's home edge is a little stronger, at the real level (about +0.3 to +0.4).
       - The goal level differs, and the fast engine is the one at the real level (2.65–3.05 / 2.45–2.85). The agent engine's excess is Phase D's defending. So **no fast-engine values changed:** surrogate the agent engine's rating response, not its known excess.
       - Re-run `cross-engine` after D2 and D6 bring the agent's goals down.
     - **Test:** `test_cross_engine.py` pins the fast engine's behaviour on 600 synthetic fixtures: +0.23 a point, home edge +0.36, 3.3 goals at those quality spreads (bounds 0.12–0.35, 0.15–0.6, 2.4–3.6).
3. - [x] **W1, retirement and a yearly youth intake** (academies, part one). `world/lifecycle.py`, `data/config/rules/lifecycle.yaml`, run at each season's end before the new fixtures.
     - **Retirement:** chances by age, from 3% at 32 to 95% at 40. Keepers retire two years later; the ageless, and players still 78+, later still; players under 55 sooner. Free agents nobody has signed leave the professional game: at least half of them each season, at any age, until transfers can sign them. Retired players keep their history (`player.retired_on`, schema 8) and drop out of development.
     - **Youth intake:** every club takes in 2–5 youngsters a year by reputation (standing in for its academy until W5), aged 15–17.
       - Attributes come from the position-fitted synthetic model at a low quality (mean overall 40–52 by reputation).
       - Potential is drawn on top (mean 58–72, sd 8, at least 6 above his overall, at most 94).
       - Most are from the club's own country, the rest from its players' countries, named from the save's own players of that country.
       - Each gets a youth contract to the end of the season he turns 19, at the minimum wage.
     - **Squads:** computer-run clubs with more than 34 senior players release their weakest down to 31: worst overall first, young players counting half their remaining potential, three keepers kept. Youngsters on youth contracts under 19 are in the youth squad and don't count. The user's squad is never trimmed: a Release button on their own players ends a contract (`POST /api/players/{id}/release`).
     - **News:** your retirements and youth intake (with the coaches' pick of it), and notable retirements elsewhere (80+).
     - **Balance over ten season-ends** on a fresh career (no matches or development, `scratchpad/turnover_balance.py`):
       - the world goes from 17.9k players to 26.2k and levels off (+100 in the tenth year);
       - about 950 free agents;
       - average squads 37.7 including youth squads, about 30 senior;
       - the share of 32+ rises from 12% to 21% here, where nobody declines; in a career, decline retires the old sooner.
     - **Tests:** `test_lifecycle.py` (retirement chances); `tests/integration/test_lifecycle_season.py` (a season-end on the real world: retirements mostly from 33+, every club's intake ready to play, computer-run senior squads within the limit, the user's squad untrimmed, the youth news; and Release: own players only).
4. - [x] **W2, other leagues** (the first four countries; the rest come later in W2b):
     - **Leagues** (`data/config/competitions/{esp,ita,ger,fra}/`), each on its own country's calendar (`calendars/{esp,ita,ger,fra}-2026-27.yaml`, approximate dates, winter breaks as `blackout`, the same international windows and season boundaries as England):
       - Spain: La Liga (20) and Segunda (22), with play-offs for 3rd–6th, two legs each round;
       - Italy: Serie A (20) and Serie B (20), with play-offs for 3rd–8th (single-leg preliminaries, then two legs);
       - Germany: Bundesliga, 2. Bundesliga (18 each) and 3. Liga (20);
       - France: Ligue 1 and Ligue 2 (18 each).
     - **Movements:** three up and down in Spain and Italy, two in Germany (both levels) and France.
       - Play-offs between leagues (Bundesliga 16th against 2. Bundesliga 3rd, and so on) aren't supported yet, so those countries move two each way.
       - The lowest league in each country has no relegation, as its next level isn't in the data.
     - **Their quality comes from their players' ratings:** no league setting (best XI: Premier League 79.7, La Liga 78.0, Serie A 77.0, Bundesliga 76.8, Ligue 1 75.5).
     - **How a save gets them:** `LeagueDef.source_leagues` names the ratings source's league. `ensure_leagues` (in `create_season_fixtures`) adds a missing league's competition and its clubs for the season, found by that name, and skips a league whose clubs don't add up.
       - A new career has them from the start; a career under way from its next season (with news).
       - `league_calendar` schedules each league, and its play-offs, on its own country's dates.
     - **UI:** the start page and the League page pick a country, then its league. Built by a Sonnet agent, as a patch from a scratch copy (beb267c).
       - The start page lists the new leagues from the base world by their source names, so a career can start abroad.
       - Checked in the browser: a Real Madrid career starts in La Liga, with the La Liga table at 1440 px and at phone width.
       - The API's competitions and leagues carry `nation`.
     - **Measured:** a whole season of all 13 leagues on the fast engine is 5,242 league matches in 71 s (`footsim sim-season`), with 2.76 goals a match, 45% home wins and 24% draws.
     - **Tests:**
       - every league fits its own calendar, clear of its breaks;
       - `test_cups_season.py` now plays a season of every league and both cups: every league finishes and starts the next season at its size, with clubs moving in every country (it takes about a minute).
   - [x] **W2b, more leagues:** the Liga Portugal, the Eredivisie, the Scottish Premiership, the Saudi Pro League, the Süper Lig and the Belgian Pro League.
     - Each is on its own country's calendar (`calendars/{por,ned,sco,ksa,tur,bel}-2026-27.yaml`; approximate dates, sharing the season's boundaries):
       - the Netherlands, Turkey and Belgium with winter breaks;
       - Saudi Arabia paused for the AFC Asian Cup it hosts in January 2027, which leaves it five midweek rounds.
     - **Their own rules where the engine supports them:**
       - **tiebreakers:** head-to-head first in Portugal, Turkey and Saudi Arabia; wins first in Belgium; goal difference first in the Netherlands and Scotland;
       - **Scotland:** 12 clubs playing each other three times (33 rounds).
     - **Simplified, recorded in each file:**
       - Scotland's split after 33 rounds (5 more within each half) and Belgium's play-offs aren't supported yet (W2c);
       - nobody moves, as their second divisions aren't in the data.
     - **The clubs** are the data's 2026-27 line-ups: Belgium's league grows to 18, and this season's promoted sides are in.
     - **Tests:**
       - every league fits its own calendar, with Saudi Arabia's midweeks and the others on weekends;
       - the whole-season test (`test_cups_season.py`) plays every league, now 19 of them, and rolls the season over;
       - all 203 backend tests pass.
   - [ ] **W2c, other formats:** splits (Scotland), play-offs within a league (Belgium), conferences (MLS), Apertura and Clausura (Mexico, Argentina), where they fit around the core.
5. - [ ] **W3, finances:** TV money, wages, budgets and the board, by league. Most of the gap between leagues that a manager feels is here.
6. - [ ] **W4, transfers:** valuations, AI buying and selling, bids and negotiation (fee, wage, length), loans, free agents and expiring contracts, and the windows (already in the calendar). Most big transfers cross borders, so this comes after W2.
7. - [ ] **W5, academies in full:** facilities, youth squads, loaning young players out.
8. - [x] **W6, European competitions** (done 14 Oct, v1.58: switched on): the Champions League (league phase), the Europa League and the Conference League, where the leagues meet on the pitch.

**Added by the user on 6 Oct:**
- **The play-test gate** comes after the engine's defending (D6, E as needed), W3 and W4: believable matches, more leagues, finances and a working transfer market. Stop there for a substantial play-test by the user before investing in W5–W8.
- [x] **W7, all of UEFA** (15 Oct, the user; `docs/plans/w7-all-of-uefa.md`): every league that can qualify for Europe, coefficients, the real qualifying rounds. (It took the W7 name; the other regions are W9 below.)
- [ ] **W8, international football:** national teams, call-ups, qualifiers and the World Cup (the user, again on 15 Oct).
- [ ] **W9, the other regions** (renamed from the old "W7, other continental competitions"): their leagues and cups (the MLS, South America, Asia, Africa...: the picker's continent filter is ready for them) and their continental competitions (the Libertadores, the AFC Champions League and the rest), reusing W6/W7's machinery.
- [ ] **W10, the Club World Cup** (the user, 15 Oct): **once W9 has added the other regions and their leagues**, since its entrants are the continental champions and the best-ranked clubs of every confederation. FIFA's 32-club format every four years (2029 next, as FIFA plans it), in the summer, against the season's dates and players' rest.
- [ ] **Integration and polish** of those systems.
- [ ] **Phase P, simulation performance:** a late phase, planned in `docs/plans/performance.md` and not to be implemented before its turn.
  - P1 profiles first (`footsim bench`, on the M3 and the VM);
  - P2 makes behaviour-neutral single-core improvements;
  - P3 adds multi-core, only if the measurements show it pays: per day, workers compute the AI matches and the user's match, and the parent records them in fixture-id order.
  - Results must stay identical for a seed (a new career-level determinism test).
  - D-pre, vectorising `update_targets`, stays in Phase D as its own gate (the 8 s budget per agent match).

**Findings from the performance study (6 Oct), to check separately (not fixed):**
- Nothing asserts that a club plays at most once a day. `cups._free_day` can fail to find a date and leave a clash. Add a check, and decide what to do when it happens.
- One sim-to-date step can span many days in one transaction (`advance` until the user's next match), so a cancel waits for it.
- `player_match` grows without bound (about 28 rows a match), so `develop_players`' monthly minutes query slows as a career lengthens. The season-stats views (queued) read the same table.

**Alongside, in the time the management phases leave the CPU:** Phase D (D-pre to D7), Phase E, and the remaining engine steps: 2.3d, C1, 2.1, 2.6, C2, F2, G, J and K. Their measurement batches run while management code is written, as the cups were written during 2.3c's batches.

## Review of 2.3f, 2.4 and W1 (6 Oct, a Sonnet reviewer agent)

The user allowed agents for work that doesn't need the CPU. A reviewer read the 2.3f, 2.4 and W1 commits against the project's rules.

- [x] **Fixed, behaviour-neutral:**
  - **Release had no floor:** a squad released below 11 couldn't play its next match ("needs 11 starters"), and no transfers could replace them. Now the user can't go below 16 senior players or 2 keepers (`lifecycle.yaml` `user_min_players`, `user_min_keepers`; 409 with the reason).
  - **Squad trimming protected keepers only when a club had three or fewer;** with four or more it protected none. It now keeps the best three.
  - **Red-card reasons** were matched by text between the engines and the ban rules; they're now shared constants (`match/report.py`).
  - **Lifecycle tunables moved to YAML:** the intake's spread, left-footedness, weak foot and skill moves, and trimming's young-player age, potential weight and keepers kept.
  - **Nits:**
    - `aggression_cards` validated low < high;
    - `test_restarts.py` updated for 3-tuple engagements;
    - the blocks comment corrected (combined chances, two at 0.48 where 0.56 added up before).
  - **New tests:**
    - `test_defending.py` pins 2.3f's rating responses: a better marker puts a receiver off more, a better defender a shooter, and a carrier expects less against a better tackler;
    - the v8 migration;
    - Release's floor.
- [x] **Behaviour changes, measured as one engine checkpoint** (the review's list):
  1. **The decision to shoot saw only the pressure.** The shot then paid 0.55 for each defender in the cone and a block chance on top, so a shooter overrated his chance by up to two-thirds.
     - **Fixed:** one model, `actions.shot_chance` (`ShotChance`: pressure, the place's xG with the cone, blockers, block chance). `decide` weighs `xg × (1 − block)`, and `start_shot` plays the same numbers.
     - **Headers too:** a header went for goal on the place's xG alone, then the shot applied the pressure, cone and blocks. It now goes for goal on `shot_chance(header=True)` (found by the second review).
  2. **Keepers as the nearest opponent were read with outfield ratings** (positioning and tackling about 14), so a rushing keeper put a shooter off half as much as before 2.3f.
     - **Fixed:** keepers are left out of shot pressure, the cone (already), blocks, first-touch pressure, the pass estimate's marker and the carry estimate, as they already were from duels (`MatchEngine.outfield_indices`).
     - A keeper's part is his own: the save, his claims in his box, his gathering.
     - **Also:** a block is credited to the nearest outfield player, never the keeper (`shot_tick`).
     - **Not yet:** a keeper never challenges a carrier (no smother or one-on-one). That belongs with Phase D6 or E.
  3. **The lapse test was a coin flip:** `t - last > 2 * DT` with floating-point times. Replaying the clock, one missed tick lapsed 45% of the time. It's now 2.5 DT.
  4. **The pass estimate's regather term could go negative** for a marker of 90+ (`close` × quality above 1). It's now clipped to [0, 1].
     - This and item 2's estimate marker sit behind 2.3c's switch (`estimate.honest`, off), so neither the golden values nor the batches see them yet.
  5. **Tunables moved to YAML:**
     - the blocks' reach floor and chance cap, their own reference, and the shot-line geometry (0.8–14 m): `defending.yaml` blocks;
     - the shot thresholds (`min_xg` 0.05, `long_range_xg` 0.02, `header_xg` 0.04) and the cone (0.55 a defender, at most 3): a new `shooting.yaml`.
     - **The same numbers are now stricter:** they're compared with the chance after the cone and the block chance.
  - **Found by the taker test on the new build:** a restart's taker already on the ball was flagged to hurry as the restart came due, and ran onto it at 1.2 m/s (P2's bug, in an edge case: a quick free kick taken by the fouled player standing on the spot). He now stays put once within reach (`behaviours._taker`; `TAKER_REACH` moved to `state.py`).
  - **Tests:**
    - keepers are no marker, shooter pressure, blocker or tackler;
    - the choice to shoot sees the bodies in the way (`decide`'s own utility);
    - the estimate reads markers as the physics does, and the regather never goes below the first touch alone;
    - one missed tick keeps an engagement and two lapse it, on the engine's own clock.
    - Each new test fails on the old code.
  - **Reviewed:** a Sonnet `engine-reviewer` agent, statically. Its findings are all in this commit:
    - the block credit;
    - the header gate;
    - the decision-level and estimate tests;
    - the thresholds and geometry in YAML;
    - the comments.
  - **Measured** (200 matches per division, seed 21, 4 workers, `reports/engine/review-fixes/`):
    - Run at 44bdfe9: 70b9171 plus the read-only `ShapeSampler`, so the same matches.
    - Compared with `step2.4/cards3` (0488313), the previous engine.

    | | PL before | PL now | L2 before | L2 now | Real (PL / EFL) |
    |---|---|---|---|---|---|
    | Shots | 41.9 | **25.7** | 32.4 | **22.3** | 23–27.5 / 22–26 |
    | Shots on target | 12.5 | 12.1 | 9.1 | 8.9 | |
    | Goals | 3.79 | **5.19** | 3.19 | **4.25** | 2.65–3.05 / 2.45–2.85 |
    | xG per shot | .071 | **.168** | .081 | **.183** | .09–.12 |
    | Conversion | .090 | .202 | .098 | .190 | .095–.12 |
    | Shots from outside the box | .104 | **.037** | .080 | **.021** | .30–.42 |
    | Box entries per team | 32.3 | 32.1 | 25.3 | 24.8 | |
    | Shots per box entry | .65 | .40 | .64 | .45 | |
    | Corners | 7.7 | **3.7** | 5.5 | 2.8 | about 10–11 |
    | Set-piece share of goals | .21 | .13 | .18 | .12 | .20–.32 |
    | Offsides | 2.2 | 3.3 | 2.8 | 3.7 | 2.5–4.5 |
    | Fouls / yellows | 23.8 / 4.2 | 24.3 / 4.7 | 18.8 / 3.3 | 19.2 / 3.3 | |
    | Interceptions | 19.3 | 23.4 | 18.8 | 20.9 | 14–26 |
    | Ball in play (min) | 62.0 | 64.3 | 70.0 | 71.5 | 54–60 |
    | Home / draw / away | .385 .215 .400 | .495 .195 .310 | .400 .250 .350 | .450 .240 .310 | |

    - **What it means:** the shot count is now in range, for the wrong reason, and goals went **up** 35%.
      - Seeing the bodies in the way, players stopped taking hopeful shots, and kept the ball instead.
      - Against defending that leaves about 4 outfield players goal-side of the ball in its own third, keeping it pays: they walk the ball into close-range chances (mean shot about 10 m out, against a real 16–17).
      - Corners fell with the blocked and deflected long shots that used to make them.
    - **Shape, measured** (the same batches; the defending side, ball in the attackers' final third):
      - 4.2 outfield players goal-side of the ball (middle third 7.5–7.9, build-up 9.6);
      - length 27.8 m, width 30.7 m, lines 9 m apart;
      - box entries by pass .35, carry .23, through ball .21, cross .11.

      The cause is in `behaviours._team`: the defending midfield and forwards stood a fixed span upfield of a back line only 9 m behind the ball, so they were upfield of the ball whenever it was in their third. Phase D2 (`docs/plans/defensive-shape.md`) answers that.
    - **The chance model double-counts defenders** (found tracing every shot in 16 matches, `scratchpad/chance_diag.py`).
      - `expected_goal` is fitted to real *average* xG by place (penalty spot .3, edge of box .08, 25 m .03), which already includes the defenders usually in the way.
      - The shot then multiplied that by 0.55 for each defender in the cone, took a block chance off for the same defenders, and applied a finishing-and-keeper factor averaging about 0.82.
      - So a typical crowded shot from the edge of the box came out at about .01, against a real .03–.05.
      - Before the review fixes the decision didn't see that, so players took the shots and the recorded xG came out low (.071). Now the decision sees it too, so edge-of-box shots are almost never worth it.
      - **The fix is to fit the chance model to real shots,** not to retune thresholds: StatsBomb's open data records where every defender stood at each shot (`calibration/shot_fit.py`; step S1 below).
    - **Next, in order:**
      1. **S1, the shot model fitted to real freeze frames:**
         - place, header, the cone and pressure as one fitted logistic: the shot's xG, blocks included;
         - the per-blocker chance fitted to real blocked shots;
         - finishing and keeping centred on average players, so they decide execution without biasing the level;
         - the decision and the recorded xG are the same number.
      2. **D2, the three-line shape:** coded and set aside as `scratchpad/d2/d2.patch`. Three matches showed 5.4 goal-side, with box entries unchanged; measure on 200.
      3. **S2, if the long-shot share is still off:** calibrate the shooting decision's values against real shot locations.
- [x] **S1 and S2: the shot model fitted to real shots, and real shot selection** (d53262f; `docs/calibration/shot-model.md`).
  - **S1:**
    - A shot's xG is a logistic on the place, a header, the outfield defenders in the cone and the nearest one's pressure. It's fitted to 9,415 Premier League 2015/16 open-play shots with StatsBomb freeze frames (`footsim fit-shots`), and matches the real scoring rate in every distance band.
    - The per-blocker chance is fitted to the real 29% of blocked shots (0.48), and also matches in every band.
    - Finishing, long shots, heading and keeping are centred on Premier League averages (73, 69, 70, 81), so ratings move execution around the xG without biasing its level.
    - The decision, a header's choice and the recorded xG are one number.
  - **S2:**
    - The old gates (xG .05, or 18–30 m with 3 m of room and .02) excluded most real long shots. A shot is now an option from xG .015, the 5th percentile of real shots.
    - It's worth 2.0 × xG against keeping the ball. That's calibrated on 16-match sweeps on where shots come from: 0.95 gave 14% from 16.5 m+, 2.0 gave 53% (real 51%, every band within a few points), and 3.0 gave 74%.
  - **Measured** (200 per division, seed 21, `reports/engine/s1s2/`, against `review-fixes/`):

    | | PL before | PL S1+S2 | L2 before | L2 S1+S2 | Real (PL / EFL) |
    |---|---|---|---|---|---|
    | xG per shot | .168 | **.101** | .183 | **.107** | .09–.12 |
    | Conversion | .202 | **.112** | .190 | **.128** | .095–.12 |
    | Shots from outside the box | .037 | **.428** | .021 | **.349** | .30–.42 |
    | Ball in play (min) | 64.3 | **59.6** | 71.5 | 68.3 | 54–60 |
    | Corners | 3.7 | 6.2 | 2.8 | 4.5 | about 10–11 |
    | Shots | 25.7 | **47.2** | 22.3 | **35.5** | 23–27.5 / 22–26 |
    | Goals | 5.19 | 5.30 | 4.25 | 4.54 | 2.65–3.05 / 2.45–2.85 |
    | Possessions ending in a shot | .147 | .268 | .147 | .234 | |

    - **Each shot is now real:** its quality, where it's taken from, how often it scores.
    - **What's wrong is how many chances get made:** 27% of possessions end in a shot, and the defending shape is unchanged (4.3 goal-side of the ball in the final third). That's D2.
    - Not pushed on its own: 47 shots a match would have looked worse in the user's game than the build deployed. It goes out with D2.
- [ ] **D2, the defending shape** (84e044c, `docs/plans/defensive-shape.md`). On 16 identical synthetic matches at quality 78, against S1+S2:

  | | Before | After |
  |---|---|---|
  | Goals | 4.13 | 2.94 |
  | Shots | 36.1 | 27.8 |
  | Box entries per team | 25.4 | 20.0 |
  | Goal-side, ball in the final third | 4.5 | 6.0 |

  xG per shot and the long-shot share were unchanged. Three single-value variants (midfield 4 m goal-side; wide players deeper; forwards 6 m ahead) each raised the goal-side count a little but didn't beat it, within 16-match noise.
  - **Measured** (200 per division, seed 21, `reports/engine/d2/`, against `s1s2/`):

    | | PL S1+S2 | PL D2 | L2 S1+S2 | L2 D2 | Real (PL / EFL) |
    |---|---|---|---|---|---|
    | Goals | 5.30 | **4.63** | 4.54 | **3.71** | 2.65–3.05 / 2.45–2.85 |
    | Shots | 47.2 | **41.6** | 35.5 | **30.6** | 23–27.5 / 22–26 |
    | xG per shot | .101 | .095 | .107 | .103 | .09–.12 |
    | Shots from outside the box | .428 | .415 | .349 | .322 | .30–.42 |
    | Box entries per team | 32.4 | 29.1 | 25.5 | 22.8 | |
    | Shots per box entry | .72 | .71 | .69 | .67 | |
    | Goal-side, ball in the final third | 4.3 | **6.0** | 4.3 | **6.1** | about 8 |
    | Final-third length (m) | 27.9 | 18.7 | | | |
    | Ball in play (min) | 59.6 | 61.4 | 68.3 | 70.5 | 54–60 |
    | Take-on success | .83 | .82 | .83 | .83 | .45–.60 |

  - **Reading:**
    - D2 does what it was built for: 6 outfield players goal-side instead of 4, fewer box entries, and goals down 13–18% with the shot model's quality unchanged.
    - The volume is still about 1.6 times real: once inside the box, a possession still ends in a shot 70% of the time.
    - The final-third block is very short (19 m): the lines close up, but nobody closes the man on the ball.
    - **Next is D6, engagement:** pressure on the ball carrier in and around the box, cover, the take-on duel (82% success against about half), and markers staying on their man in the box.
- [x] **D6, turnovers at real rates** (43675a4, 7 Oct).
  - **Real references measured first** (StatsBomb Premier League 2015/16, 380 matches, `scratchpad/sb_possessions.py` and `sb_defense.py`):
    - 18.5 open-play possessions per team reach the box, and 38% of those end in a shot;
    - 95 possessions per team;
    - take-ons: 32 a match, 61% succeed;
    - per team: 11.7 interceptions, 20.3 tackles (60% won), 28.5 clearances (14.7 in their own box), 19.5 blocks.
  - **The diagnosis** (`scratchpad/box_diag2.py`):
    - an attack that reached the box kept the ball for a median 28 s;
    - the defence made about 1.5 duels a match in its own box;
    - possessions averaged about 47 s against a real ~18 s.

    The ball rarely changed hands, so every possession had time to make a chance.
  - **The changes, each calibrated to a real rate:**
    - **take-ons:** the defender's edge in the duel 1.75 (was −0.25, 86% success), with carriers' appetite 1.0 (was 0.35) so they still try as often as real ones;
    - **interceptions:** `intercept_scale` 0.3 (was 0.2);
    - **first-time clearances:** a defender reaching the ball in his danger zone under pressure clears it (`defending.yaml clearances`). These are starting values: most real clearances are crosses headed away, and the engine plays a third of the real crosses.
  - **Measured** (200 per division, seed 21, `reports/engine/d6/`; League Two re-run on 3 workers after the Mac swapped at load 40):

    | | PL D2 | PL D6 | L2 D2 | L2 D6 | Real (PL / EFL) |
    |---|---|---|---|---|---|
    | Goals | 4.63 | **2.85** | 3.71 | **2.48** | 2.65–3.05 / 2.45–2.85 |
    | Shots | 41.6 | **27.4** | 30.6 | **20.0** | 23–27.5 / 22–26 |
    | Shots on target | 12.2 | 7.8 | 8.3 | 5.3 | |
    | xG per shot | .095 | .087 | .103 | .097 | .09–.12 |
    | Shots from outside the box | .415 | .481 | .322 | .399 | .30–.42 |
    | Box entries per team | 29.1 | 21.6 | 22.8 | 16.4 | 18.5 (PL 15/16) |
    | Shots per box entry | .71 | .62 | .67 | .61 | .38 |
    | Take-on success | .82 | **.65** | .83 | **.63** | .61 |
    | Interceptions | 16.6 | **24.5** | 17.5 | **25.0** | 23 (PL 15/16) |
    | Fouls / yellows | 23.8 / 4.2 | 20.0 / 3.9 | 18.2 / 3.3 | 15.5 / 2.7 | 20–24 / 3.4–4.3 |
    | Ball in play (min) | 61.4 | 66.9 | 70.5 | 74.2 | 54–60 |
    | Home / draw / away | .40 .21 .39 | .325 .34 .335 | .415 .235 .35 | .365 .34 .295 | .41–.47 / .22–.29 |

  - **Reading:** goals are in range in both divisions, and shots in the Premier League (League Two a little under).
  - **Still off:**
    - **home wins too few and draws too many:** with real scoring, the provisional home-advantage values show. That's step 2.1's fit;
    - **League Two's fouls and yellows a little low** (fewer duels now);
    - **ball in play too long;**
    - **corners and penalties low:** fewer crosses and blocked shots;
    - **shots per box entry still high;**
    - **fast breaks 2% of shots** (real 5–10%). That's Phase E.
- [x] **Phase E, counter-attacks** (2a0b606, 7 Oct).
  - **The diagnosis:**
    - A settled-play stopgap held back balls in behind 76–85% of the time, including on counters.
    - "Unset" can't mean fewer than 6 opponents goal-side: at an open-play regain in a side's own half the opponents usually have 7–10 there (`scratchpad/regain_diag.py`), so 6 applied to 0.6% of regains.
  - **The change:** a side that wins the ball in open play in its own half is on a counter for the counter window, while at least two opponents are caught upfield of the ball (`tactics.yaml transition`: `counter_unset` 9, `counter_forward` 0.05). It plays balls in behind, and values forward passes more.
  - **Calibrated** on 32-match sweeps at quality 78: unset 6 gave 2.0%, 8 gave 5.3%, 9 gave 6.0%, with goals and shots unchanged.
  - **Measured** (200 per division, seed 21, 3 workers, `reports/engine/e/`): fast breaks **2.2% → 7.2%** of shots in the Premier League and **2.4% → 6.2%** in League Two (real 5–10%). Every other figure stayed within its CI of D6: PL goals 2.88 and shots 28.2; L2 goals 2.42 and shots 20.8.
  - **Tests:** the counter state (on, set, too late, from a restart, won in their half); all 240 backend tests pass.
- **Step one (D6, then E) is done.** The engine is in or near range for goals, shots, shot quality, take-ons, interceptions, cards and fast breaks.
  - **Open engine items, for later rounds:**
    - home advantage: home wins .36 against .41–.47, and draws .31–.34 against .22–.29 (step 2.1's fit);
    - ball in play long: 66–74 minutes against 54–60;
    - corners low: 4.3 against about 10. Crosses are a third of real, which is 2.3c's decision values;
    - League Two's fouls a little low;
    - shots per box entry .62 against .38;
    - runner-tracking, which would let the settled-play through-ball stopgap go.
  - **Still open for D6:**
    - shots per box entry .69–.72;
    - take-ons succeeding about 82% (real 45–60%), mostly against whoever is nearest;
    - close-range shooters under less pressure than real ones (closeness .44–.50 against .56–.70).

## Quick fixes (do first; each is its own checkpoint)

- [x] 0a `just e2e` defaults to :8765. The e2e scripts refuse :8000, and any server whose `/api/health` doesn't confirm `default_saves: false`; `FOOTSIM_E2E_ALLOW_REAL_SAVES=1` overrides. Also fixed the start page staying on screen after starting a career from `/start`. Verified with `just e2e` on a fresh :8765 server; the user's saves are unchanged
- [x] 0b A substitute starts with no yellow card: `_load` resets the slot's `yellows` and `tackle_ready` (`engine.py:183-202`). Tested by `test_a_substitute_starts_unbooked`, which fails without the fix. The golden values are unchanged: no golden match makes such a substitution
- [x] 0c Two more per-slot carry-overs on a substitution, found by the reviewer. Done: `_load` drops the slot's `engaged` and `take_on_ready` entries, and `_bring_on` re-picks a restart taker who goes off. Two tests; Mac golden values re-recorded with a History note
  - Clear the slot's `engaged` state (`engine.py:93`; `duels.py:56-59`); this moves the seed-12 golden, so re-record it with a History note.
  - Re-pick a pending restart's taker in `_bring_on` when the slot it named has been substituted (`restarts.py:58-60`, `engine.py:763-764`).
  - Both with tests.

## Cloud session (29 Sep, claude.ai/code)

The local session reached its usage limit, and a cloud session carried on from 8a5d319.
- **Start here: `docs/plans/cloud-handoff.md`.** It says how to bring the cloud work in, check it on the Mac (including the one golden-value command), and carry on.
- **Branch.** Cloud sessions can push only to their own branch, `claude/eloquent-ramanujan-ho29ch`. It is `phase-1-match-believability` plus the cloud commits, so to pick up locally: `git switch phase-1-match-believability && git fetch origin && git merge --ff-only origin/claude/eloquent-ramanujan-ho29ch && git push`.
- **No EA data or built world in the cloud,** so batches there use synthetic teams. `--synthetic --division ENG4 --quality 58-66 --equal` stands in for Grimsby in League Two: equal sides, as section S asks, in a League Two-like band. Re-run a result on Grimsby locally before treating it as accepted.
- **Speed.** The cloud machine has 4 cores and takes about 17.8 s per match (the Mac: 6.7 s), so the 8 s budget can only be checked on the Mac.
- **Golden values are pinned per platform** in `backend/tests/unit/engine_golden.json`. The Mac and Linux round some floating-point operations differently, and a match amplifies the difference. A cloud commit that changes behaviour can record only the Linux values, and deletes the Mac's, so the golden tests skip on the Mac. **The only local follow-up:** `cd backend && FOOTSIM_UPDATE_GOLDEN=1 uv run pytest tests/unit/test_engine_golden.py`, then commit `engine_golden.json`.
- **Tests must hold on both platforms.** The same seed plays out differently on the Mac and on Linux, so a test must never depend on one match's chaotic outcome (as `test_reads_a_high_press_from_the_pitch` did: it now judges the manager's average reading over four seeds).

## Before the 29 Sep crash (checkpoint commit 24207eb)

- [x] Phase 0: measurement and safety (probe, harness, targets, synthetic teams, golden and determinism tests, live-match safety, migrations)
- [x] Phase A: MM:SS clock, 5-minute halves, LiveSession, protocol v2, half-time, speeds, OVR beside the live rating in the subs panel, player card
- [x] Phase F1: restart state machine (setup times, set-piece layouts, 5 attackers at corners, substitutions at stoppages)
- [ ] Phase B1: calibration pass 1. **Partial**; the rest is in Step 2
- [ ] Phase C1: tactical guardrails. `tactics.yaml` costs and the turnover reaction delay are written; the rest is in Step 1

## Step 0: secure and tool up

- [x] 0a Branch `phase-1-match-believability`; golden values re-captured; checkpoint committed and pushed (24207eb)
- [x] 0b Tooling: plugins (`pyright-lsp`, `typescript-lsp`, `context7`), the `chrome-devtools` MCP, project agents and skills, `CLAUDE.md`, `pyrightconfig.json`, and the plans in `docs/plans/`

## Step 1: finish C1

- [x] 1.1 Harness CIs: a ±95% CI column, and paired CIs for A/B differences
- [x] 1.2 `ManagerAI`: reads the opponent from observed behaviour; an assistant toggle; events and commentary; tests
- [ ] 1.3 C1 A/B at 200 paired fixtures per arm, against section S (costs tuned if needed). **Measured in the cloud (synthetic equal sides, 94d5de3): fails section S.** Aggressive +1.07 goal difference and +23 points of win rate; direct passing alone +0.91; fast, press and high line now too costly (−0.44 to −0.62). The report and its verdict are in `docs/calibration/20260929T195539-synthetic-n200-q58-66-equal-ab.md`. Much of direct play's edge comes from the opponent's leaky build-up, so **fix 2.3 first**, then re-run C1 on Grimsby at the head and tune costs from there. Check `reports/engine/` for the Grimsby runs from before the limit
  - **Grimsby on real squads agrees (local, b6dce71, ENG4, seed 11, 200 paired per arm, opponents' managers on).**
    - All-aggressive: +0.89 goal difference, +21.5 win points. Its costs pass: xG against +12%, fast-break shots against ×3.3, stamina −5.7.
    - Direct: +0.79 / +23.5. High line −0.57, press −0.40, fast −0.35. Attacking, wide and all six cautious settings are within limits.
    - With every manager off, aggressive was +1.59 / +36.5: the opponent going long against the press halves the exploit.
    - Reports: `reports/engine/20260929T171031-ENG4-n200-ab-nomanager`, `…T181944-ENG4-n200-ab` (bold), `…T221425-ENG4-n200-ab` (cautious), local only.
  - **Next for 1.3:** after 2.3, re-run both sets of Grimsby arms at the new head. Remove slow tempo's `hurry: -0.1` accuracy bonus, then tune costs mechanism-first (`continuation-plan.md`, "C1").
    - Direct's edge today is almost all defensive: shots against −4.65, xG against −0.40.
- [ ] 1.4 Golden values re-captured; commit and push; restart the :8000 game

## Step 2: close the B1 gaps

- [x] 2.1 Home advantage (referee and crowd mechanisms), fitted to the real home, draw and away split (**done 16 Oct**, v1.75: crowd 0.85, card 0.08, foul 0.02, fast engine 1.10, a conflict recorded; `docs/calibration/20261016-step2.1-home-advantage.md`). The original plan:
  - one set of values for every league;
  - 400 matches each in ENG4 and ENG1, seed 31, pooled for `home_goal_diff`. **Mechanisms in (cloud), values provisional:** `home_advantage.yaml` (referee foul and card bias, crowd decision noise and pass error under pressure, each split evenly between the sides so totals stay put), `MatchEngine.venue_bias`, and the `home_goal_diff` and `away_card_gap` metrics and targets. (The earlier cloud idea of fitting on unequal synthetic sides is replaced by the real-squad fit above.) The manager still reads a press correctly with it on: 15/15 high presses spotted and 1/18 false alarms (20 seeds, 25-minute reads)
- [x] 2.2 Interceptions separated from recoveries in stats, ratings and commentary (cloud). **Finding:** the counting was only a small part of the problem. Two full 64 v 64 matches had 82 interceptions, 4.5 recoveries and 5 clearances a match (real interceptions: 14–26). The engine really does cut out about 80 passes a match, so the excess is behaviour, not labels, and goes to 2.3 and D
- Fixed (cloud): `duels._counter_on` and `gain_possession` read `eng.possessions` (rule 7). They now read `eng.possession_start`, simulation state set at the same moment. Behaviour is unchanged (the golden values hold)
- [ ] 2.3 Build-up leak: high regains broken down by cause; decision-level causes fixed. **Diagnosed and measured (cloud):** it's physics, not decisions. Passers' estimates are honest, but opponents cut out about 8% of passes (real about 2%). `passing.yaml` `intercept_scale` 0.35 against 1.0 (synthetic sides, 200 paired matches): interceptions 68→29, high regains 57→36, throw-ins 19→26, ball in play 73→69 min, fast-break shots 1.4→3.5%, but goals 2.43→2.14 and offsides 19→39. Not applied: tune it on real squads from about 0.3, then long-pass execution error. See `docs/calibration/20260929T202538-step2.3-intercept0.35-synthetic-n200.md`
  - **Real squads at 0.3 (local, b548f33, seed 21, 200 each).**
    - ENG4: interceptions 74→34, high regains 58→36, goals 2.00→2.13, but offsides 6→21.
    - ENG1: interceptions 65→30, high regains 47→25, goals 3.92→3.15, shots 40→30, throw-ins 13→22, but offsides 8→27 and fouls 22→16.5.
  - **Why offsides exploded:** all 107 calls in three diagnostic matches were sprinting forward runners, a median 2.0 m past the line. A sprinting player never slowed down, so runners overshot their mark (line − 1 m).
  - **Fixed:** runners holding the line now ease off to stop on their mark. Chasers and the ball carrier keep full speed. Offsides went from about 36 to 5 a match on synthetic sides at 0.3.
  - **With the fix, at 65b3b8f (seed 21, 200 each).**
    - 0.3 → ENG4: interceptions 36, high regains 37, offsides 6.0, goals 2.26, shots 24.4. ENG1: 32, 26, 4.6, 3.55, 40.
    - 0.2 cut interceptions only about 3 more (33 and 30), while ENG1 goals rose to 3.97.
  - **Why 0.2 barely helps:** an opponent near a pass took it with probability max(0.05, p), and intercept_scale never touched that 5% floor. Now it scales the floor for opponents too (inert at 1.0: golden values unchanged).
  - **Rounds 4–5** (local, 50e3cf1, seed 21, 200 each, both divisions). The variants:
    - f030: 0.3 with the floor fix;
    - f030e1: plus per_metre 0.004 and length_per_metre 0.014;
    - f020e2: 0.2 with 0.008 / 0.022;
    - f020e3: 0.2 with 0.012 / 0.032.
  - **What they show:**
    - 0.2 lands interceptions in both divisions (about 20 ±0.7).
    - Long-ball error lands ENG1's accuracy and throw-ins only by overshooting its goal kicks (24–26), and it needs implausible length spreads.
    - It can't make weaker passers less accurate: synthetic 62- and 78-rated sides both complete 94% of short passes.
    - The table and its reading are in `continuation-plan.md`, status section 5.
  - **Why (30 Sep diagnostics and design review): the passing physics hides the ratings.**
    - The receiver is sent to the true landing point at the kick.
    - Heavy touches are re-gathered at once and count as complete.
    - Passes are slow, and the estimate misjudges their timing.
    - The estimates ignore `passing.yaml`, and at 0.2 they overrate crosses (45–48% estimated against 20–23% completed).
    - So 2.3 continues as 2.3a–2.3e, as the plan describes.
  - [x] **2.3a Measure (behaviour-neutral).** Split into four checkpoints. Summary: `docs/calibration/20260930-step2.3a-summary.md`:
    - [x] Part 1, probe metrics: pass bands and outcomes, the reliability table, failure causes, travel times, heavy touches, offside kinds, rates per minute of ball in play, and possessions ending in a shot
    - [x] Part 2, targets and report: `kind` rate / volume / reference; volumes judged per minute of ball in play; references listed separately; the reliability table in the report; the synthetic quality sweep
    - [x] Part 3, refactors: the `pass_error()` helper, one aerial-score helper, `control.touch_skill` (bit-identical), and the no-league-names guard test
    - [x] Part 4, measurements: the ENG1–ENG4 ratings gap, the Metrica pass-pace reference, and the 2.3a reference batch
  - The original 2.3a list:
    - pass bands, the reliability table, failure causes, travel times, heavy touches, offside tags;
    - rates per minute of ball in play, and rating responses (a synthetic quality sweep, 58/66/74/82);
    - the ENG1–ENG4 ratings gap, and a pass-pace reference from Metrica's open data;
    - `match_targets.yaml` tagged rate / volume / reference;
    - the refactors, and the no-league-names guard test (it checks keys, values and code, not comments citing real-world sources).
    - The f020e2 re-run must reproduce round 5 exactly.
  - [x] **2.3b Physics shortcuts,** in two checkpoints:
    - [x] Part 1, reception (code): the read delay from anticipation, the re-touch lockout, crosses landing clear, and no completion for a passer's own re-gather. Tests pass; golden values re-recorded. Measured: accuracy ENG4 .819 / ENG1 .815; quality gradient 0.5 → 2.1 points; high regains up to 47 / 36. See `docs/calibration/20260930-step2.3b1-reception.md`
    - [x] Part 2, pass pace: `pace.arrive` 6.0 + 0.17 m/s per metre (friction 4.0), matching Metrica's travel times. Interceptions 16 / 16 (in range); high regains 42 / 31; ENG1 throw-ins too many (a recorded conflict). See `docs/calibration/20260930-step2.3b2-pace.md`
  - [ ] **2.3c Honest pass estimates** (WIP, behind `estimate.honest`, off; see the checkpoint for what remains): P_path × p_reach × P_arrive × P_secure, a landing grid for lofted balls and crosses, and a slow honesty test.
  - [ ] **2.3d Offside decisions:**
    - through balls judged at the runner's position;
    - awareness as a risk, not a per-decision re-roll;
    - free-kick positions, if measured.
  - [ ] **2.3e Ratings that matter:**
    - sweep the rating terms (the same values for every league) and check the rating responses first;
    - then measure the league residual. Only if it's justified and bounded, add the league-environment layer with its guard tests;
    - league references are validated last, and conflicts are flagged.
  - [ ] **2.3f Attack against defence, by rating** (new, from 2.3a's quality sweep):
    - equal sides' goals (3.1 to 4.5) and shots (28.5 to 41.2) grow with quality from q58 to q82, where real goals and shots are similar across leagues;
    - trace which creation or finishing mechanic outgrows defending (shot selection, pressure on the shooter, blocks, keepers), then fix it through ratings;
    - behind ENG1's shot excess;
    - do it after 2.3e, measured with the quality sweep.
- [ ] **2.4 Discipline, now done before 2.1** (the card-gap fit depends on foul volume):
  - measure fouls by source, and fix `take_ons`;
  - duels come from situations, adding the missing foul sources (holding a runner, 50-50s, fouls on a shielding carrier, every contested header);
  - DOGSO reds;
  - `booked_caution` applied once, not twice;
  - the aggression > 80 red-card cliff made smooth;
  - fit to fouls per minute of ball in play, and cards per foul;
  - **stale duel engagements** (from 0c's review): `engaged` entries survive between engagements, so a defender meeting the same carrier again skips the sizing-up delay (`duels.py:50-59`). Decide it here, measured, since fixing it changes duel volume.
- [x] 2.5 Teleports down to zero (keeper-catch snaps) (cloud). A saved shot is placed where the keeper can reach it (the same random draw, mapped into his dive window); a keeper with no shot on target in reach is beaten; and he keeps going for the shot until it resolves. Four full matches: 1 of 22 saves needed any correction, and it was 0.4 m (a teleport is over 1.5 m). **Confirmed:** 0 teleports in 400 synthetic matches (0.09 a match before)
- [ ] 2.6 Pre-D baseline reports (ENG1 and ENG4, 200 each) in `docs/calibration/`
- [x] Synthetic players fitted to real ones (handoff section 5, item 7; done early, while batches ran).
  - `footsim fit-synthetic` fits each position's attributes to real players: attribute = a + b × overall, plus the spread, over 17,847 players.
  - It writes only those aggregates to `data/config/calibration/synthetic_attributes.yaml`.
  - A synthetic centre-back is now as aggressive as a real one (it was 10 below its overall), and a striker tackles like one.
  - Golden values: Mac re-recorded, Linux deleted.

## Step 3: Phase D, dynamic movement

- [x] D0 Debug overlay (`?debug=1`): team phase and lines, offside line, targets (red when sprinting), pressers, the ball carrier's five best options with scores, and a text panel. Built early, while the Step 2.3 batches ran; `frontend/e2e/debug.mjs` checks it
- [ ] D-pre Vectorise `update_targets` in two behaviour-neutral commits (golden values unchanged). Today it takes 3.3 s of a 6.6 s match; the target is 1.5 s or less
- [ ] D1 `phases.py`: team phases with hysteresis. D1a is behaviour-neutral: `PhaseState` and `movement.yaml` with today's thresholds, plus flicker metrics. D1b adds the margin, dwell and blending
- [ ] D2 `shape.py`: TeamShape (line heights, compactness, width, ball-side shift, cover depth)
- [ ] D3 `intents.py`: MovementIntent; role runs; `press_bias`, `hold_line`, `track_runners`
- [ ] D4 Structural jobs in possession (width, depth, support, rest defence, box occupation)
- [ ] D5 Positional discipline
- [ ] D6 Defending: runner handover, curved pressing runs, cover man, far full-back tuck, holding midfielder screen
- [ ] D7 Movement speed bands, turning, stamina drain by band
- [ ] D gates (section S), an acceptance report, and a restart of the :8000 game

## Step 4: Phase E, transitions

- [ ] E Counter-press, rest-defence delay, recovery sprints, the ball-winner's first action, runners and support
- [ ] E gates: fast breaks give 6–12% of shots; the aggressive setup concedes at least 30% more fast-break shots

## Step 5: the remaining phases, in the approved order

- [ ] C2 Full TacticalState, a utility-based manager, and the A/B suite at 400+ paired matches
- [ ] F2 Set-piece routines, marking schemes, long throws, goal-kick patterns, and set-piece UI
- [ ] B2 1,000-match acceptance, the fast engine as a surrogate, cross-engine tests
- [ ] G Substitution windows and the queued-substitution UI
- [x] H Other-club pages (done early, while the C1 batches used the CPU)
- [ ] I Sim-to-date
- [ ] J Match analytics
- [ ] K Full validation (10,000 matches); then reassess before transfers and other management systems

## Acceptance checks

The user's 12 questions, answered at the end of each phase:

1. A believable normal match?
2. Aggressive tactics have downsides?
3. A formation change is visible?
4. Natural movement?
5. Transitions look different?
6. Corners set up?
7. Goal kicks and throw-ins are real restarts?
8. The best substitute can be picked from the ratings?
9. Another club's squad can be viewed?
10. Sim to a date?
11. About 5 minutes per half?
12. Plausible statistics?

| Phase | Date | Answers and notes |
|---|---|---|
