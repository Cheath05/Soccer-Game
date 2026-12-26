"""Duels for the ball: tackles, take-ons, fouls and cards.

Only the defender closest to the ball carrier challenges him. He first sizes the carrier up
(quicker with better anticipation), then either commits to a tackle, at a rate per second
set by his instructions, aggression and fatigue, or keeps jockeying, which is pressure
without a tackle. A carrier who chose to run at a defender takes him on, once; one who only
finds a man in his way nearly always checks. A beaten defender may stop a counter-attack with
a tactical foul. A foul's severity decides the card. Parameters: data/config/match/duels.yaml.
"""

import math
from typing import TYPE_CHECKING, Any

import numpy as np

from footsim.match.engine import actions, own_man
from footsim.match.engine.pitch import (
    LENGTH,
    MID_Y,
    PENALTY_SPOT,
    clamp,
    in_box,
    in_own_box,
    norm,
)
from footsim.match.quick import INJURIES, INJURY_WEIGHTS
from footsim.match.report import RED_DOGSO, RED_SECOND_YELLOW, RED_STRAIGHT, Injury
from footsim.match.synthetic import usual_rating

if TYPE_CHECKING:
    from footsim.match.engine.engine import MatchEngine

INJURY_IN_FOUL = 0.012  # chance a foul injures the player fouled
DT = 0.1  # seconds per engine tick


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def contest(eng: "MatchEngine", i: int, opps: np.ndarray, gaps: np.ndarray) -> bool:
    """The ball carrier ``i`` under challenge this tick, from whichever of the outfield opponents
    ``opps`` is closest (``gaps`` m away). True if he lost the ball (or was fouled), so play has
    moved on."""
    p = eng.defs.duels
    if not len(opps):
        return False
    if eng.own is not None and eng.own.on:  # somebody playing him says when he goes in
        gaps = np.where(opps == eng.own.i, np.inf, gaps)
    nearest = int(np.argmin(gaps))
    k, gap = int(opps[nearest]), float(gaps[nearest])
    if gap > p.engage_radius or eng.t < eng.tackle_ready[k]:
        eng.engaged.pop(k, None)
        return False
    carrier, since, last = eng.engaged.get(k, (-1, 0.0, -1.0))
    # Missing one tick (someone else nearest for a moment) keeps it going; missing two lets it
    # lapse. Halfway between, so the clock's rounding can't tip it either way.
    if carrier != i or eng.t - last > 2.5 * DT:
        since = eng.t  # a new engagement, or one he had let lapse: he sizes the carrier up again
        if eng.t - eng.got_at < 1.5 * DT:
            since -= p.reaction[1]  # he was tight on him before the ball came, and ready for it
    eng.engaged[k] = (i, since, eng.t)

    # A carrier running with the ball into a defender who blocks his path takes him on if that's
    # what he set out to do, and otherwise (nearly always) checks and looks for something else.
    speed = float(norm(eng.vel[i]))
    if (eng.carry_target is not None and speed > p.take_on_speed and gap < p.contact_radius
            and eng.t >= eng.take_on_ready.get((i, k), 0.0)):
        heading = eng.vel[i] / speed
        if float((eng.pos[k] - eng.pos[i]) @ heading) > 0.6 * gap:
            eng.take_on_ready[(i, k)] = eng.t + p.take_on_cooldown
            appetite = (p.take_on_appetite * (eng.a(i, "dribbling") + eng.a(i, "flair")) / 160
                        * (1 + eng.role[i].on_ball.dribble_bias))
            if eng.taking_on or eng.rng.random() < appetite:
                eng.taking_on = False
                return duel(eng, k, i, gap, crowd(eng, gaps), take_on=True)
            eng.carry_target = None  # checks: pulls up, and decides again
            eng.carry_urgent = False
            eng.carry_effort = 0.0
            eng.target[i] = eng.pos[i]
            eng.urgent[i] = False
            eng.decide_at = min(eng.decide_at, eng.t + 0.2)
            return False

    low, high = p.reaction
    reaction = high - (high - low) * eng.judges(k, "anticipation") / 100
    if eng.t - since < reaction:
        return False
    others = crowd(eng, gaps)
    rate = _tackle_rate(eng, k, i, eng.t - since) * (1 + p.crowd.tackles * others)
    if own_man.playing(eng, i):
        rate *= own_man.dawdles(eng, i)
    if eng.rng.random() >= rate * DT:
        return False
    return duel(eng, k, i, gap, others, take_on=False)


