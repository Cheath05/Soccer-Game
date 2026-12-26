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
  AI against AI: 3-minute halves have 1.3 goals and 9 shots in about 9 real minutes, 6 have 2.5 and 13, 10 have 2.4 and 18.
- **Moments** (the other choice). The match skips to the play he's in, shows the run-up, and hands over in real time.
  Between them the AI plays him. About 40 of them, ten minutes in all.
- **Engine** (`match/engine/own_man.py`, `own_man.yaml`): the pad is applied between two ticks and logged, so a match
  can be replayed. He runs where the stick says at the pace his ratings allow; passes, shots and tackles are his to
  choose, and his ratings say how well they come off. With nobody played, nothing changes (the reference values say so).
- **The AI round him** doesn't count on him to press, mark or chase, and hears him call.
- **Session** (`match/live/play.py`): the engine runs one tick ahead of the picture at most.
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

## Later stages, each waiting for the user

2. High school: star rating, position and style; a senior season of a few games, a few moments each; offers.
3. College: the coach's trust, a place in the side, transfers, the draft. The game has all of it from the coach's side.
4. Professional: the agent (tiers, pay, moves, loans), contracts, internationals.
5. Points for the ratings, to a limit set by his potential. Goalkeepers. Difficulty levels.
