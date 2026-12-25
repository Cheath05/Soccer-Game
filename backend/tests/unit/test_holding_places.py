"""Saving places for the better recruits (world/college/holding.py; the user's request of 25 Dec),
on a hand-built board: a recruit ready to commit waits while there isn't room for him beside a
better one still deciding, takes his next offer once he's waited long enough, and gets the place
if the better one goes elsewhere."""

from collections import Counter
from datetime import date

import pytest

from footsim.world.college import recruiting as rc
from footsim.world.college.holding import Holding
from footsim.world.context import World, get_world
from footsim.world.meta import CareerMeta

USER, RIVAL = 1, 2
BETTER, LESSER = 1, 2


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


def _recruit(rid: int, rank: int, position: str = "CB") -> rc.Recruit:
    hs = get_world().defs.college.recruiting
    return rc.Recruit(rid, position, position, "OH", 45.0, 55.0, 4, rank,
                      dict.fromkeys(("money", "prestige", "playing_time", "home", "attention",
                                     "pace"), 1.0),
                      0.0, rc.OPEN, None, None, f"Recruit {rid}",
                      rc.along(hs.expectations.prestige, rank),
                      rc.along(hs.expectations.share, rank))


def _board(world: World, places: int = 1, money: float = 6.0, needs: Counter[str] | None = None,
           own: set[int] | None = None, second: str = "CB") -> rc.Board:
    """The user's program with ``places`` left and offers out to a better recruit, still deciding,
    and a lesser one, ready."""
    meta = CareerMeta(world_seed=7, current_date=date(2026, 10, 5), season_id=1,
                      base_calendar="europe", user_club_id=USER, manager_name=None)
    programs = {}
    for club_id, prestige in ((USER, 70.0), (RIVAL, 40.0)):
        p = programs[club_id] = rc.Program(club_id, f"Program {club_id}", 2, "OH", prestige,
                                           money, 30.0)
        p.returning_count = world.defs.college.recruiting.programs.roster_max - places
    recruits = {BETTER: _recruit(BETTER, 60), LESSER: _recruit(LESSER, 400, second)}
    recruits[LESSER].readiness = 1.2
    board = rc.Board(world, meta, 2, date(2026, 10, 5), programs, recruits, {}, {})
    for rid in recruits:
        board.offer(rid, USER, 0.5)
    board.holding = Holding(board, [BETTER, LESSER], needs, own or set())
    return board


def _decide(board: rc.Board, rid: int, now: bool = False) -> rc.Recruit:
    r = board.recruits[rid]
    rc._decide(board, r, rc.starters(board.world), now=now, signing=False)
    return r


def test_he_waits_for_a_better_one_and_the_news_says_so_once(world: World) -> None:
    board = _board(world)
    assert _decide(board, LESSER).status == rc.OPEN
    assert board.holding is not None and board.holding.waiting == [LESSER]
    assert len(board.news) == 1 and "Recruit 1" in board.news[0]
    board.meta.recruits_waiting = [LESSER]
    _decide(board, LESSER)
    assert len(board.news) == 1


def test_the_better_one_never_waits_for_him(world: World) -> None:
    board = _board(world)
    board.recruits[BETTER].readiness = 1.2
    assert _decide(board, BETTER).club_id == USER


def test_he_commits_when_there_is_room_for_both(world: World) -> None:
    assert _decide(_board(world, places=2), LESSER).club_id == USER


def test_the_money_is_saved_too(world: World) -> None:
    assert _decide(_board(world, places=5, money=0.9), LESSER).status == rc.OPEN
    assert _decide(_board(world, places=5, money=1.0), LESSER).club_id == USER


def test_he_gets_the_place_when_the_better_one_goes_elsewhere(world: World) -> None:
    board = _board(world)
    board.recruits[BETTER].status = rc.COMMITTED
    assert _decide(board, LESSER).club_id == USER


def test_without_saving_places_the_first_to_decide_gets_it(world: World) -> None:
    board = _board(world)
    board.holding = None
    assert _decide(board, LESSER).club_id == USER


def test_he_takes_his_next_offer_once_he_has_waited_long_enough(world: World) -> None:
    board = _board(world)
    board.offer(LESSER, RIVAL, 0.5)
    r = board.recruits[LESSER]
    r.readiness = world.defs.college.recruiting.user.hold_patience - 0.1
    assert _decide(board, LESSER).status == rc.OPEN
    r.readiness += 0.2
    assert _decide(board, LESSER).club_id == RIVAL


def test_with_no_other_offer_he_goes_on_waiting(world: World) -> None:
    board = _board(world)
    board.recruits[LESSER].readiness = 9.0
    assert _decide(board, LESSER).status == rc.OPEN


def test_the_assistants_last_place_at_a_position_is_saved(world: World) -> None:
    """One centre-back needed, many places free: the assistant withdraws the other offer once it's
    filled, so the lesser one waits; at another position he needn't."""
    one = Counter({"CB": 1, "ST": 1})
    assert _decide(_board(world, places=8, needs=one, own={BETTER, LESSER}), LESSER
                   ).status == rc.OPEN
    assert _decide(_board(world, places=8, needs=one, own={BETTER, LESSER}, second="ST"), LESSER
                   ).club_id == USER
    # Two needed, or both offers the coach's own: room for both.
    assert _decide(_board(world, places=8, needs=Counter({"CB": 2}), own={BETTER, LESSER}), LESSER
                   ).club_id == USER
    assert _decide(_board(world, places=8, needs=one), LESSER).club_id == USER


def test_once_the_position_is_filled_the_assistant_withdraws(world: World) -> None:
    board = _board(world, places=8, needs=Counter({"CB": 1}), own={BETTER, LESSER})
    board.recruits[BETTER].readiness = 1.2
    _decide(board, BETTER)
    assert _decide(board, LESSER, now=True).status == rc.OPEN
    assert board.offers[(LESSER, USER)].status == rc.PULLED


def test_signing_day_asks_the_better_one_first(world: World) -> None:
    board = _board(world)
    # The lesser one comes first by id.
    board.recruits = {LESSER: board.recruits[LESSER], BETTER: board.recruits[BETTER]}
    rc._signing_day(board)
    assert board.recruits[BETTER].club_id == USER and board.recruits[LESSER].club_id is None