def crowd(eng: "MatchEngine", gaps: np.ndarray) -> int:
    """How many opponents besides the nearest are round the man on the ball, given how far off
    each of them is."""
    rules = eng.defs.duels.crowd
    return min(int(np.count_nonzero(gaps < rules.within)) - 1, rules.most) if len(gaps) else 0


def tackle_score(eng: "MatchEngine", k: int, sliding: bool = False,
                 near_own_goal: bool = False) -> float:
    """How good defender ``k`` is at winning the ball off a carrier: his side of a duel, and
    what a carrier weighs up before running at him (actions._carry_options)."""
    score = eng.skill(k, "slide" if sliding else "tackle")
    if near_own_goal:
        score += 6.0  # near their own goal defenders commit, with cover behind them
    return score


def temper(eng: "MatchEngine", k: int) -> float:
    """How readily defender ``k`` fouls: his aggression, against what's usual in a side as good as
    his. A rating rises with ability, and a man is no calmer for playing in a lower league."""
    side = eng.sheets[int(eng.team_of[k])].overall
    level = eng.defs.duels.temper_level
    group = eng.defs.positions[eng.players[k].player.primary_position].group  # wherever he plays
    lower = usual_rating(group, "aggression", level) - usual_rating(
        group, "aggression", side or level)
    return clamp(eng.a(k, "aggression") + lower, 1.0, 99.0)


def dribble_score(eng: "MatchEngine", i: int) -> float:
    """How good carrier ``i`` is at keeping the ball from a challenge: his side of a duel."""
    return eng.skill(i, "dribble")


def smother_chance(eng: "MatchEngine", keeper: int, i: int) -> float:
    """How likely ``keeper`` is to get the ball going down at the feet of ``i``."""
    alone = eng.skill(keeper, "save_alone")
    return _sigmoid((alone - dribble_score(eng, i)) / 12 + eng.defs.duels.smothers.edge)


def smother(eng: "MatchEngine", i: int) -> bool:
    """A man with the ball in their box has got right up to their keeper, who goes down at his
    feet: he has it, brings him down, or is left on the ground. True if play has moved on."""
    rules = eng.defs.duels.smothers
    team = int(eng.team_of[i])
    k = eng.keeper(1 - team)
    if k is None or eng.t < eng.tackle_ready[k] or not in_own_box(
            *eng.to_att(1 - team, *eng.pos[i].tolist())) or not in_own_box(
            *eng.to_att(1 - team, *eng.pos[k].tolist())):
        return False
    if float(norm(eng.pos[k] - eng.pos[i])) > rules.reach or eng.rng.random() >= rules.rate * DT:
        return False
    out, _ = eng.to_att(1 - team, *eng.pos[k].tolist())
    told: dict[str, Any] = {"carrier": i, "xa": round(out, 1), "sliding": True, "kind": "smother"}
    if eng.rng.random() < rules.fouls:
        eng.emit("duel", 1 - team, k, outcome="foul", **told)
        commit_foul(eng, k, i, sliding=False, source="tackle")
        return True
    if eng.rng.random() < smother_chance(eng, k, i):
        eng.emit("duel", 1 - team, k, outcome="won", **told)
        eng._announce("claim", 1 - team, f"{eng.players[k].player.name} smothers it at the feet "
                                         f"of {eng.players[i].player.short_name}")
        actions.gain_possession(eng, k, how="claim")
        return True
    eng.emit("duel", 1 - team, k, outcome="beaten", **told)
    eng.commentate(team, f"{eng.players[i].player.short_name} goes round the keeper")
    eng.tackle_ready[k] = eng.t + eng.defs.duels.beaten_recovery
    eng.vel[k] *= 0.2
    return False


