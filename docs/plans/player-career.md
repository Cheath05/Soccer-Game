# A player career: high school to college to the pros

The user's request of 25 Dec 2026: play one man yourself, on a PS5 controller, from high school (with a star rating
you pick and then raise or lower) through college to the professional game, with stats to spend, an agent to find
clubs, and so on. **They asked for a trial first: one match, one outfield player.** The rest waits for their word.
Later the same night: the controls are to be like FC 27's defaults on a PS5 controller, with elements of that game.

## Stage 1: the trial match

- **Not recorded.** A friendly between the user's side and an opponent they pick. Nothing in the save changes.
- **Full match, in short halves** (the user's request of 26 Dec: "like how fc does it where it is 3 min halves"; the
  default). The play keeps its pace and the clock runs faster: 45 / minutes times. FC 27's choices of half length are
  3 to 10, 15 and 20 minutes ([fifauteam](https://fifauteam.com/fc-27-game-settings/)); nothing found says how EA scale
  the rest. A real match has a shot every two minutes of play, so six minutes of it would hold three. Everybody is
  livelier the shorter the halves are (`own_man.yaml` `short`): quicker on the ball, keener to go forward, shoot and run,
  looser marking, better finishing. Tiredness, substitutions and the managers go by the clock.
  The ball dead, the picture cuts to a second before it's taken (`play.py` `_cut`; at first it all went 8 times faster,
  and the user didn't want that): a match of 3-minute halves takes about 6.6 real ones.
  AI against AI: 3-minute halves have 1.3 goals and 9 shots in about 7.5 real minutes, 6 have 2.5 and 13, 10 have 2.4 and 18.
- **Moments** (the other choice). The match skips to the play he's in, shows the run-up, and hands over in real time.
  Between them the AI plays him. About 40 of them, ten minutes in all.
- **Feel** (the user's verdict on v1.286: "very slow... like in on a ice rink and also stuck in mud"). His man is moved by the
  page itself, 60 times a second (`match-viewer/legs.ts`), and the engine goes where the page says he is (`follows`; it's
  logged with the pad, so a match can still be replayed). In a browser: 25 ms from the stick to his first step, 0.43 s to
  full speed, 0.23 s to stop, 0.26 s to turn a right angle. The play goes at 1.35 times life (`tempo`), at one pace.
- **Help** (the user, 26 Dec: "smart adaptive passing and assisted passing for me as well as shooting and other things";
  `own_man.yaml` `assists`). With passes assisted, each ball that could be played near where he points is judged as the
  computer's own players judge theirs (`actions.estimate`), and the likeliest counts for more. The same moments played all
  three ways: passes completed 84% assisted, 79% semi, 65% manual; through balls 76, 73, 63; lobs and crosses 59, 48, 43;
  shots scored 15, 12, 1. What's shown on the grass (`aims`) is worked out by the code that plays it.
- **Engine** (`match/engine/own_man.py`, `own_man.yaml`): the pad is applied between two ticks and logged, so a match
  can be replayed. He runs where the stick says at the pace his ratings allow; passes, shots and tackles are his to
  choose, and his ratings say how well they come off. With nobody played, nothing changes (the reference values say so).
- **The AI round him** doesn't count on him to press, mark or chase, and hears him call.
- **Session** (`match/live/play.py`): the engine runs one tick ahead of the picture at most.
- **In time** (the user's emphasis of 26 Dec: "the game animations must be as in sync and correct as possible"). A leg takes
  0.3 to 0.5 s to swing, more than the engine is ahead, so the picture is told what's coming if nothing more is pressed
  (`engine/ahead.py`), and told again with every update. What the player presses takes a moment to reach the ball (`swings`:
  0.2 s for a pass, 0.28 for a shot, 0.16 for a tackle), his missed tackles and skill moves are seen, and men near the ball
  are painted for every picture. The controller shakes for his own touches, tackles and knocks.
- **His rating** (`match/live/marks.py`, `own_man.yaml` `marks`) goes up and down with each thing he does, and says what for.
  The game's own match rating is for ninety minutes and wants ten passes before it counts any, so it stood at 6.0 all through
  a short match. It's the number the later stages would go by (minutes, offers, points).
- **From FC 27** ([EA's notes](https://www.ea.com/games/ea-sports-fc/fc-27/news/pitch-notes-fc27-gameplay-deep-dive)): defending
  is by hand, and through balls go where the stick says. EA's own list of what makes a game feel slow
  ([FC 26](https://www.ea.com/games/ea-sports-fc/fc-26/news/pitch-notes-fc26-gameplay-responsiveness-update)) is input held up, and
  animations that start late or can't be broken off. Ideas for later: men who stumble after a knock and keep the ball,
  runs into the box at corners by hand, curved runs asked for, and a choice between quick and lifelike handling.
- **The pages:** `PlayPage.tsx` (Schedule, Play as a player) and `PlayMatchPage.tsx`; `play/controller.ts` reads the
  controller, `play/hands.ts` turns it into messages, and `look.me` has the camera keep him and the ball in the picture.
- **Not in the trial:** taking set pieces, goalkeepers, difficulty levels, switching player, touch controls.
- **Controller:** Apple's GameController in the iPhone, iPad and Mac apps (`ios/Footsim/Pad.swift`, both apps' file); the browser's own elsewhere; and a keyboard.

| Button | On the ball | A team-mate has it | They have it |
|---|---|---|---|
| Left stick, R2 | Move, sprint | the same | the same |
| X | Pass (R1: driven) | Call for a pass | Hold: close him down |
| Triangle | Through ball (L1: lifted) | Call for it in behind | - |
| Square | Lob or cross | Call for a cross | Slide tackle |
| Circle | Shoot (R1 finesse, L1 chip, L1+R1 power) | Tell him to shoot | Standing tackle |
| L2 | Shield | - | Jockey |
| L1 held | - | Take up his position | the same |
| R1 held | - | - | A team-mate goes to the ball |
| Right stick | Skill move | - | - |

## What the games out now get right and wrong (read 26 Dec 2026)

- **College Football 27, high school.** You pick 2 to 5 stars and how you play moves them
  ([ClutchPoints](https://clutchpoints.com/gaming/college-football-27-road-to-glory-guide)). The complaint of its reviews: only four
  games, made of set moments, where a fine play that isn't the one asked for counts as a failure
  ([SSBCrack](https://news.ssbcrack.com/college-football-27-review-road-to-glory-fails-to-impress-despite-gameplay-improvements/),
  [SmashPad](https://smashpad.com/ea-sports-college-football-27-review/)). Also scenes that can't be skipped, and points sold for money.
  **Here:** whole matches or his moments, as the user likes, judged by what he does in them (his rating), never by a script.
- **College.** Coach's trust comes from practice and leads to a place in the side; each week's time is shared out
  ([EA](https://help.ea.com/en/articles/ea-sports-college-football/road-to-glory/)). **Here:** trust from matches first, training second.
- **FC 27's player career.** Overall now moves with form, morale and fitness, growth comes in six shapes (early, late, long), and good
  play can raise a man's ceiling; computer team-mates and opponents have sliders of their own
  ([EA](https://www.ea.com/games/ea-sports-fc/fc-27/news/pitch-notes-fc27-career-mode-deep-dive)). Players complain that ratings are
  mean and unexplained, and that team-mates don't pass to them
  ([ratings](https://forums.ea.com/discussions/fc-27-career-mode-en/player-career-match-ratings/13804869),
  [team-mates](https://forums.ea.com/discussions/fc-26-game-modes-en/player-career---teammates/12623685); search extracts only, the pages
  wouldn't open). **Here:** the rating says what for; and he gets about a fifth of his side's passes when he moves and calls
  (an even share is a tenth).
- **New Star Soccer:** good for a few minutes or a few hours ([Trusted Reviews](https://www.trustedreviews.com/reviews/new-star-soccer-mobile-game)).
  **Here:** a week should take one press when nothing needs him.
- **How it really goes.** Division I coaches may talk to a player from 15 June after his second year of high school
  ([NCSA](https://www.ncsasports.org/mens-soccer/recruiting-rules-calendar)); many hold no more than 28. The MLS draft takes college players from their
  second year up, and a man may be drafted and stay in college
  ([MLS](https://www.mlssoccer.com/superdraft/news/2026-mls-superdraft-eligible-players)).

## Later stages, each waiting for the user

2. **High school.** Stars, position and style of his own; a senior season of about eight real matches. His rating each match, set
   against how good the opponents are, moves the stars; the game's own recruiting (`world/college/recruiting.py`) then has
   programs that need his position follow him and offer. He visits, picks and signs.
3. **College.** The coach's trust decides starts and minutes; transfers; the draft, or staying on. The game has all of it
   from the coach's side: what's new is seeing it from the player's.
4. **Professional.** An agent (tiers and a fee) who finds clubs, and does as he's told: more minutes, more money, a bigger club, a loan.
   Contracts, form, internationals.
5. **Stats.** Points earned by playing and training, dearer the higher a stat is, to a limit set by his potential, which
   very good seasons can raise a little. Nothing is ever for sale. Then difficulty levels (with team-mates' and opponents'
   settings apart), set pieces, and goalkeepers.

What has to be so before any of it: the trial is fun on the user's own controller.
