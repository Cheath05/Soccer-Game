"""A penalty shootout is played out kick by kick, the same whether anyone watches or not, and
counts for nothing but who goes through."""

from collections import Counter

import numpy as np
import pytest

from footsim.core.rng import derive_rng
from footsim.match.engine.clock import SHOOTOUT
from footsim.match.engine.engine import MatchEngine
from footsim.match.live.session import LiveSession, replay
from footsim.match.penalties import decided
from footsim.match.report import Decider
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

SEED = 12


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _engine(world: World, seed: int, decider: Decider | None) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 73)
    away = synthetic_sheet(world.defs, world.picker, 2, 71, formation="4-4-2")
    return MatchEngine(world.defs, home, away, derive_rng(seed, "live"), record=False,
                       decider=decider)


def _level(world: World, seed: int, sent_off: int = 0) -> MatchEngine:
    """A match at the point where only a shootout is left."""
    engine = _engine(world, seed, Decider(extra_time=False))
    for i in range(1, 1 + sent_off):
        engine.send_off(i, "a second yellow")
    engine.played_to = engine.t
    engine._break_before(SHOOTOUT)
    return engine


@pytest.mark.parametrize(("score", "taken", "winner"), [
    ((3, 0), (3, 3), 0), ((3, 1), (3, 3), -1), ((4, 2), (5, 4), 0), ((4, 3), (5, 4), -1),
    ((4, 3), (5, 5), 0), ((5, 5), (6, 5), -1), ((5, 4), (6, 5), -1), ((5, 6), (6, 6), 1),
    ((2, 4), (4, 4), 1), ((0, 0), (0, 0), -1)])
def test_it_ends_once_one_side_cannot_be_caught(score: tuple[int, int], taken: tuple[int, int],
                                                winner: int) -> None:
    assert decided(score, taken) == winner


@pytest.mark.parametrize("seed", range(6))
def test_every_kick_is_taken_from_the_spot_in_turn(world: World, seed: int) -> None:
    engine = _level(world, seed)
    before = None
    while not engine.finished:
        here = engine.pos.copy()
        engine.step()
        if before is not None:  # nobody jumps from place to place
            moved = np.hypot(*(engine.pos - here).T)[engine.active]
            assert moved.max() < 3.0  # (a keeper's dive is the furthest)
        before = here
    so = engine.shootout
    assert so is not None and engine.pens == so.score and engine.pens[0] != engine.pens[1]
    assert so.winner == (0 if engine.pens[0] > engine.pens[1] else 1)
    # one each in turn, nobody twice before all his side have been, and none after it's won
    assert [k.team for k in so.kicks] == [(so.first + n) % 2 for n in range(len(so.kicks))]
    for team in (0, 1):
        takers = [k.taker for k in so.kicks if k.team == team]
        assert max(Counter(takers).values()) == (1 if len(takers) <= 11 else 2)
        best = [engine.players[i].player.attr("penalties") for i in takers[:11]]
        assert best == sorted(best, reverse=True)
    kicks = [e for e in engine.log if e.kind == "pen_kick"]
    assert len(kicks) == len(so.kicks)
    for e in kicks:
        assert abs(e.x - (94.0 if so.end > 0 else 11.0)) < 0.1 and e.y == pytest.approx(34.0)


def test_a_side_with_more_men_left_leaves_some_out(world: World) -> None:
    engine = _level(world, 1, sent_off=2)
    engine.run()
    assert engine.shootout is not None
    assert [len(side) for side in engine.shootout.order] == [9, 9]


@pytest.fixture(scope="module")
def league(world: World) -> MatchEngine:
    engine = _engine(world, SEED, None)
    engine.run()
    return engine


@pytest.fixture(scope="module")
def decider(league: MatchEngine) -> Decider:
    """The second leg of a tie that this score leaves level."""
    home, away = league.score
    return Decider(extra_time=False, first_leg=(away, home))


@pytest.fixture(scope="module")
def played(world: World, decider: Decider) -> MatchEngine:
    engine = _engine(world, SEED, decider)
    engine.run()
    assert engine.shootout is not None
    return engine


def test_it_counts_for_nothing_but_who_goes_through(league: MatchEngine,
                                                    played: MatchEngine) -> None:
    """The report of the ninety minutes is the one it would have been without it."""
    cup, plain = played.report(), league.report()
    assert (cup.home_pens, cup.away_pens) == played.pens
    assert plain.home_pens is None and not cup.extra_time
    assert (cup.home_goals, cup.away_goals) == (plain.home_goals, plain.away_goals)
    assert cup.home_stats == plain.home_stats and cup.away_stats == plain.away_stats
    assert cup.players == plain.players and cup.injuries == plain.injuries
    assert cup.fitness == plain.fitness


def test_watching_it_changes_nothing(world: World, decider: Decider,
                                     played: MatchEngine) -> None:
    session = LiveSession(_engine(world, SEED, decider), world,
                          world.defs.presentation, user_team=0)
    session.apply({"type": "speed", "value": 8}, 0.0)
    session.apply({"type": "resume"}, 0.0)
    now, tallies, breaks = 0.0, [], []
    while not (state := session.state(now))["finished"]:
        if state["at_break"]:
            breaks.append(state["next_period"])
            assert state["shootout"] is None
            if breaks[-1] == SHOOTOUT:  # nobody can come on now
                off = next(p for p in session.scenes.now["lineup"] if p["team"] == 0)
                on = session.engine.bench[0][0].player_id
                refused = session.apply({"type": "sub", "out": off["player_id"], "in": on}, now)
                assert refused is not None and "shootout" in refused
            session.apply({"type": "start_period"}, now)
        elif (shown := state["shootout"]) is not None:
            taken = [e for e in session.engine.log
                     if e.kind == "pen_over" and e.t <= state["t"] + 1e-6]
            assert len(shown["kicks"]) == len(taken)  # no more than has been seen
            if not tallies or tallies[-1] != shown["score"]:
                tallies.append(shown["score"])
        session.pump(now)
        now += 0.05
    engine = session.engine
    assert breaks == [2, SHOOTOUT] and tallies[0] == [0, 0]
    assert tuple(tallies[-1]) == engine.pens == played.pens
    assert engine.tick_count == played.tick_count
    assert engine.rng.bit_generator.state == played.rng.bit_generator.state
    again = _engine(world, SEED, decider)
    replay(again, 0, session.log)
    assert again.pens == engine.pens and again.pos.tobytes() == engine.pos.tobytes()


@pytest.mark.parametrize("way", ["highlights", "joins", "finish"])
def test_it_ends_the_same_however_it_is_watched(world: World, way: str) -> None:
    """In highlights, by a viewer who comes back to it, and with the rest of it skipped."""
    alone = _level(world, 3)
    alone.run()
    session = LiveSession(_level(world, 3), world, world.defs.presentation, user_team=0)
    session.apply({"type": "start_period"}, 0.0)
    if way == "highlights":
        session.apply({"type": "mode", "value": "highlights"}, 0.0)
    now, seen = 0.0, 0
    while not (state := session.state(now))["finished"]:
        assert now < 400
        seen = max(seen, len((state["shootout"] or {"kicks": []})["kicks"]))
        if seen == 3 and way == "joins":
            message = session.init_message(("Home", "Away"), now)
            assert len(message["shootout"]["kicks"]) >= 3
        if seen == 3 and way == "finish":
            session.finish()
            break
        session.pump(now)
        now += 0.05
    assert session.engine.finished and session.engine.pens == alone.pens
    if way != "finish":
        so = session.engine.shootout
        assert so is not None and seen == len(so.kicks)