def _tackle_rate(eng: "MatchEngine", k: int, i: int, engaged: float = 0.0) -> float:
    """Tackle attempts per second by defender ``k`` who has been on carrier ``i`` for ``engaged``
    seconds."""
    p = eng.defs.duels
    team = int(eng.team_of[k])
    x, y = eng.to_att(team, float(eng.pos[i, 0]), float(eng.pos[i, 1]))
    rate = p.tackle_rate_deep if x < 35 else p.tackle_rate
    if x >= eng.defs.defending.press.danger:  # near our goal every side goes in alike
        rate *= float(eng.effect(team, "pressing").commits)
    rate *= 0.6 + eng.a(k, "aggression") / 250
    rate *= 0.7 + 0.3 * float(eng.stamina[k])
    if in_own_box(x, y):
        rate *= p.careful_in_own_box
    if x < 35:  # he can't let him stand there with it
        rate *= 1 + p.patience.grows * max(0.0, engaged - p.patience.after)
    return rate


def _foul_chance(eng: "MatchEngine", k: int, i: int, sliding: bool, from_behind: bool) -> float:
    """How likely defender ``k``'s challenge on carrier ``i`` is to be a foul: his temper, how well
    he times a tackle, the way he goes in and where they are."""
    p = eng.defs.duels
    defending = int(eng.team_of[k])
    carrier_x, carrier_y = eng.to_att(defending, float(eng.pos[i, 0]), float(eng.pos[i, 1]))
    foul = p.foul_chance * temper(eng, k) / 65
    foul *= (1.3 if sliding else 1.0) * (1.25 if from_behind else 1.0)
    timing = p.foul_timing
    foul *= clamp(1 + timing.per_point * (
        timing.reference - eng.skill(k, "slide" if sliding else "tackle")),
        timing.least, timing.most)
    foul *= p.fouls_by_place.at(carrier_x)
    if in_own_box(carrier_x, carrier_y):
        foul *= p.box_foul_scale
    elif denies_goal_chance(eng, k, i):  # he'd be sent off for it, and he knows it
        foul *= p.dogso.care
    if eng.yellows[k]:
        # A booked player stays on his feet, whoever starts the duel. (It also cut how often he
        # tackled until 2.4: applied twice, it made second yellows almost impossible.)
        foul *= p.booked_caution
    return float(foul * eng.venue_bias(defending, eng.defs.home_advantage.referee.foul))


def duel(eng: "MatchEngine", k: int, i: int, gap: float, others: int, take_on: bool,
         sliding: bool | None = None) -> bool:
    """Defender ``k`` goes in on the man on the ball, ``i``, ``gap`` m away, or is run at by him
    (``take_on``). ``sliding``: whether he goes to ground, if it isn't left to him. True if play has
    moved on."""
    p = eng.defs.duels
    team = int(eng.team_of[i])
    defending = 1 - team
    slides = p.slides
    tackler_x, _ = eng.to_att(defending, float(eng.pos[k, 0]), float(eng.pos[k, 1]))
    carrier_x, carrier_y = eng.to_att(defending, float(eng.pos[i, 0]), float(eng.pos[i, 1]))
    from_behind = tackler_x > carrier_x + 0.5  # he's chasing, not goal-side
    # He stays on his feet unless he's stretching for it, and then mostly when he's chasing: one
    # who's better at it sliding than standing goes down more.
    down, up = eng.a(k, "sliding_tackle"), eng.a(k, "standing_tackle")
    if sliding is None:
        sliding = gap > slides.stretching and eng.rng.random() < (
            slides.chasing if from_behind else slides.facing) * 2 * down / max(down + up, 1.0)
    kind = "take_on" if take_on else "tackle"
    if eng.rng.random() < _foul_chance(eng, k, i, sliding, from_behind):
        eng.emit("duel", defending, k, outcome="foul", carrier=i, xa=round(tackler_x, 1),
                 sliding=sliding, kind=kind)
        commit_foul(eng, k, i, sliding=sliding, from_behind=from_behind, source=kind)
        return True
    tackle = tackle_score(eng, k, sliding, near_own_goal=carrier_x < 35)
    dribble = dribble_score(eng, i)
    edge = (p.take_on_edge if take_on else p.tackle_edge) + p.crowd.edge * others
    edge -= own_man.fends(eng, i, take_on)
    if eng.rng.random() < _sigmoid((tackle - dribble) / 12 + edge):
        eng.emit("duel", defending, k, outcome="won", carrier=i, xa=round(tackler_x, 1),
                 sliding=sliding, kind=kind)
        eng.tackle_ready[k] = eng.t + p.tackle_cooldown
        eng.lines[eng.players[k].player_id].tackles += 1
        eng.commentate(defending, f"{eng.players[k].player.short_name} wins it with a tackle "
                                  f"on {eng.players[i].player.short_name}")
        # The man who has lost it has to size the other up before he can go for it himself.
        eng.tackle_ready[i] = max(float(eng.tackle_ready[i]), eng.t + 2 * DT)
        midfield, deep = p.keep_after_tackle
        out = actions.goes_out(eng, k)
        if not out and eng.rng.random() < (deep if carrier_x < 35 else midfield):
            actions.gain_possession(eng, k, how="tackle")
            return True
        if not out:  # poked away, up the pitch
            angle = float(eng.rng.normal(0, 1.0))
            direction = np.array([math.cos(angle) * eng.attack_dir[defending], math.sin(angle)])
            actions.runs_loose(eng, k, direction * float(eng.rng.uniform(*p.poked)))
        # It has gone from both of them: they have to turn and go after it.
        eng.touch_ready[[k, i]] = eng.t + eng.defs.passing.control.retouch_lockout
        return True
    eng.tackle_ready[k] = eng.t + p.beaten_recovery  # wrong-footed: needs a moment
    eng.emit("duel", defending, k, outcome="beaten", carrier=i, xa=round(tackler_x, 1),
             sliding=sliding, kind=kind)
    eng.vel[k] *= 0.2
    eng.commentate(team, f"{eng.players[i].player.short_name} skips past "
                         f"{eng.players[k].player.short_name}")
    if _counter_on(eng, i) and eng.rng.random() < p.tactical_foul_chance * (
            temper(eng, k) / 70) * (p.booked_caution if eng.yellows[k] else 1.0):
        commit_foul(eng, k, i, tactical=True, source="tactical")
        return True
    return False


