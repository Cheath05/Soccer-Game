"""The autosave after an action is made behind its answer (api/session.py), and nothing that
needs it goes on without it."""

import threading
from pathlib import Path
from typing import cast

import pytest

from footsim.api.session import CareerSession
from footsim.persistence.saves import SaveManager


class SlowSaves:
    """Saves that take until ``go`` is set, and count what was asked of them."""

    def __init__(self) -> None:
        self.go, self.begun = threading.Event(), threading.Event()
        self.made: list[str] = []
        self.wrong: Exception | None = None

    def autosave(self, slot: int) -> None:
        self.begun.set()
        assert self.go.wait(10)
        if self.wrong is not None:
            raise self.wrong
        self.made.append(f"autosave {slot}")

    def save(self, slot: int) -> None:
        self.made.append(f"save {slot}")


@pytest.fixture
def game(tmp_path: Path) -> tuple[CareerSession, SlowSaves]:
    session, saves = CareerSession(tmp_path, tmp_path / "world.sqlite"), SlowSaves()
    session.saves = cast(SaveManager, saves)
    session.slot = 2
    return session, saves


def test_an_action_doesnt_wait_for_it(game: tuple[CareerSession, SlowSaves]) -> None:
    session, saves = game
    session.autosave()
    assert saves.begun.wait(10) and not saves.made
    session.autosave()
    session.autosave()  # these two came while the first was being made: one more has them both
    saves.go.set()
    session.settle()
    assert saves.made == ["autosave 2", "autosave 2"]
    session.settle()  # nothing to wait for


def test_leaving_the_career_waits_for_it(game: tuple[CareerSession, SlowSaves]) -> None:
    session, saves = game
    session.autosave()
    closing = threading.Thread(target=session.close)
    closing.start()
    closing.join(0.1)
    assert closing.is_alive() and session.slot == 2
    saves.go.set()
    closing.join(10)
    assert saves.made == ["autosave 2"] and session.slot is None
    session.autosave()  # no career: nothing to save
    session.settle()
    assert saves.made == ["autosave 2"]


def test_saving_by_hand_and_in_a_sim_are_done_when_they_return(
        game: tuple[CareerSession, SlowSaves]) -> None:
    session, saves = game
    saves.go.set()
    session.autosave_now()
    session.save()
    assert saves.made == ["autosave 2", "save 2"]


def test_the_next_action_says_it_failed(game: tuple[CareerSession, SlowSaves]) -> None:
    session, saves = game
    saves.go.set()
    saves.wrong = OSError("the disk is full")
    session.autosave()
    session.settle()
    saves.wrong = None
    with pytest.raises(OSError, match="the disk is full"):
        session.autosave()
    session.settle()  # and that one was made
    assert saves.made == ["autosave 2"]
    session.autosave()
    session.settle()