def _counter_on(eng: "MatchEngine", i: int) -> bool:
    """Is carrier ``i`` running at a thin defence on a counter-attack?"""
    team = int(eng.team_of[i])
    start = eng.possession_start  # (team, time, x where it was won, how)
    if start is None or start[0] != team or eng.t - start[1] > 12 or start[2] > LENGTH / 2:
        return False
    x, _ = eng.to_att(team, float(eng.pos[i, 0]), float(eng.pos[i, 1]))
    if not 35 < x < 80:
        return False
    keeper = eng.keeper(1 - team)
    goal_side = sum(1 for k in eng.team_indices(1 - team) if k != keeper
                    and eng.to_att(team, float(eng.pos[k, 0]), float(eng.pos[k, 1]))[0] > x)
    return goal_side <= 3


def denies_goal_chance(eng: "MatchEngine", fouler: int, victim: int) -> bool:
    """Law 12: a foul on the ball carrier that denies an obvious goal-scoring opportunity. He's
    close enough to goal (duels.yaml ``dogso``) and no outfield defender other than the fouler
    is covering between him and the goal."""
    if eng.owner != victim:
        return False
    rules = eng.defs.duels.dogso
    team = int(eng.team_of[victim])
    vx, vy = eng.to_att(team, float(eng.pos[victim, 0]), float(eng.pos[victim, 1]))
    distance = math.hypot(LENGTH - vx, MID_Y - vy)
    if distance > rules.max_distance:
        return False
    to_goal = np.array([LENGTH - vx, MID_Y - vy]) / max(distance, 1e-6)
    keeper = eng.keeper(1 - team)
    for k in eng.team_indices(1 - team):
        if k in (fouler, keeper):
            continue
        dx, dy = eng.to_att(team, float(eng.pos[k, 0]), float(eng.pos[k, 1]))
        rel = np.array([dx - vx, dy - vy])
        along = float(rel @ to_goal)
        if 0 < along < distance and abs(rel[0] * to_goal[1] - rel[1] * to_goal[0]) < rules.corridor:
            return False  # he's covering
    return True


def commit_foul(eng: "MatchEngine", fouler: int, victim: int, *, sliding: bool = False,
                from_behind: bool = False, tactical: bool = False, source: str = "tackle") -> None:
    """A foul by ``fouler`` on ``victim``. ``source``: tackle, take_on, tactical or aerial."""
    p = eng.defs.duels
    team = int(eng.team_of[fouler])
    name = eng.players[fouler].player.name
    eng.stats[team].fouls += 1
    eng._announce("foul", team, f"Foul by {name}" + (", stopping the counter" if tactical else ""))
    pid = eng.players[fouler].player_id
    eng.player_fouls[pid] = eng.player_fouls.get(pid, 0) + 1
    low, high = p.aggression_cards
    aggressive = clamp((temper(eng, fouler) - low) / (high - low), 0.0, 1.0)
    if tactical:
        yellow, red = p.yellow.tactical, 0.0
    else:
        yellow = (p.yellow.base + p.yellow.sliding * sliding + p.yellow.aggressive * aggressive
                  + p.yellow.from_behind * from_behind)
        red = p.red.base + p.red.reckless * sliding * aggressive
    bias = eng.venue_bias(team, eng.defs.home_advantage.referee.card)
    yellow, red = yellow * bias, red * bias
    victim_team = 1 - team
    vx, vy = eng.to_att(victim_team, float(eng.pos[victim, 0]), float(eng.pos[victim, 1]))
    penalty = in_box(vx, vy)
    dogso = denies_goal_chance(eng, fouler, victim)
    if dogso:
        # Sent off for it, unless it was a challenge for the ball in his own area: the
        # penalty is punishment enough, and it's a caution (Law 12's double jeopardy).
        if penalty and source in ("tackle", "take_on"):
            yellow, red = 1.0, red
        else:
            red = 1.0
    roll = eng.rng.random()
    card = "none"
    at = (float(eng.pos[victim, 0]), float(eng.pos[victim, 1]))
    if roll < red:
        card = "red"
        eng.send_off(fouler, RED_DOGSO if dogso else RED_STRAIGHT)
    elif roll < red + yellow:
        card = "yellow"
        eng.yellows[fouler] += 1
        eng.lines[pid].yellow += 1
        eng.stats[team].yellow += 1
        eng.record_event("yellow", team, pid)
        eng.clock.ledger.add("card")
        eng._announce("yellow", team, f"Yellow card: {name}")
        if eng.yellows[fouler] >= 2:
            card = "second_yellow"
            eng.send_off(fouler, RED_SECOND_YELLOW)
    if eng.rng.random() < INJURY_IN_FOUL:
        injure(eng, victim)
    eng.emit("foul", team, fouler, at=at, victim=victim, card=card, penalty=penalty,
             tactical=tactical, xa=round(LENGTH - vx, 1), source=source, dogso=dogso)
    if penalty:
        spot = eng.to_pitch(victim_team, PENALTY_SPOT, MID_Y)
        eng._announce("penalty", victim_team, "PENALTY!")
        eng.clock.ledger.add("penalty")
        eng.award_restart("penalty", victim_team, spot)
    else:
        eng.award_restart("free_kick", victim_team, at)


def aerial_foul(eng: "MatchEngine", attacker: int, defender: int) -> bool:
    """A push as two men go up for a header: usually the attacker's. False if the referee lets it
    go, as he nearly always does a defender's in his own box."""
    p = eng.defs.duels
    ours = eng.rng.random() < p.aerial.pushes
    if not ours and in_own_box(*eng.to_att(int(eng.team_of[defender]), float(eng.ball[0]),
                                           float(eng.ball[1]))) \
            and eng.rng.random() >= p.box_foul_scale:
        return False
    eng.pass_info = None
    if ours:
        commit_foul(eng, attacker, defender, source="aerial")
    else:
        commit_foul(eng, defender, attacker, source="aerial")
    return True


def injure(eng: "MatchEngine", i: int) -> None:
    kind = int(eng.rng.choice(len(INJURIES), p=np.array(INJURY_WEIGHTS) / sum(INJURY_WEIGHTS)))
    name, median, spread = INJURIES[kind]
    days = max(1, int(round(median * math.exp(eng.rng.normal(0, spread)))))
    team = int(eng.team_of[i])
    sp = eng.players[i]
    eng.injuries.append(Injury(sp.player_id, eng.sheets[team].club_id, days, name))
    eng.record_event("injury", team, sp.player_id, detail=name)
    eng.clock.ledger.add("injury")
    eng.emit("injury", team, i, days=days, name=name)
    eng._announce("injury", team, f"{sp.player.name} is injured ({name})")
    eng.stamina[i] = min(float(eng.stamina[i]), 0.2)  # the AI will take him off
